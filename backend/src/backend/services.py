"""Claim lifecycle orchestration: adjudication, audit trail, and SLA actions."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Mapping, Sequence

from psycopg import Connection

from . import repository as repo
from .adjudication import (
    AdjudicationResult,
    adjudicate,
    count_prior_approved,
    has_duplicate,
    is_terminal_status,
    normalize_claim_type,
    normalize_documents,
    normalize_part_type,
)
from .config import OPS_SELECTABLE_STATUSES, now_ist
from .messages import (
    next_step_for,
    notification_payload,
    status_customer_summary,
    status_internal_summary,
)
from .sla import evaluate_sla


class ServiceError(Exception):
    status_code = 400
    detail = "Request failed."

    def __init__(self, detail: str | None = None) -> None:
        if detail:
            self.detail = detail
        super().__init__(self.detail)


class NotFound(ServiceError):
    status_code = 404
    detail = "Not found."


class Conflict(ServiceError):
    status_code = 409
    detail = "This action is not allowed in the claim's current state."


class Invalid(ServiceError):
    status_code = 422
    detail = "Invalid request."


CUSTOMER_EVENT_TITLES = {
    "CLAIM_FILED": "Claim filed",
    "STATUS_CHANGED": "Status updated",
    "DOCUMENTS_UPDATED": "Documents updated",
    "NOTE": "Message from ClaimDesk",
    "REMINDER": "Document reminder",
    "NCB_DECISION": "Your decision",
}


def normalize_policy_no(value: str) -> str:
    return str(value).strip().upper()


def normalize_reg_no(value: str) -> str:
    return "".join(str(value).split()).upper()


def _policy_or_404(conn: Connection, policy_no: str) -> dict[str, Any]:
    policy = repo.get_policy(conn, normalize_policy_no(policy_no))
    if policy is None:
        raise NotFound(f"Policy {policy_no} not found.")
    return policy


def _claim_or_404(conn: Connection, claim_id: str) -> dict[str, Any]:
    claim = repo.get_claim(conn, claim_id)
    if claim is None:
        raise NotFound(f"Claim {claim_id} not found.")
    return claim


def _editable(claim: Mapping[str, Any]) -> None:
    """Reject any change to a closed claim. The audit trail stays readable."""

    if is_terminal_status(str(claim["status"])):
        state = str(claim["status"]).replace("_", " ").lower()
        raise Conflict(
            f"Claim {claim['claim_id']} is {state}; closed claims are read-only."
        )


def _effective_estimate(conn: Connection, claim_id: str) -> list[dict[str, Any]]:
    return repo.effective_estimate(repo.get_estimates(conn, claim_id))


def _payload_from_claim(
    claim: Mapping[str, Any], estimate: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    return {
        "claim_type": claim["claim_type"],
        "incident_date": claim["incident_date"],
        "reported_at": claim["reported_at"],
        "garage_id": claim["garage_id"],
        "documents_submitted": claim["documents_submitted"],
        "declarations": claim["declarations"],
        "estimate": [dict(line) for line in estimate],
    }


def adjudicate_claim(
    conn: Connection,
    policy: Mapping[str, Any],
    claim_payload: Mapping[str, Any],
    *,
    claim_id: str | None,
    ncb_confirmed: bool = False,
) -> AdjudicationResult:
    policy_claims = repo.get_policy_claims(conn, policy["policy_no"])
    garage_id = claim_payload.get("garage_id")
    garage = repo.get_garage(conn, garage_id) if garage_id else None
    return adjudicate(
        policy,
        claim_payload,
        prior_approved=count_prior_approved(policy, policy_claims, claim_id),
        network_garage=bool(garage and garage["network"]),
        duplicate_exists=has_duplicate(
            policy_claims,
            claim_id,
            claim_payload["incident_date"],
            policy["policy_no"],
        ),
        ncb_confirmed=ncb_confirmed,
    )


def _creation_response(claim: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "claim_id": claim["claim_id"],
        "status": claim["status"],
        "flags": list(claim["flags"]),
        "estimated_payable_inr": claim["estimated_payable_inr"],
        "missing_documents": list(claim["missing_documents"]),
        "notifications": list(claim["notifications"]),
        "customer_pays_inr": claim["customer_pays_inr"],
    }


def verify_policy(conn: Connection, policy_no: str, reg_no: str) -> dict[str, Any]:
    policy = repo.verify_policy(
        conn, normalize_policy_no(policy_no), normalize_reg_no(reg_no)
    )
    if policy is None:
        raise NotFound("Policy number and vehicle registration do not match.")
    return policy


def create_claim(
    conn: Connection,
    payload: Any,
    *,
    persist: bool = True,
) -> dict[str, Any]:
    policy = _policy_or_404(conn, payload.policy_no)
    try:
        claim_type = normalize_claim_type(payload.claim_type)
    except ValueError as exc:
        raise Invalid(str(exc)) from exc
    garage_id = None if claim_type == "theft" else payload.garage_id
    if garage_id and repo.get_garage(conn, garage_id) is None:
        raise Invalid(f"Garage {garage_id} not found.")

    declarations = payload.declarations.model_dump()
    documents = normalize_documents(payload.documents_submitted)
    if claim_type == "theft" and declarations.get("key_misplaced"):
        note = (declarations.get("key_misplacement_note") or "").strip()
        if not note:
            raise Invalid(
                "Describe when and where the key was misplaced before filing."
            )
        declarations["key_misplacement_note"] = note
        if "KEY_MISPLACEMENT" not in documents:
            documents.append("KEY_MISPLACEMENT")

    estimate = [
        {
            "item": line.item,
            "part_type": normalize_part_type(line.part_type),
            "amount_inr": line.amount_inr,
        }
        for line in payload.estimate
    ]

    if payload.claim_id and repo.claim_exists(conn, payload.claim_id):
        return _creation_response(_claim_or_404(conn, payload.claim_id))

    claim_id = payload.claim_id or repo.next_claim_id(conn)
    reported_at = payload.reported_at or now_ist()
    claim_payload = {
        "claim_type": claim_type,
        "incident_date": payload.incident_date,
        "reported_at": reported_at,
        "garage_id": garage_id,
        "documents_submitted": documents,
        "declarations": declarations,
        "estimate": estimate,
    }
    result = adjudicate_claim(
        conn, policy, claim_payload, claim_id=claim_id
    )

    claim = {
        "claim_id": claim_id,
        "policy_no": policy["policy_no"],
        "claim_type": claim_type,
        "incident_date": payload.incident_date,
        "reported_at": reported_at,
        "garage_id": garage_id,
        "description": payload.description.strip(),
        "declarations": declarations,
        "documents_submitted": documents,
        "status": result.status,
        "status_updated_at": reported_at,
        "reminders_sent": 0,
        "last_reminder_at": None,
        "approved_amount_inr": None,
        "estimated_payable_inr": result.estimated_payable_inr,
        "customer_pays_inr": result.customer_pays_inr,
        "missing_documents": result.missing_documents,
        "flags": result.flags,
        "notifications": result.notifications,
        "ncb_stake_inr": result.ncb_stake_inr,
        "ncb_confirmed": False,
        "priority": "NORMAL",
        "created_at": reported_at,
    }

    if persist:
        customer_summary = status_customer_summary(
            result.status,
            amount_inr=result.estimated_payable_inr,
            missing_documents=result.missing_documents,
        )
        with conn.transaction():
            repo.insert_claim(conn, claim, estimate, "CUSTOMER")
            repo.insert_event(
                conn,
                claim_id=claim_id,
                event_type="CLAIM_FILED",
                actor_role="CUSTOMER",
                actor_name=policy["holder_first_name"],
                summary="Claim filed.",
                customer_summary="We received your claim.",
                customer_visible=True,
                created_at=reported_at,
            )
            repo.insert_event(
                conn,
                claim_id=claim_id,
                event_type="STATUS_CHANGED",
                actor_role="SYSTEM",
                summary=status_internal_summary(
                    result.status,
                    amount_inr=result.estimated_payable_inr,
                    missing_documents=result.missing_documents,
                ),
                customer_summary=customer_summary,
                customer_visible=customer_summary is not None,
                created_at=reported_at,
            )
            if claim_type == "theft" and declarations.get("key_misplaced"):
                repo.insert_event(
                    conn,
                    claim_id=claim_id,
                    event_type="KEY_MISPLACEMENT",
                    actor_role="CUSTOMER",
                    summary=(
                        "Customer declared a misplaced key: "
                        f"{declarations.get('key_misplacement_note')}"
                    ),
                    customer_visible=False,
                    created_at=reported_at,
                )
            for template in result.notifications:
                repo.insert_outbox(
                    conn,
                    claim_id=claim_id,
                    recipient="CUSTOMER",
                    template=template,
                    payload=notification_payload(
                        template,
                        result=result,
                        missing_documents=result.missing_documents,
                    ),
                    created_at=reported_at,
                )
        claim = _claim_or_404(conn, claim_id)

    return _creation_response(claim)


def get_tracking(conn: Connection, claim_id: str) -> dict[str, Any]:
    claim = _claim_or_404(conn, claim_id)
    policy = _policy_or_404(conn, claim["policy_no"])
    garage = repo.get_garage(conn, claim["garage_id"]) if claim["garage_id"] else None
    estimates = repo.get_estimates(conn, claim_id)
    customer_estimate = estimates.get("CUSTOMER") or estimates.get("SEED") or []
    ops_estimate = estimates.get("OPS") or []
    effective_estimate = ops_estimate or customer_estimate
    events = repo.list_events(conn, claim_id, customer_only=True)
    timeline = [
        {
            "at": event["created_at"],
            "title": CUSTOMER_EVENT_TITLES.get(
                event["event_type"], event["event_type"].replace("_", " ").title()
            ),
            "detail": event["customer_summary"] or event["summary"],
            "event_type": event["event_type"],
        }
        for event in events
    ]
    settlement_mode = (
        "IDV_SETTLEMENT"
        if claim["claim_type"] == "theft"
        else ("CASHLESS" if garage and garage["network"] else "REIMBURSEMENT")
    )
    return {
        "claim_id": claim["claim_id"],
        "policy_no": claim["policy_no"],
        "claim_type": claim["claim_type"],
        "incident_date": claim["incident_date"],
        "reported_at": claim["reported_at"],
        "status": claim["status"],
        "status_updated_at": claim["status_updated_at"],
        "holder_first_name": policy["holder_first_name"],
        "vehicle": policy["vehicle"],
        "garage": garage,
        "settlement_mode": settlement_mode,
        "estimated_payable_inr": claim["estimated_payable_inr"],
        "customer_pays_inr": claim["customer_pays_inr"],
        "approved_amount_inr": claim["approved_amount_inr"],
        "ncb_stake_inr": claim["ncb_stake_inr"],
        "ncb_confirmed": claim["ncb_confirmed"],
        "documents_submitted": claim["documents_submitted"],
        "missing_documents": claim["missing_documents"],
        "customer_estimate": customer_estimate,
        "customer_estimate_total": sum(
            int(line["amount_inr"]) for line in customer_estimate
        ),
        "estimate_total_inr": sum(int(line["amount_inr"]) for line in effective_estimate),
        "timeline": timeline,
        "next_step": next_step_for(
            claim["status"],
            estimated_payable_inr=claim["estimated_payable_inr"],
            approved_amount_inr=claim["approved_amount_inr"],
            missing_documents=claim["missing_documents"],
            ncb_stake_inr=claim["ncb_stake_inr"],
            closure_reason=claim["closure_reason"],
        ),
    }


def update_documents(
    conn: Connection, claim_id: str, documents: Sequence[str]
) -> dict[str, Any]:
    claim = _claim_or_404(conn, claim_id)
    _editable(claim)
    policy = _policy_or_404(conn, claim["policy_no"])
    normalized = normalize_documents(documents)
    if (
        claim["claim_type"] == "theft"
        and (claim["declarations"] or {}).get("key_misplaced")
        and "KEY_MISPLACEMENT" not in normalized
    ):
        normalized.append("KEY_MISPLACEMENT")

    now = now_ist()
    with conn.transaction():
        repo.update_documents(conn, claim_id, normalized)
        repo.insert_event(
            conn,
            claim_id=claim_id,
            event_type="DOCUMENTS_UPDATED",
            actor_role="CUSTOMER",
            summary="Customer updated the document checklist.",
            customer_summary="Your document checklist was updated.",
            changes={"documents_submitted": normalized},
            customer_visible=True,
            created_at=now,
        )
        if claim["status"] == "DOCS_PENDING":
            updated_claim = _claim_or_404(conn, claim_id)
            effective = _effective_estimate(conn, claim_id)
            result = adjudicate_claim(
                conn,
                policy,
                _payload_from_claim(updated_claim, effective),
                claim_id=claim_id,
                ncb_confirmed=updated_claim["ncb_confirmed"],
            )
            repo.update_derived(conn, claim_id, result)
            repo.update_status(
                conn,
                claim_id,
                status=result.status,
                at=now,
                missing_documents=result.missing_documents,
                flags=result.flags,
            )
            summary = status_customer_summary(
                result.status,
                amount_inr=result.estimated_payable_inr,
                missing_documents=result.missing_documents,
            )
            if result.status != "DOCS_PENDING":
                repo.insert_event(
                    conn,
                    claim_id=claim_id,
                    event_type="STATUS_CHANGED",
                    actor_role="SYSTEM",
                    summary=status_internal_summary(
                        result.status,
                        amount_inr=result.estimated_payable_inr,
                        missing_documents=result.missing_documents,
                    ),
                    customer_summary=summary,
                    customer_visible=summary is not None,
                    created_at=now,
                )
            if result.status == "FAST_TRACK_APPROVED":
                repo.insert_outbox(
                    conn,
                    claim_id=claim_id,
                    recipient="CUSTOMER",
                    template="APPROVED",
                    payload=notification_payload("APPROVED", result=result),
                    created_at=now,
                )
            elif result.status == "CUSTOMER_CONFIRMATION_PENDING":
                repo.insert_outbox(
                    conn,
                    claim_id=claim_id,
                    recipient="CUSTOMER",
                    template="NCB_ADVISORY",
                    payload=notification_payload("NCB_ADVISORY", result=result),
                    created_at=now,
                )
    return get_tracking(conn, claim_id)


def ncb_decision(conn: Connection, claim_id: str, decision: str) -> dict[str, Any]:
    claim = _claim_or_404(conn, claim_id)
    if claim["status"] != "CUSTOMER_CONFIRMATION_PENDING":
        raise Conflict("This claim is not waiting on a no-claim-bonus decision.")
    policy = _policy_or_404(conn, claim["policy_no"])
    now = now_ist()

    if decision == "withdraw":
        with conn.transaction():
            repo.update_status(
                conn,
                claim_id,
                status="WITHDRAWN",
                at=now,
                closure_reason="CUSTOMER_DECLINED_NCB",
            )
            repo.insert_event(
                conn,
                claim_id=claim_id,
                event_type="NCB_DECISION",
                actor_role="CUSTOMER",
                summary="Customer withdrew the claim after the NCB advisory.",
                customer_summary=(
                    "You chose not to continue because using the claim would "
                    "reduce your no-claim bonus."
                ),
                customer_visible=True,
                created_at=now,
            )
            repo.insert_outbox(
                conn,
                claim_id=claim_id,
                recipient="CUSTOMER",
                template="WITHDRAWN",
                payload={"reason": "NCB_ADVISORY"},
                created_at=now,
            )
        return get_tracking(conn, claim_id)

    effective = _effective_estimate(conn, claim_id)
    result = adjudicate_claim(
        conn,
        policy,
        _payload_from_claim(claim, effective),
        claim_id=claim_id,
        ncb_confirmed=True,
    )
    with conn.transaction():
        repo.set_ncb_confirmed(conn, claim_id, True)
        repo.update_derived(conn, claim_id, result)
        repo.update_status(
            conn,
            claim_id,
            status=result.status,
            at=now,
            missing_documents=result.missing_documents,
            flags=result.flags,
        )
        repo.insert_event(
            conn,
            claim_id=claim_id,
            event_type="NCB_DECISION",
            actor_role="CUSTOMER",
            summary="Customer chose to proceed despite the NCB impact.",
            customer_summary=(
                "You chose to continue with the claim despite the no-claim "
                "bonus impact."
            ),
            customer_visible=True,
            created_at=now,
        )
        summary = status_customer_summary(
            result.status,
            amount_inr=result.estimated_payable_inr,
            missing_documents=result.missing_documents,
        )
        if summary:
            repo.insert_event(
                conn,
                claim_id=claim_id,
                event_type="STATUS_CHANGED",
                actor_role="SYSTEM",
                summary=status_internal_summary(
                    result.status,
                    amount_inr=result.estimated_payable_inr,
                    missing_documents=result.missing_documents,
                ),
                customer_summary=summary,
                customer_visible=True,
                created_at=now,
            )
        if result.status == "FAST_TRACK_APPROVED":
            repo.insert_outbox(
                conn,
                claim_id=claim_id,
                recipient="CUSTOMER",
                template="APPROVED",
                payload=notification_payload("APPROVED", result=result),
                created_at=now,
            )
    return get_tracking(conn, claim_id)


# --- ops --------------------------------------------------------------------


def list_ops_claims(conn: Connection, **filters: Any) -> list[dict[str, Any]]:
    return repo.list_claims(conn, **filters)


def get_ops_detail(conn: Connection, claim_id: str) -> dict[str, Any]:
    claim = _claim_or_404(conn, claim_id)
    policy = _policy_or_404(conn, claim["policy_no"])
    garage = repo.get_garage(conn, claim["garage_id"]) if claim["garage_id"] else None
    estimates = repo.get_estimates(conn, claim_id)
    customer_estimate = estimates.get("CUSTOMER") or estimates.get("SEED") or []
    ops_estimate = estimates.get("OPS") or []
    effective = repo.effective_estimate(estimates)
    return {
        "claim": claim,
        "policy": policy,
        "garage": garage,
        "customer_estimate": customer_estimate,
        "ops_estimate": ops_estimate,
        "effective_estimate": effective,
        "customer_estimate_total": sum(
            int(line["amount_inr"]) for line in customer_estimate
        ),
        "ops_estimate_total": sum(int(line["amount_inr"]) for line in ops_estimate),
        "events": repo.list_events(conn, claim_id),
        "tracking": get_tracking(conn, claim_id),
    }


def ops_update_status(
    conn: Connection,
    claim_id: str,
    *,
    status: str,
    message: str | None,
    approved_amount_inr: int | None,
) -> dict[str, Any]:
    if status not in OPS_SELECTABLE_STATUSES:
        raise Invalid(f"Unknown status {status}.")
    claim = _claim_or_404(conn, claim_id)
    _editable(claim)
    policy = _policy_or_404(conn, claim["policy_no"])
    now = now_ist()
    amount: int | None = None
    if status in {"FAST_TRACK_APPROVED", "APPROVED", "SETTLED"}:
        amount = (
            approved_amount_inr
            if approved_amount_inr is not None
            else claim["approved_amount_inr"]
            if claim["approved_amount_inr"] is not None
            else claim["estimated_payable_inr"]
        )
        if amount < 0 or amount > policy["idv_inr"]:
            raise Invalid("Approved amount must be between 0 and the IDV.")
    closure_reason = {
        "REJECTED": "REJECTED_BY_OPS",
        "AUTO_CLOSED": "AUTO_CLOSED_BY_OPS",
        "WITHDRAWN": "WITHDRAWN_BY_OPS",
    }.get(status)

    summary = None
    if status != "REJECT_RECOMMENDED":
        summary = status_customer_summary(
            status,
            amount_inr=amount if amount is not None else claim["estimated_payable_inr"],
            missing_documents=claim["missing_documents"],
        )
    if message and status != "REJECT_RECOMMENDED":
        summary = message.strip()

    with conn.transaction():
        repo.update_status(
            conn,
            claim_id,
            status=status,
            at=now,
            approved_amount_inr=amount,
            closure_reason=closure_reason,
        )
        repo.insert_event(
            conn,
            claim_id=claim_id,
            event_type="STATUS_CHANGED",
            actor_role="OPS",
            summary=f"Status changed from {claim['status']} to {status}.",
            customer_summary=summary,
            changes={
                "from": claim["status"],
                "to": status,
                "approved_amount_inr": amount,
                "message": message,
            },
            customer_visible=summary is not None,
            created_at=now,
        )
        if summary is not None:
            template = {
                "FAST_TRACK_APPROVED": "APPROVED",
                "APPROVED": "APPROVED",
                "SETTLED": "SETTLED",
                "REJECTED": "REJECTED",
                "AUTO_CLOSED": "AUTO_CLOSED",
                "WITHDRAWN": "WITHDRAWN",
            }.get(status, "STATUS_UPDATE")
            repo.insert_outbox(
                conn,
                claim_id=claim_id,
                recipient="CUSTOMER",
                template=template,
                payload={
                    "status": status,
                    "message": summary,
                    "amount_inr": amount,
                },
                created_at=now,
            )
    return get_ops_detail(conn, claim_id)


def ops_add_note(
    conn: Connection,
    claim_id: str,
    *,
    note: str,
    customer_visible: bool,
) -> dict[str, Any]:
    claim = _claim_or_404(conn, claim_id)
    _editable(claim)
    now = now_ist()
    with conn.transaction():
        repo.insert_event(
            conn,
            claim_id=claim_id,
            event_type="NOTE",
            actor_role="OPS",
            summary=note.strip(),
            customer_summary=note.strip() if customer_visible else None,
            customer_visible=customer_visible,
            created_at=now,
        )
        if customer_visible:
            repo.insert_outbox(
                conn,
                claim_id=claim_id,
                recipient="CUSTOMER",
                template="MESSAGE",
                payload={"message": note.strip()},
                created_at=now,
            )
    return get_ops_detail(conn, claim_id)


def ops_update_estimate(
    conn: Connection,
    claim_id: str,
    lines: Sequence[Any],
) -> dict[str, Any]:
    claim = _claim_or_404(conn, claim_id)
    _editable(claim)
    policy = _policy_or_404(conn, claim["policy_no"])
    normalized = [
        {
            "item": line.item,
            "part_type": normalize_part_type(line.part_type),
            "amount_inr": line.amount_inr,
        }
        for line in lines
    ]
    effective = normalized or (
        repo.get_estimates(conn, claim_id).get("CUSTOMER")
        or repo.get_estimates(conn, claim_id).get("SEED")
        or []
    )
    result = adjudicate_claim(
        conn,
        policy,
        _payload_from_claim(claim, effective),
        claim_id=claim_id,
        ncb_confirmed=claim["ncb_confirmed"],
    )
    now = now_ist()
    with conn.transaction():
        repo.replace_estimate(conn, claim_id, "OPS", normalized)
        repo.update_derived(conn, claim_id, result)
        repo.insert_event(
            conn,
            claim_id=claim_id,
            event_type="ESTIMATE_UPDATED",
            actor_role="OPS",
            summary="Garage estimate updated.",
            changes={
                "lines": normalized,
                "previous_payable_inr": claim["estimated_payable_inr"],
                "payable_inr": result.estimated_payable_inr,
            },
            customer_visible=False,
            created_at=now,
        )
    return get_ops_detail(conn, claim_id)


def ops_set_priority(
    conn: Connection,
    claim_id: str,
    *,
    priority: str,
    reason: str | None,
) -> dict[str, Any]:
    claim = _claim_or_404(conn, claim_id)
    _editable(claim)
    if priority == "ESCALATED" and not (reason or "").strip():
        raise Invalid("A reason is required to escalate a claim.")
    now = now_ist()
    with conn.transaction():
        repo.set_priority(
            conn,
            claim_id,
            priority=priority,
            reason=(reason or "").strip() or None,
            at=now if priority == "ESCALATED" else None,
            actor="OPS" if priority == "ESCALATED" else "",
        )
        repo.insert_event(
            conn,
            claim_id=claim_id,
            event_type="PRIORITY_CHANGED",
            actor_role="OPS",
            summary=f"Priority changed from {claim['priority']} to {priority}.",
            changes={
                "from": claim["priority"],
                "to": priority,
                "reason": (reason or "").strip() or None,
            },
            customer_visible=False,
            created_at=now,
        )
    return get_ops_detail(conn, claim_id)


# --- SLA --------------------------------------------------------------------


def run_sla(conn: Connection, now: datetime) -> list[dict[str, str]]:
    candidates = repo.list_sla_candidates(conn)
    actions = evaluate_sla(candidates, now)
    results: list[dict[str, str]] = []
    with conn.transaction():
        for action in actions:
            claim = repo.get_claim(conn, action.claim_id)
            if claim is None:
                continue
            if action.action == "REMINDER_SENT":
                repo.set_reminder(
                    conn,
                    claim["claim_id"],
                    sent_at=now,
                    reminders_sent=int(claim["reminders_sent"]) + 1,
                )
                missing = ", ".join(claim["missing_documents"]) or "documents"
                repo.insert_event(
                    conn,
                    claim_id=claim["claim_id"],
                    event_type="REMINDER",
                    actor_role="SYSTEM",
                    summary=f"Document reminder sent ({missing}).",
                    customer_summary=(
                        f"Reminder: we still need {missing} to continue your claim."
                    ),
                    customer_visible=True,
                    created_at=now,
                )
                repo.insert_outbox(
                    conn,
                    claim_id=claim["claim_id"],
                    recipient="CUSTOMER",
                    template="REMINDER",
                    payload={"missing_documents": claim["missing_documents"]},
                    created_at=now,
                )
            elif action.action == "AUTO_CLOSED":
                repo.update_status(
                    conn,
                    claim["claim_id"],
                    status="AUTO_CLOSED",
                    at=now,
                    closure_reason="SLA_DOCUMENTS",
                )
                repo.insert_event(
                    conn,
                    claim_id=claim["claim_id"],
                    event_type="STATUS_CHANGED",
                    actor_role="SYSTEM",
                    summary="Auto-closed after the document SLA expired.",
                    customer_summary=(
                        "Your claim was closed because the requested documents "
                        "were not received in time."
                    ),
                    customer_visible=True,
                    created_at=now,
                )
                repo.insert_outbox(
                    conn,
                    claim_id=claim["claim_id"],
                    recipient="CUSTOMER",
                    template="AUTO_CLOSED",
                    payload={"reason": "DOCUMENTS_NOT_RECEIVED"},
                    created_at=now,
                )
            elif action.action == "SLA_BREACH":
                repo.insert_event(
                    conn,
                    claim_id=claim["claim_id"],
                    event_type="SLA_BREACH",
                    actor_role="SYSTEM",
                    summary="Review SLA breached (48h).",
                    customer_visible=False,
                    created_at=now,
                )
                repo.insert_outbox(
                    conn,
                    claim_id=claim["claim_id"],
                    recipient="OPS_LEAD",
                    template="SLA_BREACH",
                    payload={"status": claim["status"]},
                    created_at=now,
                )
            results.append(
                {"claim_id": action.claim_id, "action": action.action}
            )
    return results


def reset_database(conn: Connection) -> None:
    repo.seed_database(conn)
