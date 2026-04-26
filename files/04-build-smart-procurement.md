# Build 4 — Smart Procurement

**Goal:** The system looks at the menu calendar, calculates exactly what's needed for the next 30 days, finds the best prices from vendor catalogs, generates purchase orders, emails them to vendors, and tracks confirmed delivery dates. The owner doesn't create a single PO manually.

**Deliverable:** Owner sets avg covers/day + uploads a vendor price list → system generates a week's POs automatically → vendor receives email → delivery dates locked → manager approves in one click.

**Duration:** 3–4 weeks

---

## Prerequisites
- Build 3 complete (confirmed BOM for at least one active menu)
- SendGrid account + verified sender domain
- At least 2 vendor contacts with email addresses

---

## Scope

- **Menu calendar** — `restauro.menu_calendar`: date ranges, calendar_type (regular/weekend/holiday/special_event), applies_to_days, priority; PWA month-view calendar; drag blocks to assign menus; holiday presets (US federal); weekend overrides
- **`QuantityPlannerAgent`** — covers × BOM × calendar → weekly quantity per ingredient; uses `avg_covers_per_day` / `avg_covers_weekend`; includes non-food supplies via `restauro.supply_ratio`; 10% safety buffer; outputs `restauro.quantity_plan_line` per ingredient per week
- **Vendor catalog upload** — Manager uploads CSV or PDF price list; Claude extracts: vendor name, SKU, item description, unit, price; fuzzy-matched to Odoo products; stored as `restauro.vendor_price_quote`
- **Price comparison UI** — table of ingredients × vendors; green = cheapest; one-click override; "Lock selections" commits choices
- **Smart PO generation** — groups locked items by vendor; respects MOV and delivery schedule; back-calculates order date from `needed_date − lead_time_days`; creates `purchase.order` in Odoo with `source='ai_generated'` in `draft` state; manager reviews + approves in one click
- **Vendor email** — on PO approval, SendGrid sends PO PDF to vendor; structured "confirm delivery date" request included
- **`restauro.delivery_commitment`** — vendor-confirmed delivery date; manager can log manually if vendor replies by phone
- **Basic receiving** — manager/chef manually enters quantities received against an open PO; creates `stock.picking` in Odoo; discrepancy flagged if received ≠ ordered; `restauro.cost_history` updated on receipt

---

## Data models

| Model | Key fields |
|-------|-----------|
| `restauro.menu_calendar` | restaurant_id, menu_version_id, starts_on, ends_on, calendar_type, applies_to_days, priority |
| `restauro.menu_special_day` | calendar_id, event_name, date, menu_version_id |
| `restauro.quantity_plan` | restaurant_id, plan_period_start, plan_period_end, status |
| `restauro.quantity_plan_line` | plan_id, product_id, week_start, quantity_needed, unit, current_stock, net_to_order |
| `restauro.vendor_price_quote` | product_id, supplier_id, quoted_price, unit, min_order_qty, lead_time_days, source, quoted_at |
| `restauro.delivery_commitment` | po_id, vendor_id, requested_date, confirmed_date, status |

---

## API endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET/POST | `/api/menu/calendar` | Get/create calendar entries |
| PUT/DELETE | `/api/menu/calendar/{id}` | Update/remove entry |
| GET | `/api/menu/active?date=` | Which menu is active on date |
| POST | `/api/quantity-plan/generate` | Run QuantityPlannerAgent |
| GET | `/api/quantity-plan/{id}` | Plan details with lines |
| POST | `/api/vendor-catalog/upload` | Upload CSV/PDF catalog |
| GET | `/api/procurement/price-comparison` | Price comparison results |
| POST | `/api/procurement/lock-prices` | Lock vendor selections |
| POST | `/api/procurement/generate-pos` | Generate draft POs |
| GET | `/api/procurement/pos` | List AI-generated POs |
| POST | `/api/procurement/pos/{id}/approve` | Approve + email vendor |
| POST | `/api/receiving/manual` | Manual receiving against PO |
| POST | `/webhooks/vendor-delivery-confirm` | Vendor confirms delivery date |

---

## Acceptance criteria

- [ ] Menu calendar: regular, weekend, and holiday blocks all save; priority rules correct (holiday overrides weekend)
- [ ] QuantityPlannerAgent: given a 30-item menu + 120 avg covers → weekly quantities plausible and match manual calc within 5%
- [ ] Non-food supplies (napkins, plates) appear in the quantity plan
- [ ] Vendor CSV upload: 20-item price list extracted with ≥ 90% accuracy by Claude
- [ ] Price comparison table shows ≥ 2 vendors per ingredient where data exists
- [ ] POs generated, grouped by vendor, respecting MOV and delivery schedule rules
- [ ] PO approval sends email to vendor via SendGrid with PDF attached (verified in test)
- [ ] Manual receiving against PO: inventory in Odoo updates; discrepancy flagged when qty differs
- [ ] Mother's Day (high-cover event) causes AI to suggest surge quantities
- [ ] Pytest + Vitest green; coverage ≥ 65%

---

## Out of scope
Barcode scan receiving, auto-reorder, Sysco/US Foods live APIs — Build 5.

**Next:** `05-build-nothing-runs-out.md`
