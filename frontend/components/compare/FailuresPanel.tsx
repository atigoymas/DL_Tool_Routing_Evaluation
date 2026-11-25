// Failures panel on /flow.
// Implemented by: LLM owner (same person as analysis/failures/template.py).
//
// Reads results/failures/<model>.json:
//   categories:        {category: {count, share, mean_confidence}}
//   top_confusions:    [{true, predicted, count, similarity}]
//   similar_vs_random: {num_tools: {random: {accuracy, ...}, similar: {accuracy, ...}}}
//   order:             {pairs, flip_rate, flip_ci}
//   wording:           {variant: {num_tools: {accuracy, accuracy_ci, n, p_vs_original}}}
//   examples:          {category: [{text, true_label, predicted_label, confidence}]}

import { type MetricResults, type Row, Panel, pct } from "./common";

const ROWS: Row[] = [
  // Starter row: how often the answer changes when only the tool order changes.
  { label: "Order flip rate", hint: "same tools, shuffled", value: (r) => pct(r.order?.flip_rate) },
  // TODO (LLM owner): add rows for
  //   - share of errors that are similar-intent confusions (categories["Similar-intent confusion"].share)
  //   - accuracy with similar distractors vs random ones at 10 tools
  //   - the most common confusion (top_confusions[0]: "true → predicted ×count")
  //   - wording effect: short vs detailed descriptions at 77 tools
  // Optional: list one example error per category below the table (pass it as children).
];

export default function FailuresPanel({ results }: { results?: MetricResults }) {
  return (
    <Panel
      metric="failures"
      title="Failures"
      owner="LLM owner"
      question="Why does each model pick the wrong tool: similar intents, tool order, wording, or ambiguous requests?"
      results={results}
      rows={ROWS}
    />
  );
}
