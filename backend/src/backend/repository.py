"""Database access for policies, garages, claims, events, and the outbox."""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any, Iterable, Mapping, Sequence

from psycopg import Connection
from psycopg.types.json import Jsonb

from .adjudication import (
    adjudicate,
    count_prior_approved,
    has_duplicate,
    normalize_documents,
    normalize_part_type,
)
from .config import DATA_DIR, now_ist
from .messages import status_customer_summary, status_internal_summary

_CLAIM_COLUMNS = (
    "claim_id, policy_no, claim_type, incident_date, reported_at, garage_id, "
    "description, declarations, documents_submitted, status, status_updated_at, "
    "reminders_sent, last_reminder_at, approved_amount_inr, estimated_payable_inr, "
    "customer_pays_inr, missing_documents, flags, notifications, ncb_stake_inr, "
    "ncb_confirmed, priority, escalation_reason, escalated_at, escalated_by, "
    "closure_reason, created_at"
)


# --- seed files -------------------------------------------------------------


def load_seed_data() -> dict[str, Any]:
    policies = json.loads((DATA_DIR / "policies.json").read_text(encoding="utf-8"))
    garages = json.loads((DATA_DIR / "garages.json").read_text(encoding="utf-8"))
    claims = json.loads((DATA_DIR / "seed_claims.json").read_text(encoding="utf-8"))
    return {
        "policies": policies["policies"],
        "garages": garages["garages"],
        "claims": claims["claims"],
    }


# --- conversions ------------------------------------------------------------


def _policy_from_row(row: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "policy_no": row["policy_no"],
        "holder_first_name": row["holder_first_name"],
        "city": row["city"],
        "vehicle": {
            "make_model": row["make_model"],
            "reg_no": row["reg_no"],
            "first_registration_date": row["first_registration_date"],
        },
        "idv_inr": row["idv_inr"],
        "start_date": row["start_date"],
        "end_date": row["end_date"],
        "zero_dep_addon": row["zero_dep_addon"],
        "ncb_percent": int(row["ncb_percent"]),
        "base_od_premium_inr": row["base_od_premium_inr"],
    }


def _garage_from_row(row: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "garage_id": row["garage_id"],
        "name": row["name"],
        "city": row["city"],
        "network": row["network"],
    }


def _claim_from_row(row: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "claim_id": row["claim_id"],
        "policy_no": row["policy_no"],
        "claim_type": row["claim_type"],
        "incident_date": row["incident_date"],
        "reported_at": row["reported_at"],
        "garage_id": row["garage_id"],
        "description": row["description"],
        "declarations": row["declarations"] or {},
        "documents_submitted": list(row["documents_submitted"] or []),
        "status": row["status"],
        "status_updated_at": row["status_updated_at"],
        "reminders_sent": row["reminders_sent"],
        "last_reminder_at": row["last_reminder_at"],
        "approved_amount_inr": row["approved_amount_inr"],
        "estimated_payable_inr": row["estimated_payable_inr"],
        "customer_pays_inr": row["customer_pays_inr"],
        "missing_documents": list(row["missing_documents"] or []),
        "flags": list(row["flags"] or []),
        "notifications": list(row["notifications"] or []),
        "ncb_stake_inr": row["ncb_stake_inr"],
        "ncb_confirmed": row["ncb_confirmed"],
        "priority": row["priority"],
        "escalation_reason": row["escalation_reason"],
        "escalated_at": row["escalated_at"],
        "escalated_by": row["escalated_by"],
        "closure_reason": row["closure_reason"],
        "created_at": row["created_at"],
    }


# --- policies and garages ---------------------------------------------------


def get_policy(conn: Connection, policy_no: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM policies WHERE policy_no = %s", (policy_no,)
    ).fetchone()
    return _policy_from_row(row) if row else None


