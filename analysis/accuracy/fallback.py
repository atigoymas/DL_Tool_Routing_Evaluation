"""accuracy for fallback (Fallback-agent owner). Logic: analysis/accuracy/template.py

    python -m analysis.accuracy.fallback
"""

from analysis.accuracy.template import run

MODEL = "fallback"

if __name__ == "__main__":
    run(MODEL)
