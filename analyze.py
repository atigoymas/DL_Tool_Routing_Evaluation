"""
Summarise routing results into results/summary.json (used by the report and slides).

    python analyze.py

Input: results/runs/<model>.json from each member's run (python runner.py --model X).
If that folder is empty, the pilot run in results/results.json is used instead.

Main curve (random distractors, independent draws):
  * per model and tool count: top-1 accuracy with a 95% Wilson interval, mean
    confidence on right vs. wrong picks (95% bootstrap CI), median latency
  * per model overall: ECE and reliability-diagram bins (10 bins, or 5 under 300 cases), AUROC of
    confidence for telling right from wrong picks, wrong picks at confidence >= 0.8
Controlled comparisons (final run):
  * draws:   accuracy on two independent candidate draws per size (spread)
  * order:   same tools in a new order; share of predictions that change
  * similar: most-similar distractors vs. random, same examples and size
Error categories (each wrong pick gets the first that applies):
  failed call, order-sensitive, similar-intent confusion, hard for all models, other
Fallback policy (primary model, LLM below threshold t):
  * t chosen on "val", reported on "test" (in-sample if there is no split)
  * accuracy, latency, share sent to the LLM, LLM calls per 1,000 requests,
    and the full curve over thresholds
"""

import argparse
import glob
import json
import math
import os
import random
import statistics as st
from collections import Counter, defaultdict

from tool_similarity import SIMILAR_CUTOFF, similarity

MODELS = ("laya", "jev", "llm")
PRIMARIES = ("jev", "laya")
FALLBACK = "llm"
SWEEP = [0.0] + [round(0.5 + 0.05 * i, 2) for i in range(10)] + [1.01]  # 1.01 = always ask the LLM
HIGH_CONFIDENCE = 0.8
Z = 1.96
BOOTSTRAP = 2000
CATEGORIES = ["Failed call", "Order-sensitive", "Similar-intent confusion", "Hard for all models", "Other"]


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------

def wilson(k, n):
    if n == 0:
        return [None, None]
    p = k / n
    centre = (p + Z * Z / (2 * n)) / (1 + Z * Z / n)
    half = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / (1 + Z * Z / n)
    return [round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)]


def bootstrap_mean(values, seed=0):
    if not values:
        return None, [None, None]
    mean = st.mean(values)
    if len(values) == 1:
        return round(mean, 4), [round(mean, 4), round(mean, 4)]
    rng = random.Random(seed)
    means = sorted(st.mean(rng.choices(values, k=len(values))) for _ in range(BOOTSTRAP))
    return round(mean, 4), [round(means[int(0.025 * BOOTSTRAP)], 4), round(means[int(0.975 * BOOTSTRAP) - 1], 4)]


def auroc(rows):
    """Probability that a random right pick has higher confidence than a random wrong pick (0.5 = chance)."""
    right = [r["confidence"] for r in rows if r["correct"]]
    wrong = [r["confidence"] for r in rows if not r["correct"]]
    if not right or not wrong:
        return None
    wins = sum((a > b) + 0.5 * (a == b) for a in right for b in wrong)
    return round(wins / (len(right) * len(wrong)), 4)


def reliability(rows, bins=10):
    groups = defaultdict(list)
    for r in rows:
        groups[min(int(r["confidence"] * bins), bins - 1)].append(r)
    out = [{
        "bin": [b / bins, (b + 1) / bins],
        "confidence": round(st.mean(r["confidence"] for r in g), 4),
        "accuracy": round(st.mean(r["correct"] for r in g), 4),
        "n": len(g),
    } for b, g in sorted(groups.items())]
    ece = sum(x["n"] / len(rows) * abs(x["accuracy"] - x["confidence"]) for x in out)
    return out, round(ece, 4)


def accuracy(rows):
    k = sum(r["correct"] for r in rows)
    return {"accuracy": round(k / len(rows), 4) if rows else None, "accuracy_ci": wilson(k, len(rows)), "n": len(rows)}


def stats(rows):
    scored = [r for r in rows if r["confidence"] is not None]
    c_right, ci_right = bootstrap_mean([r["confidence"] for r in scored if r["correct"]])
    c_wrong, ci_wrong = bootstrap_mean([r["confidence"] for r in scored if not r["correct"]])
    return {
        **accuracy(rows),
        "n_correct": sum(r["correct"] for r in rows),
        "n_wrong": sum(not r["correct"] for r in rows),
        "median_latency_ms": round(st.median(r["latency_ms"] for r in rows)) if rows else None,
        "conf_correct": c_right, "conf_correct_ci": ci_right,
        "conf_wrong": c_wrong, "conf_wrong_ci": ci_wrong,
        "failed_calls": sum("error" in r for r in rows),
    }