def verify_policy(
    conn: Connection, policy_no: str, reg_no: str
) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM policies WHERE policy_no = %s AND reg_no = %s",
        (policy_no, reg_no),
    ).fetchone()
    return _policy_from_row(row) if row else None


def list_garages(conn: Connection, city: str | None = None) -> list[dict[str, Any]]:
    if city:
        rows = conn.execute(
            "SELECT * FROM garages WHERE city = %s ORDER BY name", (city,)
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM garages ORDER BY city, name").fetchall()
    return [_garage_from_row(row) for row in rows]


def get_garage(conn: Connection, garage_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM garages WHERE garage_id = %s", (garage_id,)
    ).fetchone()
    return _garage_from_row(row) if row else None


def list_policies(conn: Connection) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT * FROM policies ORDER BY policy_no").fetchall()
    return [_policy_from_row(row) for row in rows]


# --- claims -----------------------------------------------------------------


def claim_exists(conn: Connection, claim_id: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM claims WHERE claim_id = %s", (claim_id,)
    ).fetchone()
    return row is not None


def claim_count(conn: Connection) -> int:
    row = conn.execute("SELECT count(*) AS n FROM claims").fetchone()
    return int(row["n"])


def next_claim_id(conn: Connection) -> str:
    row = conn.execute("SELECT nextval('claim_id_seq') AS n").fetchone()
    return f"CL-{int(row['n']):04d}"


def get_claim(conn: Connection, claim_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        f"SELECT {_CLAIM_COLUMNS} FROM claims WHERE claim_id = %s", (claim_id,)
    ).fetchone()
    return _claim_from_row(row) if row else None


def get_policy_claims(conn: Connection, policy_no: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT claim_id, policy_no, incident_date, status FROM claims "
        "WHERE policy_no = %s",
        (policy_no,),
    ).fetchall()
    return [dict(row) for row in rows]


def get_estimates(conn: Connection, claim_id: str) -> dict[str, list[dict[str, Any]]]:
    rows = conn.execute(
        "SELECT source, item, part_type, amount_inr, position "
        "FROM claim_estimate_lines WHERE claim_id = %s "
        "ORDER BY source, position, id",
        (claim_id,),
    ).fetchall()
    grouped: dict[str, list[dict[str, Any]]] = {
        "CUSTOMER": [],
        "OPS": [],
        "SEED": [],
    }
    for row in rows:
        grouped.setdefault(row["source"], []).append(
            {
                "item": row["item"],
                "part_type": row["part_type"],
                "amount_inr": row["amount_inr"],
            }
        )
    return grouped


def effective_estimate(
    estimates: Mapping[str, Sequence[Mapping[str, Any]]]
) -> list[dict[str, Any]]:
    if estimates.get("OPS"):
        return [dict(line) for line in estimates["OPS"]]
    if estimates.get("CUSTOMER"):
        return [dict(line) for line in estimates["CUSTOMER"]]
    return [dict(line) for line in estimates.get("SEED", [])]


def list_claims(
    conn: Connection,
    *,
    status: str | None = None,
    claim_type: str | None = None,
    priority: str | None = None,
    search: str | None = None,
) -> list[dict[str, Any]]:
    sql = (
        "SELECT c.*, p.holder_first_name, p.city, p.make_model, p.reg_no, "
        "g.name AS garage_name, g.network AS garage_network "
        "FROM claims c "
        "JOIN policies p ON p.policy_no = c.policy_no "
        "LEFT JOIN garages g ON g.garage_id = c.garage_id WHERE 1 = 1"
    )
    params: list[Any] = []
    if status:
        sql += " AND c.status = %s"
        params.append(status)
    if claim_type:
        sql += " AND c.claim_type = %s"
        params.append(claim_type)
    if priority:
        sql += " AND c.priority = %s"
        params.append(priority)
    if search:
        like = f"%{search}%"
        sql += (
            " AND (c.claim_id ILIKE %s OR c.policy_no ILIKE %s "
            "OR p.holder_first_name ILIKE %s OR p.reg_no ILIKE %s "
            "OR p.make_model ILIKE %s OR c.description ILIKE %s)"
        )
        params.extend([like] * 6)
    sql += (
        " ORDER BY (c.priority = 'ESCALATED') DESC, "
        "c.reported_at ASC, c.claim_id ASC"
    )
    rows = conn.execute(sql, params).fetchall()
    results: list[dict[str, Any]] = []
    for row in rows:
        claim = _claim_from_row(row)
        claim.update(
            {
                "holder_first_name": row["holder_first_name"],
                "city": row["city"],
                "make_model": row["make_model"],
                "reg_no": row["reg_no"],
                "garage_name": row["garage_name"],
                "garage_network": row["garage_network"],
            }
        )
        results.append(claim)
    return results


def insert_claim(
    conn: Connection,
    claim: Mapping[str, Any],
    lines: Sequence[Mapping[str, Any]],
    source: str,
) -> None:
    conn.execute(
        "INSERT INTO claims ("
        "claim_id, policy_no, claim_type, incident_date, reported_at, garage_id, "
        "description, declarations, documents_submitted, status, status_updated_at, "
        "reminders_sent, last_reminder_at, approved_amount_inr, estimated_payable_inr, "
        "customer_pays_inr, missing_documents, flags, notifications, ncb_stake_inr, "
        "ncb_confirmed, priority, escalation_reason, escalated_at, escalated_by, "
        "closure_reason, created_at) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, "
        "%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (
            claim["claim_id"],
            claim["policy_no"],
            claim["claim_type"],
            claim["incident_date"],
            claim["reported_at"],
            claim.get("garage_id"),
            claim["description"],
            Jsonb(claim.get("declarations") or {}),
            list(claim.get("documents_submitted") or []),
            claim["status"],
            claim["status_updated_at"],
            int(claim.get("reminders_sent") or 0),
            claim.get("last_reminder_at"),
            claim.get("approved_amount_inr"),
            int(claim.get("estimated_payable_inr") or 0),
            int(claim.get("customer_pays_inr") or 0),
            list(claim.get("missing_documents") or []),
            list(claim.get("flags") or []),
            list(claim.get("notifications") or []),
            int(claim.get("ncb_stake_inr") or 0),
            bool(claim.get("ncb_confirmed")),
            claim.get("priority") or "NORMAL",
            claim.get("escalation_reason"),
            claim.get("escalated_at"),
            claim.get("escalated_by"),
            claim.get("closure_reason"),
            claim.get("created_at") or claim["reported_at"],
        ),
    )
    _insert_lines(conn, claim["claim_id"], source, lines)


