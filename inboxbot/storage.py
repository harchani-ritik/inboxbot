"""Files the pipeline writes: results, a readable report, and review decisions."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

RESULTS_FILE = "results.json"
REPORT_FILE = "report.md"
REVIEWS_FILE = "reviews.json"
REVIEW_STATUSES = ("approved", "rejected")

_ACTION_LABELS = {"draft_reply": "Draft reply", "route": "Route", "ignore": "Ignore"}


def save_results(results: dict, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / RESULTS_FILE).write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n")
    (output_dir / REPORT_FILE).write_text(render_report(results))


def load_results(output_dir: Path) -> dict | None:
    path = output_dir / RESULTS_FILE
    return json.loads(path.read_text()) if path.exists() else None


def load_reviews(output_dir: Path) -> dict:
    path = output_dir / REVIEWS_FILE
    return json.loads(path.read_text()) if path.exists() else {}


def save_review(output_dir: Path, email_id: str, status: str, reply: str | None) -> dict:
    if status not in REVIEW_STATUSES:
        raise ValueError(f"Review status must be one of {REVIEW_STATUSES}.")
    reviews = load_reviews(output_dir)
    reviews[email_id] = {
        "status": status,
        "reply": reply,
        "reviewed_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / REVIEWS_FILE).write_text(json.dumps(reviews, indent=2, ensure_ascii=False) + "\n")
    return reviews


def render_report(results: dict) -> str:
    summary = results["summary"]
    engine = results["engine"]
    mode = f"Gemini ({engine['model']})" if engine["model"] else "rules and templates (no model key)"
    lines = [
        "# Inbox triage report",
        "",
        f"Generated {results['generated_at']} using {mode}.",
        "",
        f"- **{summary['total']}** emails",
        f"- **{summary['drafted']}** reply drafts ready for review",
        f"- **{summary['routed']}** routed to a team",
        f"- **{summary['ignored']}** ignored",
        f"- **{summary['personal_data_masked']}** with personal data masked",
        "",
        "| Email | Subject | Action | Team | Why |",
        "|---|---|---|---|---|",
    ]
    for email in results["emails"]:
        lines.append(
            f"| {email['id']} | {_cell(email['subject'])} | {_ACTION_LABELS[email['action']]} "
            f"| {email['team'] or '—'} | {_cell(email['reason'])} |"
        )
    lines += ["", "## Reply drafts", ""]
    for email in results["emails"]:
        if email["reply"]:
            quoted = "\n".join(f"> {line}" if line else ">" for line in email["reply"].splitlines())
            lines += [f"### {email['id']}: {email['subject']}", "", quoted, ""]
            if email["flags"]:
                lines += [f"_Flags: {'; '.join(email['flags'])}_", ""]
    return "\n".join(lines)


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")
