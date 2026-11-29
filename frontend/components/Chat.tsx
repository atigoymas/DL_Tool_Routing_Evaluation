"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { type ChatResult, type RouteStep, type Router, ApiError, confirmAction, getThresholds, resetDemo, sendChat } from "@/lib/api";

const SUGGESTIONS = [
  "I lost my card.",
  "My card still hasn't arrived after 2 weeks.",
  "Why was my payment declined?",
  "I was charged twice.",
  "Where is my refund?",
  "Cancel my transfer.",
  "My ATM gave me less cash.",
];

const ROUTERS: { value: Router; label: string }[] = [
  { value: "jev_llm", label: "Fallback: Jev → LLM" },
  { value: "laya_llm", label: "Fallback: Laya → LLM" },
  { value: "jev", label: "Jev only" },
  { value: "laya", label: "Laya only" },
  { value: "llm", label: "LLM only" },
];

interface Message {
  id: number;
  role: "user" | "assistant" | "system";
  text: string;
  result?: ChatResult;
  answered?: boolean; // confirmation already answered
}

let nextId = 1;
const pct = (n: number) => `${Math.round(n * 100)}%`;
const cost = (n: number) => (n > 0 && n < 0.00001 ? "<$0.00001" : `$${n.toFixed(5)}`);

export default function Chat({ token, name, onSignOut }: { token: string; name: string; onSignOut: () => void }) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [router, setRouter] = useState<Router>("jev_llm");
  const [chosen, setChosen] = useState<Record<string, number>>({}); // thresholds chosen on val (or defaults)
  const [custom, setCustom] = useState<Record<string, number>>({}); // slider overrides per first router
  const [busy, setBusy] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    getThresholds().then(setChosen).catch(() => setChosen({}));
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, busy]);

  const push = (m: Omit<Message, "id">) => setMessages((list) => [...list, { ...m, id: nextId++ }]);

  const run = async (userText: string, request: () => Promise<{ reply: string } & Partial<ChatResult>>) => {
    push({ role: "user", text: userText });
    setBusy(true);
    try {
      const r = await request();
      push({ role: "assistant", text: r.reply, result: r.intent ? (r as ChatResult) : undefined });
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) return onSignOut();
      push({ role: "system", text: (err as Error).message });
    } finally {
      setBusy(false);
      inputRef.current?.focus();
    }
  };

  const send = (text: string) => {
    const message = text.trim();
    if (!message || busy) return;
    setInput("");
    const first = FIRST[router];
    run(message, () => sendChat(token, message, router, first ? custom[first] ?? null : null));
  };

  const answer = (msgId: number, confirmationId: string, approved: boolean) => {
    setMessages((list) => list.map((m) => (m.id === msgId ? { ...m, answered: true } : m)));
    run(approved ? "Confirm" : "Cancel", () => confirmAction(token, confirmationId, approved));
  };

  const reset = async () => {
    try {
      await resetDemo(token);
      setMessages([{ id: nextId++, role: "assistant", text: "Demo data restored." }]);
    } catch (err) {
      push({ role: "system", text: (err as Error).message });
    }
  };

  return (
    <div className="chat">
      <header>
        <div>
          <strong>Support</strong> <span className="muted">· Signed in as {name}</span>
        </div>
        <div className="actions">
          <label className="fine muted" htmlFor="router">Router</label>
          <select id="router" value={router} onChange={(e) => setRouter(e.target.value as Router)} title="Which model decides the intent">
            {ROUTERS.map((r) => (
              <option key={r.value} value={r.value}>{r.label}</option>
            ))}
          </select>
          {FIRST[router] && typeof chosen[FIRST[router]!] === "number" && (
            <ThresholdSlider
              router={FIRST[router]!}
              chosen={chosen[FIRST[router]!]}
              value={custom[FIRST[router]!] ?? chosen[FIRST[router]!]}
              onChange={(t) => setCustom((c) => ({ ...c, [FIRST[router]!]: t }))}
              onReset={() => setCustom((c) => { const { [FIRST[router]!]: _, ...rest } = c; return rest; })}
            />
          )}
          <Link className="button-link" href="/flow">Flow view</Link>
          <button className="ghost" onClick={reset} title="Restore the demo data">Reset demo</button>
          <button className="ghost" onClick={onSignOut}>Sign out</button>
        </div>
      </header>

      <main className="thread" aria-live="polite">
        {!messages.length && (
          <div className="welcome">
            <h2>Hi {name}, how can we help?</h2>
            <p className="muted">Ask about your cards, payments, transfers, top-ups, refunds or identity checks.</p>
            <div className="chips">
              {SUGGESTIONS.map((s) => (
                <button key={s} className="chip" onClick={() => send(s)}>{s}</button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m) => (
          <div key={m.id} className={`msg ${m.role}`}>
            <div className="bubble">
              {m.text}
              {m.result?.confirmation && (
                <div className="confirm">
                  <p>{m.result.confirmation.prompt}</p>
                  <div className="row">
                    <button className="primary" disabled={m.answered || busy} onClick={() => answer(m.id, m.result!.confirmation!.id, true)}>
                      Confirm
                    </button>
                    <button className="ghost" disabled={m.answered || busy} onClick={() => answer(m.id, m.result!.confirmation!.id, false)}>
                      Cancel
                    </button>
                  </div>
                </div>
              )}
            </div>
            {m.result && <RouteInfo r={m.result} />}
            {m.result && <RouteSteps steps={m.result.steps} />}

            {m.result && typeof m.result.confidence === "number" &&
              Number.isFinite(m.result.confidence) &&
              m.result.confidence >= 0 &&
              m.result.confidence <= 1 && (
                <ConfidenceBar confidence={m.result.confidence} />
              )}
          </div>
        ))}

        {busy && (
          <div className="msg assistant">
            <div className="bubble typing" aria-label="Assistant is typing">
              <span /> <span /> <span />
            </div>
          </div>
        )}
        <div ref={endRef} />
      </main>

      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault();
          send(input);
        }}
      >
        <textarea
          ref={inputRef}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              send(input);
            }
          }}
          rows={1}
          maxLength={1000}
          placeholder="Type your message…"
          autoFocus
        />
        <button className="primary" type="submit" disabled={busy || !input.trim()}>Send</button>
      </form>
      <p className="fine muted footer">Never share your full card number, PIN or password in chat.</p>
    </div>
  );
}