# ---------------------------------------------------------------------------
# Fallback policy
# ---------------------------------------------------------------------------

def paired_vs_llm(cases, primary, threshold, reps=10000, seed=0):
    """Fallback minus LLM-alone accuracy on the same cases, with a 95% bootstrap CI
    that resamples whole messages (example_id), since cases of one message are not independent."""
    by_msg = defaultdict(list)
    for c in cases:
        first = c[primary]
        use_first = first["confidence"] is not None and first["confidence"] >= threshold
        got = first["correct"] if use_first else c[FALLBACK]["correct"]
        by_msg[first["example_id"]].append(int(got) - int(c[FALLBACK]["correct"]))
    msgs = list(by_msg)
    rng = random.Random(seed)
    diffs = []
    for _ in range(reps):
        pick = [rng.choice(msgs) for _ in msgs]
        diffs.append(sum(sum(by_msg[m]) for m in pick) / sum(len(by_msg[m]) for m in pick))
    diffs.sort()
    n = sum(len(v) for v in by_msg.values())
    all_d = [d for v in by_msg.values() for d in v]
    b, c = sum(d > 0 for d in all_d), sum(d < 0 for d in all_d)  # discordant cases, exact two-sided McNemar
    p = min(1.0, 2 * sum(math.comb(b + c, i) for i in range(min(b, c) + 1)) / 2 ** (b + c)) if b + c else 1.0
    return {"mcnemar_p": round(p, 4), "difference": round(sum(all_d) / n, 4), "ci95": [round(diffs[int(0.025 * reps)], 4), round(diffs[int(0.975 * reps)], 4)],
            "cases_differing": sum(d != 0 for d in all_d), "n": n, "messages": len(msgs)}


def simulate(cases, primary, threshold):
    k = calls = 0
    latency = []
    for c in cases:
        first = c[primary]
        if first["confidence"] is not None and first["confidence"] >= threshold:
            k += first["correct"]
            latency.append(first["latency_ms"])
        else:
            calls += 1
            k += c[FALLBACK]["correct"]
            latency.append(first["latency_ms"] + c[FALLBACK]["latency_ms"])
    n = len(cases)
    return {
        "threshold": threshold, "accuracy": round(k / n, 4), "accuracy_ci": wilson(k, n),
        "llm_share": round(calls / n, 4), "llm_calls_per_1000": round(1000 * calls / n),
        "mean_latency_ms": round(st.mean(latency)), "n": n,
    }


def alone(cases, model):
    k = sum(c[model]["correct"] for c in cases)
    share = 1.0 if model == FALLBACK else 0.0
    return {
        "accuracy": round(k / len(cases), 4), "accuracy_ci": wilson(k, len(cases)),
        "mean_latency_ms": round(st.mean(c[model]["latency_ms"] for c in cases)),
        "llm_share": share, "llm_calls_per_1000": round(1000 * share), "n": len(cases),
    }


# ---------------------------------------------------------------------------
# Controlled comparisons and error categories
# ---------------------------------------------------------------------------

def controlled(rows_by_model, counts):
    out = {"draws": {}, "order": {}, "similar": {}}
    for m, rows in rows_by_model.items():
        by_id = {r["case_id"]: r for r in rows}
        # Two independent random draws per size.
        draws = {}
        for n in counts:
            per_set = [accuracy([r for r in rows if r["num_tools"] == n and r["distractors"] == "random" and r["set_id"] == s])
                       for s in (0, 1)]
            if all(p["n"] for p in per_set):
                draws[str(n)] = [p["accuracy"] for p in per_set]
        if draws:
            out["draws"][m] = draws
        # Same tools, new order.
        pairs = [(by_id[r["reorder_of"]], r) for r in rows if r["distractors"] == "reorder" and r.get("reorder_of") in by_id]
        if pairs:
            flips = sum(a["predicted_label"] != b["predicted_label"] for a, b in pairs)
            out["order"][m] = {
                "pairs": len(pairs), "flip_rate": round(flips / len(pairs), 4), "flip_ci": wilson(flips, len(pairs)),
                "accuracy_original": round(st.mean(a["correct"] for a, _ in pairs), 4),
                "accuracy_reordered": round(st.mean(b["correct"] for _, b in pairs), 4),
            }
        # Similar vs. random distractors on the same examples and sizes.
        sim = {}
        for n in sorted({r["num_tools"] for r in rows if r["distractors"] == "similar"}):
            similar_rows = [r for r in rows if r["num_tools"] == n and r["distractors"] == "similar"]
            examples = {r["example_id"] for r in similar_rows}
            random_rows = [r for r in rows if r["num_tools"] == n and r["distractors"] == "random"
                           and r["set_id"] == 0 and r["example_id"] in examples]
            if random_rows:
                sim[str(n)] = {"random": accuracy(random_rows), "similar": accuracy(similar_rows)}
        if sim:
            out["similar"][m] = sim
    return out


