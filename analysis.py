"""
Analysis for: Toolbox and Its Limits (tool routing as the tool space grows)
Input : results/results.json  (+ data/test_cases.json for the request text)
Output: tables (CSV) + figures (PNG) in ./analysis_out
Run   : python analysis.py  (from the project root)
"""
import json, os, itertools
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

OUT = "analysis_out"; os.makedirs(OUT, exist_ok=True)
df = pd.DataFrame(json.load(open("results/results.json")))
cases = {c["example_id"]: c["text"] for c in json.load(open("data/test_cases.json"))}
df["text"] = df.example_id.map(cases)
df["error"] = ~df.correct
COL = {"jev": "#2a6f97", "laya": "#d1495b", "llm": "#6a994e"}
NAMES = {"jev": "Jev", "laya": "Laya", "llm": "LLM baseline"}
SYS1 = ["laya", "jev"]

def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z*z/n
    c = (p + z*z/(2*n)) / d
    h = z*np.sqrt(p*(1-p)/n + z*z/(4*n*n)) / d
    return c-h, c+h

# ---------- 1. Accuracy vs number of tools ----------
rows = []
for (m, k), g in df.groupby(["model", "num_tools"]):
    lo, hi = wilson(g.correct.sum(), len(g))
    rows.append(dict(model=m, num_tools=k, n=len(g), correct=int(g.correct.sum()),
                     accuracy=g.correct.mean(), ci_low=lo, ci_high=hi))
acc = pd.DataFrame(rows); acc.to_csv(f"{OUT}/1_accuracy.csv", index=False)

# paired comparison between models at each size (exact McNemar = binomial on discordant pairs)
piv = df.pivot_table(index=["example_id", "num_tools"], columns="model", values="correct", aggfunc="first").astype(bool)
pair = []
for k in [5, 10, 20]:
    for a, b in itertools.combinations(["jev", "laya", "llm"], 2):
        s = piv.xs(k, level="num_tools")
        a_only = int((s[a] & ~s[b]).sum()); b_only = int((~s[a] & s[b]).sum())
        p = stats.binomtest(a_only, a_only+b_only, 0.5).pvalue if a_only+b_only else 1.0
        pair.append(dict(num_tools=k, A=a, B=b, A_only_correct=a_only, B_only_correct=b_only, p_exact=p))
pd.DataFrame(pair).to_csv(f"{OUT}/1b_paired_tests.csv", index=False)

# trend test: does accuracy fall as tools grow? (Cochran-Armitage-style via logistic slope on log2 tools, pooled per model)
trend = []
for m, g in df.groupby("model"):
    r = stats.spearmanr(np.log2(g.num_tools), g.correct)
    trend.append(dict(model=m, spearman_rho=r.statistic, p=r.pvalue))
pd.DataFrame(trend).to_csv(f"{OUT}/1c_trend.csv", index=False)

fig, ax = plt.subplots(figsize=(6.2, 4))
for m in ["jev", "llm", "laya"]:
    a = acc[acc.model == m]
    off = {"jev": -.4, "llm": 0, "laya": .4}[m]
    ax.errorbar(a.num_tools + off, a.accuracy, yerr=[a.accuracy-a.ci_low, a.ci_high-a.accuracy],
                marker="o", capsize=3, label=NAMES[m], color=COL[m])
ax.set_xticks([5, 10, 20]); ax.set_ylim(0.2, 1.05); ax.set_xlabel("Number of candidate tools")
ax.set_ylabel("Top-1 routing accuracy"); ax.set_title("Accuracy vs. tool count (n=20 per point, 95% Wilson CI)")
ax.legend(); ax.grid(alpha=.3); fig.tight_layout(); fig.savefig(f"{OUT}/fig1_accuracy.png", dpi=200); plt.close(fig)

# ---------- 2. Confidence: correct vs incorrect (Laya, Jev) ----------
s1 = df[df.model.isin(SYS1)].copy()
crow = []
for m, g in s1.groupby("model"):
    c, w = g[g.correct].confidence, g[~g.correct].confidence
    auroc = stats.mannwhitneyu(c, w, alternative="greater")
    crow.append(dict(model=m, n_correct=len(c), n_wrong=len(w), mean_conf_correct=c.mean(),
                     mean_conf_wrong=w.mean(), median_conf_wrong=w.median(),
                     AUROC_conf_separates_errors=auroc.statistic/(len(c)*len(w)), mannwhitney_p=auroc.pvalue))
