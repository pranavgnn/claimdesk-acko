"""Customer-facing copy and notification payloads."""

from __future__ import annotations

from typing import Any, Mapping, Sequence


def format_inr(value: int | None) -> str:
    if value is None:
        return "₹0"
    return f"₹{int(value):,}"


def status_customer_summary(
    status: str,
    *,
    amount_inr: int | None = None,
    missing_documents: Sequence[str] | None = None,
) -> str | None:
    if status == "DOCS_PENDING":
        missing = ", ".join(missing_documents or []) or "documents"
        return f"We need the following documents to continue: {missing}."
    if status == "SENIOR_REVIEW":
        return "Your claim is with our senior claims team for review."
    if status == "MANUAL_REVIEW":
        return "Your claim is under review."
    if status == "CUSTOMER_CONFIRMATION_PENDING":
        return (
            "Please confirm whether you want to proceed. Using this claim may "
            "reduce your no-claim bonus at renewal."
        )
    if status in {"FAST_TRACK_APPROVED", "APPROVED"}:
        return f"Your claim has been approved for {format_inr(amount_inr)}."
    if status == "SETTLED":
        return f"Your claim has been settled for {format_inr(amount_inr)}."
    if status == "REJECTED":
        return "Your claim has been rejected after review."
    if status == "AUTO_CLOSED":
        return (
            "Your claim was closed because the requested documents were not received."
        )
    if status == "WITHDRAWN":
        return "Your claim was withdrawn."
    return None


def status_internal_summary(
    status: str,
    *,
    amount_inr: int | None = None,
    missing_documents: Sequence[str] | None = None,
) -> str:
    if status == "DOCS_PENDING":
        missing = ", ".join(missing_documents or []) or "documents"
        return f"Waiting on documents: {missing}."
    if status == "REJECT_RECOMMENDED":
        return "Rejection recommended by automated triage; awaiting a human decision."
    if status == "FAST_TRACK_APPROVED":
        return f"Fast-track approved for {format_inr(amount_inr)}."
    if status == "APPROVED":
        return f"Approved for {format_inr(amount_inr)}."
    if status == "SETTLED":
        return f"Settled for {format_inr(amount_inr)}."
    if status == "AUTO_CLOSED":
        return "Auto-closed after the document SLA expired."
    return f"Status set to {status}."


def notification_payload(
    template: str,
    *,
    result: Any | None = None,
    missing_documents: Sequence[str] | None = None,
) -> dict[str, object]:
    if template == "DOCS_MISSING":
        return {"missing_documents": list(missing_documents or [])}
    if template == "APPROVED" and result is not None:
        return {"amount_inr": result.estimated_payable_inr}
    if template == "NCB_ADVISORY" and result is not None:
        return {
            "payout_inr": result.estimated_payable_inr,
            "ncb_stake_inr": result.ncb_stake_inr,
        }
    return {}


def next_step_for(
    status: str,
    *,
    estimated_payable_inr: int,
    approved_amount_inr: int | None,
    missing_documents: Sequence[str],
    ncb_stake_inr: int,
    closure_reason: str | None = None,
) -> dict[str, str | None]:
    if status == "DOCS_PENDING":
        return {
            "title": "Documents needed",
            "detail": "Add: " + (", ".join(missing_documents) or "the requested documents"),
            "action": "ADD_DOCUMENTS",
        }
    if status == "CUSTOMER_CONFIRMATION_PENDING":
        return {
            "title": "Your decision is needed",
            "detail": (
                f"The estimated payout is {format_inr(estimated_payable_inr)}, but "
                f"claiming puts {format_inr(ncb_stake_inr)} of no-claim bonus at stake."
            ),
            "action": "NCB_DECISION",
        }
    if status in {"FAST_TRACK_APPROVED", "APPROVED"}:
        amount = approved_amount_inr or estimated_payable_inr
        return {
            "title": "Approved",
            "detail": f"Your claim is approved for {format_inr(amount)}.",
            "action": "NONE",
        }
    if status == "SETTLED":
        amount = approved_amount_inr or estimated_payable_inr
        return {
            "title": "Settled",
            "detail": f"Your claim has been settled for {format_inr(amount)}.",
            "action": "NONE",
        }
    if status in {"MANUAL_REVIEW", "SENIOR_REVIEW"}:
        return {
            "title": "Under review",
            "detail": "No action is needed from you right now.",
            "action": "NONE",
        }
    if status == "REJECT_RECOMMENDED":
        return {
            "title": "Under final review",
            "detail": "Our team is reviewing whether this claim can be paid.",
            "action": "NONE",
        }
    if status == "REJECTED":
        return {
            "title": "Not payable",
            "detail": "This claim could not be approved. Contact support if you need details.",
            "action": "NONE",
        }
    if status == "AUTO_CLOSED":
        return {
            "title": "Claim closed",
            "detail": (
                "The requested documents were not received in time. Contact support "
                "if you would like the claim reopened."
            ),
            "action": "NONE",
        }
    if status == "WITHDRAWN":
        return {
            "title": "Claim withdrawn",
            "detail": "You chose not to continue with this claim.",
            "action": "NONE",
        }
    return {
        "title": "Claim received",
        "detail": "We will update this page as your claim progresses.",
        "action": "NONE",
    }
