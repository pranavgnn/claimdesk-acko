"""Admin and demo-control routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from psycopg import Connection

from .. import services
from ..config import now_ist
from ..db import get_conn
from ..schemas import RunSlaIn, RunSlaOut

router = APIRouter(prefix="/api/admin", tags=["Admin"])


@router.post("/reset")
def reset(conn: Connection = Depends(get_conn)) -> dict:
    services.reset_database(conn)
    return {}


@router.post("/run-sla", response_model=RunSlaOut)
def run_sla(payload: RunSlaIn, conn: Connection = Depends(get_conn)) -> dict:
    now = payload.now or now_ist()
    return {"actions": services.run_sla(conn, now)}
