"""fallback for llm (LLM owner). Logic: analysis/fallback/template.py

    python -m analysis.fallback.llm
"""

from analysis.fallback.template import run

MODEL = "llm"

if __name__ == "__main__":
    run(MODEL)
