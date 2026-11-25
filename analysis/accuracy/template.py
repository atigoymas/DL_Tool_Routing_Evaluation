"""
Metric: accuracy as the toolbox grows (slide 4)

Implemented by: Jev owner (the TODO functions below). Every member then runs it for their own model.

Question: at what number of tools does this model's accuracy drop, and is the
difference from the LLM baseline real or noise?

Run for one model (see the model files in this folder):
    python -m analysis.accuracy.<laya|jev|llm|fallback>

Writes results/accuracy/<model>.json:
    {
      "by_tools":       {num_tools: {"accuracy": x, "accuracy_ci": [lo, hi], "n": n}},
      "draw_spread":    {num_tools: {"set0": acc, "set1": acc, "difference": d}},
      "vs_llm":         {num_tools: {"model_only": n, "llm_only": n, "p_value": p, "p_holm": p,
                                     "significant": bool}},
      "breaking_point": num_tools or null,
      "status": "todo" | "done"
    }

Per model:
    laya, jev  this model's own rows
    llm        its own rows; "vs_llm" is left empty
    fallback   the jev_llm and laya_llm policies, simulated per case at the threshold in
               results/summary.json (fallback.<router>.chosen_threshold); report both
               under {"jev_llm": {...}, "laya_llm": {...}}

Use random-draw rows only (distractors == "random"); set_id 0 and 1 are independent draws.
"""

from analysis.common import load_runs, save_result

METRIC = "accuracy"
ALPHA = 0.05


def accuracy_by_tools(rows):
    """{num_tools: {"accuracy", "accuracy_ci" (95% Wilson), "n"}}."""
    # TODO
    return {}


def draw_spread(rows):
    """Accuracy on set_id 0 vs set_id 1 per tool count, and their difference."""
    # TODO
    return {}


def mcnemar(model_rows, llm_rows):
    """Exact McNemar test per tool count on the same case_ids (model vs. LLM),
    Holm-corrected across tool counts."""
    # TODO
    return {}


def breaking_point(rows):
    """Smallest tool count whose accuracy is significantly below the 5-tool accuracy."""
    # TODO
    return None


def run(model):
    rows = load_runs()
    # TODO: for model == "fallback", build per-case policy rows from rows["jev"],
    # rows["laya"] and rows["llm"] first, then compute the same fields for each policy.
    mine = rows.get(model, [])
    result = {
        "by_tools": accuracy_by_tools(mine),
        "draw_spread": draw_spread(mine),
        "vs_llm": {} if model == "llm" else mcnemar(mine, rows.get("llm", [])),
        "breaking_point": breaking_point(mine),
        "status": "todo",  # set to "done" when implemented
    }
    save_result(METRIC, model, result)
