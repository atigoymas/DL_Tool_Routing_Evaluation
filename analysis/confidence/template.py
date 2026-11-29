"""
Metric: is confidence a reliable warning? (slide 5)

Implemented by: Laya owner (the TODO functions below). Every member then runs it for their own model.

Question: is this model's confidence lower when it is wrong, is it calibrated,
and can recalibration fix it?

Run for one model (see the model files in this folder):
    python -m analysis.confidence.<laya|jev|llm|fallback>

Writes results/confidence/<model>.json:
    {
      "meaning": "one sentence: what this model's confidence represents",
      "before":      {"ece": x, "auroc": x, "high_conf_errors": n, "n_wrong": n, "reliability": [...]},
      "temperature": {"T": t, "ece": x, "auroc": x, "high_conf_errors": n, "reliability": [...]},
      "isotonic":    {"ece": x, "auroc": x, "high_conf_errors": n, "reliability": [...]},
      "status": "todo" | "done"
    }
Reliability bins use the format of analyze.py: [{"confidence", "accuracy", "n"}].
Fit recalibration on the "val" split, report on "test". Random-draw rows only.

Per model:
    laya, jev  their own confidence field
    llm        returns no confidence; either leave "before" empty and say so in "meaning",
               or add a confidence (log-probabilities, or agreement over 5 samples) and analyze it
    fallback   confidence of whichever router answered under jev_llm and laya_llm
"""

import math
import numpy as np
from sklearn.isotonic import IsotonicRegression
from analyze import reliability, auroc

from analysis.common import load_runs, save_result, by_case, load_summary

METRIC = "confidence"
MEANING = "TODO: what this model's confidence represents, from its documentation"


def metrics(rows):
    """Calculate confidence and calibration metrics."""

    rows = [
        r for r in rows
        if r.get("confidence") is not None
        and math.isfinite(r["confidence"])
        and 0 <= r["confidence"] <= 1
    ]

    if not rows:
        return {}

    reliability_bins, ece = reliability(rows)

    wrong = [r for r in rows if not r["correct"]]

    high_conf_errors = sum(
        r["confidence"] >= 0.8 for r in wrong
    )

    return {
        "ece": ece,
        "auroc": auroc(rows),
        "high_conf_errors": high_conf_errors,
        "n_wrong": len(wrong),
        "reliability": reliability_bins,
    }


def fit_temperature(val_rows):
    """Fit temperature on validation confidence scores."""

    rows = [
        r for r in val_rows
        if r.get("confidence") is not None
        and math.isfinite(r["confidence"])
        and 0 <= r["confidence"] <= 1
    ]

    if not rows:
        return 1.0

    p = np.array([r["confidence"] for r in rows])
    y = np.array([int(r["correct"]) for r in rows])

    p = np.clip(p, 1e-4, 1 - 1e-4)
    logits = np.log(p / (1 - p))

    best_t = 1.0
    best_loss = float("inf")

    for t in np.linspace(0.25, 5.0, 96):
        scaled = 1 / (1 + np.exp(-logits / t))
        scaled = np.clip(scaled, 1e-4, 1 - 1e-4)

        loss = -np.mean(
            y * np.log(scaled)
            + (1 - y) * np.log(1 - scaled)
        )

        if loss < best_loss:
            best_loss = loss
            best_t = float(t)

    return best_t


def fit_isotonic(val_rows):
    """Fit isotonic calibration on validation data."""

    rows = [
        r for r in val_rows
        if r.get("confidence") is not None
        and math.isfinite(r["confidence"])
        and 0 <= r["confidence"] <= 1
    ]

    if not rows:
        return lambda p: p

    p = np.array([r["confidence"] for r in rows])
    y = np.array([int(r["correct"]) for r in rows])

    calibrator = IsotonicRegression(
        y_min=0,
        y_max=1,
        out_of_bounds="clip"
    )

    calibrator.fit(p, y)

    return lambda p: float(calibrator.predict([p])[0])


def evaluate(rows, meaning):

    mine = [
        r for r in rows
        if r.get("distractors", "random") == "random"
        and r.get("confidence") is not None
        and math.isfinite(r["confidence"])
        and 0 <= r["confidence"] <= 1
    ]

    val = [r for r in mine if r.get("split") == "val"]
    test = [r for r in mine if r.get("split") == "test"]

    result = {
        "meaning": meaning,
        "before": metrics(test),
        "temperature": {},
        "isotonic": {},
        "status": "done",
    }

    if val and test:
        t = fit_temperature(val)
        isotonic = fit_isotonic(val)

        temperature_rows = []
        isotonic_rows = []

        for r in test:
            p = float(np.clip(
                r["confidence"], 1e-4, 1 - 1e-4
            ))

            logit = math.log(p / (1 - p))
            scaled = 1 / (1 + math.exp(-logit / t))

            temperature_rows.append({
                **r,
                "confidence": scaled,
            })

            isotonic_rows.append({
                **r,
                "confidence": isotonic(r["confidence"]),
            })

        result["temperature"] = {
            "T": t,
            **metrics(temperature_rows),
        }

        result["isotonic"] = metrics(isotonic_rows)

    else:
        result["status"] = "todo"

    return result


def run(model, meaning=MEANING):
    rows = load_runs()

    if model == "fallback":
        modes = {}

        for router in ("jev", "laya"):
            mode = router + "_llm"

            if not rows.get(router) or not rows.get("llm"):
                modes[mode] = {
                    "status": "todo",
                    "meaning": "Required model runs are missing."
                }
                continue

            summary = load_summary()
            policy = summary.get("fallback", {}).get(router, {})
            threshold = policy.get("chosen_threshold")

            if threshold is None or policy.get("chosen_on") != "val":
                modes[mode] = {
                    "status": "todo",
                    "meaning": "Validation-selected threshold required."
                }
                continue

            cases = by_case(
                {router: rows[router], "llm": rows["llm"]},
                "random"
            )

            selected = []

            for case in cases.values():
                first = case[router]
                confidence = first.get("confidence")

                keep = (
                    confidence is not None
                    and math.isfinite(confidence)
                    and confidence >= threshold
                )

                selected.append(first if keep else case["llm"])

            result = evaluate(
                selected,
                "Confidence of the selected router when available."
            )

            result["threshold"] = threshold
            result["n_selected"] = len(selected)
            result["n_with_confidence"] = sum(
                r.get("confidence") is not None
                and math.isfinite(r["confidence"])
                and 0 <= r["confidence"] <= 1
                for r in selected
            )

            modes[mode] = result

        save_result(METRIC, model, {
            "meaning": "Confidence of the final answering router.",
            "modes": modes,
            "status": "done" if all(
                r["status"] == "done" for r in modes.values()
            ) else "todo"
        })
        return

    mine = rows.get(model, [])

    if model == "llm" and mine and all(
        r.get("confidence") is None for r in mine
    ):
        save_result(METRIC, model, {
            "meaning": "LLM does not report confidence.",
            "before": {},
            "temperature": {},
            "isotonic": {},
            "status": "done"
        })
        return

    if model == "jev" and meaning == MEANING:
        meaning = "Jev's reported confidence for the selected tool."

    save_result(METRIC, model, evaluate(mine, meaning))
