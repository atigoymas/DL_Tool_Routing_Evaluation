"""
Laya routing adapter.

Uses the shared tool definitions in data/tools.json and returns
predictions in the same format as models/template.py.

Requires Python 3.10+. predict() calls setup() automatically, which
installs Laya and loads the model on first use.
"""

import functools
import importlib.util
import subprocess
import sys
from pathlib import Path


DEVICE = None


@functools.cache
def setup():
    """
    Install Laya if needed and load the router once.

    The checkpoint downloads on first use. Returns the cached router
    on later calls.
    """

    models_dir = str(Path(__file__).resolve().parent)
    sys.path = [p for p in sys.path if str(Path(p or ".").resolve()) != models_dir]

    if importlib.util.find_spec("laya") is None:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "laya"])

    import torch
    from laya import Router

    if torch.cuda.is_available():
        device = "cuda"
    elif torch.backends.mps.is_available():
        device = "mps"
    else:
        device = "cpu"

    global DEVICE
    DEVICE = device  # recorded with each prediction, used for compute cost (data/prices.json)
    print(f"Loading Laya on {device}")
    return Router(device=device)


def predict(text, candidate_tools, tool_definitions):
    """
    Route a user request to one of the candidate tools.

    Args:
        text: User request.
        candidate_tools: Available tool names for this test case.
        tool_definitions: Shared data/tools.json, loaded once by the caller.

    Returns:
        {
            "prediction": str,
            "confidence": float | None
        }
    """

    tools = {
        tool: tool_definitions[tool]["description"]
        for tool in candidate_tools
    }

    questions = {
        "tool": {
            "type": "choice",
            "instructions": "Which tool should handle this user request?",
            "criteria": tools,
        }
    }

    result = setup().predict(text, questions)
    answer = result["answers"]["tool"]

    prediction = answer["choice"]
    confidence = answer.get("answer_confidence", answer.get("confidence"))

    if prediction not in candidate_tools:
        raise ValueError(
            f"Invalid prediction: {prediction}"
        )

    return {
        "prediction": prediction,
        "device": DEVICE,
        "confidence": None if confidence is None else float(confidence)
    }

def warmup(text, candidate_tools, tool_definitions):
    """Initialize Laya and run one untimed prediction."""
    setup()
    predict(text, candidate_tools, tool_definitions)

##I made the below to show example usage, run setup() if you don't own laya (it requires only 1gb of RAM)
# if __name__ == "__main__":
#     import json

#     setup()

#     #Needs to be routed to baseModel
#     tools_path = Path(__file__).resolve().parent.parent / "data" / "tools.json"
#     with open(tools_path, "r") as f:
#         tool_definitions = json.load(f)

#     #Test case
#     candidates = list(tool_definitions)[:5]
#     print("Candidates:", candidates)
#     print(predict("I need to activate my new card", candidates, tool_definitions))