cd = pd.DataFrame(crow); cd.to_csv(f"{OUT}/2_confidence_correct_vs_wrong.csv", index=False)

# high-confidence errors
hc = []
for m, g in s1.groupby("model"):
    for t in [0.8, 0.9, 0.95]:
        he = int(((g.confidence >= t) & ~g.correct).sum()); hi_n = int((g.confidence >= t).sum())
        hc.append(dict(model=m, threshold=t, n_errors=int((~g.correct).sum()), high_conf_errors=he,
                       share_of_errors=he/max(1,(~g.correct).sum()),
                       precision_of_high_conf=1-he/max(1,hi_n), n_high_conf=hi_n))
pd.DataFrame(hc).to_csv(f"{OUT}/3_high_confidence_errors.csv", index=False)
byk = (s1.assign(hc=(s1.confidence >= .9) & ~s1.correct)
         .groupby(["model", "num_tools"]).agg(errors=("error", "sum"), hc_errors=("hc", "sum"),
                                              mean_conf=("confidence", "mean")).reset_index())
byk.to_csv(f"{OUT}/3b_errors_by_toolcount.csv", index=False)

fig, axs = plt.subplots(1, 2, figsize=(9, 4), sharey=True)
rng = np.random.default_rng(0)
for ax, m in zip(axs, SYS1):
    g = s1[s1.model == m]
    for i, (flag, lab) in enumerate([(True, "Correct"), (False, "Wrong")]):
        y = g[g.correct == flag].confidence
        ax.scatter(i + rng.uniform(-.15, .15, len(y)), y, alpha=.6, color=COL[m] if not flag else "#888", s=28)
        ax.hlines(y.mean(), i-.3, i+.3, color="k", lw=2)
    ax.axhline(.9, ls="--", c="gray", lw=1)
    ax.set_xticks([0, 1]); ax.set_xticklabels(["Correct", "Wrong"]); ax.set_title(NAMES[m]); ax.grid(alpha=.3)
axs[0].set_ylabel("Confidence"); fig.suptitle("Confidence on correct vs. wrong predictions (bar = mean, dashed = 0.9)")
fig.tight_layout(); fig.savefig(f"{OUT}/fig2_confidence_strip.png", dpi=200); plt.close(fig)

# ---------- 3. Calibration (ECE, Brier, reliability) ----------
def ece(conf, corr, bins=5):
    edges = np.linspace(0, 1, bins+1); e = 0; tab = []
    for i in range(bins):
        msk = (conf > edges[i]) & (conf <= edges[i+1]) if i else (conf >= edges[i]) & (conf <= edges[i+1])
        if msk.sum():
            e += msk.mean()*abs(corr[msk].mean()-conf[msk].mean())
            tab.append((edges[i], edges[i+1], int(msk.sum()), conf[msk].mean(), corr[msk].mean()))
    return e, tab
cal = []; fig, ax = plt.subplots(figsize=(4.8, 4.4)); ax.plot([0, 1], [0, 1], "k--", lw=1)
for m in SYS1:
    g = s1[s1.model == m]; c = g.confidence.values; y = g.correct.values.astype(float)
    e, tab = ece(c, y); cal.append(dict(model=m, ECE_5bins=e, Brier=np.mean((c-y)**2), n=len(g)))
    ax.plot([t[3] for t in tab], [t[4] for t in tab], marker="o", color=COL[m], label=f"{NAMES[m]} (ECE={e:.2f})")
ax.set_xlabel("Mean confidence in bin"); ax.set_ylabel("Actual accuracy in bin"); ax.set_title("Reliability diagram (5 bins)")
ax.legend(); ax.grid(alpha=.3); fig.tight_layout(); fig.savefig(f"{OUT}/fig3_reliability.png", dpi=200); plt.close(fig)
pd.DataFrame(cal).to_csv(f"{OUT}/4_calibration.csv", index=False)

# ---------- 4. Latency ----------
lat = df.groupby(["model", "num_tools"]).latency_ms.agg(["median", "mean", "max"]).reset_index()
lat.to_csv(f"{OUT}/5_latency.csv", index=False)

