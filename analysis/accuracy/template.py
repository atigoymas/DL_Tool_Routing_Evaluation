"""
Metric: accuracy as the toolbox grows (slide 4)

Implemented by: Jev owner. Every member then runs it for their own model.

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

from math import comb

from analysis.common import load_runs, load_summary, save_result
from analyze import wilson

METRIC = "accuracy"
ALPHA = 0.05
POLICIES = {"jev_llm": "jev", "laya_llm": "laya"}  # policy name -> first router


def _random(rows):
    return [r for r in rows if r.get("distractors", "random") == "random"]


def _acc(rows):
    k = sum(r["correct"] for r in rows)
    return {"accuracy": round(k / len(rows), 4), "accuracy_ci": wilson(k, len(rows)), "n": len(rows)}


def _by_count(rows):
    out = {}
    for r in _random(rows):
        out.setdefault(r["num_tools"], []).append(r)
    return dict(sorted(out.items()))


def accuracy_by_tools(rows):
    """{num_tools: {"accuracy", "accuracy_ci" (95% Wilson), "n"}}."""
    return {n: _acc(rs) for n, rs in _by_count(rows).items()}


def draw_spread(rows):
    """Accuracy on set_id 0 vs set_id 1 per tool count, and their difference."""
    out = {}
    for n, rs in _by_count(rows).items():
        a = [_acc([r for r in rs if r["set_id"] == i])["accuracy"] if any(r["set_id"] == i for r in rs) else None
             for i in (0, 1)]
        out[n] = {"set0": a[0], "set1": a[1],
                  "difference": None if None in a else round(abs(a[0] - a[1]), 4)}
    return out


def _exact_p(b, c):
    """Two-sided exact McNemar p from discordant counts b and c."""
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def _holm(pvals):
    """Holm-adjusted p-values for {key: p}."""
    order = sorted(pvals, key=pvals.get)
    out, running = {}, 0.0
    for i, k in enumerate(order):
        running = max(running, min(1.0, (len(order) - i) * pvals[k]))
        out[k] = running
    return out


def _paired(a_rows, b_rows, key=lambda r: r["case_id"]):
    """(a_only_correct, b_only_correct) over rows matched on key."""
    b_by = {key(r): r["correct"] for r in b_rows}
    pairs = [(r["correct"], b_by[key(r)]) for r in a_rows if key(r) in b_by]
    return sum(x and not y for x, y in pairs), sum(y and not x for x, y in pairs)


def mcnemar(model_rows, llm_rows):
    """Exact McNemar test per tool count on the same case_ids (model vs. LLM),
    Holm-corrected across tool counts."""
    llm_by = _by_count(llm_rows)
    stats = {}
    for n, rs in _by_count(model_rows).items():
        if n in llm_by:
            stats[n] = _paired(rs, llm_by[n])
    p = {n: _exact_p(*bc) for n, bc in stats.items()}
    holm = _holm(p)
    return {n: {"model_only": stats[n][0], "llm_only": stats[n][1], "p_value": round(p[n], 4),
                "p_holm": round(holm[n], 4), "significant": holm[n] < ALPHA} for n in stats}


def breaking_point(rows):
    """Smallest tool count whose accuracy is significantly below the 5-tool accuracy
    (paired exact McNemar on the same example and draw, Holm-corrected)."""
    by = _by_count(rows)
    if not by:
        return None
    base = min(by)
    p, lower = {}, {}
    for n, rs in by.items():
        if n == base:
            continue
        base_only, n_only = _paired(by[base], rs, key=lambda r: (r["example_id"], r["set_id"]))  # base correct and n wrong / reverse
        p[n], lower[n] = _exact_p(base_only, n_only), base_only > n_only
    holm = _holm(p)
    hits = [n for n in p if lower[n] and holm[n] < ALPHA]
    return min(hits) if hits else None


def _policy_rows(rows, router, t):
    """Per-case rows for "router answers if confidence >= t, else the LLM"."""
    llm = {r["case_id"]: r for r in _random(rows["llm"])}
    out = []
    for r in _random(rows[router]):
        l = llm.get(r["case_id"])
        if l is None:
            continue
        keep = r["confidence"] is not None and r["confidence"] >= t
        out.append({**(r if keep else l), "case_id": r["case_id"], "set_id": r["set_id"]})
    return out


def _summarize(mine):
    return {
        "by_tools": accuracy_by_tools(mine),
        "draw_spread": draw_spread(mine),
        "breaking_point": breaking_point(mine),
    }


def run(model):
    rows = load_runs()
    if model == "fallback":
        fb = load_summary()["fallback"]
        result = {}
        for name, router in POLICIES.items():
            policy = _policy_rows(rows, router, fb[router]["chosen_threshold"])
            result[name] = {**_summarize(policy), "threshold": fb[router]["chosen_threshold"],
                            "vs_llm": mcnemar(policy, rows["llm"])}
        result["status"] = "done"
    else:
        mine = rows.get(model, [])
        result = {
            **_summarize(mine),
            "vs_llm": {} if model == "llm" else mcnemar(mine, rows.get("llm", [])),
            "status": "done",
        }
    save_result(METRIC, model, result)
