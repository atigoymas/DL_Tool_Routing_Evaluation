"""
Shared helpers for the analyses in this folder.

Layout: one folder per metric, one file per model.

    analysis/<metric>/template.py   what to compute (shared; change only by agreement)
    analysis/<metric>/<model>.py    names the model and runs the template for it

    metrics: accuracy, confidence, failures, fallback
    models:  laya, jev, llm, fallback   (one owner each)

Run from the repository root, after the model runs and `python analyze.py`:

    python -m analysis.accuracy.laya
    python -m analysis.confidence.jev
    python -m analysis.fallback.fallback
    ...

Each run writes results/<metric>/<model>.json. results/summary.json (from
analyze.py) is the shared baseline everyone can read.
"""

import glob
import json
import os
from collections import defaultdict

RUNS = "results/runs/*.json"
SUMMARY = "results/summary.json"
MODELS = ("laya", "jev", "llm")


def load_runs(pattern=RUNS, include_variants=False):
    """All rows from results/runs/<model>.json, as {model: [row, ...]}.

    Rows from description-wording runs (results/runs/<model>_<variant>.json) are
    skipped unless include_variants=True. Each row has: case_id, example_id, set_id,
    split ("val"/"test"), distractors ("random"/"reorder"/"similar"), reorder_of,
    model, num_tools, true_label, predicted_label, confidence, latency_ms, correct.
    """
    rows = defaultdict(list)
    for path in sorted(glob.glob(pattern)):
        name = os.path.splitext(os.path.basename(path))[0]
        if "_" in name and not include_variants:
            continue
        with open(path, encoding="utf-8") as f:
            for r in json.load(f):
                r["correct"] = int(bool(r["correct"]))
                r.setdefault("variant", name.split("_", 1)[1] if "_" in name else "original")
                rows[r["model"]].append(r)
    if not rows:
        raise SystemExit("No runs found in results/runs/. Run: python runner.py --model <laya|jev|llm>")
    return dict(rows)


def by_case(rows_by_model, condition="random"):
    """{case_id: {model: row}} for cases every model answered, in one condition."""
    cases = defaultdict(dict)
    for model, rows in rows_by_model.items():
        for r in rows:
            if r.get("distractors", "random") == condition:
                cases[r["case_id"]][model] = r
    return {k: v for k, v in cases.items() if len(v) == len(rows_by_model)}


def split(rows, name):
    """Rows in the "val" or "test" split."""
    return [r for r in rows if r.get("split") == name]


def load_summary(path=SUMMARY):
    if not os.path.exists(path):
        raise SystemExit("results/summary.json not found. Run: python analyze.py")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_result(metric, model, value):
    """Write one model's result for one metric to results/<metric>/<model>.json."""
    folder = os.path.join("results", metric)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{model}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"metric": metric, "model": model, **value}, f, indent=2)
        f.write("\n")
    print(f"wrote {path}")