const NAMES: Record<string, string> = { jev: "Jev", laya: "Laya", llm: "LLM" };

// First router of each fallback mode (the slider sets its threshold).
const FIRST: Partial<Record<Router, string>> = { jev_llm: "jev", laya_llm: "laya" };

/** Threshold t for the first router: below it, the LLM answers instead. */
function ThresholdSlider({ router, chosen, value, onChange, onReset }: {
  router: string;
  chosen: number;
  value: number;
  onChange: (t: number) => void;
  onReset: () => void;
}) {
  return (
    <span className="threshold" title={`${NAMES[router]} answers when its confidence is at least t; otherwise the LLM does`}>
      <label className="fine muted" htmlFor="threshold">t</label>
      <input id="threshold" type="range" min={0.5} max={0.95} step={0.05} value={value}
        onChange={(e) => onChange(Number(e.target.value))} aria-label={`${NAMES[router]} threshold`} />
      <code>{value.toFixed(2)}</code>
      {value !== chosen && (
        <button type="button" className="ghost small" onClick={onReset} title="Back to the chosen threshold">reset</button>
      )}
    </span>
  );
}

function RouteInfo({ r }: { r: ChatResult }) {
  const first = r.steps[0];
  const fellBack = r.steps.length > 1;
  const firstName = NAMES[first?.router] ?? first?.router;
  const below = typeof r.threshold === "number" ? `below ${r.threshold}` : "below threshold";
  return (
    <div className="meta">
      <code>{r.intent}</code>
      {typeof r.confidence === "number" && ` · ${pct(r.confidence)}`}
      {" · answered by "}
      <strong>{r.answered_by}</strong>
      {` · ${r.latency_ms} ms`}
      {typeof r.cost_usd === "number" && ` · ${cost(r.cost_usd)}`}
      {fellBack && (
        <span className="fallback">
          {" · fell back to LLM ("}
          {first.error
            ? `${firstName} unavailable`
            : `${firstName} ${typeof first.confidence === "number" ? pct(first.confidence) : "?"} on ${first.intent}, ${below}`}
          {")"}
        </span>
      )}
    </div>
  );
}

/** "Show routing steps": every router that ran, in order (a fallback lists Jev, then the LLM). */
function RouteSteps({ steps }: { steps: RouteStep[] }) {
  if (!steps.length) return null;
  return (
    <details className="steps">
      <summary>Show routing steps</summary>
      <ol>
        {steps.map((s, i) => (
          <li key={i}>
            <strong>{NAMES[s.router] ?? s.router}</strong>
            {s.error ? ` failed: ${s.error}` : <> picked <code>{s.intent}</code></>}
            {typeof s.confidence === "number" && ` · ${pct(s.confidence)}`}
            {typeof s.latency_ms === "number" && ` · ${Math.round(s.latency_ms)} ms`}
          </li>
        ))}
      </ol>
    </details>
  );
}

function ConfidenceBar({ confidence }: { confidence: number }) {
  const percent = Math.round(confidence * 100);

  const level =
    confidence >= 0.8
      ? "high"
      : confidence >= 0.5
        ? "medium"
        : "low";

  return (
    <div className="confidence-indicator">
      <div className="confidence-label">
        <span>Router confidence</span>
        <strong>{percent}%</strong>
      </div>

      <div className="confidence-track">
        <div
          className={`confidence-fill ${level}`}
          style={{ width: `${percent}%` }}
        />
      </div>

      <span className="fine muted">
        Reported confidence, not guaranteed accuracy.
      </span>
    </div>
  );
}
