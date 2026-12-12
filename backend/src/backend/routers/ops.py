"""Ops-facing routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from psycopg import Connection

from .. import services
from ..db import get_conn
from ..schemas import (
    EstimateUpdateIn,
    NoteIn,
    PriorityIn,
    StatusUpdateIn,
)

router = APIRouter(prefix="/api/ops", tags=["Ops"])


@router.get("/claims")
def list_claims(
    status: str | None = Query(default=None),
    claim_type: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    search: str | None = Query(default=None),
    conn: Connection = Depends(get_conn),
) -> list[dict]:
    return services.list_ops_claims(
        conn,
        status=status,
        claim_type=claim_type,
        priority=priority,
        search=search,
    )


@router.get("/claims/{claim_id}")
def get_claim(claim_id: str, conn: Connection = Depends(get_conn)) -> dict:
    return services.get_ops_detail(conn, claim_id)


@router.patch("/claims/{claim_id}/status")
def update_status(
    claim_id: str,
    payload: StatusUpdateIn,
    conn: Connection = Depends(get_conn),
) -> dict:
    return services.ops_update_status(
        conn,
        claim_id,
        status=payload.status,
        message=payload.message,
        approved_amount_inr=payload.approved_amount_inr,
    )


@router.post("/claims/{claim_id}/notes")
def add_note(
    claim_id: str,
    payload: NoteIn,
    conn: Connection = Depends(get_conn),
) -> dict:
    return services.ops_add_note(
        conn,
        claim_id,
        note=payload.note,
        customer_visible=payload.customer_visible,
    )


@router.put("/claims/{claim_id}/estimate")
def update_estimate(
    claim_id: str,
    payload: EstimateUpdateIn,
    conn: Connection = Depends(get_conn),
) -> dict:
    return services.ops_update_estimate(conn, claim_id, payload.lines)


@router.post("/claims/{claim_id}/priority")
def set_priority(
    claim_id: str,
    payload: PriorityIn,
    conn: Connection = Depends(get_conn),
) -> dict:
    return services.ops_set_priority(
        conn,
        claim_id,
        priority=payload.priority,
        reason=payload.reason,
    )
