# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Status

Restauro is a multi-tenant SaaS restaurant management platform. Builds 1 and 2 are complete (ERP backbone + menu intake pipeline). The active branch is `feature/build1-core-foundation`. The `files/` directory contains 13 sequential build specs — always read the relevant spec before implementing a build.

## Commands

**Backend (FastAPI + Python) — run from `backend/`:**
```bash
uv sync                                                    # install / sync deps
uv run ruff check .                                        # lint
uv run ruff format .                                       # format
uv run pytest                                              # all tests
uv run pytest tests/test_api_menu.py::test_health_postgres_ok  # single test
uv run pytest --cov=src/restauro_api --cov-fail-under=65   # with coverage (CI threshold)
```

**Web PWA (React 18 + TypeScript) — run from repo root:**
```bash
pnpm install
pnpm --filter web dev        # dev server (port 5173)
pnpm --filter web lint
pnpm --filter web test       # Vitest
pnpm --filter web build
```

**Mobile (React Native bare) — run from repo root:**
```bash
pnpm --filter mobile start   # Metro bundler
pnpm --filter mobile test    # Jest
```

**Local infrastructure:**
```bash
docker compose up -d                           # Postgres :35432, Odoo :8069, Redis :36379, FastAPI :18001
docker compose up -d db redis                  # DB + Redis only (for backend dev without Odoo)
docker compose --profile tools up -d           # also starts pgAdmin :5050
docker compose down
```

**Run Celery worker locally (from `backend/`):**
```bash
uv run celery -A restauro_api.celery_app worker --loglevel=info -Q default,ai_agents
```

## Repository Structure

```
Restauro/
├── docker-compose.yml           # local dev services (ports mapped with prefix: 35432, 36379, 18001)
├── .env.example                 # committed template; .env is gitignored
├── files/                       # 00–13 sequential build specs (source of truth for scope)
├── restauro-mockups.html        # 33 UI screen mockups across 10 role groups
├── restauro-system-design.html  # C1/C2/C3 architecture + screen flows
├── restauro-database-schema.html
├── restauro-api-reference.html
├── restauro-security-controls.html
├── integrations/                # per-vendor setup guides + 47 env vars inventory
├── odoo/
│   └── addons/restauro_core/   # all custom Odoo models, views, security, data
│       ├── models/              # one file per model (restauro_*.py)
│       ├── security/            # restauro_security.xml + ir.model.access.csv
│       ├── views/               # form/tree views + menus.xml
│       ├── data/                # seed data (supply_ratio_data.xml)
│       └── demo/                # demo users
└── backend/
    ├── pyproject.toml           # deps + ruff (line-length 88, select E/F/I/UP) + pytest config
    └── src/restauro_api/
        ├── main.py              # FastAPI app; registers all routers
        ├── config.py            # pydantic-settings; get_settings() is lru_cache'd
        ├── auth.py              # JWT encode/decode, login(), get_current_user, require_role()
        ├── odoo_client.py       # XML-RPC wrapper (authenticate, search_read, create, write)
        ├── claude_client.py     # Anthropic client with prompt caching + ai_suggestion logging
        ├── celery_app.py        # Celery app; two queues: default, ai_agents
        ├── routers/             # health.py, auth.py, menu.py, public_menu.py
        ├── schemas/             # pydantic request/response models
        ├── tasks/               # Celery tasks (menu_intake.py, smoke_test.py)
        ├── agents/              # AI agent tasks (menu_validator.py live; others are stubs)
        └── templates/           # Jinja2 SSR (public_menu.html — mobile QR menu)
```

## Architecture

### Multi-Tenant Invariant

Every `restauro.*` Odoo model and every FastAPI DB query must filter by `restaurant_id`. The JWT encodes `user_id`, `role`, `restaurant_id` (future: `tenant_id`). `require_role("owner", "manager")` is the FastAPI dependency factory for RBAC.

### Service Ports (local Docker)

| Service | Host port | Internal port |
|---|---|---|
| PostgreSQL | 35432 | 5432 |
| Odoo | 8069 | 8069 |
| Redis | 36379 | 6379 |
| FastAPI | 18001 | 8000 |
| pgAdmin | 5050 | 80 |

### FastAPI ↔ Database Pattern

Routers use raw `psycopg2` (no ORM) via a `_conn(settings)` helper that returns a connection. All Odoo table names are snake_case with the `.` replaced by `_` (e.g. `restauro.menu_intake` → `restauro_menu_intake`). Odoo mandatory columns on every insert: `create_uid`, `create_date`, `write_uid`, `write_date`.

### Authentication Flow

`POST /api/auth/login` → `OdooClient.authenticate()` (XML-RPC) → resolve role from Odoo security groups → issue HS256 JWT (15-min access + 30-day refresh). The `get_current_user` FastAPI dependency decodes the Bearer token; `require_role(*roles)` wraps it as a factory.

