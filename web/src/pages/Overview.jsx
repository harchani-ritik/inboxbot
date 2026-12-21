import { ActionBadge, formatTime, teamLabel, URGENT_TEAMS } from "../components.jsx";

export default function Overview({ state }) {
  const { results, reviews } = state;
  const { summary, emails } = results;
  const reviewed = emails.filter((e) => e.action === "draft_reply" && reviews[e.id]);
  const approved = reviewed.filter((e) => reviews[e.id].status === "approved").length;
  const pending = summary.drafted - reviewed.length;
  const urgent = emails.filter((e) => e.action === "route" && URGENT_TEAMS.has(e.team));

  return (
    <div className="stack">
      <section className="kpis">
        <Kpi label="Total emails" value={summary.total} note="Sample day, 11 Dec" />
        <Kpi label="Auto-replies drafted" value={summary.drafted} note={`${approved} approved and sent`} tone="good" />
        <Kpi label="Pending review" value={pending} note="Drafts waiting for an agent" tone="warning" />
        <Kpi label="Escalated to teams" value={summary.routed} note={`${urgent.length} urgent`} tone="critical" />
        <Kpi label="Ignored" value={summary.ignored} note="Sales and spam" />
        <Kpi label="Personal data masked" value={summary.personal_data_masked} note="Before storing or sending" />
      </section>

      <div className="grid-2">
        <section className="card">
          <h2>Where emails went</h2>
          <p className="card-sub">One bar per destination. Auto-replies go to an agent for approval first.</p>
          <TeamBars summary={summary} />
        </section>

        <section className="card">
          <h2>Needs a person now</h2>
          <p className="card-sub">Safety, fraud and escalation cases never get an automatic reply.</p>
          <ul className="list">
            {urgent.map((email) => (
              <li key={email.id}>
                <a href={`#/inbox/${email.id}`} className="list-row">
                  <div className="list-main">
                    <div className="list-title">
                      <span className="mono muted">{email.id}</span> {email.subject}
                    </div>
                    <div className="list-meta">{email.reason}</div>
                  </div>
                  <div className="list-side">
                    <span className="team">{teamLabel(email.team)}</span>
                    <span className="muted small">{formatTime(email.received)}</span>
                  </div>
                </a>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <section className="card">
        <h2>Latest decisions</h2>
        <ul className="list">
          {emails.slice(-5).reverse().map((email) => (
            <li key={email.id}>
              <a href={`#/inbox/${email.id}`} className="list-row">
                <div className="list-main">
                  <div className="list-title">
                    <span className="mono muted">{email.id}</span> {email.subject}
                  </div>
                  <div className="list-meta">{email.reason}</div>
                </div>
                <ActionBadge action={email.action} team={email.team} />
              </a>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

function Kpi({ label, value, note, tone }) {
  return (
    <div className={`kpi ${tone ? `kpi-${tone}` : ""}`}>
      <div className="kpi-label">{label}</div>
      <div className="kpi-value">{value}</div>
      <div className="kpi-note">{note}</div>
    </div>
  );
}

function TeamBars({ summary }) {
  const rows = [
    { key: "AUTO_REPLY", label: "Auto-reply drafts", value: summary.drafted },
    ...Object.entries(summary.by_team).map(([team, value]) => ({ key: team, label: teamLabel(team), value })),
    ...(summary.ignored ? [{ key: "IGNORED", label: "Ignored", value: summary.ignored }] : []),
  ];
  const max = Math.max(...rows.map((r) => r.value));
  return (
    <table className="bars" aria-label="Emails by destination">
      <tbody>
        {rows.map((row) => {
          const share = Math.round((row.value / summary.total) * 100);
          return (
            <tr key={row.key} className="bar-row">
              <th scope="row">{row.label}</th>
              <td className="bar-cell">
                <div className="bar-track">
                  <div className="bar" style={{ width: `${(row.value / max) * 100}%` }} />
                  <span className="bar-tip" role="tooltip">
                    {row.label}: {row.value} of {summary.total} emails ({share}%)
                  </span>
                </div>
              </td>
              <td className="bar-value">{row.value}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
