"""End-to-end check for the ClaimDesk workflow.

Starts an isolated API on port 8099 against a dedicated ``claimdesk_e2e``
database, then exercises filing, tracking, ops actions, persistence across
a restart, seed reset, and the provided practice checker.

Run from ``backend/``:
    uv run python scripts/e2e_check.py
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from psycopg import connect

from backend.config import database_url

PORT = 8099
BASE = f"http://127.0.0.1:{PORT}"
DB_NAME = "claimdesk_e2e"
BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def _urls() -> tuple[str, str]:
    base = database_url().rsplit("/", 1)[0]
    return f"{base}/{DB_NAME}", f"{base}/postgres"


def _reset_database() -> None:
    _, admin_url = _urls()
    with connect(admin_url, autocommit=True) as conn:
        conn.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            "WHERE datname = %s AND pid <> pg_backend_pid()",
            (DB_NAME,),
        )
        conn.execute(f'DROP DATABASE IF EXISTS "{DB_NAME}" WITH (FORCE)')
        conn.execute(f'CREATE DATABASE "{DB_NAME}"')


def _start(env: dict[str, str]) -> subprocess.Popen:
    return subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(PORT),
            "--log-level",
            "warning",
        ],
        cwd=str(BACKEND_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


def _wait_until_ready(proc: subprocess.Popen, timeout: float = 30.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            output = proc.stdout.read() if proc.stdout else ""
            raise RuntimeError(f"API exited during startup:\n{output}")
        try:
            with urllib.request.urlopen(BASE + "/health", timeout=1) as response:
                if response.status == 200:
                    return
        except (urllib.error.URLError, OSError):
            time.sleep(0.25)
    raise RuntimeError("API did not become ready within 30 seconds.")


def _request(
    method: str, path: str, body: dict | None = None
) -> tuple[int, dict]:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        BASE + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read() or b"{}")


def _get(path: str) -> tuple[int, dict]:
    return _request("GET", path)


def _post(path: str, body: dict | None = None) -> tuple[int, dict]:
    return _request("POST", path, body)


def _patch(path: str, body: dict) -> tuple[int, dict]:
    return _request("PATCH", path, body)


def _put(path: str, body: dict) -> tuple[int, dict]:
    return _request("PUT", path, body)


def _timeline_contains(tracking: dict, needle: str) -> bool:
    return any(needle in str(item.get("detail", "")) for item in tracking["timeline"])


def run() -> None:
    print("1. reset the isolated database")
    _reset_database()
    test_url, _ = _urls()
    env = {**__import__("os").environ, "DATABASE_URL": test_url}
    proc = _start(env)
    try:
        _wait_until_ready(proc)
        status, body = _post("/api/admin/reset")
        expect(status == 200 and body == {}, "reset should return {}")

        print("2. verify policy number + registration")
        status, policy = _post(
            "/api/customer/verify",
            {"policy_no": "MP-1001", "reg_no": "KA-01-AB-1234"},
        )
        expect(status == 200 and policy["vehicle"]["reg_no"] == "KA-01-AB-1234", "verify failed")
        status, _ = _post(
            "/api/customer/verify",
            {"policy_no": "MP-1001", "reg_no": "KA-99-ZZ-9999"},
        )
        expect(status == 404, "wrong registration should fail")

        print("3. file a claim with missing documents")
        claim_body = {
            "claim_id": "CL-E2E-1",
            "policy_no": "MP-1001",
            "claim_type": "glass",
            "incident_date": "2026-12-05",
            "reported_at": "2026-12-05T10:00:00",
            "garage_id": "G-01",
            "description": "Stone cracked the windshield on the airport road.",
            "declarations": {
                "driver_had_valid_licence": True,
                "alcohol_involved": False,
                "commercial_use": False,
                "cause": "collision",
            },
            "documents_submitted": ["RC"],
            "estimate": [
                {"item": "Windshield", "part_type": "glass", "amount_inr": 6000},
                {"item": "Labour", "part_type": "labour", "amount_inr": 500},
            ],
        }
        status, created = _post("/api/claims", claim_body)
        expect(status == 200, f"claim filing failed: {created}")
        expect(created["status"] == "DOCS_PENDING", "expected DOCS_PENDING")
        expect(
            created["missing_documents"] == ["PHOTOS", "REPAIR_ESTIMATE"],
            "missing documents mismatch",
        )
        expect(
            created["notifications"] == ["ACK", "DOCS_MISSING"],
            "notifications mismatch",
        )
        expect(created["estimated_payable_inr"] == 5500, "payable mismatch")

        print("4. read customer tracking")
        status, tracking = _get("/api/claims/CL-E2E-1/tracking")
        expect(status == 200 and tracking["status"] == "DOCS_PENDING", "tracking failed")
        expect(
            tracking["next_step"]["action"] == "ADD_DOCUMENTS",
            "next step should ask for documents",
        )
        expect(
            tracking["missing_documents"] == ["PHOTOS", "REPAIR_ESTIMATE"],
            "tracking missing documents mismatch",
        )

        print("5. update the document checklist")
        status, tracking = _patch(
            "/api/claims/CL-E2E-1/documents",
            {"documents": ["RC", "PHOTOS", "REPAIR_ESTIMATE"]},
        )
        expect(status == 200 and tracking["status"] == "FAST_TRACK_APPROVED", "docs update failed")
        expect(tracking["estimated_payable_inr"] == 5500, "payable after docs mismatch")

        print("6. find the claim in the ops queue")
        status, queue = _get("/api/ops/claims?search=CL-E2E-1")
        expect(status == 200 and len(queue) == 1, "ops search failed")

        print("7. add a private note")
        status, _ = _post(
            "/api/ops/claims/CL-E2E-1/notes",
            {"note": "Internal: verify the photo set.", "customer_visible": False},
        )
        expect(status == 200, "private note failed")
        _, tracking = _get("/api/claims/CL-E2E-1/tracking")
        expect(
            not _timeline_contains(tracking, "verify the photo set"),
            "private note leaked to the customer",
        )

        print("8. enter a garage estimate")
        status, detail = _put(
            "/api/ops/claims/CL-E2E-1/estimate",
            {
                "lines": [
                    {"item": "Windshield", "part_type": "glass", "amount_inr": 7000},
                    {"item": "Labour", "part_type": "labour", "amount_inr": 800},
                ]
            },
        )
        expect(status == 200, "garage estimate failed")
        expect(detail["customer_estimate_total"] == 6500, "customer estimate changed")
        expect(detail["ops_estimate_total"] == 7800, "ops estimate total mismatch")
        expect(detail["claim"]["estimated_payable_inr"] == 6800, "payout mismatch")
        expect(
            "REPAIR_ESTIMATE" in detail["claim"]["documents_submitted"],
            "REPAIR_ESTIMATE checklist item was affected",
        )

        print("9. approve the claim with a customer message")
        status, detail = _patch(
            "/api/ops/claims/CL-E2E-1/status",
            {
                "status": "APPROVED",
                "approved_amount_inr": 6800,
                "message": "Approved after review.",
            },
        )
        expect(status == 200 and detail["claim"]["status"] == "APPROVED", "status update failed")
        _, tracking = _get("/api/claims/CL-E2E-1/tracking")
        expect(tracking["status"] == "APPROVED", "customer tracking did not update")
        expect(tracking["approved_amount_inr"] == 6800, "approved amount missing")
        expect(_timeline_contains(tracking, "Approved after review"), "customer message missing")

        print("10. escalate priority with a reason")
        status, detail = _post(
            "/api/ops/claims/CL-E2E-1/priority",
            {"priority": "ESCALATED", "reason": "Customer complaint"},
        )
        expect(status == 200 and detail["claim"]["priority"] == "ESCALATED", "escalation failed")
        _, queue = _get("/api/ops/claims")
        expect(queue[0]["claim_id"] == "CL-E2E-1", "escalated claim is not first")
        _, tracking = _get("/api/claims/CL-E2E-1/tracking")
        expect(
            not _timeline_contains(tracking, "Customer complaint"),
            "escalation reason leaked to the customer",
        )

        print("11. restart the API and verify persistence")
        proc.terminate()
        proc.wait(timeout=15)
        proc = _start(env)
        _wait_until_ready(proc)
        status, detail = _get("/api/ops/claims/CL-E2E-1")
        expect(status == 200, "claim did not survive the restart")
        expect(detail["claim"]["status"] == "APPROVED", "status lost on restart")
        expect(detail["claim"]["approved_amount_inr"] == 6800, "approved amount lost")
        expect(detail["claim"]["priority"] == "ESCALATED", "priority lost on restart")
        expect(detail["ops_estimate_total"] == 7800, "estimate lost on restart")
        expect(
            any(
                "verify the photo set" in str(event.get("summary", ""))
                for event in detail["events"]
            ),
            "private note lost on restart",
        )

        print("12. closed claims are read-only")
        status, detail = _patch(
            "/api/ops/claims/CL-E2E-1/status",
            {"status": "SETTLED", "approved_amount_inr": 6800},
        )
        expect(
            status == 200 and detail["claim"]["status"] == "SETTLED",
            "settling the claim failed",
        )
        status, body = _patch(
            "/api/ops/claims/CL-E2E-1/status",
            {"status": "APPROVED", "approved_amount_inr": 6800},
        )
        expect(status == 409, f"closed claim accepted a status change: {body}")
        status, body = _post(
            "/api/ops/claims/CL-E2E-1/notes",
            {"note": "Should be rejected.", "customer_visible": False},
        )
        expect(status == 409, f"closed claim accepted a note: {body}")
        status, body = _put(
            "/api/ops/claims/CL-E2E-1/estimate",
            {"lines": [{"item": "Windshield", "part_type": "glass", "amount_inr": 1}]},
        )
        expect(status == 409, f"closed claim accepted an estimate: {body}")
        status, body = _post(
            "/api/ops/claims/CL-E2E-1/priority",
            {"priority": "NORMAL"},
        )
        expect(status == 409, f"closed claim accepted an escalation change: {body}")
        status, body = _patch(
            "/api/claims/CL-E2E-1/documents",
            {"documents": ["RC"]},
        )
        expect(status == 409, f"closed claim accepted a document update: {body}")
        _, tracking = _get("/api/claims/CL-E2E-1/tracking")
        expect(tracking["status"] == "SETTLED", "settled status missing from tracking")

        print("13. fire and natural-calamity claim types")
        status, created = _post(
            "/api/claims",
            {
                "claim_id": "CL-E2E-FIRE",
                "policy_no": "MP-1003",
                "claim_type": "fire",
                "incident_date": "2026-12-01",
                "reported_at": "2026-12-01T09:30:00",
                "garage_id": "G-01",
                "description": "Engine bay caught fire while parked.",
                "declarations": {
                    "driver_had_valid_licence": True,
                    "alcohol_involved": False,
                    "commercial_use": False,
                    "cause": "fire",
                },
                "documents_submitted": ["RC"],
                "estimate": [
                    {"item": "Wiring loom", "part_type": "metal", "amount_inr": 9000}
                ],
            },
        )
        expect(status == 200, f"fire claim failed: {created}")
        expect(created["status"] == "DOCS_PENDING", "fire claim should wait on documents")
        expect(
            created["missing_documents"] == ["PHOTOS", "REPAIR_ESTIMATE"],
            f"fire documents mismatch: {created['missing_documents']}",
        )
        status, created = _post(
            "/api/claims",
            {
                "claim_id": "CL-E2E-CALAMITY",
                "policy_no": "MP-1004",
                "claim_type": "natural calamity",
                "incident_date": "2026-12-02",
                "reported_at": "2026-12-02T08:00:00",
                "description": "Cyclone debris damaged the roof and doors.",
                "declarations": {
                    "driver_had_valid_licence": True,
                    "alcohol_involved": False,
                    "commercial_use": False,
                    "cause": "natural_calamity",
                },
                "documents_submitted": ["RC", "PHOTOS", "REPAIR_ESTIMATE"],
                "estimate": [
                    {"item": "Roof panel", "part_type": "metal", "amount_inr": 20000}
                ],
            },
        )
        expect(status == 200, f"natural-calamity claim failed: {created}")
        expect(created["missing_documents"] == [], "calamity documents mismatch")
        _, detail = _get("/api/ops/claims/CL-E2E-CALAMITY")
        expect(
            detail["claim"]["claim_type"] == "flood",
            "natural calamity should map to the flood type",
        )
        status, rejected = _post(
            "/api/claims",
            {
                "policy_no": "MP-1005",
                "claim_type": "meteor strike",
                "incident_date": "2026-12-02",
                "description": "Not a real claim type.",
                "documents_submitted": [],
            },
        )
        expect(status == 422, "unknown claim type should be rejected")

        print("14. reset and verify the seed is restored")
        status, body = _post("/api/admin/reset")
        expect(status == 200 and body == {}, "reset failed")
        status, _ = _get("/api/ops/claims/CL-E2E-1")
        expect(status == 404, "test claim survived the reset")
        _, queue = _get("/api/ops/claims")
        expect(len(queue) == 13, f"expected 13 seed claims, found {len(queue)}")
        status, sla = _post(
            "/api/admin/run-sla", {"now": "2026-12-12T18:00:00"}
        )
        expect(status == 200, "run-sla failed")
        expect(
            sla["actions"]
            == [
                {"claim_id": "CL-0111", "action": "REMINDER_SENT"},
                {"claim_id": "CL-0113", "action": "AUTO_CLOSED"},
                {"claim_id": "CL-0115", "action": "SLA_BREACH"},
            ],
            f"unexpected SLA actions: {sla['actions']}",
        )

        print("15. run the provided practice checker")
        checker = REPO_ROOT / "check_practice.py"
        completed = subprocess.run(
            [sys.executable, str(checker), BASE],
            capture_output=True,
            text=True,
            timeout=300,
        )
        print(completed.stdout.strip())
        expect(
            "PRACTICE: 7/7 claims match" in completed.stdout,
            "check_practice.py did not report 7/7",
        )

        print("\nE2E: PASS")
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    run()
