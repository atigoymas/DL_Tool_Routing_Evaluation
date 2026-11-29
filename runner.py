"""
Shared experiment runner.

Runs a model over every test case using the same candidate tools and shared
tool descriptions, then saves results in a common format.

Each member runs their own model; results go to results/runs/<model>.json:

    python runner.py --model laya
    python runner.py --model jev
    python runner.py --model llm
    python runner.py --model laya --limit 10     # quick check first

Other tool descriptions (wording comparison, analysis/failures):

    python runner.py --model llm --tools data/tools_variants/short.json
    # writes results/runs/llm_short.json (the file name is <model>_<name of the tools file>)

Runs resume: cases already in the output file are skipped, so a long run that
stops (rate limit, network) can simply be started again. A call that raises is
recorded as an error (counted as wrong) and the run continues.

Then:  python analyze.py
"""

import argparse
import importlib
import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

MODELS = ("laya", "jev", "llm")
RUNS_DIR = "results/runs"
# Optional fields an adapter may return; saved with each row (token counts and device feed the cost analysis).
EXTRA_FIELDS = ("input_tokens", "output_tokens", "device", "retries", "raw")


def load_json(path):
    with open(path, "r") as f:
        return json.load(f)


def save(path, results):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(results, f, indent=2)
    os.replace(tmp, path)


def run(model_name, limit=None, cases_path="data/test_cases.json", tools_path="data/tools.json"):
    model = importlib.import_module(f"models.{model_name}")
    tools = load_json(tools_path)
    # The default descriptions are the "original" run; another tools file (e.g. short.json)
    # is saved next to it as <model>_<variant>.json.
    variant = Path(tools_path).stem if Path(tools_path).resolve() != Path("data/tools.json").resolve() else None
    test_cases = load_json(cases_path)
    if limit:
        test_cases = test_cases[:limit]

    os.makedirs(RUNS_DIR, exist_ok=True)
    out_path = os.path.join(RUNS_DIR, f"{model_name}_{variant}.json" if variant else f"{model_name}.json")
    results = load_json(out_path) if os.path.exists(out_path) else []
    done = {r["case_id"] for r in results if "error" not in r}
    results = [r for r in results if "error" not in r]  # retry earlier failures

    todo = [c for c in test_cases if c["case_id"] not in done]
    print(f"{model_name}: {len(done)} cases already done, {len(todo)} to run"
          + (f" (descriptions: {tools_path})" if variant else ""))

    if model_name == "laya" and todo:
        print("Warming up Laya...")
        model.warmup(
            text=todo[0]["text"],
            candidate_tools=todo[0]["candidate_tools"],
            tool_definitions=tools,
        )
        print("Warm-up complete.")

    for i, case in enumerate(todo, 1):
        start = time.perf_counter()
        error = None
        try:
            result = model.predict(
                text=case["text"],
                candidate_tools=case["candidate_tools"],
                tool_definitions=tools,
            )
            prediction, confidence = result["prediction"], result["confidence"]
            extra = {k: result[k] for k in EXTRA_FIELDS if result.get(k) is not None}
        except Exception as exc:
            prediction, confidence, extra = None, None, {}
            error = f"{type(exc).__name__}: {exc}"
        latency_ms = (time.perf_counter() - start) * 1000

        row = {
            "case_id": case["case_id"],
            "example_id": case["example_id"],
            "set_id": case.get("set_id", 0),
            "split": case.get("split"),
            "distractors": case.get("distractors", "random"),
            "reorder_of": case.get("reorder_of"),
            "model": model_name,
            "num_tools": len(case["candidate_tools"]),
            "true_label": case["true_label"],
            "predicted_label": prediction,
            "confidence": confidence,
            "latency_ms": latency_ms,
            "correct": prediction == case["true_label"],
            **extra,
        }
        if error:
            row["error"] = error
        results.append(row)

        if i % 25 == 0 or i == len(todo):
            save(out_path, results)
            errors = sum("error" in r for r in results)
            print(f"  {i}/{len(todo)} done ({errors} errors so far)")

    save(out_path, results)
    print(f"wrote {out_path}")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run one routing model over data/test_cases.json.")
    parser.add_argument("--model", choices=MODELS, required=True)
    parser.add_argument("--limit", type=int, help="only the first N cases (quick check)")
    parser.add_argument("--cases", default="data/test_cases.json")
    parser.add_argument("--tools", default="data/tools.json",
                        help="tool descriptions to use, e.g. data/tools_variants/short.json "
                             "(saved to results/runs/<model>_<name>.json)")
    args = parser.parse_args()
    run(args.model, args.limit, args.cases, args.tools)
