"""Health, policy, garage, and compatibility routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from psycopg import Connection

from .. import repository as repo
from .. import services
from ..db import get_conn

router = APIRouter()


@router.get("/health", tags=["Health"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/api/policies", tags=["Policies"])
def list_policies(conn: Connection = Depends(get_conn)) -> list[dict]:
    return repo.list_policies(conn)


@router.get("/api/garages", tags=["Garages"])
def list_garages(conn: Connection = Depends(get_conn)) -> list[dict]:
    return repo.list_garages(conn)


@router.get("/api/claims", tags=["Claims"])
def list_claims(conn: Connection = Depends(get_conn)) -> list[dict]:
    return services.list_ops_claims(conn)


@router.get("/api/claims/{claim_id}", tags=["Claims"])
def get_claim(claim_id: str, conn: Connection = Depends(get_conn)) -> dict:
    return services.get_tracking(conn, claim_id)
