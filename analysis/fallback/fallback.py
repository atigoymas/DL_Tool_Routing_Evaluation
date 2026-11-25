"""fallback for fallback (Fallback-agent owner). Logic: analysis/fallback/template.py

    python -m analysis.fallback.fallback
"""

from analysis.fallback.template import run

MODEL = "fallback"

if __name__ == "__main__":
    run(MODEL)
