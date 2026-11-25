// Shared pieces for the comparison panels on /flow (one panel per analysis, one file per panel).
// Each panel reads results/<metric>/<model>.json via GET /api/results.

import type { ReactNode } from "react";

export const MODELS = ["laya", "jev", "llm", "fallback"] as const;
export type Model = (typeof MODELS)[number];
export const MODEL_NAMES: Record<Model, string> = { laya: "Laya", jev: "Jev", llm: "LLM", fallback: "Fallback agent" };

export type Result = Record<string, any>;
export type MetricResults = Partial<Record<Model, Result | null>>;

/** One table row: a label and how to read the value out of one model's result file. */
export interface Row {
  label: string;
  value: (r: Result, model: Model) => ReactNode;
  hint?: string; // shown under the label, e.g. "test split, 77 tools"
}

// Formatting helpers (return "–" for missing values so a half-filled result still renders).
const num = (x: unknown): x is number => typeof x === "number" && Number.isFinite(x);
export const pct = (x: unknown, digits = 1) => (num(x) ? `${(x * 100).toFixed(digits)}%` : "–");
export const fixed = (x: unknown, digits = 3) => (num(x) ? x.toFixed(digits) : "–");
export const int = (x: unknown) => (num(x) ? Math.round(x).toLocaleString() : "–");
export const usd = (x: unknown) => (num(x) ? `$${x < 0.01 ? x.toPrecision(2) : x.toFixed(2)}` : "–");
export const ms = (x: unknown) => (num(x) ? `${Math.round(x)} ms` : "–");
export const ci = (x: unknown) => (Array.isArray(x) && x.every(num) ? `[${pct(x[0])}, ${pct(x[1])}]` : "");

/**
 * A panel: title, who implements the analysis, and a models-by-rows table.
 * Cells show "pending" (with the command to run) until the member's result file exists,
 * and "template not implemented" while the file still says status: "todo".
 */
export function Panel({ metric, title, owner, question, results, rows, children }: {
  metric: string;
  title: string;
  owner: string;
  question: string;
  results: MetricResults | undefined;
  rows: Row[];
  children?: ReactNode;
}) {
  const state = (m: Model) => {
    const r = results?.[m];
    if (!r) return "missing";
    return r.status === "done" ? "done" : "todo";
  };

  return (
    <section className="cmp-panel">
      <header>
        <h3>{title}</h3>
        <span className="fine muted">implemented by {owner} · <code>analysis/{metric}/template.py</code></span>
      </header>
      <p className="fine muted">{question}</p>
      <table className="cmp-table">
        <thead>
          <tr>
            <th />
            {MODELS.map((m) => (
              <th key={m}>{MODEL_NAMES[m]}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          <tr className="cmp-status">
            <td>Status</td>
            {MODELS.map((m) => (
              <td key={m} className={state(m)}>
                {state(m) === "missing" ? (
                  <>pending<br /><code>python -m analysis.{metric}.{m}</code></>
                ) : state(m) === "todo" ? (
                  <>template not implemented ({owner})</>
                ) : (
                  "done"
                )}
              </td>
            ))}
          </tr>
          {rows.map((row) => (
            <tr key={row.label}>
              <td>
                {row.label}
                {row.hint && <span className="fine muted"><br />{row.hint}</span>}
              </td>
              {MODELS.map((m) => {
                const r = results?.[m];
                return <td key={m}>{r && r.status === "done" ? row.value(r, m) ?? "–" : ""}</td>;
              })}
            </tr>
          ))}
        </tbody>
      </table>
      {children}
    </section>
  );
}
