# Build 2 — Menu Alive

**Goal:** Owner pastes their menu as text or uploads a PDF. Claude reads it, validates it, and publishes a live public QR menu page. This is the foundation every subsequent build depends on — it must be solid before anything else is built on top.

**Deliverable:** Owner submits a text or PDF menu → AI validation report in < 30 seconds → approved menu published at `/menu/{slug}` → QR code downloadable → live and readable on a phone.

**Duration:** 3–4 weeks

---

## Prerequisites
- Build 1 complete
- Anthropic API key active in `.env` with prompt caching configured
- Cloudflare R2 (or AWS S3) bucket provisioned for PDF + image storage

---

## Scope

- **FastAPI scaffold** — `backend/` with `main.py`, `config.py`, `odoo_client.py`, `claude_client.py`; JWT auth middleware; `/health` endpoint (checks Odoo, Postgres, Redis); OpenAPI at `/docs`; prompt caching configured on all Claude calls (system prompt + menu content in cache blocks)
- **PWA shell** — Vite + React 18 + TypeScript + Tailwind + shadcn/ui; React Router; TanStack Query for server state; PWA manifest + service worker (offline shell only); login screen + JWT storage; route guards by role (Owner / Manager / Chef / Staff)
- **Menu intake — text + PDF** — `POST /api/menu/intake`: accepts text paste or PDF upload (≤ 20 MB); PDF → text extracted via `pdfplumber`; async Celery task parses to structured JSON (`{categories: [{name, items: [{name, description, price, allergens}]}]}`); status polled via `GET /api/menu/intake/{id}/status`
- **`MenuValidatorAgent`** — Claude receives parsed menu JSON; returns `{score: 0–100, flags: [{level: error|warning|info, field, message}]}`; flags cover: missing price, missing allergen declaration, description too short (< 5 words), price outlier (> 3× category average), duplicate item name; uses claude-sonnet-4 with prompt caching on the validation rubric; extended thinking enabled only for menu balance assessment (keeps cost down)
- **Menu versions** — `restauro.menu_version` with status `draft | active | archived`; only one `active` version per restaurant at a time; approve intake → creates `draft` version → owner explicitly activates; activation logged to `restauro.audit_log`
- **Menu categories + items** — `restauro.menu_category` (name, display_order), `restauro.menu_item` (name, description, price, allergens, dietary_flags); items linked to version via category
- **Public QR menu** — `GET /menu/{restaurant_slug}` server-rendered mobile page (SSR via FastAPI + Jinja2 template); always shows currently active version; mobile-first layout (max-width 480px); QR code PNG generated server-side via `qrcode` library at `GET /api/menus/{id}/qr-code`; downloadable for print

> **Photo upload and URL scraping are intentionally deferred to Build 3**, where Claude vision infrastructure is being built anyway for BOM extraction. Shipping text + PDF first proves the validation pipeline before adding input complexity.

---

## Data models

| Model | Key fields |
|-------|-----------|
| `restauro.menu_intake` | restaurant_id, input_type (text/pdf), raw_content_url, parsed_json, validation_score, validation_flags_json, status (pending/parsed/validated/approved/failed), menu_version_id |
| `restauro.menu_version` | restaurant_id, name, status, effective_from, effective_to, activated_by, activated_at |
| `restauro.menu_category` | menu_version_id, name, display_order |
| `restauro.menu_item` | category_id, name, description, price, allergens_json, dietary_flags_json, image_url |
| `restauro.ai_suggestion` | agent_name, prompt_tokens, completion_tokens, cache_hit, model, latency_ms, created_at |
| `restauro.audit_log` | user_id, action, target_model, target_id, before_json, after_json, timestamp |

---

## API endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health` | Liveness check (Odoo + Postgres + Redis) |
| POST | `/api/auth/login` | Exchange credentials for JWT |
| POST | `/api/auth/refresh` | Refresh JWT |
| POST | `/api/menu/intake` | Submit menu text or PDF |
| GET | `/api/menu/intake/{id}/status` | Poll parsing + validation status |
| GET | `/api/menu/intake/{id}/validation` | Full AI validation report |
| POST | `/api/menu/intake/{id}/approve` | Approve intake → creates draft version |
| GET | `/api/menus` | List menu versions for restaurant |
| POST | `/api/menus/{id}/activate` | Activate a draft version |
| GET | `/api/menus/{id}/qr-code` | QR code PNG |
| GET | `/menu/{slug}` | Public QR menu (SSR, no auth) |

---

## Acceptance criteria

- [ ] `/health` returns `{odoo: ok, postgres: ok, redis: ok}` — fails loudly if any dependency is down
- [ ] Text intake: 15-item menu submitted as text → parsing complete in < 15 seconds → all items present in parsed JSON
- [ ] PDF intake: 3-page restaurant menu PDF → ≥ 85% of items extracted correctly (manual count vs. PDF)
- [ ] PDF extraction failure (corrupted file) → returns `{status: failed, reason: "..."}`; no 500 error
- [ ] Validation report: score + at least 3 flag categories returned for a test menu with planted errors (missing price, duplicate name, vague description)
- [ ] Validation correctly identifies all 3 planted errors; no false positives on a clean menu
- [ ] Activated menu accessible at `/menu/{slug}` on mobile (iPhone Safari + Android Chrome); renders without horizontal scroll
- [ ] QR code scans on phone camera → opens correct menu URL
- [ ] Only one menu version can be `active` at a time; activating a new version archives the previous
- [ ] All Claude calls logged to `restauro.ai_suggestion` with `cache_hit` boolean and `latency_ms`
- [ ] PWA installs to home screen on iOS + Android (manifest + service worker)
- [ ] Route guards: Chef cannot access Owner routes; Staff cannot access Manager routes
- [ ] Pytest + Vitest green; coverage ≥ 65%

---

## Gaps to reach 10/10

| Dimension | Gap | What "10" looks like |
|-----------|-----|---------------------|
| **Scope** | Duration is now honest but Celery + FastAPI + PWA + Claude in one build is still a big foundation | Pre-build spike (1–2 days) validating the Odoo → FastAPI auth handshake before the sprint starts |
| **AI accuracy** | Validation score threshold for "pass" is undefined — owner can approve a 10/100 menu | Define a minimum score (e.g., 60) below which the "Activate" button is disabled; add an override with owner acknowledgment |
| **AI accuracy** | Extended thinking cost on balance assessment is unbounded | Cap extended thinking tokens at 2,000; log cost per validation run; alert if a single run exceeds $0.50 |
| **Ext. deps** | `pdfplumber` extraction quality varies widely by PDF (scanned vs. digital) | Add AWS Textract as fallback when `pdfplumber` confidence < threshold; document the fallback path in the integration doc |
| **Ext. deps** | R2/S3 bucket permissions and CORS not validated until runtime | Add an infra smoke test to Build 1 acceptance criteria: upload + retrieve a 1 KB file from R2 |
| **Sequencing** | Build 3 assumes BOM works on the active menu — if menu version schema changes in Build 3, Build 2 data breaks | Freeze `restauro.menu_item` schema at Build 2 acceptance; treat it as a stable contract before Build 3 starts |

---

## Out of scope
Photo menu upload, URL scraping — Build 3 (shares Claude vision infrastructure with BOM extraction). Ingredient extraction, food cost, recipe editor — Build 3.

**Next:** `03-build-know-your-ingredients.md`
