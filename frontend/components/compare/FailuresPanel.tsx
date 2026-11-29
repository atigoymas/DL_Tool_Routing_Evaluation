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

import { type MetricResults, type Result, type Row, MODEL_NAMES, Panel, pct } from "./common";

const SIMILAR = "Similar-intent confusion";

// Accuracy "random → similar" distractors at one tool count, e.g. "97% → 87%".
const similarVsRandom = (r: Result, n: string) => {
  const s = r.similar_vs_random?.[n];
  return s ? `${pct(s.random?.accuracy, 0)} → ${pct(s.similar?.accuracy, 0)}` : "–";
};

const ROWS: Row[] = [
  // How often the answer changes when only the tool order changes.
  { label: "Order flip rate", hint: "same tools, shuffled", value: (r) => pct(r.order?.flip_rate) },
  { label: "Similar-intent share of errors", hint: "errors between near-identical tools",
    value: (r) => pct(r.categories?.[SIMILAR]?.share) },
  { label: "Similar vs. random distractors", hint: "accuracy at 10 tools: random → similar",
    value: (r) => similarVsRandom(r, "10") },
  { label: "Top confusion", hint: "true → predicted ×count",
    value: (r) => {
      const t = Array.isArray(r.top_confusions) ? r.top_confusions[0] : null;
      return t ? <code>{`${t.true} → ${t.predicted} ×${t.count}`}</code> : "–";
    } },
  { label: "Wording effect", hint: "accuracy at 77 tools: short / detailed descriptions",
    value: (r) => {
      const w = r.wording;
      if (!w || (!w.short && !w.detailed)) return "–"; // needs runner.py --tools data/tools_variants/<variant>.json
      return `${pct(w.short?.["77"]?.accuracy, 0)} / ${pct(w.detailed?.["77"]?.accuracy, 0)}`;
    } },
];

// One real error per category for the models that have run, so the numbers above have a face.
function Examples({ results }: { results?: MetricResults }) {
  const rows = (["llm", "jev", "laya"] as const).flatMap((m) =>
    Object.entries(results?.[m]?.examples ?? {}).slice(0, 5).map(([category, list]) => ({ m, category, e: (list as any[])[0] })),
  );
  if (!rows.length) return null;
  return (
    <ul className="fine muted">
      {rows.map(({ m, category, e }) => (
        <li key={`${m}-${category}`}>
          <strong>{MODEL_NAMES[m]} · {category}:</strong> “{e.text}” → <code>{e.true_label}</code> expected,{" "}
          <code>{e.predicted_label}</code> chosen
        </li>
      ))}
    </ul>
  );
}

export default function FailuresPanel({ results }: { results?: MetricResults }) {
  return (
    <Panel
      metric="failures"
      title="Failures"
      owner="LLM owner"
      question="Why does each model pick the wrong tool: similar intents, tool order, wording, or ambiguous requests?"
      results={results}
      rows={ROWS}
    >
      <Examples results={results} />
    </Panel>
  );
}
