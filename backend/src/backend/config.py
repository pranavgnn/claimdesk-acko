"""Runtime configuration for the ClaimDesk API."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from urllib.parse import quote_plus
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = REPO_ROOT / "data"
load_dotenv(REPO_ROOT / ".env")

IST = ZoneInfo("Asia/Kolkata")


def database_url() -> str:
    explicit = os.getenv("DATABASE_URL")
    if explicit:
        return explicit
    user = os.getenv("POSTGRES_USER", "claimdesk")
    password = os.getenv("POSTGRES_PASSWORD", "change-me")
    host = os.getenv("POSTGRES_HOST", "127.0.0.1")
    port = os.getenv("POSTGRES_PORT", "5432")
    database = os.getenv("POSTGRES_DB", "claimdesk")
    return (
        f"postgresql://{quote_plus(user)}:{quote_plus(password)}"
        f"@{host}:{port}/{database}"
    )


def now_ist() -> datetime:
    """Current IST wall-clock time, naive, as stored throughout the API."""

    return datetime.now(IST).replace(tzinfo=None, microsecond=0)


STATUSES = (
    "REJECT_RECOMMENDED",
    "DOCS_PENDING",
    "SENIOR_REVIEW",
    "MANUAL_REVIEW",
    "CUSTOMER_CONFIRMATION_PENDING",
    "FAST_TRACK_APPROVED",
    "APPROVED",
    "REJECTED",
    "SETTLED",
    "AUTO_CLOSED",
    "WITHDRAWN",
)

OPS_SELECTABLE_STATUSES = frozenset(STATUSES)
