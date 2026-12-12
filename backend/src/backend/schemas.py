"""Pydantic request and response contracts."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Declarations(BaseModel):
    model_config = ConfigDict(extra="ignore")

    driver_had_valid_licence: bool = True
    alcohol_involved: bool = False
    commercial_use: bool = False
    cause: str = "collision"
    key_misplaced: bool = False
    key_misplacement_note: str | None = None


class EstimateLineIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    item: str = Field(min_length=1, max_length=200)
    part_type: str = Field(min_length=1, max_length=40)
    amount_inr: int = Field(ge=0, le=100_000_000)


class ClaimCreate(BaseModel):
    model_config = ConfigDict(extra="ignore")

    claim_id: str | None = Field(default=None, min_length=1, max_length=64)
    policy_no: str = Field(min_length=1, max_length=64)
    claim_type: Literal["accident", "theft", "flood", "glass"]
    incident_date: date
    reported_at: datetime | None = None
    garage_id: str | None = Field(default=None, max_length=32)
    description: str = Field(min_length=1, max_length=4000)
    declarations: Declarations = Field(default_factory=Declarations)
    documents_submitted: list[str] = Field(default_factory=list, max_length=50)
    estimate: list[EstimateLineIn] = Field(default_factory=list, max_length=100)


class ClaimCreatedOut(BaseModel):
    claim_id: str
    status: str
    flags: list[str]
    estimated_payable_inr: int
    missing_documents: list[str]
    notifications: list[str]
    customer_pays_inr: int


class RunSlaIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    now: datetime | None = None


class SlaActionOut(BaseModel):
    claim_id: str
    action: Literal["REMINDER_SENT", "AUTO_CLOSED", "SLA_BREACH"]


class RunSlaOut(BaseModel):
    actions: list[SlaActionOut]


class VerifyIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    policy_no: str = Field(min_length=1, max_length=64)
    reg_no: str = Field(min_length=1, max_length=32)


class DocumentsUpdateIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    documents: list[str] = Field(default_factory=list, max_length=50)


class NcbDecisionIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    decision: Literal["proceed", "withdraw"]


class StatusUpdateIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    status: str
    message: str | None = Field(default=None, max_length=2000)
    approved_amount_inr: int | None = Field(default=None, ge=0)


class NoteIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    note: str = Field(min_length=1, max_length=4000)
    customer_visible: bool = False


class EstimateUpdateIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    lines: list[EstimateLineIn] = Field(default_factory=list, max_length=100)


class PriorityIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    priority: Literal["NORMAL", "ESCALATED"]
    reason: str | None = Field(default=None, max_length=1000)
