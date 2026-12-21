import { useEffect, useMemo, useState } from "react";
import { api } from "../api.js";
import { ACTION_LABELS, ActionBadge, ReviewBadge, formatTime, teamLabel } from "../components.jsx";

const FILTERS = [
  { id: "all", label: "All" },
  { id: "draft_reply", label: ACTION_LABELS.draft_reply },
  { id: "route", label: ACTION_LABELS.route },
  { id: "ignore", label: ACTION_LABELS.ignore },
];

export default function Inbox({ state, selectedId, onReviewed }) {
  const { emails } = state.results;
  const [filter, setFilter] = useState("all");
  const [query, setQuery] = useState("");

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    return emails.filter(
      (e) =>
        (filter === "all" || e.action === filter) &&
        (!q || `${e.id} ${e.subject} ${e.body} ${e.team || ""}`.toLowerCase().includes(q)),
    );
  }, [emails, filter, query]);

  const selected = emails.find((e) => e.id === selectedId);
  const count = (id) => (id === "all" ? emails.length : emails.filter((e) => e.action === id).length);

  return (
    <div className={selected ? "inbox with-detail" : "inbox"}>
      <section className="card flush">
        <div className="toolbar">
          <div className="chips">
            {FILTERS.map((f) => (
              <button key={f.id} className={filter === f.id ? "chip active" : "chip"} onClick={() => setFilter(f.id)}>
                {f.label} <span className="chip-count">{count(f.id)}</span>
              </button>
            ))}
          </div>
          <input className="search" placeholder="Search emails" value={query} onChange={(e) => setQuery(e.target.value)} />
        </div>
        <table className="table">
          <thead>
            <tr>
              <th>Email</th>
              <th>Subject</th>
              <th>Decision</th>
              <th>Team</th>
              <th>Review</th>
            </tr>
          </thead>
          <tbody>
            {visible.map((email) => (
              <tr
                key={email.id}
                className={email.id === selectedId ? "row selected" : "row"}
                onClick={() => (window.location.hash = `#/inbox/${email.id}`)}
              >
                <td className="mono">
                  {email.id}
                  <div className="muted small">{formatTime(email.received)}</div>
                </td>
                <td>
                  <div className="cell-title">{email.subject}</div>
                  <div className="muted small clamp">{email.reason}</div>
                </td>
                <td>
                  <ActionBadge action={email.action} team={email.team} />
                </td>
                <td className="small">{email.team ? teamLabel(email.team) : "—"}</td>
                <td>
                  <ReviewBadge review={state.reviews[email.id]} action={email.action} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      {selected && <Detail email={selected} review={state.reviews[selected.id]} onReviewed={onReviewed} />}
    </div>
  );
}

function Detail({ email, review, onReviewed }) {
  const [reply, setReply] = useState(email.reply || "");
  const [saving, setSaving] = useState(false);
  useEffect(() => setReply(review?.reply || email.reply || ""), [email.id, email.reply, review]);

  const decide = async (status) => {
    setSaving(true);
    try {
      await api.review(email.id, status, reply);
      await onReviewed();
    } finally {
      setSaving(false);
    }
  };

  return (
    <aside className="card detail">
      <div className="detail-head">
        <div>
          <div className="muted small mono">
            {email.id} · {formatTime(email.received)}
            {email.ticket && ` · ${email.ticket}`}
          </div>
          <h2>{email.subject}</h2>
        </div>
        <a className="close" href="#/inbox" aria-label="Close">
          ×
        </a>
      </div>

      <p className="message">{email.body}</p>
      {email.personal_data_masked && <p className="muted small">Personal data was masked before processing.</p>}

      <dl className="facts">
        <dt>Decision</dt>
        <dd>
          <ActionBadge action={email.action} team={email.team} /> {email.team && teamLabel(email.team)}
        </dd>
        <dt>Why</dt>
        <dd>{email.reason}</dd>
        {email.summary && (
          <>
            <dt>Summary</dt>
            <dd>{email.summary}</dd>
          </>
        )}
        <dt>Rule</dt>
        <dd className="mono small">{email.rule}</dd>
        {email.flags.length > 0 && (
          <>
            <dt>Flags</dt>
            <dd>
              <ul className="flags">
                {email.flags.map((flag) => (
                  <li key={flag}>{flag}</li>
                ))}
              </ul>
            </dd>
          </>
        )}
      </dl>

      {email.action === "draft_reply" && (
        <div className="draft">
          <div className="draft-head">
            <h3>Reply draft</h3>
            <span className="muted small">
              written by {email.reply_engine === "gemini" ? "Gemini" : "template"} · {email.language}
            </span>
          </div>
          <textarea value={reply} onChange={(e) => setReply(e.target.value)} rows={10} />
          <div className="draft-actions">
            <ReviewBadge review={review} action={email.action} />
            <span className="spacer" />
            <button className="button ghost" disabled={saving} onClick={() => decide("rejected")}>
              Reject
            </button>
            <button className="button primary" disabled={saving} onClick={() => decide("approved")}>
              Approve &amp; send
            </button>
          </div>
          <p className="muted small">Sending is simulated: approving records the decision in output/reviews.json.</p>
        </div>
      )}
    </aside>
  );
}
