"""
Metric: fallback, a fast router first and the LLM when unsure (slide 7)

Implemented by: Fallback-agent owner (the TODO functions below). Every member then runs it for their own model.

Question: what does this model contribute to an LLM fallback, at what cost?

Run for one model (see the model files in this folder):
    python -m analysis.fallback.<laya|jev|llm|fallback>

Writes results/fallback/<model>.json:
    {
      "chosen_threshold": t,                         # chosen on "val"
      "test": {"accuracy": x, "accuracy_ci": [lo, hi], "llm_share": x,
               "llm_calls_per_1000": n, "mean_latency_ms": ms},     # reported on "test"
      "curve": [{"threshold", "accuracy", "llm_share", "mean_latency_ms"}],
      "triggers": {...},                             # fallback owner only, see below
      "status": "todo" | "done"
    }

Per model:
    laya, jev  this model as the first router: sweep t in 0.50..0.95 on val, choose
               the best, report on test, and the full curve (see analyze.simulate)
    llm        the LLM alone as the reference point: accuracy, mean and 95th-percentile
               latency, LLM calls per 1,000 (= 1000) and cost per 1,000 requests
    fallback   compare triggers on test: "jev_conf" (Jev confidence < t),
               "laya_conf" (Laya confidence < t), "disagree" (Laya and Jev pick
               different tools), "either" (jev_conf or disagree); put them in "triggers"

Random-draw cases that all three models answered (analysis.common.by_case).
"""

from analysis.common import by_case, load_runs, save_result

METRIC = "fallback"
THRESHOLDS = [round(0.5 + 0.05 * i, 2) for i in range(10)]


def simulate(cases, send_to_llm):
    """Evaluate a policy; send_to_llm(case) -> bool where case = {model: row}.
    Return accuracy, accuracy_ci (95% Wilson), llm_share, llm_calls_per_1000, mean_latency_ms."""
    # TODO
    return {}


def choose_threshold(val_cases, router):
    """Best t on validation for "router confidence < t" (accuracy, then fewer LLM calls)."""
    # TODO
    return None


def run(model):
    rows = load_runs()
    cases = by_case(rows, "random")
    val = [c for c in cases.values() if next(iter(c.values())).get("split") == "val"]
    test = [c for c in cases.values() if next(iter(c.values())).get("split") == "test"]
    result = {
        "chosen_threshold": None,
        "test": {},
        "curve": [],
        "triggers": {},
        "status": "todo",  # set to "done" when implemented
    }
    # TODO: fill the fields for this model as described above (uses val and test)
    save_result(METRIC, model, result)
