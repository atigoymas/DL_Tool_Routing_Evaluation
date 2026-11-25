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

from analysis.common import load_runs, save_result

METRIC = "confidence"
MEANING = "TODO: what this model's confidence represents, from its documentation"


def metrics(rows):
    """ECE, AUROC, wrong picks at confidence >= 0.8, and reliability bins.
    Tip: analyze.reliability() and analyze.auroc() already take rows with
    "confidence" and "correct"."""
    # TODO
    return {}


def fit_temperature(val_rows):
    """Temperature T for p' = sigmoid(logit(p) / T), minimizing negative log-likelihood
    on validation (a grid over T in 0.25..5 is enough). Clip p to [1e-4, 1 - 1e-4]."""
    # TODO
    return 1.0


def fit_isotonic(val_rows):
    """Isotonic regression from confidence to accuracy; return f(p) -> calibrated p."""
    # TODO
    return lambda p: p


def run(model):
    rows = load_runs()
    mine = [r for r in rows.get(model, []) if r.get("distractors", "random") == "random"]
    result = {
        "meaning": MEANING,
        "before": metrics(mine),
        "temperature": {},
        "isotonic": {},
        "status": "todo",  # set to "done" when implemented
    }
    # TODO: split mine into val/test, fit on val, apply to test, fill "temperature" and "isotonic"
    save_result(METRIC, model, result)