def _insert_lines(
    conn: Connection,
    claim_id: str,
    source: str,
    lines: Sequence[Mapping[str, Any]],
) -> None:
    for position, line in enumerate(lines):
        conn.execute(
            "INSERT INTO claim_estimate_lines "
            "(claim_id, source, item, part_type, amount_inr, position) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (
                claim_id,
                source,
                str(line["item"])[:200],
                normalize_part_type(str(line["part_type"])),
                int(line["amount_inr"]),
                position,
            ),
        )


def replace_estimate(
    conn: Connection,
    claim_id: str,
    source: str,
    lines: Sequence[Mapping[str, Any]],
) -> None:
    conn.execute(
        "DELETE FROM claim_estimate_lines WHERE claim_id = %s AND source = %s",
        (claim_id, source),
    )
    _insert_lines(conn, claim_id, source, lines)


def update_derived(conn: Connection, claim_id: str, result: Any) -> None:
    conn.execute(
        "UPDATE claims SET estimated_payable_inr = %s, customer_pays_inr = %s, "
        "missing_documents = %s, flags = %s, ncb_stake_inr = %s "
        "WHERE claim_id = %s",
        (
            result.estimated_payable_inr,
            result.customer_pays_inr,
            result.missing_documents,
            result.flags,
            result.ncb_stake_inr,
            claim_id,
        ),
    )


