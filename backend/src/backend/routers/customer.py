"""Customer-facing routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from psycopg import Connection

from .. import repository as repo
from .. import services
from ..db import get_conn
from ..schemas import (
    ClaimCreate,
    ClaimCreatedOut,
    DocumentsUpdateIn,
    NcbDecisionIn,
    VerifyIn,
)

router = APIRouter(tags=["Customer"])


@router.post("/api/customer/verify")
def verify(payload: VerifyIn, conn: Connection = Depends(get_conn)) -> dict:
    return services.verify_policy(conn, payload.policy_no, payload.reg_no)


@router.get("/api/customer/garages")
def garages(
    city: str | None = Query(default=None),
    conn: Connection = Depends(get_conn),
) -> list[dict]:
    return repo.list_garages(conn, city)


@router.post("/api/claims/preview", response_model=ClaimCreatedOut)
def preview_claim(
    payload: ClaimCreate, conn: Connection = Depends(get_conn)
) -> dict:
    return services.create_claim(conn, payload, persist=False)


@router.post("/api/claims", response_model=ClaimCreatedOut)
def create_claim(
    payload: ClaimCreate, conn: Connection = Depends(get_conn)
) -> dict:
    return services.create_claim(conn, payload)


@router.get("/api/claims/{claim_id}/tracking")
def tracking(claim_id: str, conn: Connection = Depends(get_conn)) -> dict:
    return services.get_tracking(conn, claim_id)


@router.patch("/api/claims/{claim_id}/documents")
def update_documents(
    claim_id: str,
    payload: DocumentsUpdateIn,
    conn: Connection = Depends(get_conn),
) -> dict:
    return services.update_documents(conn, claim_id, payload.documents)


@router.post("/api/claims/{claim_id}/ncb-decision")
def ncb_decision(
    claim_id: str,
    payload: NcbDecisionIn,
    conn: Connection = Depends(get_conn),
) -> dict:
    return services.ncb_decision(conn, claim_id, payload.decision)
