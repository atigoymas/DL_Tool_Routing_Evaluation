"""
Metric: fallback, a fast router first and the LLM when unsure (slide 7)

Implemented by: Fallback-agent owner. Every member then runs it for their own model.

Question: what does this model contribute to an LLM fallback, at what cost?

Run for one model (see the model files in this folder):
    python -m analysis.fallback.<laya|jev|llm|fallback>

Writes results/fallback/<model>.json:
    {
      "chosen_threshold": t,                         # chosen on "val"
      "test": {"accuracy": x, "accuracy_ci": [lo, hi], "llm_share": x,
               "llm_calls_per_1000": n, "mean_latency_ms": ms},     # reported on "test"
      "curve": [{"threshold", "accuracy", "llm_share", "mean_latency_ms"}],
      "by_tools": {num_tools: ...},                  # the test results per tool count (5 ... 77)
      "triggers": {...},                             # fallback owner only, see below
      "status": "todo" | "done"
    }

Per model:
    laya, jev  this model as the first router: sweep t in 0.50..0.95 on val, choose
               the best, report on test, and the full curve on test. "alone" and
               "llm_alone" on test are the two ends the fallback sits between.
    llm        the LLM alone as the reference point: accuracy, mean and 95th-percentile
               latency, LLM calls per 1,000 (= 1000) and cost per 1,000 requests
    fallback   both modes at their chosen thresholds ("test": {"jev_llm", "laya_llm"},
               "chosen_threshold": {"jev", "laya"}), and the trigger comparison:
                 jev_conf   Jev confidence < t, Jev answers otherwise
                 laya_conf  Laya confidence < t, Laya answers otherwise
                 disagree   Laya and Jev pick different tools, Jev answers otherwise
                 either     jev_conf or disagree
               each trigger's t is chosen on val and reported on test; "best_trigger"
               is chosen on val too. Also writes results/fallback/hard_cases.csv: the
               test cases all three models get wrong, with an empty "label" column to
               hand-label (ambiguous request, likely mislabeled, genuinely hard). Labels
               already in that file are kept and counted into "hard_cases".

Random-draw cases that all three models answered (analysis.common.by_case).
Latency: routers that must run before the decision run in parallel (the slower one
counts); the LLM's latency is added when the request is sent to it.
"""

import csv
import json
import math
import os
import statistics as st
from collections import Counter

from analysis.common import by_case, load_runs, save_result

METRIC = "fallback"
THRESHOLDS = [round(0.5 + 0.05 * i, 2) for i in range(10)]
FALLBACK = "llm"
ROUTERS = ("jev", "laya")
Z = 1.96
HARD_CASES = os.path.join("results", METRIC, "hard_cases.csv")
TEST_CASES = os.path.join("data", "test_cases.json")
LABELS = ("ambiguous request", "likely mislabeled", "genuinely hard")


def wilson(k, n):
    if n == 0:
        return [None, None]
    p = k / n
    centre = (p + Z * Z / (2 * n)) / (1 + Z * Z / n)
    half = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / (1 + Z * Z / n)
    return [round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)]


def confident(row, t):
    return row.get("confidence") is not None and row["confidence"] >= t


def simulate(cases, send_to_llm, first="jev", runs=None):
    """Evaluate a policy; send_to_llm(case) -> bool where case = {model: row}.

    `first` answers when the request is not sent to the LLM; `runs` are the routers that
    run before the decision (default: just `first`).
    Return accuracy, accuracy_ci (95% Wilson), llm_share, llm_calls_per_1000, mean_latency_ms."""
    runs = runs or (first,)
    n = len(cases)
    if n == 0:
        return {}
    k = calls = 0
    latency = []
    for c in cases:
        before = max(c[r]["latency_ms"] for r in runs)
        if send_to_llm(c):
            calls += 1
            k += c[FALLBACK]["correct"]
            latency.append(before + c[FALLBACK]["latency_ms"])
        else:
            k += c[first]["correct"]
            latency.append(before)
    return {
        "accuracy": round(k / n, 4), "accuracy_ci": wilson(k, n),
        "llm_share": round(calls / n, 4), "llm_calls_per_1000": round(1000 * calls / n),
        "mean_latency_ms": round(st.mean(latency)), "n": n,
    }


