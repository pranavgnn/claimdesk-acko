"""ClaimDesk demo API.

Serves the JSON seed data in `data/` over HTTP for the customer and ops
frontends. Read-only: no database yet, the JSON files are the source of truth.

Run from `backend/`:
    uv run fastapi dev src/backend/main.py

Docs:
    http://127.0.0.1:8000/docs    (Swagger UI)
    http://127.0.0.1:8000/scalar  (Scalar API reference)
"""

import json
from datetime import date, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from scalar_fastapi import add_scalar_reference

# backend/src/backend/main.py -> repo root is three levels up.
DATA_DIR = Path(__file__).resolve().parents[3] / "data"


# --- Response models (typed so /openapi.json carries real schemas) ---------


class Declarations(BaseModel):
    driver_had_valid_licence: bool
    alcohol_involved: bool
    commercial_use: bool
    cause: str


class EstimateItem(BaseModel):
    item: str
    part_type: str
    amount_inr: int


class Claim(BaseModel):
    claim_id: str
    policy_no: str
    claim_type: str
    incident_date: date
    reported_at: datetime
    garage_id: str | None = None
    description: str
    declarations: Declarations
    documents_submitted: list[str]
    estimate: list[EstimateItem]
    status: str
    status_updated_at: datetime
    reminders_sent: int
    last_reminder_at: datetime | None = None
    approved_amount_inr: int | None = None


class Garage(BaseModel):
    garage_id: str
    name: str
    city: str
    network: bool


class Vehicle(BaseModel):
    make_model: str
    reg_no: str
    first_registration_date: date


class Policy(BaseModel):
    policy_no: str
    holder_first_name: str
    city: str
    vehicle: Vehicle
    idv_inr: int
    start_date: date
    end_date: date
    zero_dep_addon: bool
    ncb_percent: int
    base_od_premium_inr: int


# --- Seed data loading -------------------------------------------------------


def _load(name: str) -> dict:
    with (DATA_DIR / name).open(encoding="utf-8") as f:
        return json.load(f)


_claims: list[Claim] = [
    Claim.model_validate(c) for c in _load("seed_claims.json")["claims"]
]
_garages: list[Garage] = [
    Garage.model_validate(g) for g in _load("garages.json")["garages"]
]
_policies: list[Policy] = [
    Policy.model_validate(p) for p in _load("policies.json")["policies"]
]


# --- App ---------------------------------------------------------------------

app = FastAPI(
    title="ClaimDesk API",
    version="0.1.0",
    description="Demo API serving ClaimDesk seed data (claims, garages, policies).",
    openapi_tags=[
        {"name": "Health", "description": "Liveness check."},
        {"name": "Claims", "description": "Insurance claims under assessment."},
        {"name": "Garages", "description": "Partner garages, network and out-of-network."},
        {"name": "Policies", "description": "Motor policies referenced by claims."},
    ],
)

# Keep Swagger UI at /docs and add Scalar at /scalar (both render /openapi.json).
add_scalar_reference(app)

# Vite dev servers: customer-app (5173) and ops-app (5174).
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


@app.get("/health", tags=["Health"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/claims", response_model=list[Claim], tags=["Claims"])
def list_claims() -> list[Claim]:
    return _claims


@app.get("/api/claims/{claim_id}", response_model=Claim, tags=["Claims"])
def get_claim(claim_id: str) -> Claim:
    for claim in _claims:
        if claim.claim_id == claim_id:
            return claim
    raise HTTPException(status_code=404, detail=f"Claim {claim_id} not found")


@app.get("/api/garages", response_model=list[Garage], tags=["Garages"])
def list_garages() -> list[Garage]:
    return _garages


@app.get("/api/policies", response_model=list[Policy], tags=["Policies"])
def list_policies() -> list[Policy]:
    return _policies
