"""Banking support chat API: a small local server (Python standard library only).

    python app.py                               # API on http://localhost:8000
    cd frontend && npm install && npm run dev   # chat page on http://localhost:3000 (forwards /api/* here)

Each message is routed to one intent by models/fallback_agent.py:
    jev_llm           Jev first; if its confidence is below its threshold, the LLM decides
    laya_llm          Laya first; if its confidence is below its threshold, the LLM decides
    jev / laya / llm  that model alone
Then the bank answers from data/bank.db using that intent's tool (tools/<tool>/tool.py). Intents marked sensitive
always ask the customer to confirm before anything changes, whatever the confidence.

Models need their usual credentials in the environment (e.g. CREATEAI_SERVICE_TOKEN for the LLM).
"""

import json
import random
import secrets
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tools import ACTIONS, LOOKUPS
from tools.common import Decline, audit
from db import get_db, reset_db
from models.fallback_agent import CHOICES as ROUTERS
from models.fallback_agent import FALLBACK_MODES, THRESHOLDS, call_model, load_tools, route
from analysis.cost.template import row_cost

PORT = 8000
BANKING77_TEST = "data/test_data/banking77_test.json"

sessions = {}       # token -> customer_id
pending = {}        # confirmation id -> {"customer_id", "intent", "message"}


# ---------------------------------------------------------------------------
# Chat logic
# ---------------------------------------------------------------------------

PRICES_PATH = Path(__file__).resolve().parent / "data" / "prices.json"


