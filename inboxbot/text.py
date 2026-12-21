"""Text helpers: masking personal data, finding ticket numbers, guessing language."""

from __future__ import annotations

import re
from dataclasses import dataclass

GOVERNMENT_ID = "government_id"
PHONE = "phone"

_MASKS = (
    # Aadhaar: 12 digits, optionally grouped 4-4-4.
    (GOVERNMENT_ID, re.compile(r"(?<!\d)\d{4}\s?\d{4}\s?\d{4}(?!\d)"), "[ID NUMBER REMOVED]"),
    # PAN: five letters, four digits, one letter.
    (GOVERNMENT_ID, re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"), "[ID NUMBER REMOVED]"),
    # Indian mobile numbers, with or without +91.
    (PHONE, re.compile(r"(?:\+91[\s-]?)?(?<!\d)[6-9]\d{4}[\s-]?\d{5}(?!\d)"), "[PHONE REMOVED]"),
)

_TICKET = re.compile(r"\bSR\s*-?\s*(\d{3,8})\b", re.IGNORECASE)
TICKET_DIGITS = 5

_HINGLISH_WORDS = frozenset(
    "kab hai hain aayega ayega hoga batao bataiye kya nahi mera meri bhaiya kal se kar rahe "
    "abhi kyun kaise ji".split()
)


@dataclass(frozen=True)
class Masked:
    text: str
    found: frozenset[str]


@dataclass(frozen=True)
class TicketRefs:
    valid: tuple[str, ...]
    invalid: tuple[str, ...]


def mask_personal_data(text: str) -> Masked:
    """Replace ID numbers and phone numbers before text is stored or sent anywhere."""
    found: set[str] = set()
    for kind, pattern, replacement in _MASKS:
        text, count = pattern.subn(replacement, text)
        if count:
            found.add(kind)
    return Masked(text=text, found=frozenset(found))


def find_ticket_refs(text: str) -> TicketRefs:
    """Normalise every SR reference to SR-NNNNN. Wrong-length numbers are kept apart, never guessed."""
    valid: list[str] = []
    invalid: list[str] = []
    for digits in _TICKET.findall(text):
        ticket = f"SR-{digits}"
        bucket = valid if len(digits) == TICKET_DIGITS else invalid
        if ticket not in bucket:
            bucket.append(ticket)
    return TicketRefs(valid=tuple(valid), invalid=tuple(invalid))


def detect_language(text: str) -> str:
    words = re.findall(r"[a-z]+", text.lower())
    hits = sum(word in _HINGLISH_WORDS for word in words)
    return "hinglish" if hits >= 2 else "english"
