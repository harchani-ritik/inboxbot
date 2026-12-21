"""The triage pipeline: one email in, one decision out.

Order matters. Each step can stop the email from reaching automation; none can
push an email back into it.

    mask personal data
    -> custom policies (safety, fraud, legal ...)       route or ignore
    -> government ID found                              route
    -> classify intent (rules or Gemini)                route unless status query
    -> find and check the ticket in the export          route, or draft a reply
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime

from .classifier import Classifier, GeminiClassifier, RuleClassifier
from .config import Settings
from .gemini import GeminiClient
from .models import Action, Decision, Email, Inbox, Ticket, load_inbox
from .policies import Policy, first_match, load_policies
from .responder import (
    AWAITING_PART,
    INVALID_TICKET,
    SCHEDULED,
    GeminiResponder,
    ReplyFacts,
    Responder,
    TemplateResponder,
    format_day,
    format_hour,
)
from .text import GOVERNMENT_ID, find_ticket_refs, mask_personal_data

SENDER_NOT_VERIFIED = "Sender not verified (no contact details in ticket export)"

TEAM_FOR_INTENT = {
    "refund": "REFUNDS",
    "cancellation": "SERVICE_DESK",
    "new_booking": "SERVICE_DESK",
    "complaint": "ESCALATIONS",
    "safety": "SAFETY",
    "fraud": "FRAUD_PREVENTION",
    "vendor": "ACCOUNTS",
    "other": "SUPPORT_TEAM",
}


@dataclass(frozen=True)
class Engine:
    classifier: Classifier
    responder: Responder
    model: str | None
    client: GeminiClient | None = None


def build_engine(settings: Settings) -> Engine:
    rules = RuleClassifier()
    templates = TemplateResponder(settings.reply_signature)
    if not settings.model_enabled:
        return Engine(classifier=rules, responder=templates, model=None)

    client = GeminiClient(settings.gemini_api_key, settings.model, settings.output_dir / ".model-cache.json")
    return Engine(
        classifier=GeminiClassifier(client, fallback=rules),
        responder=GeminiResponder(client, fallback=templates, signature=settings.reply_signature),
        model=client.model_name,
        client=client,
    )


def triage(
    email: Email,
    inbox: Inbox,
    policies: list[Policy],
    engine: Engine,
    earlier_contacts: list[str],
) -> Decision:
    subject = mask_personal_data(email.subject)
    body = mask_personal_data(email.body)
    text = f"{subject.text}\n{body.text}"

    def route(team: str, reason: str, rule: str, **extra) -> Decision:
        return Decision(email_id=email.id, action=Action.ROUTE, team=team, reason=reason, rule=rule, **extra)

    hit = first_match(policies, text)
    if hit:
        policy, keyword = hit
        reason = f'Policy "{policy.name}" matched "{keyword}".'
        if policy.action == "ignore":
            return Decision(email_id=email.id, action=Action.IGNORE, reason=reason, rule=f"policy:{policy.id}")
        return route(policy.team, reason, f"policy:{policy.id}")

    if GOVERNMENT_ID in subject.found | body.found:
        return route("SUPPORT_TEAM", "Contains a government ID number. A person must handle documents.", "guard:sensitive_id")

    cls = engine.classifier.classify(text)
    flags = []
    if cls.urgency == "high":
        flags.append("Customer sounds upset")
    if earlier_contacts:
        flags.append(f"Follow-up to {', '.join(earlier_contacts)}")
    context = {"language": cls.language, "summary": cls.summary, "flags": flags}

    if cls.intent != "status_query":
        team = TEAM_FOR_INTENT.get(cls.intent)
        if team is None:
            return Decision(email_id=email.id, action=Action.IGNORE, reason=f"Classified as {cls.intent}.", rule=f"intent:{cls.intent}", **context)
        return route(team, f"Classified as {cls.intent.replace('_', ' ')}.", f"intent:{cls.intent}", **context)

    refs = find_ticket_refs(text)
    if len(refs.valid) > 1:
        return route("SUPPORT_TEAM", f"Mentions several tickets ({', '.join(refs.valid)}).", "ticket:multiple", **context)
    if not refs.valid:
        if refs.invalid:
            facts = ReplyFacts(kind=INVALID_TICKET, ticket=refs.invalid[0], language=cls.language)
            return _draft(email, engine, facts, text, "Ticket number has the wrong length; asking the customer to check it.", "ticket:invalid", context)
        return route("SUPPORT_TEAM", "Asks about a service but gives no ticket number.", "ticket:missing", **context)

    ticket_id = refs.valid[0]
    ticket = inbox.tickets.get(ticket_id)
    if ticket is None:
        exported = inbox.exported_at.strftime("%d %b %H:%M")
        return route("SUPPORT_TEAM", f"{ticket_id} is not in the ticket export ({exported}); it may be newer.", "ticket:not_found", ticket=ticket_id, **context)

    return _decide_on_ticket(email, ticket, engine, text, context)


def _decide_on_ticket(email: Email, ticket: Ticket, engine: Engine, text: str, context: dict) -> Decision:
    def route(team: str, reason: str) -> Decision:
        return Decision(email_id=email.id, action=Action.ROUTE, team=team, reason=reason, rule=f"ticket:{ticket.status}", ticket=ticket.id, **context)

    if ticket.status == "closed":
        return route("ESCALATIONS", f"{ticket.id} is closed, but the customer is still writing about it.")
    if ticket.status == "unassigned":
        return route("DISPATCH", f"{ticket.id} has no technician assigned yet.")
    if ticket.status == "awaiting_documents":
        return route("SERVICE_DESK", f"{ticket.id} is waiting for documents; a person must check them.")
    if ticket.status == "awaiting_part":
        facts = ReplyFacts(kind=AWAITING_PART, ticket=ticket.id, product=ticket.product, language=context["language"])
        return _draft(email, engine, facts, text, f"{ticket.id} is waiting for a spare part.", "ticket:awaiting_part", context)
    if ticket.status == "scheduled" and ticket.visit_date and ticket.slot:
        received = email.received.date()
        if ticket.visit_date < received:
            return route("DISPATCH", f"{ticket.id} visit date ({ticket.visit_date:%d %b}) has passed.")
        if ticket.visit_date == received:
            return route("DISPATCH", f"{ticket.id} visit is today. Only live dispatch knows if the technician is running late.")
        start, end = ticket.slot.split("-")
        facts = ReplyFacts(
            kind=SCHEDULED,
            ticket=ticket.id,
            product=ticket.product,
            language=context["language"],
            visit_day=format_day(ticket.visit_date),
            slot_start=format_hour(start),
            slot_end=format_hour(end),
        )
        return _draft(email, engine, facts, text, f"{ticket.id} is scheduled for {facts.visit_day}.", "ticket:scheduled", context)
    return route("SUPPORT_TEAM", f"{ticket.id} has status '{ticket.status}', which has no reply template.")


def _draft(email: Email, engine: Engine, facts: ReplyFacts, text: str, reason: str, rule: str, context: dict) -> Decision:
    draft = engine.responder.draft(facts, text)
    flags = [*context["flags"], SENDER_NOT_VERIFIED]
    if draft.note:
        flags.append(draft.note)
    return Decision(
        email_id=email.id,
        action=Action.DRAFT_REPLY,
        reason=reason,
        rule=rule,
        ticket=facts.ticket,
        reply=draft.text,
        reply_engine=draft.engine,
        language=context["language"],
        summary=context["summary"],
        flags=flags,
    )


def run(settings: Settings, policies: list[Policy] | None = None, engine: Engine | None = None) -> dict:
    """Triage the whole inbox and return a JSON-ready result."""
    inbox = load_inbox(settings.inbox_path)
    policies = load_policies() if policies is None else policies
    engine = engine or build_engine(settings)

    seen_by_ticket: dict[str, list[str]] = defaultdict(list)
    records = []
    for email in inbox.emails:
        refs = find_ticket_refs(f"{email.subject}\n{email.body}")
        earlier = sorted({e for t in refs.valid for e in seen_by_ticket[t]})
        decision = triage(email, inbox, policies, engine, earlier)
        for ticket in refs.valid:
            seen_by_ticket[ticket].append(email.id)
        records.append(_record(email, decision))

    return {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "engine": {
            "classifier": engine.classifier.name,
            "responder": engine.responder.name,
            "model": engine.model,
            "model_error": engine.client.failure if engine.client else None,
        },
        "ticket_export_at": inbox.exported_at.isoformat(),
        "summary": summarise(records),
        "emails": records,
    }


def summarise(records: list[dict]) -> dict:
    actions = Counter(r["action"] for r in records)
    by_team = Counter(r["team"] for r in records if r["team"])
    return {
        "total": len(records),
        "drafted": actions[Action.DRAFT_REPLY.value],
        "routed": actions[Action.ROUTE.value],
        "ignored": actions[Action.IGNORE.value],
        "personal_data_masked": sum(r["personal_data_masked"] for r in records),
        "by_team": dict(by_team.most_common()),
    }


def _record(email: Email, decision: Decision) -> dict:
    subject = mask_personal_data(email.subject)
    body = mask_personal_data(email.body)
    return {
        "id": email.id,
        "received": email.received.isoformat(),
        "subject": subject.text,
        "body": body.text,
        "personal_data_masked": bool(subject.found | body.found),
        "action": decision.action.value,
        "team": decision.team,
        "reason": decision.reason,
        "rule": decision.rule,
        "ticket": decision.ticket,
        "language": decision.language,
        "summary": decision.summary,
        "flags": decision.flags,
        "reply": decision.reply,
        "reply_engine": decision.reply_engine,
    }
