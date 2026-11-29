// Client for the Python server (app.py). Requests go to /api/*, which next.config.mjs forwards.

export type Router = "jev_llm" | "laya_llm" | "jev" | "laya" | "llm";

export interface RouteStep {
  router: string;
  intent?: string;
  confidence?: number | null;
  latency_ms?: number;
  error?: string;
}

export interface ChatResult {
  reply: string;
  intent: string;
  confidence: number | null;
  answered_by: string;
  threshold: number | null;
  latency_ms: number;
  cost_usd: number | null; // list-price cost of every router call behind this reply
  steps: RouteStep[];
  confirmation: { id: string; prompt: string } | null;
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function post<T>(path: string, body: unknown, token?: string | null): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: JSON.stringify(body ?? {}),
    });
  } catch {
    throw new ApiError(0, "Can't reach the server. Is app.py running?");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const fallback = res.status >= 500 ? "Can't reach the server. Is app.py running?" : `Request failed (${res.status})`;
    throw new ApiError(res.status, (data as { error?: string }).error ?? fallback);
  }
  return data as T;
}

export const login = (email: string, password: string) =>
  post<{ token: string; name: string }>("/api/login", { email, password });

export const logout = (token: string) => post("/api/logout", {}, token).catch(() => undefined);

/** `threshold` (0–1) overrides the first router's threshold in a fallback mode; omit it for the chosen one. */
export const sendChat = (token: string, message: string, router: Router, threshold?: number | null) =>
  post<ChatResult>("/api/chat", { message, router, ...(typeof threshold === "number" ? { threshold } : {}) }, token);

export const confirmAction = (token: string, id: string, approved: boolean) =>
  post<{ reply: string }>("/api/confirm", { id, approved }, token);

export const resetDemo = (token: string) => post("/api/reset", {}, token);

// ---------------------------------------------------------------------------
// Flow page: one message through every routing variant
// ---------------------------------------------------------------------------

export interface Variant {
  name: string; // "Laya alone", "Jev → LLM", ...
  mode: string; // laya | jev | llm | jev_llm | laya_llm
  steps: RouteStep[]; // the router(s) that ran, in order
  fell_back: boolean;
  threshold: number | null;
  intent: string | null; // final tool
  correct: boolean | null; // null when no expected intent was given
  latency_ms: number;
}

export interface Comparison {
  message: string;
  expected: string | null;
  variants: Variant[];
}

async function get<T>(path: string): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path);
  } catch {
    throw new ApiError(0, "Can't reach the server. Is app.py running?");
  }
  if (!res.ok) throw new ApiError(res.status, `Request failed (${res.status})`);
  return (await res.json()) as T;
}

export const getIntents = () => get<string[]>("/api/intents");

export const getSample = () => get<{ message: string; expected: string }>("/api/sample");

export const compareVariants = (token: string, message: string, expected: string | null) =>
  post<Comparison>("/api/compare", { message, expected }, token);

/** One router on all 77 tools; the flow page calls this for laya, jev and llm in parallel. */
export const routeOne = (token: string, message: string, model: "laya" | "jev" | "llm") =>
  post<RouteStep>("/api/route", { message, model }, token);

export const getThresholds = () => get<Record<string, number>>("/api/thresholds");

/** results/<metric>/<model>.json for every metric and model (null where a member hasn't produced it yet). */
export type AnalysisResults = Record<string, Record<string, Record<string, any> | null>>;
export const getResults = () => get<AnalysisResults>("/api/results");