def by_tools(cases, fn):
    """fn(cases) for each tool count separately: {num_tools: result}."""
    counts = sorted({next(iter(c.values()))["num_tools"] for c in cases})
    return {str(n): fn([c for c in cases if next(iter(c.values()))["num_tools"] == n]) for n in counts}


def best(results):
    """Highest accuracy, then fewer LLM calls."""
    return max(results, key=lambda r: (r["accuracy"], -r["llm_share"]))


def choose_threshold(val_cases, router):
    """Best t on validation for "router confidence < t" (accuracy, then fewer LLM calls)."""
    if not val_cases:
        return None
    swept = [{**simulate(val_cases, lambda c, t=t: not confident(c[router], t), router), "threshold": t}
             for t in THRESHOLDS]
    return best(swept)["threshold"]


def alone(cases, model):
    """A model on its own, as the reference point."""
    n = len(cases)
    if n == 0:
        return {}
    k = sum(c[model]["correct"] for c in cases)
    latency = sorted(c[model]["latency_ms"] for c in cases)
    share = 1.0 if model == FALLBACK else 0.0
    return {
        "accuracy": round(k / n, 4), "accuracy_ci": wilson(k, n),
        "llm_share": share, "llm_calls_per_1000": round(1000 * share),
        "mean_latency_ms": round(st.mean(latency)),
        "p95_latency_ms": round(latency[min(n - 1, math.ceil(0.95 * n) - 1)]), "n": n,
    }


def llm_cost_per_1000(cases):
    """Cost per 1,000 requests for the LLM alone, priced like analysis/cost (None if not priced)."""
    from analysis.cost.template import load_prices, row_cost

    prices = load_prices()
    costs = [row_cost(c[FALLBACK], prices) for c in cases]
    costs = [x for x in costs if x is not None]
    return round(1000 * st.mean(costs), 4) if costs else None


# ---------------------------------------------------------------------------
# Triggers (fallback owner)
# ---------------------------------------------------------------------------

def disagree(c):
    return c["jev"]["predicted_label"] != c["laya"]["predicted_label"]


def trigger_policies(val):
    """{name: (send_to_llm, first, runs, threshold)} with each threshold chosen on val."""
    t_jev = choose_threshold(val, "jev")
    t_laya = choose_threshold(val, "laya")
    either = [{**simulate(val, lambda c, t=t: not confident(c["jev"], t) or disagree(c), "jev", ROUTERS), "threshold": t}
              for t in THRESHOLDS]
    t_either = best(either)["threshold"] if val else None
    return {
        "jev_conf": (lambda c: not confident(c["jev"], t_jev), "jev", ("jev",), t_jev),
        "laya_conf": (lambda c: not confident(c["laya"], t_laya), "laya", ("laya",), t_laya),
        "disagree": (disagree, "jev", ROUTERS, None),
        "either": (lambda c: not confident(c["jev"], t_either) or disagree(c), "jev", ROUTERS, t_either),
    }


def triggers(val, test):
    out = {}
    for name, (send, first, runs, t) in trigger_policies(val).items():
        out[name] = {"threshold": t, "val": simulate(val, send, first, runs), "test": simulate(test, send, first, runs)}
    chosen = best([{**v["val"], "name": k} for k, v in out.items() if v["val"]]) if val else None
    return out, chosen["name"] if chosen else None


# ---------------------------------------------------------------------------
# Cases every model gets wrong (hand-labelled by the fallback owner)
# ---------------------------------------------------------------------------

