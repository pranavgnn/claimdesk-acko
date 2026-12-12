"""Pure claim adjudication rules.

Implements the policy rules (Part A) and the triage/flag/notification
playbook (Part B) as side-effect-free functions so they can be tested
without a database or an HTTP server.

Every money value is computed with :class:`~decimal.Decimal` and rounded
half-up to whole rupees.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Iterable, Mapping, Sequence

APPROVED_STATUSES = frozenset({"FAST_TRACK_APPROVED", "APPROVED", "SETTLED"})
CLOSED_STATUSES = frozenset({"REJECTED", "AUTO_CLOSED"})

# Outcomes that end the claim. Nothing changes after these, by customer or ops.
TERMINAL_STATUSES = frozenset({"SETTLED", "REJECTED", "AUTO_CLOSED", "WITHDRAWN"})

CLAIM_TYPES = ("accident", "fire", "theft", "flood", "glass")

REQUIRED_DOCUMENTS: dict[str, tuple[str, ...]] = {
    "accident": ("RC", "DRIVING_LICENCE", "REPAIR_ESTIMATE", "PHOTOS"),
    "fire": ("RC", "PHOTOS", "REPAIR_ESTIMATE"),
    "theft": ("RC", "DRIVING_LICENCE", "FIR", "BOTH_KEYS"),
    "flood": ("RC", "PHOTOS", "REPAIR_ESTIMATE"),
    "glass": ("RC", "PHOTOS", "REPAIR_ESTIMATE"),
}

# "Flood" is the canonical bucket for water damage and other natural
# calamities, so both share one checklist and one set of payout rules.
CLAIM_TYPE_ALIASES: dict[str, str] = {
    "ACCIDENT": "accident",
    "COLLISION": "accident",
    "FIRE": "fire",
    "FIRE_DAMAGE": "fire",
    "SELF_IGNITION": "fire",
    "THEFT": "theft",
    "STOLEN": "theft",
    "VEHICLE_THEFT": "theft",
    "FLOOD": "flood",
    "FLOODING": "flood",
    "WATER_DAMAGE": "flood",
    "INUNDATION": "flood",
    "NATURAL_CALAMITY": "flood",
    "NATURAL_CALAMITIES": "flood",
    "OTHER_NATURAL_CALAMITY": "flood",
    "OTHER_NATURAL_CALAMITIES": "flood",
    "CALAMITY": "flood",
    "CYCLONE": "flood",
    "STORM": "flood",
    "EARTHQUAKE": "flood",
    "LANDSLIDE": "flood",
    "HAIL": "flood",
    "GLASS": "glass",
    "BROKEN_GLASS": "glass",
    "GLASS_BREAKAGE": "glass",
    "WINDSHIELD": "glass",
    "WINDSCREEN": "glass",
}

ALLOWED_DOCUMENTS = frozenset(
    {
        "RC",
        "DRIVING_LICENCE",
        "REPAIR_ESTIMATE",
        "PHOTOS",
        "FIR",
        "BOTH_KEYS",
        "KEY_MISPLACEMENT",
    }
)

ZERO = Decimal("0")
ONE = Decimal("1")
DEDUCTIBLE = Decimal("1000")
HIGH_VALUE_THRESHOLD = 100_000
FAST_TRACK_LIMIT = 25_000
TOTAL_LOSS_RATIO = Decimal("0.75")
EARLY_CLAIM_DAYS = 15
LATE_INTIMATION_DAYS = 7
DUPLICATE_WINDOW_DAYS = 3

EXCLUDED_CAUSES = frozenset(
    {"mechanical_breakdown", "electrical_breakdown", "wear_and_tear"}
)


def normalize_code(value: str) -> str:
    """Normalise document codes and enum-like values to UPPER_SNAKE_CASE."""

    return "_".join(str(value).strip().upper().replace("-", " ").split())


def normalize_part_type(value: str) -> str:
    return normalize_code(value).lower()


def normalize_claim_type(value: str) -> str:
    """Map a filed claim type (or a synonym) to its canonical value.

    Raises:
        ValueError: when the type is not one of :data:`CLAIM_TYPES` or a
            recognised synonym such as ``natural calamity`` or ``broken glass``.
    """

    canonical = CLAIM_TYPE_ALIASES.get(normalize_code(value))
    if canonical is None:
        raise ValueError(f"Unknown claim type {value!r}.")
    return canonical


def is_terminal_status(status: str) -> bool:
    """A terminal claim is read-only: settled, rejected, closed, or withdrawn."""

    return status in TERMINAL_STATUSES


def normalize_documents(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        code = normalize_code(value)
        if code and code not in seen:
            seen.add(code)
            result.append(code)
    return result


def round_inr(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def full_months(first_registration: date, incident: date) -> int:
    """Completed months between two dates (day-of-month must be reached)."""

    months = (incident.year - first_registration.year) * 12 + (
        incident.month - first_registration.month
    )
    if incident.day < first_registration.day:
        months -= 1
    return max(0, months)


def metal_depreciation(months: int) -> Decimal:
    if months <= 6:
        return ZERO
    if months <= 12:
        return Decimal("0.05")
    if months <= 24:
        return Decimal("0.10")
    if months <= 36:
        return Decimal("0.15")
    if months <= 48:
        return Decimal("0.25")
    if months <= 60:
        return Decimal("0.35")
    return Decimal("0.40")


def depreciation(part_type: str, months: int) -> Decimal:
    part = normalize_part_type(part_type)
    if part in {"plastic", "rubber"}:
        return Decimal("0.50")
    if part in {"fibreglass", "fiberglass", "fibre_glass"}:
        return Decimal("0.30")
    if part == "glass":
        return ZERO
    if part == "paint":
        return Decimal("0.25")
    if part == "labour":
        return ZERO
    if part == "metal":
        return metal_depreciation(months)
    return ZERO


def ncb_stake_inr(policy: Mapping[str, Any]) -> int:
    percent = Decimal(str(policy["ncb_percent"]))
    premium = Decimal(str(policy["base_od_premium_inr"]))
    return round_inr(percent * premium / Decimal("100"))


def is_excluded(declarations: Mapping[str, Any]) -> bool:
    cause = normalize_code(str(declarations.get("cause") or "")).lower()
    return (
        not bool(declarations.get("driver_had_valid_licence", True))
        or bool(declarations.get("alcohol_involved", False))
        or bool(declarations.get("commercial_use", False))
        or cause in EXCLUDED_CAUSES
    )


def key_was_misplaced(
    claim_type: str,
    documents: Sequence[str],
    declarations: Mapping[str, Any],
) -> bool:
    if claim_type != "theft":
        return False
    normalised = {normalize_code(document) for document in documents}
    return bool(declarations.get("key_misplaced")) or "KEY_MISPLACEMENT" in normalised


def missing_documents_for(
    claim_type: str,
    documents: Sequence[str],
    declarations: Mapping[str, Any] | None = None,
) -> list[str]:
    declarations = declarations or {}
    required = set(REQUIRED_DOCUMENTS[claim_type])
    normalised = {normalize_code(document) for document in documents}
    if key_was_misplaced(claim_type, documents, declarations):
        required.discard("BOTH_KEYS")
    return sorted(required - normalised)


def count_prior_approved(
    policy: Mapping[str, Any],
    claims: Sequence[Mapping[str, Any]],
    claim_id: str | None,
) -> int:
    """Approved claims in the same policy year, excluding the current claim."""

    start = _as_date(policy["start_date"])
    end = _as_date(policy["end_date"])
    count = 0
    for claim in claims:
        if claim_id is not None and claim.get("claim_id") == claim_id:
            continue
        if claim.get("policy_no") and claim["policy_no"] != policy["policy_no"]:
            continue
        if claim.get("status") not in APPROVED_STATUSES:
            continue
        incident = _as_date(claim["incident_date"])
        if start <= incident <= end:
            count += 1
    return count


def has_duplicate(
    claims: Sequence[Mapping[str, Any]],
    claim_id: str | None,
    incident_date: date,
    policy_no: str | None = None,
) -> bool:
    for claim in claims:
        if claim_id is not None and claim.get("claim_id") == claim_id:
            continue
        if policy_no is not None and claim.get("policy_no") not in (None, policy_no):
            continue
        if claim.get("status") in CLOSED_STATUSES:
            continue
        other = _as_date(claim["incident_date"])
        if abs((other - incident_date).days) <= DUPLICATE_WINDOW_DAYS:
            return True
    return False


@dataclass(frozen=True)
class AdjudicationResult:
    status: str
    flags: list[str]
    estimated_payable_inr: int
    customer_pays_inr: int
    missing_documents: list[str]
    notifications: list[str]
    ncb_stake_inr: int
    gross_estimate_inr: int
    months_old: int


def adjudicate(
    policy: Mapping[str, Any],
    claim: Mapping[str, Any],
    *,
    prior_approved: int,
    network_garage: bool,
    duplicate_exists: bool,
    ncb_confirmed: bool = False,
) -> AdjudicationResult:
    """Run B2 flags, Part A payout, and B3 triage for one claim."""

    claim_type = str(claim["claim_type"]).lower()
    incident = _as_date(claim["incident_date"])
    reported_at = _as_datetime(claim["reported_at"])
    declarations = claim.get("declarations") or {}
    documents = normalize_documents(claim.get("documents_submitted") or [])
    estimate = claim.get("estimate") or []

    start = _as_date(policy["start_date"])
    end = _as_date(policy["end_date"])
    idv = int(policy["idv_inr"])
    active = start <= incident <= end
    excluded = is_excluded(declarations)
    months = full_months(_as_date(policy["vehicle"]["first_registration_date"]), incident)

    gross = sum((Decimal(str(line["amount_inr"])) for line in estimate), ZERO)
    zero_dep_addon = bool(policy.get("zero_dep_addon"))
    zero_dep_exhausted = zero_dep_addon and prior_approved >= 2
    zero_dep_active = zero_dep_addon and not zero_dep_exhausted

    if claim_type == "theft":
        payout = max(0, idv - int(DEDUCTIBLE))
    else:
        depreciated = ZERO
        for line in estimate:
            rate = ZERO if zero_dep_active else depreciation(
                str(line["part_type"]), months
            )
            depreciated += Decimal(str(line["amount_inr"])) * (ONE - rate)
        capped = min(Decimal(idv), depreciated - DEDUCTIBLE)
        payout = round_inr(max(ZERO, capped))

    if not active or excluded:
        payout = 0

    basis = Decimal(idv) if claim_type == "theft" else gross
    customer_pays = round_inr(max(ZERO, basis - Decimal(payout)))

    early = 0 <= (incident - start).days < EARLY_CLAIM_DAYS
    late = (reported_at.date() - incident).days > LATE_INTIMATION_DAYS
    total_loss = claim_type != "theft" and gross > TOTAL_LOSS_RATIO * Decimal(idv)
    high_value = payout > HIGH_VALUE_THRESHOLD
    missing = missing_documents_for(claim_type, documents, declarations)
    stake = ncb_stake_inr(policy)
    misplaced_key = key_was_misplaced(claim_type, documents, declarations)

    flags: list[str] = []
    if not active:
        flags.append("POLICY_INACTIVE")
    if excluded:
        flags.append("EXCLUSION")
    if early:
        flags.append("EARLY_CLAIM")
    if late:
        flags.append("LATE_INTIMATION")
    if duplicate_exists:
        flags.append("DUPLICATE_SUSPECTED")
    if total_loss:
        flags.append("TOTAL_LOSS_CANDIDATE")
    if high_value:
        flags.append("HIGH_VALUE")
    if zero_dep_exhausted:
        flags.append("ZERO_DEP_EXHAUSTED")
    if misplaced_key:
        flags.append("KEY_MISPLACEMENT")

    if not active or excluded:
        status = "REJECT_RECOMMENDED"
    elif missing:
        status = "DOCS_PENDING"
    elif claim_type == "theft" or total_loss or high_value:
        status = "SENIOR_REVIEW"
    elif early or late or duplicate_exists:
        status = "MANUAL_REVIEW"
    elif stake > 0 and payout < stake and not ncb_confirmed:
        status = "CUSTOMER_CONFIRMATION_PENDING"
        flags.append("NCB_ADVISORY")
    elif payout <= FAST_TRACK_LIMIT and network_garage:
        status = "FAST_TRACK_APPROVED"
    else:
        status = "MANUAL_REVIEW"

    notifications = ["ACK"]
    if status == "DOCS_PENDING":
        notifications.append("DOCS_MISSING")
    elif status == "FAST_TRACK_APPROVED":
        notifications.append("APPROVED")
    elif status == "CUSTOMER_CONFIRMATION_PENDING":
        notifications.append("NCB_ADVISORY")

    return AdjudicationResult(
        status=status,
        flags=flags,
        estimated_payable_inr=payout,
        customer_pays_inr=customer_pays,
        missing_documents=missing,
        notifications=notifications,
        ncb_stake_inr=stake,
        gross_estimate_inr=round_inr(gross),
        months_old=months,
    )


def _as_date(value: date | datetime | str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _as_datetime(value: datetime | str) -> datetime:
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value))
