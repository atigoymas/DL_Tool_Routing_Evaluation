"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { type RouteStep, ApiError, getIntents, getSample, getThresholds, routeOne } from "@/lib/api";
import Comparison from "@/components/compare/Comparison";

// Labelled demo messages (the correct intent is known, so lanes can be marked right or wrong).
const DEMOS: { message: string; expected: string }[] = [
  { message: "I lost my card.", expected: "lost_or_stolen_card" },
  { message: "My card still hasn't arrived after 2 weeks.", expected: "card_arrival" },
  { message: "The ATM kept my card.", expected: "card_swallowed" },
  { message: "I was charged twice at Pret.", expected: "transaction_charged_twice" },
];

type Model = "laya" | "jev" | "llm";
const MODELS: Model[] = ["laya", "jev", "llm"];
const NAMES: Record<Model, string> = { laya: "Laya", jev: "Jev", llm: "LLM" };
const KIND: Record<Model, string> = { laya: "local model", jev: "hosted API", llm: "GPT-5.6 Luna" };

// The five variants. A fallback lane asks `first`, and the LLM only when first's confidence < t.
const LANES: { name: string; mode: string; first: Model; fallback: boolean }[] = [
  { name: "Laya alone", mode: "laya", first: "laya", fallback: false },
  { name: "Jev alone", mode: "jev", first: "jev", fallback: false },
  { name: "LLM alone", mode: "llm", first: "llm", fallback: false },
  { name: "Jev → LLM", mode: "jev_llm", first: "jev", fallback: true },
  { name: "Laya → LLM", mode: "laya_llm", first: "laya", fallback: true },
];

// Per-model state: idle (nothing run yet), running, or the model's answer.
type Slot = "idle" | "running" | RouteStep;
type Steps = Record<Model, Slot>;
const IDLE: Steps = { laya: "idle", jev: "idle", llm: "idle" };
const done = (s: Slot): s is RouteStep => typeof s === "object";

type State = "" | "right" | "wrong" | "muted" | "gate" | "running" | "idle";
const pct = (n: number | null | undefined) => (typeof n === "number" ? `${Math.round(n * 100)}%` : "–");

