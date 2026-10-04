"""
Build data/test_cases.json from Banking77.

Small pipeline test: data/tools.json currently only defines the first
20 Banking77 tools (labels 0-19), so this script filters to examples
whose true label falls in that range and builds candidate sets at
5 / 10 / 20 tools (can't go to 40 / 77 until tools.json is complete).
"""

import json
import random

from datasets import load_dataset

SEED = 0
NUM_EXAMPLES = 20
TOOL_COUNT_LEVELS = [5, 10, 20]


def load_tools():
    with open("data/tools.json", "r") as f:
        return json.load(f)


def build_candidate_tools(correct_tool, all_tools, num_tools, rng):
    distractors = [t for t in all_tools if t != correct_tool]
    sampled = rng.sample(distractors, num_tools - 1)
    candidates = sampled + [correct_tool]
    rng.shuffle(candidates)
    return candidates


def main():
    tool_definitions = load_tools()
    label_to_tool = {
        info["label"]: name for name, info in tool_definitions.items()
    }
    all_tools = list(tool_definitions.keys())

    dataset = load_dataset("legacy-datasets/banking77", split="test")
    candidates = [
        row for row in dataset if row["label"] in label_to_tool
    ]

    rng = random.Random(SEED)
    rng.shuffle(candidates)
    filtered = candidates[:NUM_EXAMPLES]

    test_cases = []
    for example_id, row in enumerate(filtered):
        true_label = label_to_tool[row["label"]]
        for num_tools in TOOL_COUNT_LEVELS:
            test_cases.append({
                "example_id": example_id,
                "text": row["text"],
                "true_label": true_label,
                "candidate_tools": build_candidate_tools(
                    true_label, all_tools, num_tools, rng
                ),
            })

    with open("data/test_cases.json", "w") as f:
        json.dump(test_cases, f, indent=2)

    print(f"Wrote {len(test_cases)} test cases from {len(filtered)} examples.")


if __name__ == "__main__":
    main()
