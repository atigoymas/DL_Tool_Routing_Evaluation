"""confidence for llm (LLM owner). Logic: analysis/confidence/template.py

    python -m analysis.confidence.llm
"""

from analysis.confidence.template import run

MODEL = "llm"

if __name__ == "__main__":
    run(MODEL)
