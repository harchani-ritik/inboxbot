export const ACTION_LABELS = {
  draft_reply: "Auto-reply",
  route: "Routed",
  ignore: "Ignored",
};

export const TEAM_LABELS = {
  SAFETY: "Safety",
  FRAUD_PREVENTION: "Fraud prevention",
  ESCALATIONS: "Escalations",
  DISPATCH: "Dispatch",
  REFUNDS: "Refunds",
  SERVICE_DESK: "Service desk",
  ACCOUNTS: "Accounts",
  SUPPORT_TEAM: "Support team",
};

export const URGENT_TEAMS = new Set(["SAFETY", "FRAUD_PREVENTION", "ESCALATIONS"]);

export function teamLabel(team) {
  return TEAM_LABELS[team] || team;
}

export function ActionBadge({ action, team }) {
  const urgent = action === "route" && URGENT_TEAMS.has(team);
  const tone = action === "draft_reply" ? "good" : urgent ? "critical" : action === "route" ? "neutral" : "muted";
  return <span className={`badge badge-${tone}`}>{ACTION_LABELS[action]}</span>;
}

export function ReviewBadge({ review, action }) {
  if (action !== "draft_reply") return null;
  if (!review) return <span className="badge badge-warning">Pending review</span>;
  return review.status === "approved" ? (
    <span className="badge badge-good">Approved</span>
  ) : (
    <span className="badge badge-muted">Rejected</span>
  );
}

export function formatTime(iso) {
  return new Date(iso).toLocaleTimeString("en-IN", {
    hour: "numeric",
    minute: "2-digit",
    timeZone: "Asia/Kolkata",
  });
}
