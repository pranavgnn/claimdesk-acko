"""Table-driven tests for the pure adjudication engine."""

from __future__ import annotations

import json
from datetime import date, datetime

import pytest

from backend.adjudication import (
    CLAIM_TYPES,
    REQUIRED_DOCUMENTS,
    adjudicate,
    count_prior_approved,
    depreciation,
    full_months,
    has_duplicate,
    is_terminal_status,
    metal_depreciation,
    missing_documents_for,
    ncb_stake_inr,
    normalize_claim_type,
    normalize_documents,
    normalize_part_type,
)
from backend.config import DATA_DIR

DATA = DATA_DIR


def _load(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def _policy(raw: dict) -> dict:
    return {
        **raw,
        "start_date": date.fromisoformat(raw["start_date"]),
        "end_date": date.fromisoformat(raw["end_date"]),
        "vehicle": {
            **raw["vehicle"],
            "first_registration_date": date.fromisoformat(
                raw["vehicle"]["first_registration_date"]
            ),
        },
    }


def _claim(raw: dict) -> dict:
    return {
        "claim_type": raw["claim_type"],
        "incident_date": date.fromisoformat(raw["incident_date"]),
        "reported_at": datetime.fromisoformat(raw["reported_at"]),
        "garage_id": raw.get("garage_id"),
        "documents_submitted": normalize_documents(
            raw.get("documents_submitted", [])
        ),
        "declarations": raw.get("declarations", {}),
        "estimate": [
            {
                "item": line["item"],
                "part_type": normalize_part_type(line["part_type"]),
                "amount_inr": line["amount_inr"],
            }
            for line in raw.get("estimate", [])
        ],
    }


def _corpus(raw_claims: list[dict]) -> list[dict]:
    return [
        {
            "claim_id": claim["claim_id"],
            "policy_no": claim["policy_no"],
            "incident_date": date.fromisoformat(claim["incident_date"]),
            "status": claim["status"],
        }
        for claim in raw_claims
    ]


POLICIES = {
    raw["policy_no"]: _policy(raw) for raw in _load("policies.json")["policies"]
}
GARAGES = {raw["garage_id"]: raw for raw in _load("garages.json")["garages"]}
SEED_CLAIMS = _load("seed_claims.json")["claims"]
SEED_CORPUS = _corpus(SEED_CLAIMS)
PRACTICE_CLAIMS = _load("practice_claims.json")["claims"]
PRACTICE_EXPECTED = {
    expected["claim_id"]: expected
    for expected in _load("practice_expected.json")["expected"]
}


@pytest.mark.parametrize(
    "claim", PRACTICE_CLAIMS, ids=[claim["claim_id"] for claim in PRACTICE_CLAIMS]
)
def test_practice_claims_match_expected(claim: dict) -> None:
    policy = POLICIES[claim["policy_no"]]
    garage = GARAGES.get(claim.get("garage_id") or "")
    result = adjudicate(
        policy,
        _claim(claim),
        prior_approved=count_prior_approved(
            policy, SEED_CORPUS, claim["claim_id"]
        ),
        network_garage=bool(garage and garage["network"]),
        duplicate_exists=has_duplicate(
            SEED_CORPUS,
            claim["claim_id"],
            date.fromisoformat(claim["incident_date"]),
            policy["policy_no"],
        ),
    )
    expected = PRACTICE_EXPECTED[claim["claim_id"]]
    assert result.status == expected["status"]
    assert sorted(result.flags) == sorted(expected["flags"])
    assert result.estimated_payable_inr == expected["estimated_payable_inr"]
    assert sorted(result.missing_documents) == sorted(
        expected["missing_documents"]
    )
    assert result.notifications == expected["notifications"]


@pytest.mark.parametrize("claim", SEED_CLAIMS, ids=[c["claim_id"] for c in SEED_CLAIMS])
def test_seed_approved_amounts_match_engine(claim: dict) -> None:
    policy = POLICIES[claim["policy_no"]]
    garage = GARAGES.get(claim.get("garage_id") or "")
    result = adjudicate(
        policy,
        _claim(claim),
        prior_approved=count_prior_approved(
            policy, SEED_CORPUS, claim["claim_id"]
        ),
        network_garage=bool(garage and garage["network"]),
        duplicate_exists=has_duplicate(
            SEED_CORPUS,
            claim["claim_id"],
            date.fromisoformat(claim["incident_date"]),
            policy["policy_no"],
        ),
    )
    if claim.get("approved_amount_inr") is not None:
        assert result.estimated_payable_inr == claim["approved_amount_inr"]


@pytest.mark.parametrize(
    ("months", "rate"),
    [
        (0, "0"),
        (6, "0"),
        (7, "0.05"),
        (12, "0.05"),
        (13, "0.10"),
        (24, "0.10"),
        (25, "0.15"),
        (36, "0.15"),
        (37, "0.25"),
        (48, "0.25"),
        (49, "0.35"),
        (60, "0.35"),
        (61, "0.40"),
    ],
)
def test_metal_depreciation_bands(months: int, rate: str) -> None:
    from decimal import Decimal

    assert metal_depreciation(months) == Decimal(rate)


@pytest.mark.parametrize(
    ("part", "rate"),
    [
        ("plastic", "0.50"),
        ("rubber", "0.50"),
        ("fibreglass", "0.30"),
        ("glass", "0"),
        ("paint", "0.25"),
        ("labour", "0"),
        ("unknown", "0"),
    ],
)
def test_non_metal_depreciation(part: str, rate: str) -> None:
    from decimal import Decimal

    assert depreciation(part, 30) == Decimal(rate)


def test_full_months_requires_day_of_month() -> None:
    assert full_months(date(2024, 1, 31), date(2024, 2, 29)) == 0
    assert full_months(date(2024, 1, 15), date(2024, 2, 15)) == 1
    assert full_months(date(2024, 1, 15), date(2024, 2, 14)) == 0
    assert full_months(date(2023, 12, 31), date(2024, 1, 31)) == 1


def _base_policy(**overrides) -> dict:
    policy = {
        "policy_no": "MP-TEST",
        "holder_first_name": "Test",
        "city": "Bengaluru",
        "vehicle": {
            "make_model": "Test",
            "reg_no": "KA-01-XX-0001",
            "first_registration_date": date(2025, 5, 1),
        },
        "idv_inr": 500_000,
        "start_date": date(2026, 1, 1),
        "end_date": date(2026, 12, 31),
        "zero_dep_addon": False,
        "ncb_percent": 0,
        "base_od_premium_inr": 10_000,
    }
    policy.update(overrides)
    return policy


def _base_claim(**overrides) -> dict:
    claim = {
        "claim_type": "accident",
        "incident_date": date(2026, 6, 1),
        "reported_at": datetime(2026, 6, 1, 10, 0),
        "garage_id": "G-01",
        "documents_submitted": [
            "RC",
            "DRIVING_LICENCE",
            "REPAIR_ESTIMATE",
            "PHOTOS",
        ],
        "declarations": {
            "driver_had_valid_licence": True,
            "alcohol_involved": False,
            "commercial_use": False,
            "cause": "collision",
        },
        "estimate": [
            {"item": "Door", "part_type": "metal", "amount_inr": 10_000}
        ],
    }
    claim.update(overrides)
    return claim


def _run(
    policy: dict | None = None,
    claim: dict | None = None,
    *,
    prior: int = 0,
    network: bool = True,
    duplicate: bool = False,
    ncb_confirmed: bool = False,
):
    return adjudicate(
        policy or _base_policy(),
        claim or _base_claim(),
        prior_approved=prior,
        network_garage=network,
        duplicate_exists=duplicate,
        ncb_confirmed=ncb_confirmed,
    )


def test_zero_dep_waives_depreciation_for_first_two_approved_claims() -> None:
    policy = _base_policy(zero_dep_addon=True)
    # 13 months old -> 10% metal depreciation, waived by zero-dep.
    assert _run(policy, prior=0).estimated_payable_inr == 9_000
    assert _run(policy, prior=1).estimated_payable_inr == 9_000
    exhausted = _run(policy, prior=2)
    assert exhausted.estimated_payable_inr == 8_000
    assert "ZERO_DEP_EXHAUSTED" in exhausted.flags


def test_payout_is_capped_at_idv() -> None:
    result = _run(
        _base_policy(zero_dep_addon=True, idv_inr=5_000),
    )
    assert result.estimated_payable_inr == 5_000


def test_theft_pays_idv_minus_deductible_and_ignores_estimate() -> None:
    result = _run(
        _base_policy(idv_inr=500_000),
        _base_claim(
            claim_type="theft",
            documents_submitted=["RC", "DRIVING_LICENCE", "FIR", "BOTH_KEYS"],
            estimate=[{"item": "Vehicle", "part_type": "total", "amount_inr": 1}],
        ),
    )
    assert result.status == "SENIOR_REVIEW"
    assert result.estimated_payable_inr == 499_000
    assert "HIGH_VALUE" in result.flags


def test_exclusion_zeroes_payout_and_skips_customer_rejection_message() -> None:
    result = _run(
        claim=_base_claim(
            declarations={
                "driver_had_valid_licence": True,
                "alcohol_involved": False,
                "commercial_use": False,
                "cause": "mechanical_breakdown",
            }
        )
    )
    assert result.status == "REJECT_RECOMMENDED"
    assert result.estimated_payable_inr == 0
    assert result.flags == ["EXCLUSION"]
    assert result.notifications == ["ACK"]


def test_inactive_policy_wins_first() -> None:
    result = _run(
        _base_policy(start_date=date(2026, 7, 1)),
    )
    assert result.status == "REJECT_RECOMMENDED"
    assert result.flags == ["POLICY_INACTIVE"]
    assert result.estimated_payable_inr == 0


def test_missing_documents_beat_other_triage_rules() -> None:
    result = _run(
        claim=_base_claim(documents_submitted=["RC"]),
    )
    assert result.status == "DOCS_PENDING"
    assert result.missing_documents == [
        "DRIVING_LICENCE",
        "PHOTOS",
        "REPAIR_ESTIMATE",
    ]
    assert result.notifications == ["ACK", "DOCS_MISSING"]


def test_early_late_and_duplicate_route_to_manual_review() -> None:
    early = _run(
        _base_policy(start_date=date(2026, 5, 25)),
    )
    assert early.status == "MANUAL_REVIEW"
    assert "EARLY_CLAIM" in early.flags

    late = _run(
        claim=_base_claim(reported_at=datetime(2026, 6, 9, 10, 0)),
    )
    assert late.status == "MANUAL_REVIEW"
    assert "LATE_INTIMATION" in late.flags

    duplicate = _run(duplicate=True)
    assert duplicate.status == "MANUAL_REVIEW"
    assert "DUPLICATE_SUSPECTED" in duplicate.flags


def test_total_loss_and_high_value_route_to_senior_review() -> None:
    total_loss = _run(
        _base_policy(idv_inr=10_000),
        _base_claim(
            estimate=[{"item": "Car", "part_type": "metal", "amount_inr": 8_000}]
        ),
    )
    assert total_loss.status == "SENIOR_REVIEW"
    assert "TOTAL_LOSS_CANDIDATE" in total_loss.flags

    high_value = _run(
        _base_policy(idv_inr=500_000),
        _base_claim(
            estimate=[{"item": "Car", "part_type": "metal", "amount_inr": 130_000}]
        ),
    )
    assert high_value.status == "SENIOR_REVIEW"
    assert "HIGH_VALUE" in high_value.flags


def test_ncb_advisory_and_confirmation_path() -> None:
    policy = _base_policy(
        zero_dep_addon=True,
        ncb_percent=20,
        base_od_premium_inr=10_000,
    )
    claim = _base_claim(
        estimate=[{"item": "Door", "part_type": "metal", "amount_inr": 2_500}]
    )
    result = _run(policy, claim)
    assert ncb_stake_inr(policy) == 2_000
    assert result.estimated_payable_inr == 1_500
    assert result.status == "CUSTOMER_CONFIRMATION_PENDING"
    assert "NCB_ADVISORY" in result.flags
    assert result.notifications == ["ACK", "NCB_ADVISORY"]

    confirmed = _run(policy, claim, ncb_confirmed=True)
    assert confirmed.status == "FAST_TRACK_APPROVED"
    assert "NCB_ADVISORY" not in confirmed.flags


def test_key_misplacement_replaces_both_keys_for_theft() -> None:
    claim = _base_claim(
        claim_type="theft",
        documents_submitted=["RC", "DRIVING_LICENCE", "FIR", "KEY_MISPLACEMENT"],
        declarations={
            "driver_had_valid_licence": True,
            "alcohol_involved": False,
            "commercial_use": False,
            "cause": "collision",
            "key_misplaced": True,
            "key_misplacement_note": "Lost at the market on Friday.",
        },
        estimate=[],
    )
    assert missing_documents_for(
        "theft", claim["documents_submitted"], claim["declarations"]
    ) == []
    result = _run(claim=claim)
    assert result.status == "SENIOR_REVIEW"
    assert "KEY_MISPLACEMENT" in result.flags


def test_notification_order_is_ack_first() -> None:
    result = _run(
        _base_policy(zero_dep_addon=True),
        _base_claim(
            estimate=[{"item": "Door", "part_type": "metal", "amount_inr": 2_000}]
        ),
    )
    assert result.notifications[0] == "ACK"


@pytest.mark.parametrize(
    ("raw", "canonical"),
    [
        ("accident", "accident"),
        ("Accident", "accident"),
        ("collision", "accident"),
        ("fire", "fire"),
        ("Fire Damage", "fire"),
        ("theft", "theft"),
        ("vehicle theft", "theft"),
        ("flood", "flood"),
        ("flooding", "flood"),
        ("natural calamity", "flood"),
        ("Other Natural Calamities", "flood"),
        ("cyclone", "flood"),
        ("earthquake", "flood"),
        ("glass", "glass"),
        ("broken glass", "glass"),
        ("Glass-Breakage", "glass"),
        ("windscreen", "glass"),
    ],
)
def test_normalize_claim_type_accepts_aliases(raw: str, canonical: str) -> None:
    assert normalize_claim_type(raw) == canonical


@pytest.mark.parametrize("raw", ["", "meteor strike", "engine failure", "own damage"])
def test_normalize_claim_type_rejects_unknown_types(raw: str) -> None:
    with pytest.raises(ValueError):
        normalize_claim_type(raw)


@pytest.mark.parametrize("claim_type", CLAIM_TYPES)
def test_every_claim_type_has_a_document_checklist(claim_type: str) -> None:
    assert REQUIRED_DOCUMENTS[claim_type]


def test_fire_uses_the_calamity_checklist() -> None:
    assert missing_documents_for("fire", ["RC"]) == ["PHOTOS", "REPAIR_ESTIMATE"]
    assert (
        missing_documents_for("fire", ["RC", "PHOTOS", "REPAIR_ESTIMATE"]) == []
    )


def test_fire_pays_like_other_own_damage_claims() -> None:
    result = _run(
        claim=_base_claim(
            claim_type="fire",
            documents_submitted=["RC", "PHOTOS", "REPAIR_ESTIMATE"],
        )
    )
    # 13 months of metal depreciation (10%) on ₹10,000, minus the ₹1,000 excess.
    assert result.estimated_payable_inr == 8_000
    assert "TOTAL_LOSS_CANDIDATE" not in result.flags


@pytest.mark.parametrize(
    ("status", "terminal"),
    [
        ("SETTLED", True),
        ("REJECTED", True),
        ("AUTO_CLOSED", True),
        ("WITHDRAWN", True),
        ("APPROVED", False),
        ("FAST_TRACK_APPROVED", False),
        ("DOCS_PENDING", False),
        ("MANUAL_REVIEW", False),
        ("SENIOR_REVIEW", False),
        ("CUSTOMER_CONFIRMATION_PENDING", False),
    ],
)
def test_terminal_statuses_are_read_only(status: str, terminal: bool) -> None:
    assert is_terminal_status(status) is terminal
