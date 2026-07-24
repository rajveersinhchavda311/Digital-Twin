import { useState } from "react";
import { LiveView } from "./views/LiveView";
import { ReplayView } from "./views/ReplayView";

type Tab = "live" | "replay";

export function App() {
  const [tab, setTab] = useState<Tab>("live");

  return (
    <div className="app">
      <div className="app-header">
        <div>
          <h1>Digital Twin Drift-Correction Engine</h1>
          <p>
            Context-aware autonomous selection &amp; self-verified application of drift-correction
            strategies — reference implementation of QC IDF-B.
          </p>
        </div>
      </div>

      <div className="tabs">
        <button className={`tab ${tab === "live" ? "active" : ""}`} onClick={() => setTab("live")}>
          Live step-through
        </button>
        <button className={`tab ${tab === "replay" ? "active" : ""}`} onClick={() => setTab("replay")}>
          Benchmark replay (A/B/C/D)
        </button>
      </div>

      {tab === "live" ? <LiveView /> : <ReplayView />}
    </div>
  );
}
