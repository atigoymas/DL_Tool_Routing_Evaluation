"""
The 77 banking tools, one folder each: tools/<tool>/tool.py

Every tool.py defines:
    NAME         exact BANKING77 intent name (what the routers return)
    LABEL        BANKING77 label number
    DESCRIPTION  what Jev / Laya / the LLM see when choosing a tool

and, depending on its type (see the docstring at the top of each tool.py):
    lookup(db, customer_id, message) -> str | None        read-only tools
    prompt(db, customer_id, message) -> str | None        tools that change data:
    run(db, customer_id, message) -> str                  ask first, then act

Commands (from the repo root):
    python -m tools            check all tools and show progress per banking area
    python -m tools --export   write data/tools.json from the DESCRIPTIONs
"""

import argparse
import importlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

TOOLS_DIR = Path(__file__).resolve().parent
ROOT = TOOLS_DIR.parent
TOOLS_JSON = ROOT / "data" / "tools.json"


@dataclass
class Action:
    prompt: Callable
    run: Callable


def _load():
    tools = {}
    labels = set()
    for folder in sorted(p for p in TOOLS_DIR.iterdir() if (p / "tool.py").is_file()):
        module = importlib.import_module(f"tools.{folder.name}.tool")
        for attr in ("NAME", "LABEL", "DESCRIPTION"):
            if not hasattr(module, attr):
                raise ValueError(f"{folder.name}/tool.py is missing {attr}")
        if module.NAME in tools or module.LABEL in labels:
            raise ValueError(f"{folder.name}/tool.py: duplicate NAME or LABEL")
        has_prompt, has_run = hasattr(module, "prompt"), hasattr(module, "run")
        if has_prompt != has_run:
            raise ValueError(f"{folder.name}/tool.py: define both prompt() and run(), or neither")
        tools[module.NAME] = module
        labels.add(module.LABEL)
    return dict(sorted(tools.items(), key=lambda kv: kv[1].LABEL))


TOOLS = _load()
LOOKUPS = {name: m.lookup for name, m in TOOLS.items() if hasattr(m, "lookup")}
ACTIONS = {name: Action(m.prompt, m.run) for name, m in TOOLS.items() if hasattr(m, "prompt")}


def tool_definitions():
    """{name: {"label", "description"}} in label order, the format of data/tools.json."""
    return {name: {"label": m.LABEL, "description": m.DESCRIPTION} for name, m in TOOLS.items()}


def export_tools_json(path=TOOLS_JSON):
    Path(path).write_text(json.dumps(tool_definitions(), indent=2) + "\n", encoding="utf-8")


def _check():
    """Validate tools against the database and print progress per banking area."""
    from db import get_db

    db = get_db()
    try:
        intents = {r["name"]: r for r in db.execute("SELECT name, label, kind, sensitive FROM intents")}
    finally:
        db.close()

    problems = []
    if set(intents) != set(TOOLS):
        problems.append(f"tools vs database intents differ: {sorted(set(intents) ^ set(TOOLS))}")
    progress = {}
    for name, m in TOOLS.items():
        row = intents.get(name)
        if row is None:
            continue
        if row["label"] != m.LABEL:
            problems.append(f"{name}: LABEL {m.LABEL} != database label {row['label']}")
        kind = "informational" if row["kind"] == "informational" else ("action" if row["sensitive"] else "lookup")
        if kind != "action" and name in ACTIONS:
            problems.append(f"{name}: prompt()/run() on a tool that must not change data")
        if kind != "lookup" and name in LOOKUPS:
            problems.append(f"{name}: lookup() on a {kind} tool")
        owner = re.search(r"Area:\s+(.*)", m.__doc__ or "").group(1).strip()
        done = kind == "informational" or name in LOOKUPS or name in ACTIONS
        stats = progress.setdefault(owner, {"done": 0, "total": 0, "todo": []})
        stats["total"] += 1
        stats["done"] += done
        if not done:
            stats["todo"].append(name)

    for owner in sorted(progress):
        s = progress[owner]
        print(f"{owner}: {s['done']}/{s['total']} tools done")
        if s["todo"]:
            print("  todo: " + ", ".join(s["todo"]))
    print(f"\n{len(TOOLS)} tools loaded, {len(LOOKUPS)} lookups, {len(ACTIONS)} actions implemented")
    for p in problems:
        print(f"PROBLEM: {p}")
    return not problems


def main():
    parser = argparse.ArgumentParser(description="Check the banking tools or export data/tools.json.")
    parser.add_argument("--export", action="store_true", help="write data/tools.json from the tool DESCRIPTIONs")
    args = parser.parse_args()
    if args.export:
        export_tools_json()
        print(f"wrote {TOOLS_JSON.relative_to(ROOT)} with {len(TOOLS)} tools")
    raise SystemExit(0 if _check() else 1)