def update_status(
    conn: Connection,
    claim_id: str,
    *,
    status: str,
    at: datetime,
    approved_amount_inr: int | None = None,
    closure_reason: str | None = None,
    missing_documents: Sequence[str] | None = None,
    flags: Sequence[str] | None = None,
    notifications: Sequence[str] | None = None,
) -> None:
    assignments = ["status = %s", "status_updated_at = %s"]
    params: list[Any] = [status, at]
    if approved_amount_inr is not None:
        assignments.append("approved_amount_inr = %s")
        params.append(approved_amount_inr)
    if closure_reason is not None:
        assignments.append("closure_reason = %s")
        params.append(closure_reason)
    if missing_documents is not None:
        assignments.append("missing_documents = %s")
        params.append(list(missing_documents))
    if flags is not None:
        assignments.append("flags = %s")
        params.append(list(flags))
    if notifications is not None:
        assignments.append("notifications = %s")
        params.append(list(notifications))
    params.append(claim_id)
    conn.execute(
        f"UPDATE claims SET {', '.join(assignments)} WHERE claim_id = %s",
        params,
    )


def update_documents(
    conn: Connection, claim_id: str, documents: Sequence[str]
) -> None:
    conn.execute(
        "UPDATE claims SET documents_submitted = %s WHERE claim_id = %s",
        (list(documents), claim_id),
    )


def set_ncb_confirmed(
    conn: Connection,
    claim_id: str,
    confirmed: bool,
    *,
    status: str | None = None,
    at: datetime | None = None,
) -> None:
    assignments = ["ncb_confirmed = %s"]
    params: list[Any] = [confirmed]
    if status is not None:
        assignments.append("status = %s")
        params.append(status)
    if at is not None:
        assignments.append("status_updated_at = %s")
        params.append(at)
    params.append(claim_id)
    conn.execute(
        f"UPDATE claims SET {', '.join(assignments)} WHERE claim_id = %s", params
    )


def set_priority(
    conn: Connection,
    claim_id: str,
    *,
    priority: str,
    reason: str | None,
    at: datetime | None,
    actor: str,
) -> None:
    conn.execute(
        "UPDATE claims SET priority = %s, escalation_reason = %s, "
        "escalated_at = %s, escalated_by = %s WHERE claim_id = %s",
        (priority, reason, at, actor, claim_id),
    )


def list_sla_candidates(conn: Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT claim_id, status, reminders_sent, last_reminder_at, "
        "status_updated_at FROM claims WHERE status IN "
        "('DOCS_PENDING', 'MANUAL_REVIEW', 'SENIOR_REVIEW')"
    ).fetchall()
    return [dict(row) for row in rows]


def set_reminder(
    conn: Connection, claim_id: str, *, sent_at: datetime, reminders_sent: int
) -> None:
    conn.execute(
        "UPDATE claims SET reminders_sent = %s, last_reminder_at = %s "
        "WHERE claim_id = %s",
        (reminders_sent, sent_at, claim_id),
    )


# --- events and outbox ------------------------------------------------------


def insert_event(
    conn: Connection,
    *,
    claim_id: str,
    event_type: str,
    actor_role: str,
    summary: str,
    customer_summary: str | None = None,
    changes: Mapping[str, Any] | None = None,
    customer_visible: bool = False,
    created_at: datetime | None = None,
    actor_name: str | None = None,
) -> None:
    conn.execute(
        "INSERT INTO claim_events "
        "(claim_id, event_type, actor_role, actor_name, summary, customer_summary, "
        "changes, customer_visible, created_at) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (
            claim_id,
            event_type,
            actor_role,
            actor_name,
            summary,
            customer_summary,
            Jsonb(dict(changes or {})),
            customer_visible,
            created_at or now_ist(),
        ),
    )