### Menu Intake Pipeline (Build 2)

```
POST /api/menu/intake
  → insert restauro_menu_intake (status=pending)
  → parse_menu_intake.delay(intake_id)          ← Celery, queue=ai_agents
      → pdfplumber or passthrough text
      → Claude parse → parsed_json (regex fallback if no API key)
      → status=parsed
      → validate_menu_intake.delay(intake_id)   ← chained task
          → Claude validate → score + flags
          → status=validated
POST /api/menu/intake/{id}/approve
  → creates restauro_menu_version (status=draft) + categories + items
POST /api/menus/{id}/activate
  → archives previous active version
  → status=active, writes restauro_audit_log
GET /menu/{slug}                                 ← public SSR, no auth, Jinja2
```

### Claude API Usage

`ClaudeClient` (in `claude_client.py`) wraps every call with prompt caching (`cache_control: ephemeral` on the system prompt) and auto-logs to `restauro_ai_suggestion`. The `menu_intake.py` task also calls Claude directly for parsing (same caching pattern). When `ANTHROPIC_API_KEY` is unset, both fall back to local rule-based logic — this is the CI path.

### Celery Queues

- `default` — general tasks
- `ai_agents` — all Claude calls; routed via `task_routes` in `celery_app.py`

Agent stubs in `agents/` (`bom_extractor.py`, `quantity_planner.py`, `reorder_monitor.py`, `invoice_ocr.py`) raise `NotImplementedError` — they are slots reserved for future builds. `agents/` is excluded from coverage reporting.

### Odoo Module (`restauro_core`)

Models built so far (Builds 1–2):
- **Build 1:** `restauro.restaurant`, `restauro.supply_ratio`, `restauro.cost_history`, `restauro.agent_run`, extended `res.partner` (supplier fields), extended `product.template` (ingredient/menu-item flags)
- **Build 2:** `restauro.menu_intake`, `restauro.menu_version`, `restauro.menu_category`, `restauro.menu_item`, `restauro.ai_suggestion`, `restauro.audit_log`

RBAC: 4 security groups — `group_restauro_owner`, `group_restauro_manager`, `group_restauro_chef`, `group_restauro_staff`. Access rules in `security/ir.model.access.csv`.

### Testing

Tests connect to a live PostgreSQL instance. `conftest.py` (session-scoped, autouse) creates table stubs if absent — this is the CI path (no Odoo process). Locally, Odoo has already created the real tables and the stubs are no-ops.

FastAPI endpoint tests use `TestClient` + `app.dependency_overrides[get_settings]` with a test `Settings` (known JWT secret, test DB URL). Celery tasks are tested with `.apply()` (synchronous, no broker). Celery `.delay()` calls in endpoint tests are patched at the source module: `patch("restauro_api.tasks.menu_intake.parse_menu_intake")`.

**Starlette 1.0.0 note:** `TemplateResponse` signature changed — `request` is now the first positional argument, not a key in the context dict.

## Tech Stack Conventions

**Python:** Type hints on all endpoints and service functions. Ruff (line-length 88, `select = ["E", "F", "I", "UP"]`) is the only formatter/linter.

**TypeScript (web/mobile, not yet scaffolded):** Strict mode. Prettier for formatting, ESLint + @typescript-eslint.

**Commit messages:** Conventional Commits — `feat:`, `fix:`, `chore:`, `docs:`, `refactor:`, `test:`.

**Custom Odoo models** use `restauro.*` namespace. Standard Odoo models extended in-place (`res.partner`, `product.template`).

## Key Reference Files

Consult these before implementing — they supersede assumptions:

| File | Contents |
|---|---|
| `files/00-pre-build.md` | Toolchain, Docker, branching strategy |
| `files/01-build-core-foundation.md` … `files/13-build-ai-brain.md` | Per-build scope, data models, API endpoints, acceptance criteria |
| `restauro-mockups.html` | 33 UI screens across 10 role groups; interactive navigator |
| `restauro-system-design.html` | C1/C2/C3 diagrams, SaaS tenant model |
| `restauro-database-schema.html` | All 55+ custom Odoo models, field definitions |
| `restauro-api-reference.html` | Full endpoint catalog with request/response examples |
| `restauro-security-controls.html` | Auth flow, RBAC, PCI DSS/GDPR/SOC 2 controls |
| `integrations/00-integrations-overview.md` | 19 external services + lead times |

## Integration Lead Times

Check before scheduling: Sysco API (3–6 months), US Foods API (4–12 weeks), Gusto Partner (4–8 weeks), Twilio A2P 10DLC (2–4 weeks), OpenTable/Resy (4–8 weeks), Plaid Production (2–6 weeks), TripAdvisor API (4–12 weeks).
