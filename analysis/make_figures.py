"""
Build the report figure from results/summary.json (run analyze.py first).

    python analysis/make_figures.py    # writes report/figures/routing.pdf

(a) accuracy vs. number of candidate tools, 95% Wilson intervals
(b) reliability diagram for Laya and Jev, 95% intervals per bin
(c) fallback trade-off: accuracy vs. share of requests sent to the LLM
"""

import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SUMMARY = ROOT / "results" / "summary.json"
OUT = ROOT / "report" / "figures" / "routing.pdf"

COLORS = {"laya": "#C0602A", "jev": "#2B7A78", "llm": "#6B7B83"}
NAMES = {"laya": "Laya", "jev": "Jev", "llm": "LLM"}
MARKERS = {"laya": "o", "jev": "^", "llm": "s"}


def wilson(p, n, z=1.96):
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)


def main():
    s = json.loads(SUMMARY.read_text(encoding="utf-8"))
    counts = s["tool_counts"]
    plt.rcParams.update({"font.size": 7.5, "font.family": "serif", "axes.spines.top": False, "axes.spines.right": False})
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(5.5, 1.9))

    for i, m in enumerate(("laya", "llm", "jev")):
        b = [s["models"][m]["by_tools"][str(n)] for n in counts]
        x = [n * (1 + 0.04 * (i - 1)) for n in counts]  # small offset so overlapping intervals stay visible
        acc = [v["accuracy"] for v in b]
        err = [[a - v["accuracy_ci"][0] for a, v in zip(acc, b)], [v["accuracy_ci"][1] - a for a, v in zip(acc, b)]]
        ax1.errorbar(x, acc, yerr=err, marker=MARKERS[m], markersize=3, capsize=2, linewidth=1.2,
                     linestyle="--" if m == "llm" else "-", color=COLORS[m], label=NAMES[m])
    ax1.set_xscale("log")
    ax1.set_xticks(counts)
    ax1.set_xticklabels([str(n) for n in counts])
    ax1.minorticks_off()
    ax1.set_xlabel("Candidate tools")
    ax1.set_ylabel("Top-1 accuracy")
    ax1.set_ylim(0, 1.03)
    ax1.set_title("(a) Accuracy, 95% CI", fontsize=7.5)
    ax1.legend(frameon=False, loc="lower left", fontsize=6.5)

    ax2.plot([0, 1], [0, 1], linestyle=":", color="#999999", linewidth=0.8)
    for m in ("laya", "jev"):
        o = s["models"][m]["overall"]
        bins = o["reliability"]
        conf = [b["confidence"] for b in bins]
        acc = [b["accuracy"] for b in bins]
        cis = [wilson(b["accuracy"], b["n"]) for b in bins]
        err = [[a - c[0] for a, c in zip(acc, cis)], [c[1] - a for a, c in zip(acc, cis)]]
        ax2.errorbar(conf, acc, yerr=err, marker=MARKERS[m], markersize=3, capsize=2, linewidth=1.2,
                     color=COLORS[m], label=f"{NAMES[m]} (ECE {o['ece']:.2f})")
    ax2.set_xlim(0, 1.02)
    ax2.set_ylim(0, 1.05)
    ax2.set_xlabel("Confidence (binned)")
    ax2.set_ylabel("Observed accuracy")
    ax2.set_title("(b) Calibration", fontsize=7.5)
    ax2.legend(frameon=False, loc="upper left", fontsize=6.5)

    for p in ("jev", "laya"):
        pts = sorted({(c["llm_share"], c["accuracy"]) for c in s["fallback"][p]["curve"]})
        ax3.plot([x for x, _ in pts], [y for _, y in pts], marker=".", markersize=3, linewidth=1.2, color=COLORS[p],
                 label=f"{NAMES[p]} first")
    chosen = s["fallback"]["jev"]["result"]
    ax3.plot([chosen["llm_share"]], [chosen["accuracy"]], marker="D", markersize=4, color="#D9A441", linestyle="none",
             label=f"chosen t = {s['fallback']['jev']['chosen_threshold']}")
    ax3.set_xlabel("Share sent to LLM")
    ax3.set_ylabel("Top-1 accuracy")
    ax3.set_title("(c) Fallback trade-off", fontsize=7.5)
    ax3.legend(frameon=False, loc="lower right", fontsize=6.5)

    fig.tight_layout(w_pad=0.8)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, bbox_inches="tight")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
