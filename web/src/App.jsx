import { useCallback, useEffect, useState } from "react";
import { api } from "./api.js";
import Overview from "./pages/Overview.jsx";
import Inbox from "./pages/Inbox.jsx";
import Policies from "./pages/Policies.jsx";

const PAGES = [
  { id: "overview", label: "Overview" },
  { id: "inbox", label: "Inbox" },
  { id: "policies", label: "Policies" },
];

function useHashRoute() {
  const read = () => window.location.hash.replace(/^#\/?/, "").split("/");
  const [route, setRoute] = useState(read);
  useEffect(() => {
    const onChange = () => setRoute(read());
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}

export default function App() {
  const [page = "overview", selectedId] = useHashRoute();
  const [state, setState] = useState(null);
  const [error, setError] = useState(null);
  const [running, setRunning] = useState(false);

  const load = useCallback(() => api.state().then(setState).catch((e) => setError(e.message)), []);
  useEffect(() => {
    load();
  }, [load]);

  const rerun = async () => {
    setRunning(true);
    try {
      setState(await api.rerun());
      setError(null);
    } catch (e) {
      setError(e.message);
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">✉</span>
          <div>
            <div className="brand-name">Inboxbot</div>
            <div className="brand-sub">Kelvin Home Appliances · support inbox</div>
          </div>
        </div>
        <nav className="tabs">
          {PAGES.map((p) => (
            <a key={p.id} href={`#/${p.id}`} className={page === p.id ? "tab active" : "tab"}>
              {p.label}
            </a>
          ))}
        </nav>
        <div className="topbar-right">
          {state && <EnginePill engine={state.results.engine} config={state.config} />}
          <button className="button" onClick={rerun} disabled={running}>
            {running ? "Running…" : "Re-run triage"}
          </button>
        </div>
      </header>

      <main className="content">
        {error && <div className="alert">{error}</div>}
        {!state && !error && <p className="muted">Loading…</p>}
        {state && page === "overview" && <Overview state={state} />}
        {state && page === "inbox" && <Inbox state={state} selectedId={selectedId} onReviewed={load} />}
        {state && page === "policies" && <Policies onApplied={rerun} running={running} />}
      </main>
    </div>
  );
}

function EnginePill({ engine, config }) {
  if (engine.model && engine.model_error) {
    return (
      <span className="pill" title={`Gemini failed (${engine.model_error}); this run used rules and templates`}>
        <span className="dot dot-warning" /> Gemini unavailable · rules used
      </span>
    );
  }
  if (engine.model) {
    return (
      <span className="pill pill-ai" title="Gemini classifies emails and writes drafts; rules still run first">
        <span className="dot" /> Gemini · {engine.model}
      </span>
    );
  }
  const reason = config.use_model ? "no GEMINI_API_KEY set" : "use_model is off";
  return (
    <span className="pill" title={`Rules and templates (${reason})`}>
      <span className="dot dot-muted" /> Rules mode
    </span>
  );
}
