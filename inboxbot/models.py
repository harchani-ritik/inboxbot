"""Plain data types shared across the pipeline."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from pathlib import Path


class Action(str, Enum):
    DRAFT_REPLY = "draft_reply"
    ROUTE = "route"
    IGNORE = "ignore"


@dataclass(frozen=True)
class Email:
    id: str
    received: datetime
    subject: str
    body: str


@dataclass(frozen=True)
class Ticket:
    id: str
    product: str
    status: str
    visit_date: date | None
    slot: str | None


@dataclass(frozen=True)
class Inbox:
    emails: list[Email]
    tickets: dict[str, Ticket]
    exported_at: datetime


@dataclass(frozen=True)
class Classification:
    intent: str
    language: str
    urgency: str
    summary: str
    source: str


@dataclass
class Decision:
    email_id: str
    action: Action
    reason: str
    rule: str
    team: str | None = None
    ticket: str | None = None
    reply: str | None = None
    reply_engine: str | None = None
    language: str = "english"
    summary: str = ""
    flags: list[str] = field(default_factory=list)


def load_inbox(path: Path) -> Inbox:
    raw = json.loads(path.read_text())
    emails = [
        Email(
            id=item["id"],
            received=datetime.fromisoformat(item["received"]),
            subject=item["subject"],
            body=item["body"],
        )
        for item in raw["inbox"]
    ]
    export = raw["open_tickets_export"]
    tickets = {
        item["ticket"]: Ticket(
            id=item["ticket"],
            product=item["product"],
            status=item["status"],
            visit_date=date.fromisoformat(item["visit_date"]) if item["visit_date"] else None,
            slot=item["slot"],
        )
        for item in export["tickets"]
    }
    emails.sort(key=lambda email: email.received)
    return Inbox(emails=emails, tickets=tickets, exported_at=datetime.fromisoformat(export["exported_at"]))
