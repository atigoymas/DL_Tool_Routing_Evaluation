"""cost for llm (LLM owner). Logic: analysis/cost/template.py

    python -m analysis.cost.llm
"""

from analysis.cost.template import run

MODEL = "llm"

if __name__ == "__main__":
    run(MODEL)
