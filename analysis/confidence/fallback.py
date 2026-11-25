"""confidence for fallback (Fallback-agent owner). Logic: analysis/confidence/template.py

    python -m analysis.confidence.fallback
"""

from analysis.confidence.template import run

MODEL = "fallback"

if __name__ == "__main__":
    run(MODEL)
