# ClaimGuard AI

ClaimGuard is a personal insurance dashboard with a FastAPI backend and a
React/Vite frontend. Users create an account, keep their health, bike, car,
home, life, travel, and other policies together, and track claims they add to
their own account.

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
- SQLite for local development (included with Python)
- PostgreSQL only if you choose a PostgreSQL database URL

## Configuration

Copy `.env.example` to `.env`. Keep `.env` local; it is ignored by Git.

```env
CLAIMGUARD_DATABASE_URL=sqlite:///./claimguard.db
CLAIMGUARD_SESSION_TTL_HOURS=12
CLAIMGUARD_SESSION_COOKIE_SECURE=false

# Optional: used for consented, non-identifying insurance guidance.
CLAIMGUARD_GROQ_API_KEY=
CLAIMGUARD_GEMINI_API_KEY=
CLAIMGUARD_OPENROUTER_API_KEY=
CLAIMGUARD_HUGGINGFACE_API_KEY=
```

For PostgreSQL:

```env
CLAIMGUARD_DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/claimguard
```

The frontend provides account registration and sign-in; there is no shared
application API key to enter. Sessions use an HttpOnly cookie and expire after
the configured number of hours. Set `CLAIMGUARD_SESSION_COOKIE_SECURE=true`
when serving the app over HTTPS.

This starter does not yet include email verification, password recovery, or
production rate limiting. Before exposing it publicly, add those controls and
use HTTPS plus encrypted database storage and backups.

Each account can view only its own policies and claims. Existing records from
before account ownership was added remain unassigned and are not automatically
matched to users by name. Assign legacy records only after verifying ownership.
ClaimGuard stores information entered by users; it does not automatically
retrieve claim records from insurers.
Policies include the selected insurer name and an official portal link when
available. Existing policies without a saved insurer receive a clearly marked
sample insurer during migration; replace it with the actual insurer before
relying on the portal link. Newly added claims start as `PENDING_REVIEW`;
account owners can view the recorded claim status in the dashboard. ClaimGuard
does not automatically sync status updates from insurers.

The profile shows the account name and email, requires a phone number, and
allows optional age range, broad region, and household size. Aadhaar and PAN
are not requested. General AI suggestions require explicit consent and send
only selected insurance categories and broad profile categories to one
selected provider; they do not include name, email, phone, policy numbers, or
claim details. Suggestions are general information, not policy quotes or
confirmation of coverage.

The optional AI-assisted claim-intake flow is separate. It requires its own
consent and two different configured providers. Common emails, Indian phone
numbers, Aadhaar-like numbers, PAN-like values, labelled policy/claim
identifiers, and the account holder's exact name are redacted before the text
is sent. Redaction is best-effort, not a guarantee; users must omit unnecessary
medical or other sensitive information. The text is not stored in the audit
log. The first model extracts a structured draft; Pydantic validation permits
one bounded retry for invalid extraction output. A second provider independently
verifies the draft. Any disagreement, provider error, or invalid verification
requires manual review and returns no usable draft. The result is never saved
as a claim automatically: the user must review it and submit the ordinary
claim form. Deterministic claim validation remains authoritative for status,
policy ownership, dates, coverage limits, missing information, and duplicate
references. AI does not approve or deny claims.

Claim text is capped by `CLAIMGUARD_AI_CLAIM_TEXT_MAX_CHARS` (default 8,000);
larger inputs are rejected rather than truncated. The workflow reserves a
worst-case token budget before provider calls and is also subject to the
account's monthly token allowance. A per-request estimated-cost ceiling is
enforced only when verified prices for the exact selected model IDs are set in
`CLAIMGUARD_AI_PROVIDER_PRICING`, for example
`{"groq":{"model":"<exact-model-id>","input_usd_per_million":0.1,"output_usd_per_million":0.3}}`.
No model prices are assumed when configuration is blank or does not match the
selected model; in that case dollar cost is reported as unavailable and token
limits still apply. Provider pricing changes, so configure current prices
before relying on the dollar budget.

Each claim workflow stores a user-scoped audit trail of stage, provider/model,
validation state, token usage, optional estimated cost, and safe error
metadata. Raw claim text and model outputs are deliberately excluded. Retrieve
one workflow's events with
`GET /api/v1/claims/ai-workflows/{workflow_id}`.
Choose a configured AI provider before requesting suggestions; only that
provider is called. The provider status check validates authentication but
does not guarantee access to the configured model or available quota.

