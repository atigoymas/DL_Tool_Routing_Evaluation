"use client";

import { useState } from "react";
import { login } from "@/lib/api";

export default function Login({ onSignedIn }: { onSignedIn: (s: { token: string; name: string }) => void }) {
  const [email, setEmail] = useState("customer001@example.com");
  const [password, setPassword] = useState("demo1234");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onSignedIn(await login(email, password));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="login-wrap">
      <form className="login" onSubmit={submit}>
        <h1>Sign in to get help</h1>
        <p className="muted">Our assistant can check your cards, payments and transfers.</p>
        <label>
          Email
          <input type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </label>
        <label>
          Password
          <input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        </label>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" type="submit" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
        <p className="fine muted">Demo bank, synthetic data. Customers: customer001–003@example.com, password demo1234.</p>
      </form>
    </div>
  );
}
