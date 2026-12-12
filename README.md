# ClaimDesk

Motor insurance claims, from first notice to settlement — a customer app for
filing and tracking, an ops console for triage and decisions, and a Postgres
backend that owns every authoritative outcome.

The two-user workflow is deliberately unauthenticated. Claims are adjudicated by
deterministic policy rules (depreciation, excess, zero-depreciation add-on, NCB),
triaged into a queue, and audited in an append-only event trail.

## Quick start

Prerequisites: Docker, [uv](https://docs.astral.sh/uv/), and
[pnpm](https://pnpm.io/) (Node 20.19+).

**One command** — starts Postgres, installs dependencies if needed, then runs the
API and both apps:

```bash
python dev.py
```

| App             | URL                            |
| --------------- | ------------------------------ |
| Customer portal | http://localhost:5173          |
| Ops console     | http://localhost:5174          |
| API docs        | http://127.0.0.1:8000/docs     |

**Or start each piece manually** (three commands):

```bash
cp .env.example .env && docker compose up -d postgres
cd backend && uv sync && uv run uvicorn backend.main:app --port 8000
cd frontend && pnpm install && pnpm dev
```

The Vite apps hot-reload. The API runs without a file watcher, so restart the
second command after changing code under `backend/`.

`dev.py` creates `.env` from `.env.example` if it is missing. Postgres data lives
in the Compose volume, so claims survive API restarts. Garage (S3) is part of the
Compose stack for future document uploads but is not used in this scope.

## Try the demo

Sign in as a customer with a seeded policy — the registration must match:

| Policy  | Holder | Registration  | Vehicle         |
| ------- | ------ | ------------- | --------------- |
| MP-1001 | Arjun  | KA-01-AB-1234 | Hyundai i20     |
| MP-1002 | Sneha  | MH-12-CD-5678 | Maruti Swift    |
| MP-1003 | Imran  | TS-09-EF-2468 | Honda City      |
| MP-1012 | Divya  | KL-07-YZ-9900 | Honda Amaze     |

1. **File a claim** in the customer app. Pick a type (accident, fire, theft,
   flood/natural calamity, or broken glass), describe the incident, tick the
   documents you have, and optionally add repair-estimate lines. Theft claims
   skip garage selection and settle at IDV minus the ₹1,000 excess.
2. **Track it** with the returned `CL-####` reference: status timeline, missing
   documents, payout estimate, and the next step. Missing documents can be added
   later, and NCB advisories ask the customer to proceed or withdraw.
3. **Work the queue** in the ops console. Filters and search sit above a queue
   ordered escalated-first, then oldest-first. Open a claim to see policy,
   vehicle, declarations, documents, customer vs garage estimates, and the audit
   trail. From there you can update status, add private or customer-visible
   notes, enter the garage estimate, and escalate with a reason. Closed outcomes
   (settled, rejected, auto-closed, withdrawn) are read-only.
4. **Reset** the demo with **Reset demo** in the ops header (or
   `POST /api/admin/reset`); it restores the seed exactly.

The suggested walkthrough: file a claim with only `RC`, add the rest from the
tracking page, enter a garage estimate in ops, approve it, escalate it, restart
the API, then reset. The `e2e_check.py` script below automates all of it.

## API

All money is INR. Timestamps are naive IST, formatted `YYYY-MM-DDTHH:MM:SS`.

| Method | Path                              | Purpose                                |
| ------ | --------------------------------- | -------------------------------------- |
| GET    | `/health`                         | Liveness                               |
| POST   | `/api/customer/verify`            | Policy number + registration check     |
| GET    | `/api/customer/garages`           | Garages, optionally `?city=`           |
| POST   | `/api/claims`                     | File a claim (practice-shaped object)  |
| GET    | `/api/claims/{id}/tracking`       | Customer-safe tracking view            |
| PATCH  | `/api/claims/{id}/documents`      | Update the document checklist          |
| POST   | `/api/claims/{id}/ncb-decision`   | `{"decision": "proceed" \| "withdraw"}` |
| GET    | `/api/ops/claims`                 | Queue (`search`, `status`, `claim_type`, `priority`) |
| GET    | `/api/ops/claims/{id}`            | Full ops detail + audit trail          |
| PATCH  | `/api/ops/claims/{id}/status`     | Status, customer message, approved amount |
| POST   | `/api/ops/claims/{id}/notes`      | Note, `customer_visible` flag          |
| PUT    | `/api/ops/claims/{id}/estimate`   | Replace the garage estimate lines      |
| POST   | `/api/ops/claims/{id}/priority`   | Escalate/clear with a reason           |
| POST   | `/api/admin/reset`                | Restore seed data, returns `{}`        |
| POST   | `/api/admin/run-sla`              | Evaluate SLAs at `{"now": "..."}`      |

`POST /api/claims` returns `claim_id`, `status`, `flags`,
`estimated_payable_inr`, `missing_documents`, and `notifications`. It ignores
client-derived fields, preserves a supplied `claim_id`, and ignores `garage_id`
for theft claims. A supplied `Key_Misplacement` declaration satisfies the
both-keys requirement and adds an internal flag.

Five claim types are supported: **accident**, **fire**, **theft**,
**flood / natural calamity**, and **broken glass**. Synonyms are normalised
(`natural calamity`, `cyclone`, `earthquake`, … → flood; `broken glass`,
`windshield` → glass), and unknown types are rejected with `422`. Fire uses the
same checklist as flood and glass (`RC`, `PHOTOS`, `REPAIR_ESTIMATE`).

Settled, rejected, auto-closed, and withdrawn claims are **read-only**: any
status change, note, garage estimate, escalation, or customer document update
returns `409`. The audit trail and tracking view stay available.

## How decisions are made

Pure modules under `backend/src/backend/`:

- **Adjudication** (`adjudication.py`) applies Part A payout rules: metal
  depreciation by completed months (0% ≤6, 5% 7–12, 10% 13–24, 15% 25–36,
  25% 37–48, 35% 49–60, 40% >60), plastic/rubber 50%, fibreglass 30%, paint 25%,
  glass/labour 0%. Zero-depreciation waives depreciation for the first two
  approved claims in the policy year. Payout is depreciated lines minus the
  ₹1,000 excess, clamped to `[0, IDV]`, rounded half-up; theft pays IDV minus
  excess. Invalid licence, alcohol/drugs, commercial use, breakdown, and wear and
  tear zero the payout.
- **Triage** produces the status, flags (`EARLY_CLAIM`, `LATE_INTIMATION`,
  `DUPLICATE_SUSPECTED`, `TOTAL_LOSS_CANDIDATE`, `HIGH_VALUE`,
  `ZERO_DEP_EXHAUSTED`, `NCB_ADVISORY`, …) and customer notifications. Order:
  reject recommendation → documents pending → senior review → manual review →
  NCB confirmation → fast-track (≤ ₹25,000 at a network garage) → manual review.
- **SLA** (`sla.py`) sends document reminders every 72h (max 3), auto-closes
  after 15 days without progress, and raises a breach after 48h in review.

Every change is written to `claim_events` with an actor, internal summary, and
optional customer summary. Private notes, escalation reasons, and rejection
recommendations are never exposed by the tracking endpoint. Notification rows
land in `outbox` for the customer or ops lead.

Seed data comes from `data/policies.json`, `data/garages.json`, and
`data/seed_claims.json`; the schema is applied idempotently on startup and the
seed is loaded when the claims table is empty.

## Tests

```bash
cd backend
uv run pytest                       # pure adjudication + SLA tests
uv run python scripts/e2e_check.py  # isolated DB, full workflow, restart, reset
```

With the API running, the acceptance checker can also run directly:

```bash
python check_practice.py http://127.0.0.1:8000
```

Frontend checks:

```bash
cd frontend
pnpm typecheck && pnpm lint && pnpm build
```

## Layout

```
dev.py                      one-command local stack
frontend/
  apps/customer-app/        customer portal (Vite, port 5173)
  apps/ops-app/             ops console (Vite, port 5174)
  packages/ui/              shared shadcn/ui components (@workspace/ui)
backend/
  src/backend/              FastAPI app, pure adjudication/SLA, Postgres access
  scripts/e2e_check.py      end-to-end workflow check
  tests/                    pytest suites
data/                       seeds: policies, garages, claims, practice fixtures
compose.yaml                postgres:17-alpine + Garage (S3) dev stack
garage.toml                 Garage single-node config (dev-only tokens)
```

## Adding shared UI components

From `frontend/`, targeting either app (components land in `packages/ui`):

```bash
pnpm dlx shadcn@latest add <component> -c apps/customer-app
```

Import from either app:

```tsx
import { Button } from "@workspace/ui/components/button";
```
