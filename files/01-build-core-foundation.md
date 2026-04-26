# Build 1 — Core Foundation

**Goal:** Stand up the ERP backbone and get every team member logged in with the right access. No features yet — just the infrastructure every future build depends on.

**Deliverable:** Docker stack boots; 4 roles log in and see only what they should; a supplier and a product can be created; Celery processes a test task.

**Duration:** 2–3 weeks

---

## Prerequisites
- Pre-build checklist complete (Docker, Python 3.11+, Node 20, pnpm)
- `restauro_dev` Odoo database created

---

## Scope

- **Docker Compose** — Postgres 15, Odoo 17, Redis 7, Celery worker, pgAdmin
- **`restauro_core` Odoo module** — standard scaffold, depends on `base`, `purchase`, `stock`, `hr`, `mail`
- **`restauro.restaurant`** — name, address, timezone, currency, `avg_covers_per_day`, `avg_covers_weekend`, `seating_capacity`, `restaurant_slug`
- **RBAC** — 4 Odoo security groups: Owner, Manager, Chef, Staff; `ir.model.access.csv` for all models; demo users `owner@demo`, `manager@demo`, `chef@demo`, `staff@demo`
- **Supplier directory** — extend `res.partner`: `is_food_supplier`, `is_supply_vendor`, `supplier_category`, `average_lead_time_days`, `delivery_schedule`, `minimum_order_value`, `api_integration_type`
- **Product catalog infrastructure** — extend `product.template`: `is_ingredient`, `is_menu_item`, `is_supply`, `supply_subcategory`, `storage_type`, `shelf_life_days`, `par_level`, `reorder_point`, `ai_generated`
- **`restauro.supply_ratio`** — per-cover and per-order ratios for non-food supplies; seeded defaults (napkins × 2.5, plates × 1.0, etc.)
- **`restauro.cost_history`** — price change log per ingredient
- **`restauro.agent_run`** — AI agent execution log (name, status, input/output JSON, timing)
- **Celery worker** — scaffolded with Redis broker; 5 agent slots registered (not yet implemented)
- **CI pipeline** — GitHub Actions: Ruff lint + pytest on every PR

---

## Data models

| Model | Key fields |
|-------|-----------|
| `restauro.restaurant` | name, slug, avg_covers_per_day, avg_covers_weekend |
| `restauro.supply_ratio` | restaurant_id, product_id, ratio_per_cover, ratio_per_order, buffer_pct |
| `restauro.cost_history` | product_id, date, unit_price, supplier_id, source |
| `restauro.agent_run` | agent_name, status, input_json, output_json, started_at, completed_at |

---

## Acceptance criteria

- [ ] `docker compose up -d` boots all services cleanly; Odoo accessible at `:8069`
- [ ] `restauro_core` installs on a fresh DB without errors
- [ ] Each demo user logs in and sees only role-appropriate menu items
- [ ] Owner can create a supplier; Chef cannot delete one
- [ ] `avg_covers_per_day` saves on the restaurant record
- [ ] Supply ratios seeded for napkins, plates, forks, knives, cleaning solution
- [ ] Celery worker starts; a test task creates an `agent_run` record with `status=success`
- [ ] GitHub Actions runs on a test PR and passes
- [ ] Pytest coverage ≥ 60% on new Python code

---

## Out of scope
Menu items, recipes, FastAPI, React PWA — all Build 2+.

**Next:** `02-build-menu-alive.md`