def reply_cost(steps):
    """USD for one reply: every router call priced like analysis/cost/template.py (list prices in
    data/prices.json; Jev and the LLM by token counts, Laya by compute time). None if no step could be priced."""
    try:
        prices = json.loads(PRICES_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    costs = []
    for step in steps:
        row = {"model": step.get("router"), "latency_ms": step.get("latency_ms", 0),
               "input_tokens": step.get("input_tokens"), "output_tokens": step.get("output_tokens"),
               "device": step.get("device")}
        if row["model"] in prices:
            costs.append(row_cost(row, prices))
    costs = [c for c in costs if c is not None]
    return sum(costs) if costs else None


def chat(customer_id, message, router="jev_llm", intent=None, threshold=None):
    """Route the message (or use `intent` directly, for tests) and build the bank's reply.

    `threshold` overrides the first router's confidence threshold in a fallback mode."""
    if intent is None:
        routed = route(message, router, threshold=threshold)
    else:
        routed = {"intent": intent, "confidence": None, "answered_by": "forced", "latency_ms": 0, "threshold": None, "steps": []}
    intent = routed["intent"]
    routed = {**routed, "cost_usd": reply_cost(routed["steps"])}
    db = get_db()
    try:
        row = db.execute("SELECT * FROM intents WHERE name = ?", (intent,)).fetchone()
        if row is None:
            return {**routed, "reply": "Sorry, I couldn't work out how to help with that."}

        reply = row["answer"]
        confirmation = None

        if row["sensitive"]:
            action = ACTIONS.get(intent)
            prompt = action.prompt(db, customer_id, message) if action else f"I can start this request for you: {row['answer']} Go ahead?"
            if isinstance(prompt, Decline):
                reply = str(prompt)  # the action can't go ahead; explain why, ask nothing
            elif prompt:
                conf_id = secrets.token_urlsafe(8)
                pending[conf_id] = {"customer_id": customer_id, "intent": intent, "message": message}
                confirmation = {"id": conf_id, "prompt": prompt}
        elif intent in LOOKUPS:
            reply = LOOKUPS[intent](db, customer_id, message) or reply

        return {**routed, "reply": reply, "confirmation": confirmation}
    finally:
        db.close()


def confirm(customer_id, conf_id, approved):
    item = pending.pop(conf_id, None)
    if item is None or item["customer_id"] != customer_id:
        return {"reply": "That request has expired. Please ask again."}
    if not approved:
        return {"reply": "Okay, I haven't changed anything."}
    db = get_db()
    try:
        action = ACTIONS.get(item["intent"])
        if action:
            return {"reply": action.run(db, customer_id, item["message"])}
        audit(db, customer_id, item["intent"], "request_logged")
        db.commit()
        return {"reply": "Your request has been logged. (This action isn't automated in the demo yet.)"}
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Flow page: every routing variant on one message
# ---------------------------------------------------------------------------

def _step(router, text, tools):
    try:
        return call_model(router, text, list(tools), tools)
    except Exception as exc:
        return {"router": router, "intent": None, "confidence": None, "latency_ms": 0,
                "error": f"{type(exc).__name__}: {exc}"}


def compare(message, expected=None):
    """Run Laya, Jev and the LLM once each (in parallel) and derive both fallback variants.

    Returns {"message", "expected", "variants": [{"name", "steps", "fell_back", "intent", "correct",
    "latency_ms", "threshold"}]}; "correct" is None when no expected intent is given.
    """
    tools = load_tools()
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {m: pool.submit(_step, m, message, tools) for m in ("laya", "jev", "llm")}
        step = {m: f.result() for m, f in futures.items()}

    def judged(intent):
        return None if not expected else intent == expected

    variants = []
    for name, router in (("Laya alone", "laya"), ("Jev alone", "jev"), ("LLM alone", "llm")):
        s = step[router]
        variants.append({"name": name, "mode": router, "steps": [s], "fell_back": False, "threshold": None,
                         "intent": s.get("intent"), "correct": judged(s.get("intent")), "latency_ms": s["latency_ms"]})
    for mode, router in FALLBACK_MODES.items():
        first, llm = step[router], step["llm"]
        t = THRESHOLDS[router]
        keep = first.get("confidence") is not None and first["confidence"] >= t
        chosen = first if keep else llm
        variants.append({
            "name": f"{router.capitalize()} → LLM", "mode": mode, "threshold": t,
            "steps": [first] if keep else [first, llm], "fell_back": not keep,
            "intent": chosen.get("intent"), "correct": judged(chosen.get("intent")),
            "latency_ms": first["latency_ms"] + (0 if keep else llm["latency_ms"]),
        })
    return {"message": message, "expected": expected, "variants": variants}


METRICS = ("accuracy", "confidence", "failures", "fallback", "cost")
OWNERS = ("laya", "jev", "llm", "fallback")


def route_one(message, model):
    """One router on all 77 tools (the flow page calls this once per model, in parallel)."""
    tools = load_tools()
    return _step(model, message, tools)


def analysis_results():
    """{metric: {model: contents of results/<metric>/<model>.json, or None}} for the comparison panels."""
    out = {}
    for metric in METRICS:
        out[metric] = {}
        for model in OWNERS:
            path = f"results/{metric}/{model}.json"
            try:
                with open(path, encoding="utf-8") as f:
                    out[metric][model] = json.load(f)
            except (OSError, ValueError):
                out[metric][model] = None
    return out


def sample_message():
    """A random labelled message from the Banking77 test split."""
    with open(BANKING77_TEST, encoding="utf-8") as f:
        row = random.choice(json.load(f))
    return {"message": row["text"], "expected": row["intent"]}


def login(email, password):
    db = get_db()
    try:
        row = db.execute(
            "SELECT id, name FROM customers WHERE email = ? AND password = ?", (email.strip().lower(), password)
        ).fetchone()
    finally:
        db.close()
    if row is None:
        return None
    token = secrets.token_urlsafe(16)
    sessions[token] = row["id"]
    return {"token": token, "name": row["name"].split()[0]}


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body, content_type="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _customer(self):
        auth = self.headers.get("Authorization", "")
        return sessions.get(auth.removeprefix("Bearer ").strip())

    def do_GET(self):
        if self.path == "/api/health":
            self._send(200, {"ok": True})
        elif self.path == "/api/intents":
            self._send(200, sorted(load_tools()))
        elif self.path == "/api/sample":
            self._send(200, sample_message())
        elif self.path == "/api/thresholds":
            self._send(200, THRESHOLDS)
        elif self.path == "/api/results":
            self._send(200, analysis_results())
        else:
            self._send(404, {"error": "Not found. The chat page runs on http://localhost:3000 (see frontend/)."})

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return self._send(400, {"error": "Invalid JSON"})

        if self.path == "/api/login":
            result = login(body.get("email", ""), body.get("password", ""))
            return self._send(200, result) if result else self._send(401, {"error": "Wrong email or password."})

        customer_id = self._customer()
        if customer_id is None:
            return self._send(401, {"error": "Please sign in again."})

        try:
            if self.path == "/api/logout":
                sessions.pop(self.headers.get("Authorization", "").removeprefix("Bearer ").strip(), None)
                return self._send(200, {"ok": True})
            if self.path == "/api/chat":
                message = str(body.get("message", "")).strip()[:1000]
                router = body.get("router", "jev_llm")
                if not message:
                    return self._send(400, {"error": "Message is empty."})
                if router not in ROUTERS:
                    return self._send(400, {"error": f"Unknown router: {router}"})
                threshold = body.get("threshold")
                if threshold is not None:
                    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not 0 <= threshold <= 1:
                        return self._send(400, {"error": "threshold must be a number between 0 and 1."})
                    threshold = float(threshold) if router in FALLBACK_MODES else None
                return self._send(200, chat(customer_id, message, router, threshold=threshold))
            if self.path == "/api/route":
                message = str(body.get("message", "")).strip()[:1000]
                model = body.get("model")
                if not message:
                    return self._send(400, {"error": "Message is empty."})
                if model not in ("laya", "jev", "llm"):
                    return self._send(400, {"error": f"Unknown model: {model}"})
                return self._send(200, route_one(message, model))
            if self.path == "/api/compare":
                message = str(body.get("message", "")).strip()[:1000]
                expected = body.get("expected") or None
                if not message:
                    return self._send(400, {"error": "Message is empty."})
                if expected is not None and expected not in load_tools():
                    return self._send(400, {"error": f"Unknown intent: {expected}"})
                return self._send(200, compare(message, expected))
            if self.path == "/api/confirm":
                return self._send(200, confirm(customer_id, str(body.get("id", "")), bool(body.get("approved"))))
            if self.path == "/api/reset":
                reset_db().close()
                pending.clear()
                return self._send(200, {"ok": True})
        except Exception as exc:
            return self._send(502, {"error": f"{type(exc).__name__}: {exc}"})
        return self._send(404, {"error": "Not found"})

    def log_message(self, fmt, *args):
        print(f"{self.address_string()} {fmt % args}")


def _warm_up_laya():
    """Laya loads its model on first use (~30 s); do it at startup so the first real request isn't slow."""
    try:
        tools = load_tools()
        call_model("laya", "I lost my card.", list(tools)[:5], tools)
        print("Laya warmed up")
    except Exception as exc:  # Laya unavailable: the rest of the app still works
        print(f"Laya warm-up skipped: {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    import threading

    get_db().close()  # build data/bank.db if needed
    threading.Thread(target=_warm_up_laya, daemon=True).start()
    print(f"Banking support API on http://localhost:{PORT}  (chat page: cd frontend && npm run dev -> http://localhost:3000)")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
