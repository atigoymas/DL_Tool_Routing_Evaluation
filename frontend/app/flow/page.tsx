"use client";

import { useEffect, useState } from "react";
import Flow from "@/components/Flow";
import Login from "@/components/Login";
import { logout } from "@/lib/api";

interface Session {
  token: string;
  name: string;
}

export default function FlowPage() {
  const [session, setSession] = useState<Session | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const saved = sessionStorage.getItem("session");
    if (saved) setSession(JSON.parse(saved));
    setReady(true);
  }, []);

  const signIn = (s: Session) => {
    sessionStorage.setItem("session", JSON.stringify(s));
    setSession(s);
  };

  const signOut = () => {
    if (session) logout(session.token);
    sessionStorage.removeItem("session");
    setSession(null);
  };

  if (!ready) return null;
  return session ? <Flow token={session.token} onSignOut={signOut} /> : <Login onSignedIn={signIn} />;
}
