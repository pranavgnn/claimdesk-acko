"""Tests for the Part B5 SLA evaluator."""

from __future__ import annotations

import json
from datetime import datetime, timedelta

import pytest

from backend.config import DATA_DIR
from backend.sla import evaluate_sla

SEED = json.loads((DATA_DIR / "seed_claims.json").read_text(encoding="utf-8"))[
    "claims"
]


def _seed_candidates() -> list[dict]:
    return [
        {
            "claim_id": claim["claim_id"],
            "status": claim["status"],
            "reminders_sent": claim.get("reminders_sent", 0),
            "last_reminder_at": (
                datetime.fromisoformat(claim["last_reminder_at"])
                if claim.get("last_reminder_at")
                else None
            ),
            "status_updated_at": datetime.fromisoformat(claim["status_updated_at"]),
        }
        for claim in SEED
        if claim["status"] in {"DOCS_PENDING", "MANUAL_REVIEW", "SENIOR_REVIEW"}
    ]


def test_seed_sla_actions_at_known_now() -> None:
    now = datetime(2026, 12, 12, 18, 0)
    actions = evaluate_sla(_seed_candidates(), now)
    assert [(action.claim_id, action.action) for action in actions] == [
        ("CL-0111", "REMINDER_SENT"),
        ("CL-0113", "AUTO_CLOSED"),
        ("CL-0115", "SLA_BREACH"),
    ]


def _candidate(**overrides) -> dict:
    base = {
        "claim_id": "CL-TEST",
        "status": "DOCS_PENDING",
        "reminders_sent": 0,
        "last_reminder_at": None,
        "status_updated_at": datetime(2026, 12, 12, 12, 0),
    }
    base.update(overrides)
    return base


NOW = datetime(2026, 12, 12, 18, 0)


def test_reminder_needs_at_least_72_hours() -> None:
    at_72 = _candidate(status_updated_at=NOW - timedelta(hours=72))
    assert [a.action for a in evaluate_sla([at_72], NOW)] == ["REMINDER_SENT"]

    just_under = _candidate(
        status_updated_at=NOW - timedelta(hours=71, minutes=59, seconds=59)
    )
    assert evaluate_sla([just_under], NOW) == []


def test_last_reminder_is_the_reminder_baseline() -> None:
    old_reminder = _candidate(
        reminders_sent=2,
        last_reminder_at=NOW - timedelta(hours=72),
        status_updated_at=NOW - timedelta(days=10),
    )
    assert [a.action for a in evaluate_sla([old_reminder], NOW)] == [
        "REMINDER_SENT"
    ]


def test_three_reminders_auto_close_only_after_15_days() -> None:
    at_15 = _candidate(
        reminders_sent=3,
        status_updated_at=NOW - timedelta(days=15),
        last_reminder_at=NOW - timedelta(days=20),
    )
    assert [a.action for a in evaluate_sla([at_15], NOW)] == ["AUTO_CLOSED"]

    just_under = _candidate(
        reminders_sent=3,
        status_updated_at=NOW - timedelta(days=15) + timedelta(seconds=1),
        last_reminder_at=NOW - timedelta(days=20),
    )
    assert evaluate_sla([just_under], NOW) == []


def test_review_breach_is_strictly_more_than_48_hours() -> None:
    at_48 = _candidate(
        status="MANUAL_REVIEW",
        status_updated_at=NOW - timedelta(hours=48),
    )
    assert evaluate_sla([at_48], NOW) == []

    just_over = _candidate(
        status="SENIOR_REVIEW",
        status_updated_at=NOW - timedelta(hours=48, seconds=1),
    )
    assert [a.action for a in evaluate_sla([just_over], NOW)] == ["SLA_BREACH"]


@pytest.mark.parametrize("status", ["FAST_TRACK_APPROVED", "APPROVED", "SETTLED"])
def test_approved_claims_are_not_sla_candidates(status: str) -> None:
    candidate = _candidate(
        status=status,
        status_updated_at=NOW - timedelta(days=30),
    )
    assert evaluate_sla([candidate], NOW) == []
