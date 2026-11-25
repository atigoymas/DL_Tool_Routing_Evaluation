"use client";

// The comparison section at the bottom of /flow: one panel per analysis, models side by side.
// Each panel lives in its own file, owned by the member who implements that analysis.

import { useEffect, useState } from "react";
import { type AnalysisResults, getResults } from "@/lib/api";
import AccuracyPanel from "./AccuracyPanel";
import ConfidencePanel from "./ConfidencePanel";
import CostPanel from "./CostPanel";
import FailuresPanel from "./FailuresPanel";
import FallbackPanel from "./FallbackPanel";

export default function Comparison() {
  const [results, setResults] = useState<AnalysisResults | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () =>
    getResults()
      .then((r) => {
        setResults(r);
        setError(null);
      })
      .catch((err) => setError((err as Error).message));

  useEffect(() => {
    load();
  }, []);

  return (
    <section className="cmp" id="comparison">
      <div className="cmp-head">
        <h2>Comparison on the Banking77 test cases</h2>
        <button className="ghost" onClick={load}>Reload results</button>
      </div>
      <p className="fine muted">
        From each member&apos;s analysis output in <code>results/&lt;metric&gt;/&lt;model&gt;.json</code>. Run the model first
        (<code>python runner.py --model &lt;model&gt;</code>), then the command shown in a pending cell.
      </p>
      {error && <p className="error">{error}</p>}
      <AccuracyPanel results={results?.accuracy} />
      <ConfidencePanel results={results?.confidence} />
      <FailuresPanel results={results?.failures} />
      <FallbackPanel results={results?.fallback} />
      <CostPanel results={results?.cost} />
    </section>
  );
}
