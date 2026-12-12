# ClaimDesk backend

Demo FastAPI server serving the JSON seed data in `../data/` (read-only; no
database yet).

## Run

```bash
uv run fastapi dev src/backend/main.py
```

- API: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs
- Scalar API reference: http://127.0.0.1:8000/scalar
- OpenAPI document: http://127.0.0.1:8000/openapi.json

## Endpoints

| Method | Path                    | Description            |
| ------ | ----------------------- | ---------------------- |
| GET    | `/health`               | Liveness check         |
| GET    | `/api/claims`           | All seed claims        |
| GET    | `/api/claims/{claim_id}`| Single claim (404 if missing) |
| GET    | `/api/garages`          | Partner garages        |
| GET    | `/api/policies`         | Motor policies         |

CORS is pre-configured for the Vite dev servers (`localhost:5173`/`5174`).
Response models are typed Pydantic schemas matching the seed JSON, so the
OpenAPI document carries real schemas.