def error_categories(rows_by_model):
    all_ids = {m: {r["case_id"]: r for r in rows} for m, rows in rows_by_model.items()}
    twins = {}
    for rows in rows_by_model.values():
        for r in rows:
            if r.get("reorder_of"):
                twins[r["case_id"]] = r["reorder_of"]
                twins[r["reorder_of"]] = r["case_id"]
    out, pairs = {}, Counter()
    for m, rows in rows_by_model.items():
        counts = Counter()
        conf = defaultdict(list)
        for r in rows:
            if r["correct"] or r["distractors"] == "similar":
                continue
            twin = all_ids[m].get(twins.get(r["case_id"], ""))
            others = [all_ids[o].get(r["case_id"]) for o in rows_by_model if o != m]
            if "error" in r or r["predicted_label"] is None:
                cat = "Failed call"
            elif twin is not None and twin["correct"]:
                cat = "Order-sensitive"
            elif similarity(r["true_label"], r["predicted_label"]) >= SIMILAR_CUTOFF:
                cat = "Similar-intent confusion"
            elif others and all(o is not None and not o["correct"] for o in others):
                cat = "Hard for all models"
            else:
                cat = "Other"
            counts[cat] += 1
            if r["confidence"] is not None:
                conf[cat].append(r["confidence"])
            if r["predicted_label"]:
                pairs[(r["true_label"], r["predicted_label"])] += 1
        total = sum(counts.values())
        out[m] = {
            "total_errors": total,
            "counts": {c: counts[c] for c in CATEGORIES},
            "share": {c: round(counts[c] / total, 4) if total else 0 for c in CATEGORIES},
            "mean_confidence": {c: round(st.mean(v), 4) for c, v in conf.items()},
        }
    top = [{"true": t, "predicted": p, "count": k, "similarity": similarity(t, p)} for (t, p), k in pairs.most_common(8)]
    return out, top


# ---------------------------------------------------------------------------

def load_rows(runs_glob, pilot):
    # results/runs/<model>_<variant>.json are wording runs (runner.py --tools): not part of the main summary
    files = [f for f in sorted(glob.glob(runs_glob)) if "_" not in os.path.basename(f)]
    if files:
        rows = [r for f in files for r in json.load(open(f, encoding="utf-8"))]
        source = [os.path.basename(f) for f in files]
    else:
        rows = json.load(open(pilot, encoding="utf-8"))
        source = [os.path.basename(pilot) + " (pilot run)"]
    for r in rows:
        r["correct"] = int(bool(r["correct"]))
        r.setdefault("set_id", 0)
        r.setdefault("distractors", "random")
        r.setdefault("case_id", f"{r['example_id']}-{r['num_tools']}-{r['distractors']}-{r['set_id']}")
    return [r for r in rows if r["model"] in MODELS], source