def list_events(
    conn: Connection, claim_id: str, *, customer_only: bool = False
) -> list[dict[str, Any]]:
    sql = (
        "SELECT id, claim_id, event_type, actor_role, actor_name, summary, "
        "customer_summary, changes, customer_visible, created_at "
        "FROM claim_events WHERE claim_id = %s"
    )
    if customer_only:
        sql += " AND customer_visible = true"
    sql += " ORDER BY created_at ASC, id ASC"
    rows = conn.execute(sql, (claim_id,)).fetchall()
    return [dict(row) for row in rows]


def insert_outbox(
    conn: Connection,
    *,
    claim_id: str | None,
    recipient: str,
    template: str,
    payload: Mapping[str, Any] | None = None,
    created_at: datetime | None = None,
) -> None:
    conn.execute(
        "INSERT INTO outbox (claim_id, recipient, template, payload, created_at) "
        "VALUES (%s, %s, %s, %s, %s)",
        (
            claim_id,
            recipient,
            template,
            Jsonb(dict(payload or {})),
            created_at or now_ist(),
        ),
    )


# --- seed / reset -----------------------------------------------------------


def _seed_policy_dict(raw: Mapping[str, Any]) -> dict[str, Any]:
    vehicle = raw["vehicle"]
    return {
        "policy_no": raw["policy_no"],
        "holder_first_name": raw["holder_first_name"],
        "city": raw["city"],
        "vehicle": {
            "make_model": vehicle["make_model"],
            "reg_no": vehicle["reg_no"],
            "first_registration_date": date.fromisoformat(
                vehicle["first_registration_date"]
            ),
        },
        "idv_inr": int(raw["idv_inr"]),
        "start_date": date.fromisoformat(raw["start_date"]),
        "end_date": date.fromisoformat(raw["end_date"]),
        "zero_dep_addon": bool(raw["zero_dep_addon"]),
        "ncb_percent": int(raw["ncb_percent"]),
        "base_od_premium_inr": int(raw["base_od_premium_inr"]),
    }


def _insert_policy(conn: Connection, policy: Mapping[str, Any]) -> None:
    vehicle = policy["vehicle"]
    conn.execute(
        "INSERT INTO policies (policy_no, holder_first_name, city, make_model, "
        "reg_no, first_registration_date, idv_inr, start_date, end_date, "
        "zero_dep_addon, ncb_percent, base_od_premium_inr) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (
            policy["policy_no"],
            policy["holder_first_name"],
            policy["city"],
            vehicle["make_model"],
            vehicle["reg_no"],
            vehicle["first_registration_date"],
            policy["idv_inr"],
            policy["start_date"],
            policy["end_date"],
            policy["zero_dep_addon"],
            policy["ncb_percent"],
            policy["base_od_premium_inr"],
        ),
    )


def _insert_garage(conn: Connection, garage: Mapping[str, Any]) -> None:
    conn.execute(
        "INSERT INTO garages (garage_id, name, city, network) VALUES (%s, %s, %s, %s)",
        (garage["garage_id"], garage["name"], garage["city"], garage["network"]),
    )


