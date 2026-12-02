# ClaimGuard AI

ClaimGuard AI is a claims intake and supervisor-review application. It exposes a FastAPI backend and a React/Vite frontend for creating policies and claims and identifying claims that need human review.

## Project structure

```text
backend/
  app/
    api/routes/       FastAPI route handlers
    core/             Application configuration
    db/               SQLAlchemy database setup
    models/           Database models
    schemas/          API request and response models
    services/         Claim review business logic
  migrations/         Alembic migrations
  tests/              Backend tests
frontend/
  src/                React application
  public/             Static frontend assets
.env                  Environment configuration
```

## Prerequisites

- Python 3.10 or newer
- Node.js 20 or newer
- PostgreSQL, if using the default environment database configuration
- SQLite can be used for local development

## Configuration

Create or update the root `.env` file:

```env
CLAIMGUARD_DATABASE_URL=sqlite:///./claimguard.db
CLAIMGUARD_API_KEY=replace-with-a-long-random-secret
```

For PostgreSQL:

```env
CLAIMGUARD_DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/claimguard
CLAIMGUARD_API_KEY=replace-with-a-long-random-secret
```

API requests to protected endpoints require:

```text
X-API-Key: replace-with-a-long-random-secret
```

## Backend setup

From the repository root:

```powershell
cd backend
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The API will be available at:

- API: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

## Frontend setup

In a second terminal:

```powershell
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

Open http://127.0.0.1:5173/.

## Database migrations

Create a migration after changing SQLAlchemy models:

```powershell
cd backend
python -m alembic revision --autogenerate -m "describe the change"
python -m alembic upgrade head
```

To return to a previous revision:

```powershell
python -m alembic downgrade -1
```

## API endpoints

All endpoints below use the `/api/v1` prefix and require `X-API-Key`.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Service health check |
| `POST` | `/policies` | Create an insurance policy |
| `GET` | `/policies/{policy_number}` | Retrieve a policy |
| `POST` | `/claims` | Submit a claim for review |
| `GET` | `/claims` | List claims |
| `GET` | `/claims/{claim_id}` | Retrieve a claim |

Example claim request:

```json
{
  "external_claim_id": "EXT-001",
  "policy_number": "POL-1001",
  "claimant_name": "A. Example",
  "incident_date": "2026-03-10",
  "claimed_amount": "150000.00",
  "injury_or_damage_type": "Vehicle damage"
}
```

Claims are saved with `PENDING_REVIEW` status. Review reasons can include:

- `POLICY_INACTIVE`
- `INCIDENT_OUTSIDE_POLICY_PERIOD`
- `CLAIM_EXCEEDS_COVERAGE_LIMIT`
- `MISSING_INFORMATION`
- `CONTRADICTORY_INFORMATION`
- `POLICY_NOT_FOUND`

## Tests

Run the backend test suite from the `backend` directory:

```powershell
python -m pytest -q
```

## Frontend build

Create a production frontend build:

```powershell
cd frontend
npm run build
npm run preview
```
