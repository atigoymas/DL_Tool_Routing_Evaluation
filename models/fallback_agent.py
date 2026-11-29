"""
Fallback agent: routes a request with one model alone, or with a confidence-based
fallback where a fast router answers first and the LLM takes over when it isn't
confident. Two fallback modes:

    jev_llm    Jev first; the LLM answers when Jev's confidence < THRESHOLDS["jev"]
    laya_llm   Laya first; the LLM answers when Laya's confidence < THRESHOLDS["laya"]

Interactive use (from the repo root):

    python models/fallback_agent.py                     # pick a mode from a menu
    python models/fallback_agent.py --model jev_llm     # jev_llm | laya_llm | jev | laya | llm
    python models/fallback_agent.py --model laya_llm --threshold 0.8
    python models/fallback_agent.py --evaluate          # both modes live on 30 test cases vs. the simulation

Programmatic use:

    from models.fallback_agent import route
    route("I lost my card", model="jev_llm")
    # {"intent", "confidence", "answered_by", "latency_ms", "steps": [...]}

predict() and predict_laya_llm() follow models/template.py, so runner.py can
evaluate either mode like any other model.
"""

import argparse
import importlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS_PATH = ROOT / "data" / "tools.json"

MODELS = ("jev", "laya", "llm")
FALLBACK_MODES = {"jev_llm": "jev", "laya_llm": "laya"}  # mode -> first router
CHOICES = tuple(FALLBACK_MODES) + MODELS
FALLBACK = "llm"

SUMMARY_PATH = ROOT / "results" / "summary.json"
TEST_CASES_PATH = ROOT / "data" / "test_cases.json"
RUNS_DIR = ROOT / "results" / "runs"
LIVE_CHECK_PATH = ROOT / "results" / "fallback" / "live_check.json"

# Confidence below which each first router hands over to the LLM. These defaults come
# from the pilot run (chosen in-sample) and are used until analyze.py has chosen
# thresholds on the validation split (results/summary.json: fallback.<router>.chosen_threshold).
DEFAULT_THRESHOLDS = {"jev": 0.55, "laya": 0.95}


def load_thresholds(path=SUMMARY_PATH):
    """Thresholds chosen on val in results/summary.json, else the defaults.

    Returns ({router: t}, {router: "val" | "default"}). In-sample thresholds (a pilot
    summary without a val/test split) are ignored."""
    thresholds, source = dict(DEFAULT_THRESHOLDS), {r: "default" for r in DEFAULT_THRESHOLDS}
    try:
        with open(path, encoding="utf-8") as f:
            fallback = json.load(f).get("fallback", {})
    except (OSError, ValueError):
        return thresholds, source
    for router in thresholds:
        entry = fallback.get(router) or {}
        t = entry.get("chosen_threshold")
        if isinstance(t, (int, float)) and entry.get("chosen_on") == "val":
            thresholds[router], source[router] = float(t), "val"
    return thresholds, source


THRESHOLDS, THRESHOLD_SOURCE = load_thresholds()