def hard_cases(test):
    """Write results/fallback/hard_cases.csv (keeping existing labels) and count the labels."""
    texts = {}
    if os.path.exists(TEST_CASES):
        with open(TEST_CASES, encoding="utf-8") as f:
            texts = {c["case_id"]: c["text"] for c in json.load(f)}
    labels = {}
    if os.path.exists(HARD_CASES):
        with open(HARD_CASES, encoding="utf-8", newline="") as f:
            labels = {r["case_id"]: r.get("label", "") for r in csv.DictReader(f)}

    # One row per message (the same message appears at several tool counts).
    seen, rows = set(), []
    for c in sorted(test, key=lambda c: c["llm"]["case_id"]):
        if any(c[m]["correct"] for m in ("laya", "jev", "llm")):
            continue
        r = c["llm"]
        if r["example_id"] in seen:
            continue
        seen.add(r["example_id"])
        rows.append({
            "case_id": r["case_id"], "num_tools": r["num_tools"], "text": texts.get(r["case_id"], ""),
            "true_label": r["true_label"], "laya": c["laya"]["predicted_label"],
            "jev": c["jev"]["predicted_label"], "llm": r["predicted_label"],
            "label": labels.get(r["case_id"], ""),
        })
    os.makedirs(os.path.dirname(HARD_CASES), exist_ok=True)
    with open(HARD_CASES, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["case_id", "num_tools", "text", "true_label", "laya", "jev", "llm", "label"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {HARD_CASES} ({len(rows)} messages; fill the label column with one of: {', '.join(LABELS)})")
    counts = Counter(r["label"].strip().lower() or "unlabelled" for r in rows)
    return {"messages": len(rows), "labels": dict(counts)}


# ---------------------------------------------------------------------------

def run(model):
    rows = load_runs()
    missing = [m for m in ("laya", "jev", "llm") if m not in rows]
    if missing:
        raise SystemExit(f"Needs all three model runs; missing: {', '.join(missing)}. Run: python runner.py --model <name>")
    cases = by_case(rows, "random")
    val = [c for c in cases.values() if next(iter(c.values())).get("split") == "val"]
    test = [c for c in cases.values() if next(iter(c.values())).get("split") == "test"]
    if not val or not test:
        raise SystemExit("No val/test split in the runs. Rerun prepare_dataset.py and the model runs.")

    result = {"chosen_threshold": None, "test": {}, "curve": [], "triggers": {}, "n_val": len(val), "n_test": len(test)}

    if model in ROUTERS:
        t = choose_threshold(val, model)
        policy = lambda t: (lambda c: not confident(c[model], t))  # noqa: E731
        result.update({
            "chosen_threshold": t,
            "chosen_on": "val", "reported_on": "test",
            "test": {**simulate(test, policy(t), model), "threshold": t},
            "alone": alone(test, model),
            "llm_alone": alone(test, FALLBACK),
            "by_tools": by_tools(test, lambda cs: {"fallback": simulate(cs, policy(t), model), "alone": alone(cs, model),
                                                   "llm_alone": alone(cs, FALLBACK)}),
            "curve": [{**simulate(test, policy(x), model), "threshold": x} for x in THRESHOLDS],
        })
    elif model == FALLBACK:
        result["test"] = {**alone(test, FALLBACK), "usd_per_1000": llm_cost_per_1000(test)}
        result["by_tools"] = by_tools(test, lambda cs: alone(cs, FALLBACK))
    elif model == "fallback":
        chosen = {r: choose_threshold(val, r) for r in ROUTERS}
        result["chosen_threshold"] = chosen
        result["test"] = {
            f"{r}_llm": {**simulate(test, lambda c, r=r: not confident(c[r], chosen[r]), r), "threshold": chosen[r]}
            for r in ROUTERS
        }
        result["by_tools"] = by_tools(test, lambda cs: {
            f"{r}_llm": simulate(cs, lambda c, r=r: not confident(c[r], chosen[r]), r) for r in ROUTERS})
        result["triggers"], result["best_trigger"] = triggers(val, test)
        result["hard_cases"] = hard_cases(test)
    else:
        raise SystemExit(f"Unknown model: {model}")

    result["status"] = "done"
    save_result(METRIC, model, result)
