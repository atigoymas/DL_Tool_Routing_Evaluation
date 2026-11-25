// Accuracy panel on /flow.
// Implemented by: Jev owner (same person as analysis/accuracy/template.py).
//
// Reads results/accuracy/<model>.json:
//   by_tools:       {num_tools: {accuracy, accuracy_ci: [lo, hi], n}}
//   draw_spread:    {num_tools: {set0, set1, difference}}
//   vs_llm:         {num_tools: {model_only, llm_only, p_value, p_holm, significant}}
//   breaking_point: num_tools or null
// The fallback agent's file has the same fields under {"jev_llm": {...}, "laya_llm": {...}}.

import { type MetricResults, type Result, type Row, Panel, ci, pct } from "./common";

// Fallback results are nested per mode; show Jev → LLM here (TODO: also show laya_llm).
const pick = (r: Result, model: string) => (model === "fallback" ? r.jev_llm ?? {} : r);

const ROWS: Row[] = [
  // Starter row: accuracy with all 77 tools, with its 95% interval.
  {
    label: "Accuracy, 77 tools",
    hint: "Wilson 95% CI",
    value: (r, m) => (
      <>
        {pct(pick(r, m).by_tools?.["77"]?.accuracy)} <span className="fine muted">{ci(pick(r, m).by_tools?.["77"]?.accuracy_ci)}</span>
      </>
    ),
  },
  // TODO (Jev owner): add rows for
  //   - accuracy at 5 / 10 / 20 / 40 tools (or one row "5 → 77" showing the drop)
  //   - breaking point (first tool count where accuracy drops significantly)
  //   - draw-to-draw spread at 77 tools (set0 vs set1)
  //   - McNemar vs the LLM at 77 tools: Holm-corrected p and whether it is significant
];

export default function AccuracyPanel({ results }: { results?: MetricResults }) {
  return (
    <Panel
      metric="accuracy"
      title="Accuracy"
      owner="Jev owner"
      question="How often does each model pick the right tool, and when does it break as the tool space grows?"
      results={results}
      rows={ROWS}
    />
  );
}
