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
  // Starter row: calibration error before any recalibration.
  { label: "ECE (raw)", hint: "lower is better", value: (r) => fixed(r.before?.ece) },
  // TODO (Laya owner): add rows for
  //   - what the confidence means (r.meaning), so the audience knows what is being compared
  //   - AUROC (does confidence separate right from wrong?)
  //   - errors made at confidence ≥ 0.8, out of all errors
  //   - ECE after temperature scaling and after isotonic (fit on val, reported on test)
  // Optional: draw a small reliability diagram from r.before.reliability below the table (pass it as children).
];

export default function ConfidencePanel({ results }: { results?: MetricResults }) {
  return (
    <Panel
      metric="confidence"
      title="Confidence"
      owner="Laya owner"
      question="Can we trust each model's confidence enough to decide when to fall back?"
      results={results}
      rows={ROWS}
    />
  );
}