def seed_database(conn: Connection) -> None:
    data = load_seed_data()
    policies = {
        policy["policy_no"]: _seed_policy_dict(policy)
        for policy in data["policies"]
    }
    garages = {garage["garage_id"]: garage for garage in data["garages"]}
    seed_claims = data["claims"]
    corpus = [
        {
            "claim_id": claim["claim_id"],
            "policy_no": claim["policy_no"],
            "incident_date": date.fromisoformat(claim["incident_date"]),
            "status": claim["status"],
        }
        for claim in seed_claims
    ]

    with conn.transaction():
        conn.execute(
            "TRUNCATE TABLE outbox, claim_events, claim_estimate_lines, claims, "
            "garages, policies RESTART IDENTITY CASCADE"
        )
        conn.execute("ALTER SEQUENCE claim_id_seq RESTART WITH 200")
        for policy in policies.values():
            _insert_policy(conn, policy)
        for garage in garages.values():
            _insert_garage(conn, garage)

        for raw in seed_claims:
            policy = policies[raw["policy_no"]]
            incident = date.fromisoformat(raw["incident_date"])
            reported_at = datetime.fromisoformat(raw["reported_at"])
            status_updated_at = (
                datetime.fromisoformat(raw["status_updated_at"])
                if raw.get("status_updated_at")
                else reported_at
            )
            garage = garages.get(raw.get("garage_id") or "")
            estimate = [
                {
                    "item": line["item"],
                    "part_type": normalize_part_type(line["part_type"]),
                    "amount_inr": int(line["amount_inr"]),
                }
                for line in raw.get("estimate", [])
            ]
            claim_payload = {
                "claim_type": raw["claim_type"],
                "incident_date": incident,
                "reported_at": reported_at,
                "garage_id": raw.get("garage_id"),
                "documents_submitted": raw.get("documents_submitted", []),
                "declarations": raw.get("declarations", {}),
                "estimate": estimate,
            }
            result = adjudicate(
                policy,
                claim_payload,
                prior_approved=count_prior_approved(
                    policy, corpus, raw["claim_id"]
                ),
                network_garage=bool(garage and garage["network"]),
                duplicate_exists=has_duplicate(
                    corpus, raw["claim_id"], incident, policy["policy_no"]
                ),
            )
            claim = {
                "claim_id": raw["claim_id"],
                "policy_no": raw["policy_no"],
                "claim_type": raw["claim_type"],
                "incident_date": incident,
                "reported_at": reported_at,
                "garage_id": raw.get("garage_id"),
                "description": raw.get("description", ""),
                "declarations": raw.get("declarations", {}),
                "documents_submitted": normalize_documents(
                    raw.get("documents_submitted", [])
                ),
                "status": raw["status"],
                "status_updated_at": status_updated_at,
                "reminders_sent": int(raw.get("reminders_sent") or 0),
                "last_reminder_at": (
                    datetime.fromisoformat(raw["last_reminder_at"])
                    if raw.get("last_reminder_at")
                    else None
                ),
                "approved_amount_inr": raw.get("approved_amount_inr"),
                "estimated_payable_inr": result.estimated_payable_inr,
                "customer_pays_inr": result.customer_pays_inr,
                "missing_documents": result.missing_documents,
                "flags": result.flags,
                "notifications": [],
                "ncb_stake_inr": result.ncb_stake_inr,
                "ncb_confirmed": False,
                "created_at": reported_at,
            }
            insert_claim(conn, claim, estimate, "SEED")

            insert_event(
                conn,
                claim_id=claim["claim_id"],
                event_type="CLAIM_FILED",
                actor_role="CUSTOMER",
                actor_name=policy["holder_first_name"],
                summary="Claim filed.",
                customer_summary="We received your claim.",
                customer_visible=True,
                created_at=reported_at,
            )
            customer_summary = status_customer_summary(
                claim["status"],
                amount_inr=claim.get("approved_amount_inr")
                or claim.get("estimated_payable_inr"),
                missing_documents=claim["missing_documents"],
            )
            insert_event(
                conn,
                claim_id=claim["claim_id"],
                event_type="STATUS_CHANGED",
                actor_role="SYSTEM",
                summary=status_internal_summary(
                    claim["status"],
                    amount_inr=claim.get("approved_amount_inr")
                    or claim.get("estimated_payable_inr"),
                    missing_documents=claim["missing_documents"],
                ),
                customer_summary=customer_summary,
                customer_visible=customer_summary is not None,
                created_at=max(status_updated_at, reported_at),
            )


def seed_if_empty(conn: Connection) -> bool:
    if claim_count(conn) > 0:
        return False
    seed_database(conn)
    return True
