// Confidence panel on /flow.
// Implemented by: Laya owner (same person as analysis/confidence/template.py).
//
// Reads results/confidence/<model>.json:
//   meaning:     what this model's confidence represents
//   before:      {ece, auroc, high_conf_errors, n_wrong, reliability: [...]}
//   temperature: {T, ece, auroc, high_conf_errors, reliability}
//   isotonic:    {ece, auroc, high_conf_errors, reliability}

import { type MetricResults, type Row, Panel, fixed } from "./common";

const ROWS: Row[] = [
  {
    label: "Confidence meaning",
    value: (r) => r.meaning ?? "N/A",
  },
  {
    label: "ECE (raw)",
    hint: "lower is better",
    value: (r) => fixed(r.before?.ece),
  },
  {
    label: "AUROC (raw)",
    hint: "higher is better",
    value: (r) => fixed(r.before?.auroc),
  },
  {
    label: "High-confidence errors",
    hint: "confidence ≥ 0.8",
    value: (r) =>
      r.before?.high_conf_errors != null &&
      r.before?.n_wrong != null
        ? `${r.before.high_conf_errors} / ${r.before.n_wrong}`
        : "N/A",
  },
  {
    label: "ECE (Temperature Scaling)",
    hint: "lower is better",
    value: (r) => fixed(r.temperature?.ece),
  },
  {
    label: "ECE (Isotonic)",
    hint: "lower is better",
    value: (r) => fixed(r.isotonic?.ece),
  },
  {
    label: "AUROC (Temperature Scaling)",
    value: (r) => fixed(r.temperature?.auroc),
  },
  {
    label: "AUROC (Isotonic)",
    value: (r) => fixed(r.isotonic?.auroc),
  },
  {
    label: "High-confidence errors (Temperature)",
    value: (r) => fixed(r.temperature?.high_conf_errors, 0),
  },
  {
    label: "High-confidence errors (Isotonic)",
    value: (r) => fixed(r.isotonic?.high_conf_errors, 0),
  },
];

export default function ConfidencePanel({ results }: { results?: MetricResults }) {
  return (
    <Panel
      metric="confidence"
      title="Confidence"
      owner="Laya owner"
      question="Can we trust each model's confidence enough to decide when to fall back?"
      results={results}
      rows={ROWS.map((row) => ({
        ...row,
        value: (r, model) => {
          if (model !== "fallback" || !r.modes) {
            return row.value(r, model);
          }

          return (
            <>
              {["jev_llm", "laya_llm"].map((mode) => (
                <div key={mode} className="cmp-sub">
                  <strong>
                    {mode === "jev_llm" ? "Jev → LLM" : "Laya → LLM"}:
                  </strong>{" "}
                  {r.modes[mode]?.status === "done"
                    ? row.value(r.modes[mode], model)
                    : "Pending"}
                </div>
              ))}
            </>
          );
        },
      }))}
    />
  );
}
