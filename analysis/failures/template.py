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
                    (categories, top_confusions and examples are then nested one level
                    deeper: {"jev_llm": {...}, "laya_llm": {...}}; the other fields are empty)

Implementation notes (LLM owner):
  * The category rules are the same as analyze.py (error_categories), so the counts here
    must equal results/summary.json["errors"][model]["counts"]. Rows with the "similar"
    distractor condition are not categorised: they are the controlled experiment itself.
  * A wrong answer is "order-sensitive" if the same model got the reordered twin right
    (or, for a reordered row, the original right).
  * The wording comparison pairs each variant run with the original run on the same case_ids
    (random distractors only), so a variant run on only the first N cases (--limit N) still works.
"""

import json
import math
import statistics as st
from collections import Counter, defaultdict

from analysis.common import MODELS, load_runs, load_summary, save_result
from tool_similarity import SIMILAR_CUTOFF, similarity

METRIC = "failures"
CATEGORIES = ["Failed call", "Order-sensitive", "Similar-intent confusion", "Hard for all models", "Other"]
TEST_CASES = "data/test_cases.json"
Z = 1.96
FALLBACK_MODES = {"jev_llm": "jev", "laya_llm": "laya"}  # mode -> first router
FALLBACK_ROUTER = "llm"
VARIANTS = ("short", "detailed")


# ---------------------------------------------------------------------------
# Small statistics helpers
# ---------------------------------------------------------------------------

def _wilson(k, n):
    """95% Wilson interval for k successes out of n."""
    if n == 0:
        return [None, None]
    p = k / n
    centre = (p + Z * Z / (2 * n)) / (1 + Z * Z / n)
    half = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / (1 + Z * Z / n)
    return [round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)]


def _acc(rows):
    """{"accuracy", "accuracy_ci", "n"} for a list of rows."""
    n = len(rows)
    k = sum(r["correct"] for r in rows)
    return {"accuracy": round(k / n, 4) if n else None, "accuracy_ci": _wilson(k, n), "n": n}


def _mcnemar_exact(only_a, only_b):
    """Two-sided exact McNemar p-value from the two discordant counts."""
    n = only_a + only_b
    if n == 0:
        return 1.0
    k = min(only_a, only_b)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return round(min(1.0, 2 * tail), 4)


def _message_text():
    with open(TEST_CASES, encoding="utf-8") as f:
        return {c["case_id"]: c["text"] for c in json.load(f)}


# ---------------------------------------------------------------------------
# Error categories
# ---------------------------------------------------------------------------

def _classify(rows_by_model):
    """{model: [(row, category), ...]} for every wrong answer outside the similar condition.

    Same rules as analyze.py:error_categories, applied in this order:
    failed call, order-sensitive, similar-intent confusion, hard for all models, other."""
    by_id = {m: {r["case_id"]: r for r in rows} for m, rows in rows_by_model.items()}
    twins = {}
    for rows in rows_by_model.values():
        for r in rows:
            if r.get("reorder_of"):
                twins[r["case_id"]] = r["reorder_of"]
                twins[r["reorder_of"]] = r["case_id"]

    out = {}
    for m, rows in rows_by_model.items():
        labelled = []
        for r in rows:
            if r["correct"] or r.get("distractors") == "similar":
                continue
            twin = by_id[m].get(twins.get(r["case_id"], ""))
            others = [by_id[o].get(r["case_id"]) for o in rows_by_model if o != m]
            if "error" in r or r.get("predicted_label") is None:
                cat = "Failed call"
            elif twin is not None and twin["correct"]:
                cat = "Order-sensitive"
            elif similarity(r["true_label"], r["predicted_label"]) >= SIMILAR_CUTOFF:
                cat = "Similar-intent confusion"
            elif others and all(o is not None and not o["correct"] for o in others):
                cat = "Hard for all models"
            else:
                cat = "Other"
            labelled.append((r, cat))
        out[m] = labelled
    return out


def _summarise_categories(labelled):
    counts = Counter(cat for _, cat in labelled)
    total = sum(counts.values())
    conf = defaultdict(list)
    for r, cat in labelled:
        if r.get("confidence") is not None:
            conf[cat].append(r["confidence"])
    return {
        c: {
            "count": counts[c],
            "share": round(counts[c] / total, 4) if total else 0,
            # None when the model gives no confidence (the LLM) or the category is empty
            "mean_confidence": round(st.mean(conf[c]), 4) if conf[c] else None,
        }
        for c in CATEGORIES
    }


def _fallback_errors(rows_by_model, labelled):
    """{mode: [(row, category)]}: errors that remain after the fallback policy.

    Per case, the first router's answer stands if its confidence >= the threshold chosen on
    validation (results/summary.json: fallback.<router>.chosen_threshold); otherwise (or if
    its call failed) the LLM's answer stands. A remaining error keeps the category it
    has for the model that produced it."""
    summary = load_summary()
    category = {(m, r["case_id"]): cat for m, pairs in labelled.items() for r, cat in pairs}
    llm = {r["case_id"]: r for r in rows_by_model.get(FALLBACK_ROUTER, [])}
    out = {}
    for mode, router in FALLBACK_MODES.items():
        t = (summary.get("fallback", {}).get(router) or {}).get("chosen_threshold")
        if t is None or router not in rows_by_model or not llm:
            continue
        remaining = []
        for r in rows_by_model[router]:
            ask_llm = r.get("confidence") is None or "error" in r or r["confidence"] < t
            final = llm.get(r["case_id"]) if ask_llm else r
            if final is None or final["correct"]:
                continue
            cat = category.get((final["model"], final["case_id"]))
            if cat is not None:  # similar-condition rows are not categorised
                remaining.append((final, cat))
        out[mode] = remaining
    return out


def categories(model, rows_by_model):
    """Error categories for this model, with counts, shares and mean confidence."""
    labelled = _classify(rows_by_model)
    if model == "fallback":
        return {mode: _summarise_categories(pairs)
                for mode, pairs in _fallback_errors(rows_by_model, labelled).items()}
    return _summarise_categories(labelled.get(model, []))


def top_confusions(model, rows_by_model, k=8):
    """Most frequent (true, predicted) mistakes, with how similar the two tools are."""
    def top(pairs):
        counts = Counter((r["true_label"], r["predicted_label"]) for r, _ in pairs if r.get("predicted_label"))
        return [{"true": t, "predicted": p, "count": n, "similarity": similarity(t, p)}
                for (t, p), n in counts.most_common(k)]

    labelled = _classify(rows_by_model)
    if model == "fallback":
        return {mode: top(pairs) for mode, pairs in _fallback_errors(rows_by_model, labelled).items()}
    return top(labelled.get(model, []))


# ---------------------------------------------------------------------------
# Similar vs. random distractors
# ---------------------------------------------------------------------------

def similar_vs_random(rows):
    """Accuracy with similar vs. random distractors on the same examples and sizes."""
    out = {}
    for n in sorted({r["num_tools"] for r in rows if r.get("distractors") == "similar"}):
        similar = [r for r in rows if r["num_tools"] == n and r.get("distractors") == "similar"]
        examples = {r["example_id"] for r in similar}
        random_rows = [r for r in rows if r["num_tools"] == n and r.get("distractors", "random") == "random"
                       and r["set_id"] == 0 and r["example_id"] in examples]
        if random_rows:
            out[str(n)] = {"random": _acc(random_rows), "similar": _acc(similar)}
    return out


# ---------------------------------------------------------------------------
# Tool order
# ---------------------------------------------------------------------------

def order_sensitivity(rows):
    """Share of predictions that change when only the order changes (reorder pairs)."""
    by_id = {r["case_id"]: r for r in rows}
    pairs = [(by_id[r["reorder_of"]], r) for r in rows
             if r.get("distractors") == "reorder" and r.get("reorder_of") in by_id]
    if not pairs:
        return {}
    flips = sum(a["predicted_label"] != b["predicted_label"] for a, b in pairs)
    return {"pairs": len(pairs), "flip_rate": round(flips / len(pairs), 4), "flip_ci": _wilson(flips, len(pairs))}


# ---------------------------------------------------------------------------
# Tool-description wording
# ---------------------------------------------------------------------------

def wording(model):
    """Accuracy per description variant vs. the original (paired McNemar).

    Variants come from results/runs/<model>_short.json and <model>_detailed.json
    (python runner.py --model <m> --tools data/tools_variants/<variant>.json).
    Returns {} if no variant run exists for this model."""
    if model not in MODELS:
        return {}
    try:
        rows = load_runs(include_variants=True).get(model, [])
    except SystemExit:
        return {}
    original = {r["case_id"]: r for r in rows
                if r.get("variant") == "original" and r.get("distractors", "random") == "random"}
    out = {}
    for variant in VARIANTS:
        variant_rows = [r for r in rows if r.get("variant") == variant
                        and r.get("distractors", "random") == "random" and r["case_id"] in original]
        if not variant_rows:
            continue
        per_size = {}
        for n in sorted({r["num_tools"] for r in variant_rows}):
            mine = [r for r in variant_rows if r["num_tools"] == n]
            base = [original[r["case_id"]] for r in mine]
            variant_only = sum(a["correct"] and not b["correct"] for a, b in zip(mine, base))
            original_only = sum(b["correct"] and not a["correct"] for a, b in zip(mine, base))
            per_size[str(n)] = {**_acc(mine), "p_vs_original": _mcnemar_exact(variant_only, original_only)}
        out[variant] = per_size
    return out


# ---------------------------------------------------------------------------
# Readable examples
# ---------------------------------------------------------------------------

def examples(model, rows_by_model, per_category=2):
    """Readable real examples per category; join with data/test_cases.json on case_id
    for the message text."""
    text = _message_text()
    labelled = _classify(rows_by_model)

    def pick(pairs):
        by_cat = defaultdict(list)
        for r, cat in pairs:
            by_cat[cat].append(r)
        out = {}
        for cat in CATEGORIES:
            # most confident mistakes first (the interesting ones), then by case id for stability;
            # different intents per category so the examples are not all the same mistake
            ordered = sorted(by_cat[cat], key=lambda r: (-(r.get("confidence") or 0), r["case_id"]))
            chosen, seen = [], set()
            for r in ordered:
                if r["true_label"] in seen:
                    continue
                seen.add(r["true_label"])
                chosen.append({
                    "text": text.get(r["case_id"], ""),
                    "true_label": r["true_label"],
                    "predicted_label": r.get("predicted_label"),
                    "confidence": r.get("confidence"),
                })
                if len(chosen) == per_category:
                    break
            if chosen:
                out[cat] = chosen
        return out

    if model == "fallback":
        return {mode: pick(pairs) for mode, pairs in _fallback_errors(rows_by_model, labelled).items()}
    return pick(labelled.get(model, []))


# ---------------------------------------------------------------------------

def run(model):
    rows = load_runs()
    mine = rows.get(model, [])
    result = {
        "categories": categories(model, rows),
        "top_confusions": top_confusions(model, rows),
        "similar_vs_random": similar_vs_random(mine),
        "order": order_sensitivity(mine),
        "wording": wording(model),
        "examples": examples(model, rows),
        "status": "done",
    }
    save_result(METRIC, model, result)
