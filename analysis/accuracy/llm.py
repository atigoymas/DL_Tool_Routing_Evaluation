"""accuracy for llm (LLM owner). Logic: analysis/accuracy/template.py

    python -m analysis.accuracy.llm
"""

from analysis.accuracy.template import run

MODEL = "llm"

if __name__ == "__main__":
    run(MODEL)
