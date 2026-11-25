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

# Confidence below which each first router hands over to the LLM. Provisional values
# from the pilot run (chosen in-sample); replace with the thresholds chosen on the
# validation split (results/summary.json: fallback.<router>.chosen_threshold).
THRESHOLDS = {"jev": 0.55, "laya": 0.95}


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
    return {
        "router": name,
        "intent": result["prediction"],
        "confidence": result["confidence"],
        "latency_ms": round((time.perf_counter() - start) * 1000),
    }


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


def main():
    parser = argparse.ArgumentParser(description="Route banking requests with Jev, Laya, the LLM, or a fallback mode.")
    parser.add_argument("--model", choices=CHOICES, help="mode to use (asks if omitted)")
    parser.add_argument("--threshold", type=float, help="override the first router's confidence threshold")
    args = parser.parse_args()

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
