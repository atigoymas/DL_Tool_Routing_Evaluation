"""
Build data/test_cases.json from the Banking77 test split (data/test_data/banking77_test.json).

    python prepare_dataset.py                 # final experiment (defaults below)
    python prepare_dataset.py --examples 20   # smaller run

Tools: each of the 77 Banking77 intents is a tool, described by one neutral
sentence in data/tools.json. Every model sees the same cases.

Candidate sets for each sampled example (the correct tool is always included):
  * random  - at every size in TOOL_COUNT_LEVELS, two independent draws of
              distractors (set 0, set 1), each in shuffled order
  * reorder - set 0's exact tools in a new order (set 2): only the order differs,
              so prediction changes measure order sensitivity
  * similar - at SIMILAR_LEVELS, the most similar tools as distractors
              (tool_similarity.py), shuffled: same size, harder choice

Each example is assigned to "val" (choose fallback thresholds) or "test"
(report them); the split is by example, so a sentence never appears in both.
"""

import argparse
import json
import random

from tool_similarity import most_similar

BANKING77_TEST = "data/test_data/banking77_test.json"
SEED = 0
NUM_EXAMPLES = 100
TOOL_COUNT_LEVELS = [5, 10, 20, 40, 77]
SIMILAR_LEVELS = [5, 10, 20]
VAL_FRACTION = 0.4


def load_tools():
    with open("data/tools.json", "r") as f:
        return json.load(f)


def build_candidate_tools(correct_tool, all_tools, num_tools, rng):
    distractors = [t for t in all_tools if t != correct_tool]
    sampled = rng.sample(distractors, num_tools - 1)
    candidates = sampled + [correct_tool]
    rng.shuffle(candidates)
    return candidates


def reordered(candidates, rng):
    """Same tools, different order (guaranteed to differ when there are 2+ tools)."""
    new = candidates[:]
    while new == candidates and len(new) > 1:
        rng.shuffle(new)
    return new


def similar_candidates(correct_tool, num_tools, rng):
    candidates = most_similar(correct_tool, num_tools - 1) + [correct_tool]
    rng.shuffle(candidates)
    return candidates


def load_banking77_test():
    """The Banking77 test split, from the local copy in data/test_data/ (see its README)."""
    with open(BANKING77_TEST, encoding="utf-8") as f:
        return json.load(f)


def main():
    parser = argparse.ArgumentParser(description="Build test cases from Banking77.")
    parser.add_argument("--examples", type=int, default=NUM_EXAMPLES, help="Banking77 examples to sample")
    parser.add_argument("--out", default="data/test_cases.json")
    args = parser.parse_args()

    tool_definitions = load_tools()
    label_to_tool = {info["label"]: name for name, info in tool_definitions.items()}
    all_tools = list(tool_definitions.keys())
    levels = [n for n in TOOL_COUNT_LEVELS if n <= len(all_tools)]

    # The test split is grouped by label, so shuffle before sampling.
    dataset = load_banking77_test()
    rows = [row for row in dataset if row["label"] in label_to_tool]
    rng = random.Random(SEED)
    rng.shuffle(rows)
    sampled = rows[:args.examples]

    test_cases = build_cases(sampled, label_to_tool, all_tools, levels, rng)
    with open(args.out, "w") as f:
        json.dump(test_cases, f, indent=2)
    num_val = round(len(sampled) * VAL_FRACTION)
    print(f"Wrote {len(test_cases)} test cases from {len(sampled)} examples ({num_val} val, "
          f"{len(sampled) - num_val} test); tool counts {levels}; similar distractors at {SIMILAR_LEVELS}.")


def build_cases(sampled, label_to_tool, all_tools, levels, rng):
    num_val = round(len(sampled) * VAL_FRACTION)
    cases = []

    def add(example_id, row, split, num_tools, set_id, distractors, candidates, pair=None):
        case = {
            "case_id": f"{example_id}-{num_tools}-{distractors}-{set_id}",
            "example_id": example_id,
            "set_id": set_id,
            "split": split,
            "distractors": distractors,
            "text": row["text"],
            "true_label": label_to_tool[row["label"]],
            "candidate_tools": candidates,
        }
        if pair:
            case["reorder_of"] = pair
        cases.append(case)
        return case

    for example_id, row in enumerate(sampled):
        true_label = label_to_tool[row["label"]]
        split = "val" if example_id < num_val else "test"
        for num_tools in levels:
            first = add(example_id, row, split, num_tools, 0, "random",
                        build_candidate_tools(true_label, all_tools, num_tools, rng))
            add(example_id, row, split, num_tools, 1, "random",
                build_candidate_tools(true_label, all_tools, num_tools, rng))
            add(example_id, row, split, num_tools, 2, "reorder",
                reordered(first["candidate_tools"], rng), pair=first["case_id"])
        for num_tools in SIMILAR_LEVELS:
            if num_tools in levels:
                add(example_id, row, split, num_tools, 0, "similar", similar_candidates(true_label, num_tools, rng))
    return cases


if __name__ == "__main__":
    main()
