"""
Shared experiment runner.

Runs every model over every test case using the same candidate tools
and shared tool descriptions, then saves results in a common format.
"""

import json
import os
import time

from dotenv import load_dotenv

load_dotenv()

from models import jev, laya, llm

MODELS = {
    "laya": laya,
    "jev": jev,
    "llm": llm,
}


def load_json(path):
    with open(path, "r") as f:
        return json.load(f)


def run():
    tools = load_json("data/tools.json")
    test_cases = load_json("data/test_cases.json")

    results = []

    for case in test_cases:
        for model_name, model in MODELS.items():
            start = time.perf_counter()

            result = model.predict(
                text=case["text"],
                candidate_tools=case["candidate_tools"],
                tool_definitions=tools
            )

            latency_ms = (time.perf_counter() - start) * 1000

            prediction = result["prediction"]
            confidence = result["confidence"]

            correct = (
                prediction == case["true_label"]
            )

            results.append({
                "example_id": case["example_id"],
                "model": model_name,
                "num_tools": len(case["candidate_tools"]),
                "true_label": case["true_label"],
                "predicted_label": prediction,
                "confidence": confidence,
                "latency_ms": latency_ms,
                "correct": correct,
            })

    os.makedirs("results", exist_ok=True)
    with open("results/results.json", "w") as f:
        json.dump(results, f, indent=2)

    return results


if __name__ == "__main__":
    run()