# ---------- 5. Confidence-based fallback (System-1 -> LLM) ----------
llm = df[df.model == "llm"].set_index(["example_id", "num_tools"])
fb = []
for m in SYS1:
    g = df[df.model == m].set_index(["example_id", "num_tools"])
    llm_c = llm.correct.reindex(g.index); llm_lat = llm.latency_ms.reindex(g.index)
    for t in [0.0, 0.5, 0.7, 0.8, 0.9, 0.95, 0.99, 1.01]:
        esc = g.confidence < t
        corr = np.where(esc, llm_c, g.correct)
        lat_ms = np.where(esc, g.latency_ms + llm_lat, g.latency_ms)
        fb.append(dict(system=m, threshold=t, accuracy=corr.mean(), pct_to_llm=esc.mean(),
                       median_latency_ms=np.median(lat_ms), mean_latency_ms=lat_ms.mean()))
fb = pd.DataFrame(fb); fb.to_csv(f"{OUT}/6_fallback.csv", index=False)
fig, ax = plt.subplots(figsize=(5.6, 4))
for m in SYS1:
    f = fb[(fb.system == m) & (fb.threshold <= 1)]
    ax.plot(f.pct_to_llm*100, f.accuracy*100, marker="o", color=COL[m], label=f"{NAMES[m]} → LLM")
    for _, r in f.iterrows():
        if r.threshold in (0.7, 0.9): ax.annotate(f"t={r.threshold}", (r.pct_to_llm*100, r.accuracy*100), fontsize=7, xytext=(3, -9), textcoords="offset points")
llm_acc = df[df.model == "llm"].correct.mean()*100; ax.axhline(llm_acc, c=COL["llm"], ls="--", label=f"LLM only ({llm_acc:.0f}%)")
ax.set_xlabel("% of requests escalated to LLM"); ax.set_ylabel("Accuracy (%)"); ax.set_title("Fallback trade-off (all tool counts pooled)")
ax.legend(fontsize=8); ax.grid(alpha=.3); fig.tight_layout(); fig.savefig(f"{OUT}/fig4_fallback.png", dpi=200); plt.close(fig)

# ---------- 6. Failure analysis ----------
err = df[df.error].copy()
err["pair"] = err.true_label + " → " + err.predicted_label
err[["example_id", "model", "num_tools", "text", "true_label", "predicted_label", "confidence"]].sort_values(
    ["example_id", "num_tools", "model"]).to_csv(f"{OUT}/7_all_errors.csv", index=False)
(err.groupby("true_label").size().sort_values(ascending=False)).to_csv(f"{OUT}/7b_errors_by_true_label.csv")
# examples that fooled several models
ex = df.groupby("example_id").agg(text=("text", "first"), true=("true_label", "first"), errors=("error", "sum"),
                                  n=("error", "size")).sort_values("errors", ascending=False)
ex.to_csv(f"{OUT}/7c_hard_examples.csv")
# Do models fail on the same items? (agreement of errors, per size)
agree = []
for k in [5, 10, 20]:
    s = piv.xs(k, level="num_tools")
    for a, b in [("jev", "llm"), ("laya", "jev"), ("laya", "llm")]:
        both = int((~s[a] & ~s[b]).sum()); either = int((~s[a] | ~s[b]).sum())
        agree.append(dict(num_tools=k, A=a, B=b, both_wrong=both, either_wrong=either))
pd.DataFrame(agree).to_csv(f"{OUT}/7d_error_overlap.csv", index=False)
# Laya: does confidence on wrong answers go UP with tool count?
print("\n=== ACCURACY ===\n", acc.round(3).to_string(index=False))
print("\n=== PAIRED ===\n", pd.DataFrame(pair).round(3).to_string(index=False))
print("\n=== TREND ===\n", pd.DataFrame(trend).round(3).to_string(index=False))
print("\n=== CONF ===\n", cd.round(3).to_string(index=False))
print("\n=== HIGH-CONF ERR ===\n", pd.DataFrame(hc).round(3).to_string(index=False))
print("\n=== ERR BY K ===\n", byk.round(3).to_string(index=False))
print("\n=== CALIB ===\n", pd.DataFrame(cal).round(3).to_string(index=False))
print("\n=== LATENCY ===\n", lat.round(0).to_string(index=False))
print("\n=== FALLBACK ===\n", fb.round(3).to_string(index=False))
print("\n=== HARD EX ===\n", ex.head(8).to_string())
print("\n=== BY LABEL ===\n", err.groupby("true_label").size().sort_values(ascending=False).head(8).to_string())
print("\n=== OVERLAP ===\n", pd.DataFrame(agree).to_string(index=False))
print("\n=== Laya wrong conf by k ===\n", s1[~s1.correct].groupby(["model","num_tools"]).confidence.agg(["count","mean"]).round(3))
