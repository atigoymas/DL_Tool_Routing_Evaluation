"""
Metric: what makes routing fail? (slide 6)

Implemented by: LLM owner (the TODO functions below). Every member then runs it for their own model.

Question: are this model's errors driven by similar tools, tool order, or how the
tools are described?

Run for one model (see the model files in this folder):
    python -m analysis.failures.<laya|jev|llm|fallback>

Writes results/failures/<model>.json:
    {
      "categories":  {category: {"count": n, "share": x, "mean_confidence": x}},
      "top_confusions": [{"true", "predicted", "count", "similarity"}],
      "similar_vs_random": {num_tools: {"random": {"accuracy", "accuracy_ci", "n"},
                                        "similar": {"accuracy", "accuracy_ci", "n"}}},
      "order": {"pairs": n, "flip_rate": x, "flip_ci": [lo, hi]},
      "wording": {variant: {num_tools: {"accuracy", "accuracy_ci", "n", "p_vs_original"}}},
      "examples": {category: [{"text", "true_label", "predicted_label", "confidence"}]},
      "status": "todo" | "done"
    }

Categories (first match wins): failed call, order-sensitive (right on the reordered
copy), similar-intent confusion (tool_similarity.similarity >= SIMILAR_CUTOFF),
hard for all models, other. results/summary.json["errors"] has the baseline counts.

Wording: needs runs on data/tools_variants/short.json and detailed.json
(results/runs/<model>_short.json, <model>_detailed.json); load them with
load_runs(include_variants=True). Skip "wording" if those runs don't exist.

Per model:
    laya, jev, llm  their own rows
    fallback        the errors that remain under jev_llm and laya_llm
"""

from analysis.common import load_runs, save_result

METRIC = "failures"


def categories(model, rows_by_model):
    """Error categories for this model, with counts, shares and mean confidence."""
    # TODO
    return {}


def similar_vs_random(rows):
    """Accuracy with similar vs. random distractors on the same examples and sizes."""
    # TODO
    return {}


def order_sensitivity(rows):
    """Share of predictions that change when only the order changes (reorder pairs)."""
    # TODO
    return {}


def wording(model):
    """Accuracy per description variant vs. the original (paired McNemar)."""
    # TODO
    return {}


def examples(model, rows_by_model, per_category=2):
    """Readable real examples per category; join with data/test_cases.json on case_id
    for the message text."""
    # TODO
    return {}


def run(model):
    rows = load_runs()
    mine = rows.get(model, [])
    result = {
        "categories": categories(model, rows),
        "top_confusions": [],
        "similar_vs_random": similar_vs_random(mine),
        "order": order_sensitivity(mine),
        "wording": wording(model),
        "examples": examples(model, rows),
        "status": "todo",  # set to "done" when implemented
    }
    save_result(METRIC, model, result)
