"""failures for fallback (Fallback-agent owner). Logic: analysis/failures/template.py

    python -m analysis.failures.fallback
"""

from analysis.failures.template import run

MODEL = "fallback"

if __name__ == "__main__":
    run(MODEL)
