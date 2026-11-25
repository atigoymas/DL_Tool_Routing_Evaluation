"""cost for fallback (Fallback-agent owner). Logic: analysis/cost/template.py

    python -m analysis.cost.fallback
"""

from analysis.cost.template import run

MODEL = "fallback"

if __name__ == "__main__":
    run(MODEL)