def load_tools():
    with open(TOOLS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _model(name):
    if name not in MODELS:
        raise ValueError(f"Unknown model: {name}. Choose from {', '.join(CHOICES)}.")
    return importlib.import_module(f"models.{name}")


def call_model(name, text, candidate_tools, tool_definitions):
    """Run one model and time it."""
    start = time.perf_counter()
    result = _model(name).predict(
        text=text, candidate_tools=candidate_tools, tool_definitions=tool_definitions
    )
    step = {
        "router": name,
        "intent": result["prediction"],
        "confidence": result["confidence"],
        "latency_ms": round((time.perf_counter() - start) * 1000),
    }
    # Needed to price the step (analysis/cost/template.py): tokens for Jev and the LLM,
    # the device Laya ran on. Left out when the model does not report them.
    for key in ("input_tokens", "output_tokens", "device"):
        if result.get(key) is not None:
            step[key] = result[key]
    return step


def route(text, model="jev_llm", candidate_tools=None, tool_definitions=None, threshold=None):
    """
    Route one request.

    model = "jev_llm" or "laya_llm": ask that router first; accept its answer if its
    confidence >= threshold (default THRESHOLDS[router]), otherwise (or if it errors)
    ask the LLM. model = "jev", "laya" or "llm": that model alone.

    Returns {"intent", "confidence", "answered_by", "latency_ms", "threshold", "steps"}.
    """
    tool_definitions = tool_definitions or load_tools()
    candidate_tools = list(candidate_tools or tool_definitions)

    if model not in FALLBACK_MODES:
        step = call_model(model, text, candidate_tools, tool_definitions)
        return {**step, "answered_by": model, "threshold": None, "steps": [step]}

    primary = FALLBACK_MODES[model]
    threshold = THRESHOLDS[primary] if threshold is None else threshold
    steps = []
    try:
        first = call_model(primary, text, candidate_tools, tool_definitions)
        steps.append(first)
        if first["confidence"] is not None and first["confidence"] >= threshold:
            return {**first, "answered_by": primary, "threshold": threshold, "steps": steps}
    except Exception as exc:
        steps.append({"router": primary, "error": f"{type(exc).__name__}: {exc}"})

    final = call_model(FALLBACK, text, candidate_tools, tool_definitions)
    steps.append(final)
    return {
        **final,
        "answered_by": FALLBACK,
        "latency_ms": sum(s.get("latency_ms", 0) for s in steps),
        "threshold": threshold,
        "steps": steps,
    }


def _as_prediction(result):
    return {
        "prediction": result["intent"],
        "confidence": result["confidence"],
        "answered_by": result["answered_by"],
        "steps": result["steps"],
    }


def predict(text, candidate_tools, tool_definitions):
    """models/template.py interface: Jev first, LLM fallback."""
    return _as_prediction(route(text, "jev_llm", candidate_tools, tool_definitions))


def predict_laya_llm(text, candidate_tools, tool_definitions):
    """models/template.py interface: Laya first, LLM fallback."""
    return _as_prediction(route(text, "laya_llm", candidate_tools, tool_definitions))


# ---------------------------------------------------------------------------
# Interactive CLI
# ---------------------------------------------------------------------------

def _label(name):
    if name in FALLBACK_MODES:
        primary = FALLBACK_MODES[name]
        return f"{primary} first, {FALLBACK} below {THRESHOLDS[primary]}"
    return "alone"


def _describe(result):
    conf = result["confidence"]
    conf_text = f"{conf:.2f}" if isinstance(conf, (int, float)) else "n/a"
    lines = [
        f"  intent      : {result['intent']}",
        f"  confidence  : {conf_text}",
        f"  answered by : {result['answered_by']}  ({result['latency_ms']} ms)",
    ]
    if len(result["steps"]) > 1:
        first = result["steps"][0]
        why = first.get("error") or (
            f"{first['router']} said {first['intent']} at {first['confidence']:.2f}, below {result['threshold']}"
        )
        lines.append(f"  fell back   : {why}")
    return "\n".join(lines)


def _pick_model():
    print("Select a mode:")
    for i, name in enumerate(CHOICES, 1):
        print(f"  {i}. {name} ({_label(name)})")
    while True:
        choice = input("> ").strip().lower()
        if choice in CHOICES:
            return choice
        if choice.isdigit() and 1 <= int(choice) <= len(CHOICES):
            return CHOICES[int(choice) - 1]
        print(f"Type 1-{len(CHOICES)} or a mode name.")


# ---------------------------------------------------------------------------
# Live check: both fallback modes on real test cases vs. the simulation
# ---------------------------------------------------------------------------

def _run_rows():
    """{model: {case_id: row}} from results/runs/<model>.json (empty if not run yet)."""
    out = {}
    for name in MODELS:
        path = RUNS_DIR / f"{name}.json"
        if path.exists():
            with open(path, encoding="utf-8") as f:
                out[name] = {r["case_id"]: r for r in json.load(f) if "error" not in r}
    return out


def _pick_cases(n):
    """n test-split, random-draw cases, spread evenly over the tool counts."""
    with open(TEST_CASES_PATH, encoding="utf-8") as f:
        cases = [c for c in json.load(f) if c.get("split") == "test" and c.get("distractors", "random") == "random"]
    by_size = {}
    for c in cases:
        by_size.setdefault(len(c["candidate_tools"]), []).append(c)
    picked, sizes = [], sorted(by_size)
    while len(picked) < n and any(by_size.values()):
        for size in sizes:
            if by_size[size] and len(picked) < n:
                picked.append(by_size[size].pop(0))
    return picked


def _ratio(k, n, digits=4):
    return round(k / n, digits) if n else None


def evaluate(n=30):
    """Run jev_llm and laya_llm live on n test cases and compare with the simulation.

    The simulation replays the same cases from results/runs/ (the separate model runs)
    with the same thresholds; the two should agree except where a model's answer or
    confidence changed between calls. Writes results/fallback/live_check.json.
    """
    tools = load_tools()
    cases = _pick_cases(n)
    runs = _run_rows()
    report = {"n": len(cases), "thresholds": THRESHOLDS, "threshold_source": THRESHOLD_SOURCE, "modes": {}}

    for mode, router in FALLBACK_MODES.items():
        t = THRESHOLDS[router]
        correct = llm_calls = errors = 0
        latency = []
        sim_n = sim_correct = sim_llm = same_route = same_intent = 0
        print(f"\n{mode} (t = {t}, {THRESHOLD_SOURCE[router]}) on {len(cases)} test cases")
        for i, case in enumerate(cases, 1):
            try:
                r = route(case["text"], mode, case["candidate_tools"], tools, threshold=t)
            except Exception as exc:
                errors += 1
                print(f"  {i:>2}. error: {type(exc).__name__}: {exc}")
                continue
            ok = r["intent"] == case["true_label"]
            fell_back = r["answered_by"] == FALLBACK
            correct += ok
            llm_calls += fell_back
            latency.append(r["latency_ms"])

            first = runs.get(router, {}).get(case["case_id"])
            llm = runs.get(FALLBACK, {}).get(case["case_id"])
            note = ""
            if first and llm:
                sim_fell_back = not (first["confidence"] is not None and first["confidence"] >= t)
                chosen = llm if sim_fell_back else first
                sim_n += 1
                sim_correct += chosen["predicted_label"] == case["true_label"]
                sim_llm += sim_fell_back
                same_route += sim_fell_back == fell_back
                same_intent += chosen["predicted_label"] == r["intent"]
                note = "" if sim_fell_back == fell_back else "  (simulation routed differently)"
            print(f"  {i:>2}. {'right' if ok else 'wrong'}  {r['answered_by']:<4} {r['intent']}{note}")

        done = len(latency)
        live = {"n": done, "errors": errors, "accuracy": _ratio(correct, done), "llm_share": _ratio(llm_calls, done),
                "mean_latency_ms": round(sum(latency) / done) if done else None}
        sim = {"n": sim_n, "accuracy": _ratio(sim_correct, sim_n), "llm_share": _ratio(sim_llm, sim_n),
               "same_route": _ratio(same_route, sim_n), "same_intent": _ratio(same_intent, sim_n)}
        report["modes"][mode] = {"threshold": t, "live": live, "simulated": sim}
        print(f"  live: accuracy {live['accuracy']}, LLM share {live['llm_share']}, mean {live['mean_latency_ms']} ms")
        if sim_n:
            print(f"  simulated on the same cases: accuracy {sim['accuracy']}, LLM share {sim['llm_share']}; "
                  f"same route {sim['same_route']}, same tool {sim['same_intent']}")
        else:
            print(f"  no simulation: run `python runner.py --model {router}` and `--model llm` first")

    LIVE_CHECK_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(LIVE_CHECK_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    print(f"\nwrote {LIVE_CHECK_PATH.relative_to(ROOT)}")
    return report


def main():
    parser = argparse.ArgumentParser(description="Route banking requests with Jev, Laya, the LLM, or a fallback mode.")
    parser.add_argument("--model", choices=CHOICES, help="mode to use (asks if omitted)")
    parser.add_argument("--threshold", type=float, help="override the first router's confidence threshold")
    parser.add_argument("--evaluate", action="store_true",
                        help="run both fallback modes live on test cases and compare with the simulation")
    parser.add_argument("--n", type=int, default=30, help="number of test cases for --evaluate (default 30)")
    args = parser.parse_args()

    if args.evaluate:
        evaluate(args.n)
        return

    tools = load_tools()
    model = args.model or _pick_model()
    print(f"\nUsing {model} ({_label(model)}) over {len(tools)} tools. "
          "Type a request, ':model' to switch, or ':q' to quit.\n")

    while True:
        try:
            text = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not text:
            continue
        if text in (":q", ":quit", "exit"):
            break
        if text == ":model":
            model = _pick_model()
            continue
        try:
            result = route(text, model, list(tools), tools, threshold=args.threshold)
            print(_describe(result) + "\n")
        except Exception as exc:
            print(f"  error: {type(exc).__name__}: {exc}\n")


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))  # so "models.<name>" imports work when run as a script
    main()