export default function Flow({ token, onSignOut }: { token: string; onSignOut: () => void }) {
  const [message, setMessage] = useState(DEMOS[0].message);
  const [expected, setExpected] = useState<string>(DEMOS[0].expected);
  const [intents, setIntents] = useState<string[]>([]);
  const [thresholds, setThresholds] = useState<Record<string, number>>({});
  const [steps, setSteps] = useState<Steps>(IDLE);
  const [ran, setRan] = useState<{ message: string; expected: string | null } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const runId = useRef(0); // ignore answers from an earlier run

  useEffect(() => {
    getIntents().then(setIntents).catch(() => setIntents([]));
    getThresholds().then(setThresholds).catch(() => setThresholds({}));
  }, []);

  const busy = MODELS.some((m) => steps[m] === "running");

  const run = (text = message, exp = expected) => {
    const msg = text.trim();
    if (!msg || busy) return;
    const id = ++runId.current;
    setError(null);
    setRan({ message: msg, expected: exp || null });
    setSteps({ laya: "running", jev: "running", llm: "running" });
    // One request per model, in parallel: each box fills in as soon as its model answers.
    for (const m of MODELS) {
      routeOne(token, msg, m)
        .then((s) => id === runId.current && setSteps((prev) => ({ ...prev, [m]: s })))
        .catch((err) => {
          if (err instanceof ApiError && err.status === 401) return onSignOut();
          if (id === runId.current)
            setSteps((prev) => ({ ...prev, [m]: { router: m, intent: undefined, confidence: null, latency_ms: 0, error: (err as Error).message } }));
        });
    }
  };

  const pick = (m: string, e: string) => {
    setMessage(m);
    setExpected(e);
    run(m, e);
  };

  const random = async () => {
    try {
      const s = await getSample();
      pick(s.message, s.expected);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const outcomes = LANES.map((lane) => resolve(lane, steps, thresholds));
  const finished = outcomes.filter((o) => o.final !== null);
  const rightCount = ran?.expected ? finished.filter((o) => o.final?.intent === ran.expected).length : 0;

  return (
    <div className="flow-page">
      <header>
        <div>
          <strong>Routing flow</strong> <span className="muted">· one message through every variant</span>
        </div>
        <div className="actions">
          <a className="ghost button-link" href="#comparison">Comparison ↓</a>
          <Link className="ghost button-link" href="/">Back to chat</Link>
          <button className="ghost" onClick={onSignOut}>Sign out</button>
        </div>
      </header>

      <section className="flow-input">
        <div className="chips">
          {DEMOS.map((d) => (
            <button key={d.message} className="chip" onClick={() => pick(d.message, d.expected)} disabled={busy}>
              {d.message}
            </button>
          ))}
          <button className="chip" onClick={random} disabled={busy}>Random Banking77 test message</button>
        </div>
        <form
          className="flow-form"
          onSubmit={(e) => {
            e.preventDefault();
            run();
          }}
        >
          <input value={message} onChange={(e) => setMessage(e.target.value)} placeholder="Customer message" maxLength={500} />
          <select value={expected} onChange={(e) => setExpected(e.target.value)} title="Correct intent (for right / wrong)">
            <option value="">Correct intent: unknown</option>
            {intents.map((i) => (
              <option key={i} value={i}>{i}</option>
            ))}
          </select>
          <button className="primary" type="submit" disabled={busy || !message.trim()}>
            {busy ? "Routing…" : "Run all variants"}
          </button>
        </form>
        {error && <p className="error">{error}</p>}
      </section>

      <section className="flow-board" aria-live="polite">
        <p className="flow-summary">
          {ran ? (
            <>
              <span className="muted">Message:</span> “{ran.message}”
              {ran.expected && (
                <>
                  {" "}· <span className="muted">correct tool:</span> <code>{ran.expected}</code>
                  {finished.length === LANES.length && <> · <strong>{rightCount} of {LANES.length} variants right</strong></>}
                </>
              )}
            </>
          ) : (
            <span className="muted">Pick a message above. Each box fills in as its model answers.</span>
          )}
        </p>
        {LANES.map((lane, i) => (
          <Lane key={lane.mode} lane={lane} o={outcomes[i]} expected={ran?.expected ?? null} steps={steps} />
        ))}
        <p className="legend fine muted">
          <span className="dot right" /> right tool <span className="dot wrong" /> wrong tool · faded = path not taken ·
          fallback variants reuse the same Laya, Jev and LLM answers
        </p>
      </section>

      <Comparison />
    </div>
  );
}

/** Work out one lane from the per-model answers so far. */
function resolve(lane: (typeof LANES)[number], steps: Steps, thresholds: Record<string, number>) {
  const first = steps[lane.first];
  const t = lane.fallback ? thresholds[lane.first] ?? null : null;
  if (!done(first)) return { first, t, fellBack: null as boolean | null, final: null as RouteStep | null, latency: null as number | null };
  if (!lane.fallback) return { first, t, fellBack: false, final: first, latency: first.latency_ms };
  const keep = t !== null && typeof first.confidence === "number" && first.confidence >= t;
  if (keep) return { first, t, fellBack: false, final: first, latency: first.latency_ms };
  const llm = steps.llm;
  return {
    first, t, fellBack: true,
    final: done(llm) ? llm : null,
    latency: done(llm) ? (first.latency_ms ?? 0) + (llm.latency_ms ?? 0) : null,
  };
}

function Node({ state, title, sub, extra }: { state: State; title: string; sub?: string; extra?: React.ReactNode }) {
  return (
    <div className={`node in ${state}`}>
      <strong>{title}</strong>
      {sub && <span className="node-sub">{sub}</span>}
      {extra}
    </div>
  );
}

function Arrow({ state, label, span }: { state: "idle" | "on" | "faded"; label?: string; span?: boolean }) {
  return (
    <div className={`arrow in ${state === "faded" ? "faded" : ""} ${state === "idle" ? "idle" : ""}`} style={span ? { gridColumn: "5 / span 4" } : undefined}>
      {label && <span className="arrow-label">{label}</span>}
    </div>
  );
}

function ModelNode({ model, slot, expected }: { model: Model; slot: Slot; expected: string | null }) {
  if (slot === "idle") return <Node state="idle" title={NAMES[model]} sub={KIND[model]} extra={<span className="node-meta">waiting</span>} />;
  if (slot === "running") return <Node state="running" title={NAMES[model]} sub={KIND[model]} extra={<span className="node-meta">thinking…</span>} />;
  const ok = expected ? slot.intent === expected : null;
  return (
    <Node
      state={slot.error ? "wrong" : ok === null ? "" : ok ? "right" : "wrong"}
      title={NAMES[model]}
      sub={KIND[model]}
      extra={
        <>
          <span className="node-pick">{slot.error ? "error" : <code>{slot.intent}</code>}</span>
          <span className="node-meta">confidence {pct(slot.confidence)} · {slot.latency_ms} ms</span>
        </>
      }
    />
  );
}

function Lane({ lane, o, expected, steps }: {
  lane: (typeof LANES)[number];
  o: ReturnType<typeof resolve>;
  expected: string | null;
  steps: Steps;
}) {
  const started = o.first !== "idle";
  const firstDone = done(o.first);
  const ok = o.final && expected ? o.final.intent === expected : null;
  const verdict: State = o.final ? (ok === null ? "" : ok ? "right" : "wrong") : started ? "running" : "idle";

  // Gate and LLM boxes for the fallback lanes.
  const gate = () => {
    if (!firstDone) return <Node state={started ? "running" : "idle"} title={`conf ≥ ${o.t ?? "t"}?`} sub="waiting for first router" />;
    const s = o.first as RouteStep;
    return <Node state="gate" title={`conf ≥ ${o.t}?`} sub={`${pct(s.confidence)} → ${o.fellBack ? "no" : "yes"}`} />;
  };
  const llmBox = () => {
    if (o.fellBack === false) return <Node state="muted" title="LLM" sub="not needed" />;
    if (o.fellBack === null) return <Node state={started ? "muted" : "idle"} title="LLM" sub="only if conf < t" />;
    return <ModelNode model="llm" slot={steps.llm} expected={expected} />;
  };

  return (
    <div className={`lane ${o.final ? verdict : ""}`}>
      <div className="lane-name">
        <strong>{lane.name}</strong>
        <span className="fine muted">{o.latency !== null ? `${o.latency} ms` : started ? "running…" : ""}</span>
      </div>
      <Node state={started ? "muted" : "idle"} title="Message" sub="+ 77 candidate tools" />
      <Arrow state={started ? "on" : "idle"} />
      <ModelNode model={lane.first} slot={o.first} expected={expected} />
      {lane.fallback ? (
        <>
          <Arrow state={firstDone ? "on" : "idle"} />
          {gate()}
          <Arrow state={o.fellBack === null ? "idle" : o.fellBack ? "on" : "faded"} label={o.fellBack ? "no" : ""} />
          {llmBox()}
        </>
      ) : (
        <Arrow state={firstDone ? "on" : "idle"} label="always answers" span />
      )}
      <Arrow state={o.final ? "on" : "idle"} label={lane.fallback && o.fellBack === false ? "yes" : ""} />
      <Node
        state={verdict}
        title={!o.final ? "Chosen tool" : ok === null ? "Chosen tool" : ok ? "✓ Right tool" : "✗ Wrong tool"}
        extra={<code className="node-pick">{o.final?.intent ?? (started ? "…" : "–")}</code>}
      />
    </div>
  );
}
