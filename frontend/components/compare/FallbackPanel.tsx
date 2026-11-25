// Fallback panel on /flow.
// Implemented by: Fallback-agent owner (same person as analysis/fallback/template.py).
//
// Reads results/fallback/<model>.json:
//   chosen_threshold: t (chosen on val)
//   test:     {accuracy, accuracy_ci, llm_share, llm_calls_per_1000, mean_latency_ms}  (reported on test)
//   curve:    [{threshold, accuracy, llm_share, mean_latency_ms}]
//   triggers: {...} (fallback owner only: confidence vs disagreement vs either)

import { type MetricResults, type Row, Panel, fixed, pct } from "./common";

const ROWS: Row[] = [
  // Starter row: the threshold this model would use as the first router.
  { label: "Chosen threshold t", hint: "picked on val", value: (r) => fixed(r.chosen_threshold, 2) },
  // TODO (Fallback-agent owner): add rows for
  //   - test accuracy with fallback at t (with CI), next to the model alone
  //   - share of requests sent to the LLM / LLM calls per 1,000 requests
  //   - mean latency with fallback
  //   - best trigger (confidence, disagreement, either) from r.triggers
  // Optional: draw the accuracy-vs-LLM-share curve from r.curve below the table (pass it as children).
];

export default function FallbackPanel({ results }: { results?: MetricResults }) {
  return (
    <Panel
      metric="fallback"
      title="Fallback"
      owner="Fallback-agent owner"
      question="If the first router hands low-confidence requests to the LLM, how much accuracy do we win back, and how many LLM calls does it cost?"
      results={results}
      rows={ROWS}
    />
  );
}
