// Fallback panel on /flow.
// Implemented by: Fallback-agent owner (same person as analysis/fallback/template.py).
//
// Reads results/fallback/<model>.json:
//   laya, jev:  chosen_threshold, test (fallback with this router first, at t), alone, llm_alone, curve
//   llm:        test (the LLM alone: accuracy, latency, usd_per_1000)
//   fallback:   chosen_threshold {jev, laya}, test {jev_llm, laya_llm}, triggers, best_trigger, hard_cases

import type { ReactNode } from "react";
import { type Model, type MetricResults, type Result, type Row, Panel, ci, fixed, int, ms, pct, usd } from "./common";

const MODES = [["jev_llm", "Jev → LLM"], ["laya_llm", "Laya → LLM"]] as const;
const TRIGGERS: Record<string, string> = {
  jev_conf: "Jev confidence < t",
  laya_conf: "Laya confidence < t",
  disagree: "Laya and Jev disagree",
  either: "Jev unsure or disagree",
};

// Laya and Jev columns show "this router first, LLM when unsure"; the fallback agent shows both modes;
// the LLM column is the LLM-alone reference.
const cell = (r: Result, m: Model, f: (x: Result) => ReactNode): ReactNode =>
  m === "fallback" ? (
    <>
      {MODES.map(([mode, label]) => (
        <span key={mode} className="cmp-sub">{label}: {f(r.test?.[mode] ?? {})}</span>
      ))}
    </>
  ) : (
    f(r.test ?? {})
  );

const ROWS: Row[] = [
  {
    label: "Chosen threshold t",
    hint: "picked on val",
    value: (r, m) =>
      m === "llm" ? "– (always answers)" : m === "fallback"
        ? <>Jev {fixed(r.chosen_threshold?.jev, 2)} · Laya {fixed(r.chosen_threshold?.laya, 2)}</>
        : fixed(r.chosen_threshold, 2),
  },
  {
    label: "Accuracy with fallback",
    hint: "test, 95% CI; LLM column = LLM alone",
    value: (r, m) => cell(r, m, (x) => <>{pct(x.accuracy)} <span className="fine muted">{ci(x.accuracy_ci)}</span></>),
  },
  {
    label: "Accuracy with fallback, 77 tools",
    hint: "all tools offered; LLM column = LLM alone",
    value: (r, m) => {
      const b = r.by_tools?.["77"];
      if (!b) return "–";
      if (m === "fallback")
        return <>{MODES.map(([mode, label]) => <span key={mode} className="cmp-sub">{label}: {pct(b[mode]?.accuracy)}</span>)}</>;
      if (m === "llm") return pct(b.accuracy);
      return <>{pct(b.alone?.accuracy)} → {pct(b.fallback?.accuracy)}</>;
    },
  },
  {
    label: "Router alone → with fallback",
    hint: "how much the LLM wins back",
    value: (r, m) => (m === "laya" || m === "jev" ? <>{pct(r.alone?.accuracy)} → {pct(r.test?.accuracy)}</> : ""),
  },
  { label: "Sent to the LLM", value: (r, m) => cell(r, m, (x) => pct(x.llm_share, 0)) },
  { label: "LLM calls per 1,000 requests", value: (r, m) => cell(r, m, (x) => int(x.llm_calls_per_1000)) },
  { label: "Mean latency", value: (r, m) => cell(r, m, (x) => ms(x.mean_latency_ms)) },
  { label: "LLM cost per 1,000 requests", hint: "LLM alone, list prices", value: (r, m) => (m === "llm" ? usd(r.test?.usd_per_1000) : "") },
  {
    label: "Best trigger",
    hint: "chosen on val, reported on test",
    value: (r, m) => {
      if (m !== "fallback" || !r.best_trigger) return "";
      const t = r.triggers?.[r.best_trigger]?.test ?? {};
      return <>{TRIGGERS[r.best_trigger] ?? r.best_trigger}: {pct(t.accuracy)}, {pct(t.llm_share, 0)} to LLM</>;
    },
  },
  {
    label: "All three models wrong",
    hint: "hand-labelled test messages",
    value: (r, m) =>
      m === "fallback" && r.hard_cases ? (
        <>
          {int(r.hard_cases.messages)} messages
          {Object.entries(r.hard_cases.labels ?? {}).map(([label, n]) => (
            <span key={label} className="cmp-sub fine muted">{label}: {String(n)}</span>
          ))}
        </>
      ) : "",
  },
];

/** All four triggers side by side (fallback agent's file only). */
function Triggers({ result }: { result?: Result | null }) {
  if (!result || result.status !== "done" || !result.triggers) return null;
  return (
    <table className="cmp-table cmp-triggers">
      <thead>
        <tr>
          <th>Trigger (send to the LLM when…)</th>
          <th>t</th>
          <th>Accuracy (test)</th>
          <th>Sent to LLM</th>
          <th>Mean latency</th>
        </tr>
      </thead>
      <tbody>
        {Object.entries(result.triggers as Record<string, Result>).map(([name, v]) => (
          <tr key={name} className={name === result.best_trigger ? "cmp-best" : ""}>
            <td>{TRIGGERS[name] ?? name}{name === result.best_trigger && " ★"}</td>
            <td>{v.threshold === null ? "–" : fixed(v.threshold, 2)}</td>
            <td>{pct(v.test?.accuracy)} <span className="fine muted">{ci(v.test?.accuracy_ci)}</span></td>
            <td>{pct(v.test?.llm_share, 0)}</td>
            <td>{ms(v.test?.mean_latency_ms)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default function FallbackPanel({ results }: { results?: MetricResults }) {
  return (
    <Panel
      metric="fallback"
      title="Fallback"
      owner="Fallback-agent owner"
      question="If the first router hands low-confidence requests to the LLM, how much accuracy do we win back, and how many LLM calls does it cost?"
      results={results}
      rows={ROWS}
    >
      <Triggers result={results?.fallback} />
    </Panel>
  );
}
