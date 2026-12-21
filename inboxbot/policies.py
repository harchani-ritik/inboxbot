"""Custom routing rules, stored in config/policies.json and editable from the UI.

Rules are checked top to bottom and the first match wins, so put the riskiest
rules (safety, fraud, legal) first. A rule can only route an email to a team or
ignore it; it can never send a reply.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .config import POLICIES_PATH

ACTIONS = ("route", "ignore")
TEAMS = (
    "SAFETY",
    "FRAUD_PREVENTION",
    "ESCALATIONS",
    "DISPATCH",
    "REFUNDS",
    "SERVICE_DESK",
    "ACCOUNTS",
    "SUPPORT_TEAM",
)


class PolicyError(ValueError):
    pass


@dataclass(frozen=True)
class Policy:
    id: str
    name: str
    keywords: tuple[str, ...]
    action: str
    team: str | None
    enabled: bool = True

    def match(self, text: str) -> str | None:
        """Return the first keyword found at the start of a word, or None."""
        for keyword in self.keywords:
            if re.search(r"(?<!\w)" + re.escape(keyword), text, re.IGNORECASE):
                return keyword
        return None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["keywords"] = list(self.keywords)
        return data


def parse_policies(raw: Any) -> list[Policy]:
    if not isinstance(raw, list):
        raise PolicyError("Policies must be a list.")
    policies: list[Policy] = []
    seen: set[str] = set()
    for index, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            raise PolicyError(f"Rule {index} must be an object.")
        name = str(item.get("name", "")).strip()
        policy_id = str(item.get("id") or _slug(name)).strip()
        keywords = tuple(k.strip() for k in item.get("keywords", []) if isinstance(k, str) and k.strip())
        action = item.get("action")
        team = item.get("team") or None

        if not name:
            raise PolicyError(f"Rule {index} needs a name.")
        if policy_id in seen:
            raise PolicyError(f'Two rules share the id "{policy_id}".')
        if not keywords:
            raise PolicyError(f'Rule "{name}" needs at least one keyword.')
        if action not in ACTIONS:
            raise PolicyError(f'Rule "{name}" has an unknown action "{action}".')
        if action == "route" and team not in TEAMS:
            raise PolicyError(f'Rule "{name}" must route to one of: {", ".join(TEAMS)}.')

        seen.add(policy_id)
        policies.append(
            Policy(
                id=policy_id,
                name=name,
                keywords=keywords,
                action=action,
                team=team if action == "route" else None,
                enabled=bool(item.get("enabled", True)),
            )
        )
    return policies


def load_policies(path: Path = POLICIES_PATH) -> list[Policy]:
    return parse_policies(json.loads(path.read_text()))


def save_policies(raw: Any, path: Path = POLICIES_PATH) -> list[Policy]:
    """Validate first, then write. A bad edit never reaches disk."""
    policies = parse_policies(raw)
    path.write_text(json.dumps([p.to_dict() for p in policies], indent=2, ensure_ascii=False) + "\n")
    return policies


def first_match(policies: list[Policy], text: str) -> tuple[Policy, str] | None:
    for policy in policies:
        if not policy.enabled:
            continue
        keyword = policy.match(text)
        if keyword:
            return policy, keyword
    return None


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
