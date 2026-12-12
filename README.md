# ClaimDesk

Motor insurance claims, from first notice to settlement — one app for
customers, one for ops. Demo stage: seed data, no database yet.

## Layout

```
frontend/               pnpm + Turborepo monorepo (shadcn/ui)
  apps/customer-app/    customer-facing Vite app (port 5173)
  apps/ops-app/         ops-facing Vite app (port 5174)
  packages/ui/          shared shadcn/ui components (@workspace/ui)
backend/                FastAPI demo API serving data/*.json seeds
data/                   seed JSON: claims, policies, garages
compose.yaml            postgres:17-alpine + Garage (S3) dev stack
garage.toml             Garage single-node config (dev-only tokens)
```

## Quick start

1. **Infrastructure** (Postgres + S3-compatible object storage):

   ```bash
   cp .env.example .env   # fill in real values
   docker compose up -d
   ```

   - Postgres: `localhost:5432` (healthchecked)
   - Garage S3: `localhost:3900` · Admin: `localhost:3903` (dev tokens in `garage.toml` — regenerate before any real deployment)
   - Garage CLI: `docker compose exec garage /garage status`

2. **API**:

   ```bash
   cd backend
   uv run fastapi dev src/backend/main.py
   ```

   - API: http://127.0.0.1:8000 · Swagger UI: `/docs` · Scalar: `/scalar`

3. **Frontends**:

   ```bash
   cd frontend
   pnpm install
   pnpm dev        # customer-app :5173, ops-app :5174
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
