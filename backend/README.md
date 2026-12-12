# ClaimDesk backend

FastAPI + Postgres API behind the ClaimDesk customer and ops apps. The server
owns every authoritative claim outcome: payout maths, triage, SLA actions,
status transitions, and the append-only audit trail.

## Run

From the repository root, `python dev.py` starts everything. To run the API
alone, start Postgres first and then:

```bash
uv sync
uv run uvicorn backend.main:app --port 8000
```

- API: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs
- Scalar API reference: http://127.0.0.1:8000/scalar
- OpenAPI document: http://127.0.0.1:8000/openapi.json

Connection settings come from the root `.env` (`POSTGRES_*`). The schema is
applied idempotently on startup, and the JSON seeds in `../data/` are loaded when
the claims table is empty.

## Endpoints

| Method | Path                            | Description                                |
| ------ | ------------------------------- | ------------------------------------------ |
| GET    | `/health`                       | Liveness check                             |
| POST   | `/api/customer/verify`          | Policy number + registration check         |
| GET    | `/api/customer/garages`         | Partner garages, optional `?city=`         |
| POST   | `/api/claims`                   | File a claim, returns triage result        |
| GET    | `/api/claims/{id}/tracking`     | Customer-safe tracking view                |
| PATCH  | `/api/claims/{id}/documents`    | Update the document checklist              |
| POST   | `/api/claims/{id}/ncb-decision` | Customer proceeds or withdraws             |
| GET    | `/api/ops/claims`               | Queue with `search`/`status`/`claim_type`/`priority` |
| GET    | `/api/ops/claims/{id}`          | Ops detail with policy, estimates, history |
| PATCH  | `/api/ops/claims/{id}/status`   | Status, customer message, approved amount  |
| POST   | `/api/ops/claims/{id}/notes`    | Private or customer-visible note           |
| PUT    | `/api/ops/claims/{id}/estimate` | Replace the garage estimate lines          |
| POST   | `/api/ops/claims/{id}/priority` | Escalate or clear with a reason            |
| POST   | `/api/admin/reset`              | Restore the seed data exactly              |
| POST   | `/api/admin/run-sla`            | Evaluate SLAs at a supplied timestamp      |

## Rules

Pure, framework-free modules:

- `adjudication.py` — depreciation by part type and vehicle age, ₹1,000 excess,
  zero-depreciation add-on, NCB, exclusions, theft-at-IDV.
- `sla.py` — document reminders every 72h (max 3), auto-close after 15 days,
  review breach after 48h.

Triage order, flags, and notification codes are documented in the root
`README.md`. Claim types are normalised to accident, fire, theft, flood
(including other natural calamities), and glass before adjudication. Settled,
rejected, auto-closed, and withdrawn claims are read-only: mutations return
`409` and the audit trail stays readable. `services.py` orchestrates the rules,
`repository.py` holds the SQL, and every mutation writes a `claim_events` row
plus any `outbox` notifications.

## Tests

```bash
uv run pytest                       # pure adjudication + SLA tests
uv run python scripts/e2e_check.py  # isolated DB, full workflow, restart, reset
```

`e2e_check.py` creates `claimdesk_e2e`, runs the API on port 8099, and leaves the
main database untouched. CORS is configured for the Vite dev servers
(`localhost:5173`/`5174`).
