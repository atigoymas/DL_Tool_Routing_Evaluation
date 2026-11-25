"""fallback for jev (Jev owner). Logic: analysis/fallback/template.py

    python -m analysis.fallback.jev
"""

from analysis.fallback.template import run

MODEL = "jev"

if __name__ == "__main__":
    run(MODEL)
