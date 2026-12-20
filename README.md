# OpsDesk

A full-stack service request and incident tracking system built with Python, FastAPI, semantic HTML, CSS, JavaScript and SQL. It models the workflow of a small internal IT service desk.

## Features

- Responsive workspace with request dashboard, filtering, search, pagination, and detail views.
- Registration and sign-in; signed, expiring JWT access tokens and salted scrypt password hashing.
- Role-based access: administrators can view and assign all requests; members see requests they reported or were assigned; assigned members can update status.
- Request creation, priority/category, assignment, status changes and comments.
- Relational tables for users, tickets and comments with foreign keys and query indexes.
- Portable SQLite development database and a PostgreSQL Docker Compose configuration.
- OpenAPI documentation, request latency header, and automated API/security tests.
- Dockerfile and GitHub Actions workflow for tests on SQLite/PostgreSQL and container build.

## Run locally (macOS / Windows / Linux)

Python 3.11+ is required (3.12 recommended). No Node installation or database server is needed for the SQLite version.

```bash
cd opsdesk
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m app.seed
python -m uvicorn app.main:app --reload
```

Windows: activate with `.venv\Scripts\activate` instead.
Open http://localhost:8000 (UI) or http://localhost:8000/docs (API explorer).

### Demo accounts (local use only)

| Role | Email | Password |
|---|---|---|
| Administrator | admin@example.com | DemoPass123! |
| Agent/member | agent@example.com | DemoPass123! |
| Reporter/member | member@example.com | DemoPass123! |

New accounts registered from the UI always have the member role. Demo accounts and example tickets are created only by the optional seed command. Never expose demo credentials on a public instance.

## Run with PostgreSQL using Docker

Install Docker Desktop, then from the project directory:

```bash
python3 - <<'PY'
import secrets
from pathlib import Path
Path(".env").write_text("DB_PASSWORD="+secrets.token_hex(24)+"\nJWT_SECRET="+secrets.token_hex(32)+"\n")
PY
docker compose up --build -d
docker compose exec app python -m app.seed
docker compose logs -f app
```

Open http://localhost:8000. Data persists in the Compose volume. Stop with `docker compose down`. Do not run `docker compose down -v` unless you intend to erase the database. For the simple local mode, data persists in `opsdesk.db`.

## Tests and CI

```bash
python -m unittest discover -s tests -v
node --check app/static/app.js     # optional, requires Node
```

Tests use an isolated temporary SQLite DB by default and cover password hashing, token verification, login, registration, authorization, ticket lifecycle, comments, filters, validation and static page delivery. The included GitHub Actions workflow also runs tests against a dedicated PostgreSQL service and builds the Docker image. Never set `ALLOW_TEST_DB_RESET=1` against a real database: the PostgreSQL integration test clears the dedicated test tables.

## Architecture

```
Browser (HTML/CSS/JS)
        | JSON REST / Bearer token
        v
FastAPI routes + input validation + role-based checks
        |
        v
Parameterized SQL data access
        |
        +--- SQLite (local development)
        +--- PostgreSQL (Docker / CI configuration)
```

Relational design: one user reports many tickets; a ticket can be assigned to a user; a ticket has many comments, each with a user author. IDs are UUID strings. Indexed columns support reporter/assignee visibility, status listing and comment retrieval. Pagination limits rows returned. Search uses a simple SQL LIKE pattern (a full-text index is a future enhancement).

## API overview

| Method | Route | Purpose |
|---|---|---|
| GET | /api/health | Database health |
| POST | /api/auth/register | Register member |
| POST | /api/auth/login | Authenticate and obtain token |
| GET | /api/me | Current user |
| GET | /api/users | Admin-only assignment list |
| GET | /api/summary | Role-scoped counts |
| GET | /api/tickets | Filtered and paginated tickets |
| POST | /api/tickets | Create ticket |
| GET | /api/tickets/{id} | Ticket and comments |
| PATCH | /api/tickets/{id} | Assign (admin), update status (admin/assignee) |
| POST | /api/tickets/{id}/comments | Add permitted comment |

## Debugging and performance

Every API response includes `X-Response-Time-Ms`. Inspect it in browser DevTools or with `curl -I` / `curl -i http://localhost:8000/api/health`. Use `docker compose logs app` for server logs.

For SQLite, inspect an index-supported query:

```bash
python - <<'PY'
import sqlite3
con = sqlite3.connect("opsdesk.db")
print(con.execute("EXPLAIN QUERY PLAN SELECT * FROM tickets WHERE reporter_id=? ORDER BY updated_at DESC", ("example-id",)).fetchall())
PY
```

PostgreSQL supports `EXPLAIN ANALYZE` for the corresponding query. This is basic query inspection, not a production load or performance benchmark.

## Cloud readiness and limitations

Build and deploy the Docker image to a container host with a managed PostgreSQL database. Set DATABASE_URL, APP_ENV=production and a strong JWT_SECRET in the hosting platform's secret settings. Use HTTPS, restrict database network access, configure backups, and provision accounts securely. The included Compose configuration is for local development; no AWS/GCP/Azure deployment or live production debugging is claimed.

The prototype has expiring tokens, bound SQL parameters, permission checks, input validation, security headers, and safe DOM text rendering. Bearer tokens are kept in sessionStorage for ease of local development. Before production, add rate limiting, account recovery, audit trails, token revocation, a stronger session management strategy and operational monitoring. Review and test security independently.

## GitHub and resume

Create a new **private or public** empty GitHub repository, then from this directory:

```bash
git init
git add .
git commit -m "Build OpsDesk full-stack service request tracker"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/opsdesk.git
git push -u origin main
```

After pushing, inspect the Actions tab. Add the repository URL to your resume only after it exists. Run the project, read the code and be prepared to explain the implementation and limitations before presenting it as your portfolio work.
