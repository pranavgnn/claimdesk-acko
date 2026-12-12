"""ClaimDesk API.

Motor insurance claims from first notice to settlement. The API owns all
authoritative claim outcomes, money, triage, SLA actions, and the audit
trail. Postgres is seeded from the JSON files in ``data/`` on first start
and can be restored with ``POST /api/admin/reset``.

Run from ``backend/``:
    uv run uvicorn backend.main:app --port 8000
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from scalar_fastapi import add_scalar_reference

from .db import apply_schema, close_pool, connection, open_pool
from .repository import seed_if_empty
from .routers import admin, customer, meta, ops
from .services import ServiceError


@asynccontextmanager
async def lifespan(_: FastAPI):
    open_pool()
    apply_schema()
    with connection() as conn:
        seed_if_empty(conn)
    yield
    close_pool()


app = FastAPI(
    title="ClaimDesk API",
    version="0.2.0",
    description=(
        "Motor claims for customers and ops. Postgres-backed, with a "
        "deterministic adjudication engine and an auditable ops workflow."
    ),
    lifespan=lifespan,
    openapi_tags=[
        {"name": "Health", "description": "Liveness check."},
        {"name": "Customer", "description": "Policy verification and claim filing."},
        {"name": "Ops", "description": "Claims queue, detail, and actions."},
        {"name": "Admin", "description": "Seed reset and SLA processing."},
        {"name": "Claims", "description": "Compatibility read endpoints."},
        {"name": "Garages", "description": "Partner garages."},
        {"name": "Policies", "description": "Motor policies."},
    ],
)

add_scalar_reference(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(ServiceError)
async def service_error_handler(
    _: Request, exc: ServiceError
) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


app.include_router(meta.router)
app.include_router(customer.router)
app.include_router(ops.router)
app.include_router(admin.router)
