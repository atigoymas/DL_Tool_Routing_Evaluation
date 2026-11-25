// Cost panel on /flow. Already implemented (analysis/cost/template.py is done); every member just runs it.
//
// Reads results/cost/<model>.json:
//   overall: {requests, usd_per_request, usd_per_1000, usd_per_1000_correct, latency_ms: {median, p95, mean}, input_tokens_median}
//   The fallback agent's file has {modes: {jev_llm: {threshold, overall, ...}, laya_llm: {...}}}.

import type { ReactNode } from "react";
import { type Model, type MetricResults, type Result, type Row, Panel, ms, usd } from "./common";

// For the fallback agent, show both modes in one cell.
const each = (r: Result, m: Model, f: (overall: Result) => ReactNode): ReactNode =>
  m === "fallback" ? (
    <>
      {Object.entries(r.modes ?? {}).map(([mode, v]) => (
        <span key={mode} className="cmp-sub">{mode}: {f((v as Result).overall ?? {})}</span>
      ))}
    </>
  ) : (
    f(r.overall ?? {})
  );

const ROWS: Row[] = [
  { label: "Cost per 1,000 requests", value: (r, m) => each(r, m, (o) => usd(o.usd_per_1000)) },
  { label: "Cost per 1,000 correct", value: (r, m) => each(r, m, (o) => usd(o.usd_per_1000_correct)) },
  { label: "Latency (median)", value: (r, m) => each(r, m, (o) => ms(o.latency_ms?.median)) },
  { label: "Latency (p95)", value: (r, m) => each(r, m, (o) => ms(o.latency_ms?.p95)) },
];

export default function CostPanel({ results }: { results?: MetricResults }) {
  return (
    <Panel
      metric="cost"
      title="Cost and latency"
      owner="everyone (already implemented)"
      question="What does each routing choice cost per request, using real token counts and list prices?"
      results={results}
      rows={ROWS}
    />
  );
}
