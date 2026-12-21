import { useEffect, useState } from "react";
import { api } from "../api.js";
import { teamLabel } from "../components.jsx";

const EMPTY_RULE = { name: "", keywords: "", action: "route", team: "ESCALATIONS" };

export default function Policies({ onApplied, running }) {
  const [rules, setRules] = useState([]);
  const [teams, setTeams] = useState([]);
  const [draft, setDraft] = useState(EMPTY_RULE);
  const [dirty, setDirty] = useState(false);
  const [message, setMessage] = useState(null);

  useEffect(() => {
    api.policies().then((data) => {
      setRules(data.policies);
      setTeams(data.teams);
    });
  }, []);

  const update = (next) => {
    setRules(next);
    setDirty(true);
    setMessage(null);
  };

  const move = (index, step) => {
    const next = [...rules];
    const [rule] = next.splice(index, 1);
    next.splice(index + step, 0, rule);
    update(next);
  };

  const addRule = (event) => {
    event.preventDefault();
    const keywords = draft.keywords.split(",").map((k) => k.trim()).filter(Boolean);
    if (!draft.name.trim() || keywords.length === 0) {
      setMessage({ error: true, text: "A rule needs a name and at least one keyword." });
      return;
    }
    const id = draft.name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
    const rule = { id, name: draft.name.trim(), keywords, action: draft.action, team: draft.action === "route" ? draft.team : null, enabled: true };
    update([rule, ...rules]);
    setDraft(EMPTY_RULE);
  };

  const saveAndApply = async () => {
    try {
      const data = await api.savePolicies(rules);
      setRules(data.policies);
      setDirty(false);
      setMessage({ text: "Saved. Re-running triage with the new rules…" });
      await onApplied();
      setMessage({ text: "Saved and applied to the inbox." });
    } catch (e) {
      setMessage({ error: true, text: e.message });
    }
  };

  return (
    <div className="stack">
      <section className="card">
        <div className="section-head">
          <div>
            <h2>Routing policies</h2>
            <p className="card-sub">
              Checked top to bottom before anything else; the first match wins. A policy can route an email to a team or
              ignore it. It can never send a reply.
            </p>
          </div>
          <button className="button primary" onClick={saveAndApply} disabled={!dirty || running}>
            {running ? "Applying…" : "Save & apply"}
          </button>
        </div>
        {message && <div className={message.error ? "alert" : "notice"}>{message.text}</div>}

        <form className="rule-form" onSubmit={addRule}>
          <input placeholder="Rule name, e.g. Gas leak" value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} />
          <input
            className="grow"
            placeholder="Keywords, comma separated, e.g. gas, leak, cylinder"
            value={draft.keywords}
            onChange={(e) => setDraft({ ...draft, keywords: e.target.value })}
          />
          <select value={draft.action} onChange={(e) => setDraft({ ...draft, action: e.target.value })}>
            <option value="route">Route to</option>
            <option value="ignore">Ignore</option>
          </select>
          {draft.action === "route" && (
            <select value={draft.team} onChange={(e) => setDraft({ ...draft, team: e.target.value })}>
              {teams.map((t) => (
                <option key={t} value={t}>
                  {teamLabel(t)}
                </option>
              ))}
            </select>
          )}
          <button className="button" type="submit">
            Add rule
          </button>
        </form>
      </section>

      <section className="card flush">
        <table className="table">
          <thead>
            <tr>
              <th>#</th>
              <th>Rule</th>
              <th>Keywords</th>
              <th>Then</th>
              <th>On</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {rules.map((rule, index) => (
              <tr key={rule.id} className={rule.enabled ? "row" : "row disabled"}>
                <td className="mono muted">{index + 1}</td>
                <td className="cell-title">{rule.name}</td>
                <td>
                  <div className="keywords">
                    {rule.keywords.map((k) => (
                      <span key={k} className="keyword">
                        {k}
                      </span>
                    ))}
                  </div>
                </td>
                <td className="small">{rule.action === "route" ? `Route → ${teamLabel(rule.team)}` : "Ignore"}</td>
                <td>
                  <input
                    type="checkbox"
                    className="toggle"
                    checked={rule.enabled}
                    aria-label={`Enable ${rule.name}`}
                    onChange={() => update(rules.map((r, i) => (i === index ? { ...r, enabled: !r.enabled } : r)))}
                  />
                </td>
                <td className="row-actions">
                  <button className="icon" disabled={index === 0} onClick={() => move(index, -1)} aria-label="Move up">
                    ↑
                  </button>
                  <button className="icon" disabled={index === rules.length - 1} onClick={() => move(index, 1)} aria-label="Move down">
                    ↓
                  </button>
                  <button className="icon" onClick={() => update(rules.filter((_, i) => i !== index))} aria-label="Delete">
                    ✕
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
