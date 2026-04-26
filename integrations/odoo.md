# Odoo 17 — Integration Setup

## What this does for Restauro
Serves as the ERP backbone: inventory management, purchase orders, vendor bills, accounting,
and the custom `restauro_core` module that extends Odoo's stock and purchase models with
restaurant-specific concepts (recipes, BOMs, tenant isolation, location-level reporting).

## First needed in
Build 1 — Foundation (self-hosted instance must be running before any other build can proceed)

## Lead time to get access
Immediate — Odoo 17 Community is open-source (LGPL). Docker image is available from Docker Hub.
Allow 1–2 days to stand up the instance, install dependencies, and deploy `restauro_core`.

## Estimated cost
Free (Community edition). Infrastructure cost only: a $20–40/month VPS (4 vCPU, 8 GB RAM) is
sufficient for early builds. PostgreSQL is included in the Docker Compose setup.

## Setup steps
1. Clone the Restauro repo and navigate to `infra/odoo/`.
2. Run `docker compose up -d` — this starts Odoo 17, PostgreSQL 15, and Nginx.
3. Open http://localhost:8069, create the initial database, and set the master password.
4. Install required base modules: `purchase`, `stock`, `account`, `mrp` (for BOMs).
5. Copy `modules/restauro_core/` into the Odoo addons path and restart the container.
6. Install `restauro_core` via Apps → Update Apps List → install.
7. Create an Odoo user for FastAPI integration: Settings → Users → New → set login/password.
   Give this user the "Technical" group so XML-RPC access works without UI restrictions.
8. Note the database name — it is required in every XML-RPC/JSON-RPC call.
9. For staging/production: use separate databases per environment; never share a database.

## Credentials needed
| Variable | Description |
|----------|-------------|
| `ODOO_URL` | Base URL of the Odoo instance, e.g. `http://odoo:8069` |
| `ODOO_DB` | Database name, e.g. `restauro_prod` |
| `ODOO_USERNAME` | Login for the API user, e.g. `api@restauro.internal` |
| `ODOO_PASSWORD` | Password for the API user |

## .env additions
```
ODOO_URL=http://odoo:8069
ODOO_DB=restauro_prod
ODOO_USERNAME=api@restauro.internal
ODOO_PASSWORD=
```

## Gotchas / known issues
- XML-RPC auth is a two-step process: first call `/xmlrpc/2/common` → `authenticate()` to get
  the `uid` integer, then call `/xmlrpc/2/object` with that `uid` for every subsequent request.
  The session does not persist — cache the `uid` in memory or re-authenticate per request batch.
- JSON-RPC (`/web/dataset/call_kw`) feels simpler but is not a stable public API in Odoo 17
  Community. Stick to XML-RPC for FastAPI integration; it is the documented external API.
- `restauro_core` must declare all dependencies in `__manifest__.py` `depends` list in the
  correct order: `['base', 'stock', 'purchase', 'mrp', 'account']`. Installing out of order
  causes silent field-registration failures that only appear at runtime.
- Odoo's ORM (`env['model'].search(...)`) is not available via XML-RPC — you work with
  `execute_kw` which maps to `search`, `read`, `write`, `create`, `unlink`. Avoid raw SQL via
  `env.cr.execute()` in custom modules unless absolutely necessary; it bypasses ORM security
  rules and breaks multi-company isolation.
- The `tenant_id` field added by `restauro_core` must be included in every domain filter on
  XML-RPC calls from FastAPI. Forgetting it leaks cross-tenant data.
- Odoo 17 Community does not include the REST API module (that is Enterprise-only). All FastAPI
  ↔ Odoo communication goes through XML-RPC or direct PostgreSQL reads (read-only, with care).
- Module updates (`-u restauro_core`) require a container restart; automate this in CI.

## Alternatives considered
Odoo 17 Enterprise — adds REST API and better multi-company support but costs ~$300/user/year.
Not justified for early builds; can migrate later if needed.

## Docs
https://www.odoo.com/documentation/17.0/developer/reference/external_api.html
https://www.odoo.com/documentation/17.0/developer/tutorials/server_framework_101.html
https://hub.docker.com/_/odoo
