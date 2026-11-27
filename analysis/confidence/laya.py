"""confidence for laya (Laya owner). Logic: analysis/confidence/template.py

    python -m analysis.confidence.laya
"""

from analysis.confidence.template import run

MODEL = "laya"

if __name__ == "__main__":
    run(
        MODEL,
        meaning="Laya's reported confidence score for the selected tool."
    )