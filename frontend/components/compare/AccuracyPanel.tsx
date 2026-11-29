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
  {
    label: "Accuracy, 5 → 77 tools",
    hint: "change in points",
    value: (r, m) => {
      const bt = pick(r, m).by_tools;
      const lo = bt?.["5"]?.accuracy, hi = bt?.["77"]?.accuracy;
      return <>{pct(lo)} → {pct(hi)} <span className="fine muted">({typeof lo === "number" && typeof hi === "number" ? `${((hi - lo) * 100).toFixed(1)} pts` : "–"})</span></>;
    },
  },
  {
    label: "Breaking point",
    hint: "first tool count significantly below 5 tools",
    value: (r, m) => {
      const b = pick(r, m).breaking_point;
      return b === undefined ? "–" : b === null ? "none" : `${b} tools`;
    },
  },
  {
    label: "Draw spread, 77 tools",
    hint: "set 0 vs set 1",
    value: (r, m) => {
      const d = pick(r, m).draw_spread?.["77"];
      return d ? <>{pct(d.set0)} vs {pct(d.set1)} <span className="fine muted">(Δ {pct(d.difference)})</span></> : "–";
    },
  },
  {
    label: "McNemar vs LLM, 77 tools",
    hint: "exact, Holm-corrected",
    value: (r, m) => {
      const v = pick(r, m).vs_llm?.["77"];
      return v ? <>p = {v.p_holm} <span className="fine muted">({v.significant ? "significant" : "not significant"}; {v.model_only} vs {v.llm_only} only-correct)</span></> : "–";
    },
  },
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