The dashboard also offers a small directory of official insurer plan and
contact pages for selected insurance types. Browsing these links does not send
profile data to an AI provider. The links are informational examples, not
rankings, endorsements, personalized recommendations, quotes, or a policy
purchase integration. Confirm current eligibility, terms, and prices directly
with each insurer.

AI token usage is tracked per account and resets monthly (India Standard Time).
The demo limits are 10,000 tokens for Free, 25,000 for Plus, and 50,000 for
Pro. Provider-reported token counts are used when available; otherwise the app
estimates usage from request and response text, so totals may differ from a
provider billing dashboard. The demo payment page previews Plus and Pro plan
options but never processes payment or changes the account's plan or token
allowance. Do not enter real card details. A real paid upgrade requires a
configured secure checkout and verified payment.

The recommendations feature does not search insurer or government records.
Users must add their existing policies themselves, or the deployment must
integrate with an authorized insurer/aggregator service before automatic
coverage lookup is possible.

## Backend setup

From the repository root:

```powershell
cd backend
$env:CLAIMGUARD_DATABASE_URL = "sqlite:///./claimguard.db"
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

The API will be available at:

- API: http://127.0.0.1:8001
- Swagger UI: http://127.0.0.1:8001/docs
- Health check: http://127.0.0.1:8001/health

The backend allows the local frontend origins on port `5173` by default. To
use a different frontend origin, set `CLAIMGUARD_CORS_ORIGINS` to a
comma-separated list of allowed origins.

## Frontend setup

In a second terminal:

```powershell
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

Open http://127.0.0.1:5173/.
The frontend connects to `http://127.0.0.1:8001` by default. Set
`VITE_API_BASE_URL` before starting/building the frontend to use a different
backend URL.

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

All endpoints below use the `/api/v1` prefix. Account endpoints set or require
the HttpOnly session cookie.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Service health check |
| `POST` | `/auth/register` | Create an account and sign in |
| `POST` | `/auth/login` | Sign in |
| `POST` | `/auth/logout` | Revoke the current session |
| `GET` | `/auth/me` | Get the signed-in account |
| `PATCH` | `/auth/profile` | Update profile and broad recommendation preferences |
| `POST` | `/policies` | Add a policy to the signed-in account |
| `GET` | `/policies` | List the signed-in user's policies |
| `GET` | `/policies/{policy_number}` | Retrieve an owned policy |
| `PATCH` | `/policies/{policy_number}/insurer` | Set the insurer name for an owned policy |
| `POST` | `/claims` | Add a claim to the signed-in account |
| `POST` | `/claims/assist` | Extract and independently verify a consented, redacted claim draft |
| `GET` | `/claims` | List only the signed-in user's claims |
| `GET` | `/claims/{claim_id}` | Retrieve an owned claim |
| `GET` | `/claims/ai-workflows/{workflow_id}` | Retrieve the signed-in user's workflow audit events |
| `POST` | `/recommendations` | Get consented guidance using non-identifying profile categories |
| `GET` | `/recommendations/usage` | Get the signed-in account's monthly AI token usage |
| `POST` | `/billing/upgrade` | Require payment for an upgrade; returns `402` until secure checkout is configured |
| `GET` | `/demo/provider-status` | Report provider readiness without secrets |
| `POST` | `/demo/provider-status/check` | Check configured provider authentication without returning API keys |
| `POST` | `/demo/provider-comparison` | Compare providers using the fixed synthetic scenario |

Example claim request:

```json
{
  "insurance_type": "car",
  "external_claim_id": "EXT-001",
  "policy_number": "POL-1001",
  "incident_date": "2026-03-10",
  "claimed_amount": "150000.00",
  "injury_or_damage_type": "Vehicle damage"
}
```

The claimant name is taken from the signed-in account. Claims are saved with
`PENDING_REVIEW` status. Review reasons can include:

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

## CA4 and ByteXL Nimbus preparation

See [docs/CA4_REPORT.md](./docs/CA4_REPORT.md) for the rubric coverage and
automated evaluation evidence. Portable container build files are provided in
`backend/Dockerfile` and `frontend/Dockerfile`; build the backend from the
repository root with `docker build -f backend/Dockerfile -t claimguard-api .`.
Build the frontend with its public API URL:
`docker build -f frontend/Dockerfile --build-arg VITE_API_BASE_URL=https://<api-host> -t claimguard-web .`.

The containers are deployment preparation, not proof of a ByteXL Nimbus
deployment. Nimbus workspace-specific settings, deployed URLs, screenshots,
and live-provider evaluation evidence must be added after the project is
connected to the user's Nimbus workspace. Use PostgreSQL for a shared
deployment; do not use the local SQLite database or development `.env` file
for production.