def main():
    parser = argparse.ArgumentParser(description="Summarise routing results.")
    parser.add_argument("--runs", default="results/runs/*.json")
    parser.add_argument("--pilot", default="results/results.json")
    parser.add_argument("--out", default="results/summary.json")
    args = parser.parse_args()

    rows, source = load_rows(args.runs, args.pilot)
    models = [m for m in MODELS if any(r["model"] == m for r in rows)]
    by_model = {m: [r for r in rows if r["model"] == m] for m in models}
    main_rows = {m: [r for r in rs if r["distractors"] == "random"] for m, rs in by_model.items()}
    tool_counts = sorted({r["num_tools"] for r in rows if r["distractors"] == "random"})
    has_split = all(r.get("split") in ("val", "test") for r in rows)

    summary = {
        "source": source, "models_run": models, "tool_counts": tool_counts,
        "has_split": has_split, "in_sample": not has_split,
        "models": {}, "fallback": {}, "baselines": {},
    }
    for m in models:
        mrows = main_rows[m]
        entry = {"overall": stats(mrows), "by_tools": {}}
        for n in tool_counts:
            subset = [r for r in mrows if r["num_tools"] == n]
            if subset:
                entry["by_tools"][str(n)] = stats(subset)
        scored = [r for r in mrows if r["confidence"] is not None]
        if scored:
            bins, ece = reliability(scored, bins=10 if len(scored) >= 300 else 5)
            entry["overall"].update({
                "ece": ece, "reliability": bins, "auroc": auroc(scored),
                "high_conf_errors": sum(1 for r in scored if not r["correct"] and r["confidence"] >= HIGH_CONFIDENCE),
            })
        summary["models"][m] = entry

    summary["controlled"] = controlled(by_model, tool_counts)
    summary["errors"], summary["top_confusions"] = error_categories(by_model)

    # Fallback: cases every model answered, main condition only.
    by_case = defaultdict(dict)
    for m in models:
        for r in main_rows[m]:
            by_case[r["case_id"]][m] = r
    shared = [c for c in by_case.values() if len(c) == len(models)]
    summary["n_shared_cases"] = len(shared)
    if FALLBACK in models and shared:
        split_of = lambda c: next(iter(c.values())).get("split")  # noqa: E731
        choose = [c for c in shared if split_of(c) == "val"] if has_split else shared
        report = [c for c in shared if split_of(c) == "test"] if has_split else shared
        for m in models:
            summary["baselines"][m] = alone(report, m)
        for primary in [p for p in PRIMARIES if p in models]:
            tuned = [simulate(choose, primary, t) for t in SWEEP[1:-1]]
            best = max(tuned, key=lambda x: (x["accuracy"], -x["llm_share"]))
            summary["fallback"][primary] = {
                "chosen_threshold": best["threshold"],
                "chosen_on": "val" if has_split else "all (in-sample)",
                "reported_on": "test" if has_split else "all (in-sample)",
                "result": simulate(report, primary, best["threshold"]),
                "vs_llm": paired_vs_llm(report, primary, best["threshold"]),
                "curve": [simulate(report, primary, t) for t in SWEEP],
            }

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
        f.write("\n")
    print_summary(summary, args.out)


def print_summary(s, path):
    print(f"source: {', '.join(s['source'])}")
    print(f"models: {', '.join(s['models_run'])}; tool counts {s['tool_counts']}; "
          f"{'val/test split' if s['has_split'] else 'NO split: fallback thresholds are in-sample'}")
    for m, e in s["models"].items():
        o = e["overall"]
        extra = (f", ECE {o['ece']:.3f}, AUROC {o['auroc']}, errors at >=0.8: {o['high_conf_errors']}/{o['n_wrong']}"
                 if "ece" in o else "")
        print(f"  {m:5} accuracy {o['accuracy']:.3f} {o['accuracy_ci']}, median {o['median_latency_ms']} ms{extra}"
              + (f", {o['failed_calls']} failed calls" if o["failed_calls"] else ""))
        for n, b in e["by_tools"].items():
            print(f"        {n:>3} tools (n={b['n']}): {b['accuracy']:.2f} {b['accuracy_ci']}")
    c = s["controlled"]
    for m, v in c["order"].items():
        print(f"  order  {m}: {v['flip_rate']:.0%} of predictions change when only the order changes ({v['pairs']} pairs)")
    for m, v in c["similar"].items():
        print(f"  similar {m}: " + "; ".join(f"{n} tools random {x['random']['accuracy']:.2f} vs similar {x['similar']['accuracy']:.2f}"
                                             for n, x in v.items()))
    for m, e in s["errors"].items():
        print(f"  errors {m} ({e['total_errors']}): " + ", ".join(f"{k} {v}" for k, v in e["counts"].items() if v))
    for p, f in s["fallback"].items():
        r = f["result"]
        print(f"  {p} -> {FALLBACK} below {f['chosen_threshold']} (chosen on {f['chosen_on']}): accuracy {r['accuracy']:.3f}, "
              f"{r['llm_calls_per_1000']} LLM calls per 1,000, mean latency {r['mean_latency_ms']} ms (reported on {f['reported_on']})")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
