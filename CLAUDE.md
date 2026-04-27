# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Status.

Restauro is currently in the **pre-build documentation phase** — all architecture is designed and documented, but no code exists yet. The `files/` directory contains 13 sequential build specs; begin with `files/00-pre-build.md` before any build-specific file.

## Commands

Once the monorepo is scaffolded (Build 1), the following commands will apply:

**Backend (FastAPI + Python):**
```bash
uv sync                          # install Python deps
uv run ruff check .              # lint
uv run ruff format .             # format
uv run pytest                    # all tests
uv run pytest tests/path/test_file.py::test_name  # single test
uv run pytest --cov=src          # with coverage
```

**Web (React PWA):**
```bash
pnpm install                     # install deps
pnpm --filter web dev            # dev server (port 5173)
pnpm --filter web lint           # ESLint
pnpm --filter web test           # Vitest
pnpm --filter web build          # production build
```

**Mobile (React Native):**
```bash
pnpm --filter mobile test        # Jest
pnpm --filter mobile start       # Metro bundler
```

**Local infrastructure:**
```bash
docker compose up -d             # start Odoo (8069), PostgreSQL (5432), Redis (6379), pgAdmin (5050)
docker compose down              # stop all services
```

## Repository Structure (to be created in Build 1)

```
Restauro/
├── docker-compose.yml           # local dev services
├── .env.example                 # committed template; .env is gitignored
├── odoo/
│   ├── addons/restauro_core/    # custom Odoo module (all 55+ custom models live here)
│   └── config/odoo.conf
├── backend/
│   ├── pyproject.toml           # Python deps + ruff + pytest config
│   └── src/restauro_api/        # FastAPI application
├── web/                         # React 18 + TypeScript PWA
├── mobile/                      # React Native (bare, not Expo)
└── infra/terraform/             # production IaC
```

## Architecture

### Multi-Tenant Data Model

Every database record carries `tenant_id` (chain/brand) and `restaurant_id` (location). This is the most critical invariant — never query without filtering by both. The JWT encodes `tenant_id`, `restaurant_id`, `user_id`, and `role`; FastAPI middleware extracts and enforces these on every request. PostgreSQL Row-Level Security (RLS) provides a second enforcement layer at the SQL level.

### Service Topology

| Service | Role |
|---|---|
| **Odoo 17** (port 8069) | ERP backbone — inventory, purchasing, accounting, RBAC security groups |
| **FastAPI** (port 8000) | REST API + WebSocket; integrates Odoo via XML-RPC |
| **Celery + Redis** | Async task queue for all AI agents and scheduled jobs |
| **React PWA** | Management dashboard (owner/manager/chef/staff roles) |
| **React Native** | POS + KDS (bare RN required for Stripe Terminal hardware) |
| **Claude API** | AI agents — menu validation, BOM extraction, quantity planning, reorder monitoring |

### The Core Loop (Builds 2–9)

Menu upload → AI validation → BOM extraction (ingredients per dish) → quantity planning (menu calendar × covers forecast × BOM) → smart PO generation → vendor email → barcode receiving → live inventory → nightly auto-reorder → POS order entry → Stripe payment → journal entries → P&L dashboard.

### AI Agents (all run as Celery tasks)

- **MenuValidatorAgent** — validates uploaded menu text/PDF; returns score + flags
- **BOMExtractorAgent** — Claude vision extracts ingredient list from dish photo/URL
- **QuantityPlannerAgent** — calculates weekly ingredient needs from calendar + BOMs + stock
- **ReorderMonitorAgent** — nightly; creates draft POs when stock ≤ lead-time window
- **InvoiceOCRAgent** — extracts line items from vendor invoice photos/emails (AWS Textract fallback)
- **MenuEngineeringAgent** — classifies items as stars/plows/puzzles/dogs by margin × popularity
- **AnomalyDetectionAgent** — flags unusual revenue, waste, or inventory variance

All agent runs are logged to `restauro.agent_run` (token usage, latency, cost).

### Authentication Flow

Login → Odoo XML-RPC auth → optional TOTP MFA → JWT issued (15-min access + 30-day refresh). All sensitive actions (voids, comps, overrides) require PIN and are written to `restauro.audit_log` with before/after JSON state.

### Real-Time

WebSocket endpoints at `/ws/kds/{restaurant_id}`, `/ws/orders/{restaurant_id}`, and `/ws/menu-parse/{parse_run_id}` for KDS updates, live order feeds, and AI validation progress streaming.

### API Response Envelope

All REST endpoints return:
```json
{ "success": true, "data": {}, "error": null, "meta": { "timestamp": "...", "version": "..." } }
```

## Key Documentation Files

The reference documents in the project root supersede any assumptions — consult them when implementing:

| File | Contents |
|---|---|
| `files/00-pre-build.md` | Toolchain setup, Docker compose, accounts, branching strategy |
| `files/01-build-*.md` … `files/13-build-*.md` | Per-build goals, data models, API endpoints, acceptance criteria |
| `restauro-system-design.html` | C1/C2/C3 architecture diagrams, screen flows, SaaS tenant model |
| `restauro-database-schema.html` | All 55+ custom Odoo models, field definitions, 9 data domains |
| `restauro-api-reference.html` | Full FastAPI endpoint catalog with request/response examples |
| `restauro-security-controls.html` | Auth flow, RBAC, PCI DSS / GDPR / SOC 2 compliance controls |
| `integrations/00-integrations-overview.md` | All 19 external services, lead times, 47 env vars inventory |
| `integrations/{service}.md` | Per-vendor setup guides (Stripe, Gusto, Plaid, Anthropic, etc.) |

## Tech Stack Conventions

**Python:** Type hints required on all FastAPI endpoints and service functions. Ruff is the single tool for formatting and linting (replaces Black, isort, flake8).

**TypeScript:** Strict mode everywhere. Prettier for formatting, ESLint + @typescript-eslint for linting.

**Commit messages:** Conventional Commits — `feat:`, `fix:`, `chore:`, `docs:`, `refactor:`, `test:`.

**Custom Odoo models** use the `restauro.*` namespace prefix (e.g., `restauro.menu_version`, `restauro.waste_log`). Standard Odoo models are extended in-place (e.g., `sale.order`, `product.product`).

## Integration Lead Times

Several integrations require applications weeks/months in advance. Check `integrations/00-integrations-overview.md` before scheduling build work that depends on: Sysco API (3–6 months), US Foods API (4–12 weeks), Gusto Partner (4–8 weeks), Twilio A2P 10DLC (2–4 weeks), OpenTable/Resy (4–8 weeks), Plaid Production (2–6 weeks), TripAdvisor API (4–12 weeks).

Multi-tenant rule: every restauro.* model needs tenant_id + restaurant_id
Stack: Odoo 17 + FastAPI + React PWA + React Native
Pointers to files/00-pre-build.md … files/13-build-ai-brain.md
Conventions: Ruff, Prettier, Conventional Commits
