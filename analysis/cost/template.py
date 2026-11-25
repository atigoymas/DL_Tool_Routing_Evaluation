"""
Metric: cost and latency per request

Question: what does each router cost per request, and how fast is it, as the
toolbox grows? (Prompts include every candidate tool's description, so cost and
latency can rise with the number of tools.)

Run for one model:
    python -m analysis.cost.<laya|jev|llm|fallback>

Prices come from data/prices.json (provider list prices, with sources):
    jev, llm  real token counts from each API response (input_tokens, output_tokens)
              x the provider's price per million tokens
    laya      runs locally: latency x the hourly price of the equivalent AWS instance
              for the device it ran on (cuda -> g4dn.xlarge, cpu -> c7i.xlarge)
    fallback  per case: the first router's cost, plus the LLM's cost when it falls back;
              thresholds from results/summary.json (fallback.<router>.chosen_threshold)

Writes results/cost/<model>.json:
    {
      "pricing": "...how this model is priced, with sources...",
      "overall":  {"requests": n, "usd_per_request": x, "usd_per_1000": x, "usd_per_1000_correct": x,
                   "latency_ms": {"median", "p95", "mean"}, "input_tokens_median": n},
      "by_tools": {num_tools: {same fields}},
      "missing_cost": n,     # rows without token counts / device, not costed
      ("modes": {"jev_llm": {...}, "laya_llm": {...}} for the fallback agent)
    }
Uses random-draw rows (distractors == "random").
"""

import json
import os
import statistics as st

from analysis.common import by_case, load_runs, save_result

METRIC = "cost"
PRICES_PATH = "data/prices.json"
SUMMARY_PATH = "results/summary.json"


def load_prices():
    with open(PRICES_PATH, encoding="utf-8") as f:
        return json.load(f)


def row_cost(row, prices):
    """USD for one request, or None if the row lacks what's needed to price it."""
    model = row["model"]
    p = prices[model]
    if p["billing"] == "tokens":
        if row.get("input_tokens") is None:
            return None
        out = row.get("output_tokens") or 0
        return (row["input_tokens"] * p["usd_per_million_input_tokens"]
                + out * p["usd_per_million_output_tokens"]) / 1_000_000
    instance = p["instances"].get(row.get("device") or "", None)
    if instance is None:
        return None
    return row["latency_ms"] / 1000 / 3600 * instance["usd_per_hour"]


def percentile(values, q):
    values = sorted(values)
    return values[min(len(values) - 1, int(round(q * (len(values) - 1))))]


def summarize(items):
    """items: list of {"cost": usd or None, "latency_ms", "correct", "input_tokens"}."""
    costed = [i for i in items if i["cost"] is not None]
    if not items:
        return {}
    latency = [i["latency_ms"] for i in items]
    out = {
        "requests": len(items),
        "latency_ms": {"median": round(st.median(latency)), "p95": round(percentile(latency, 0.95)),
                       "mean": round(st.mean(latency))},
    }
    tokens = [i["input_tokens"] for i in items if i.get("input_tokens") is not None]
    if tokens:
        out["input_tokens_median"] = round(st.median(tokens))
    if costed:
        per_request = st.mean(i["cost"] for i in costed)
        correct = sum(i["correct"] for i in costed)
        out.update({
            "usd_per_request": round(per_request, 8),
            "usd_per_1000": round(per_request * 1000, 5),
            "usd_per_1000_correct": round(sum(i["cost"] for i in costed) / correct * 1000, 5) if correct else None,
        })
    return out


def by_tools(items):
    counts = sorted({i["num_tools"] for i in items})
    return {str(n): summarize([i for i in items if i["num_tools"] == n]) for n in counts}


def model_items(rows, prices):
    return [{"cost": row_cost(r, prices), "latency_ms": r["latency_ms"], "correct": r["correct"],
             "input_tokens": r.get("input_tokens"), "num_tools": r["num_tools"]} for r in rows]


def thresholds():
    defaults = {"jev": 0.55, "laya": 0.95}
    if os.path.exists(SUMMARY_PATH):
        with open(SUMMARY_PATH, encoding="utf-8") as f:
            fb = json.load(f).get("fallback", {})
        for router in defaults:
            if router in fb:
                defaults[router] = fb[router]["chosen_threshold"]
    return defaults


def fallback_items(cases, router, threshold, prices):
    items = []
    for c in cases.values():
        first, llm = c[router], c["llm"]
        keep = first["confidence"] is not None and first["confidence"] >= threshold
        chosen = first if keep else llm
        costs = [row_cost(first, prices)] + ([] if keep else [row_cost(llm, prices)])
        items.append({
            "cost": None if any(x is None for x in costs) else sum(costs),
            "latency_ms": first["latency_ms"] + (0 if keep else llm["latency_ms"]),
            "correct": chosen["correct"],
            "input_tokens": None,
            "num_tools": first["num_tools"],
        })
    return items


def run(model):
    prices = load_prices()
    rows = load_runs()
    if model == "fallback":
        cases = by_case({m: rows[m] for m in ("jev", "laya", "llm") if m in rows}, "random")
        ts = thresholds()
        modes = {}
        for mode, router in (("jev_llm", "jev"), ("laya_llm", "laya")):
            items = fallback_items(cases, router, ts[router], prices)
            modes[mode] = {"threshold": ts[router], "overall": summarize(items), "by_tools": by_tools(items),
                           "missing_cost": sum(i["cost"] is None for i in items)}
        result = {"pricing": "first router's cost, plus the LLM's cost when it falls back", "modes": modes}
    else:
        mine = [r for r in rows.get(model, []) if r.get("distractors", "random") == "random"]
        items = model_items(mine, prices)
        p = prices[model]
        if p["billing"] == "tokens":
            pricing = (f"${p['usd_per_million_input_tokens']} per 1M input tokens, "
                       f"${p['usd_per_million_output_tokens']} per 1M output tokens ({prices['retrieved']})")
        else:
            pricing = "latency x " + "; ".join(f"{k}: {v['name']} at ${v['usd_per_hour']}/h"
                                               for k, v in p["instances"].items())
        result = {"pricing": pricing, "sources": p["sources"], "overall": summarize(items),
                  "by_tools": by_tools(items), "missing_cost": sum(i["cost"] is None for i in items)}
    result["status"] = "done"
    save_result(METRIC, model, result)
