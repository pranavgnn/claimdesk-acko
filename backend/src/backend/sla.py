"""SLA evaluation (Part B5).

The evaluator is pure: it returns the actions that should happen for a
given ``now``. The service layer persists the side effects.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Iterable, Mapping

REMINDER_INTERVAL = timedelta(hours=72)
AUTO_CLOSE_AFTER = timedelta(days=15)
BREACH_AFTER = timedelta(hours=48)
MAX_REMINDERS = 3


@dataclass(frozen=True)
class SlaAction:
    claim_id: str
    action: str


def evaluate_sla(
    claims: Iterable[Mapping[str, Any]], now: datetime
) -> list[SlaAction]:
    """Evaluate S1-S3 for every claim, in stable claim-id order."""

    actions: list[SlaAction] = []
    for claim in sorted(claims, key=lambda item: str(item["claim_id"])):
        status = claim["status"]
        if status == "DOCS_PENDING":
            reminders = int(claim.get("reminders_sent") or 0)
            if reminders < MAX_REMINDERS:
                baseline = claim.get("last_reminder_at") or claim["status_updated_at"]
                if now - baseline >= REMINDER_INTERVAL:
                    actions.append(SlaAction(claim["claim_id"], "REMINDER_SENT"))
            elif now - claim["status_updated_at"] >= AUTO_CLOSE_AFTER:
                actions.append(SlaAction(claim["claim_id"], "AUTO_CLOSED"))
        elif status in {"MANUAL_REVIEW", "SENIOR_REVIEW"}:
            if now - claim["status_updated_at"] > BREACH_AFTER:
                actions.append(SlaAction(claim["claim_id"], "SLA_BREACH"))
    return actions
