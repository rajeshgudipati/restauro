# Build 9 — Revenue Visibility

**Goal:** Every dollar of revenue is accounted for. POS orders automatically post journal entries to Odoo. The owner sees a live P&L, COGS variance, and a 90-day cash flow chart — all driven by real transaction data, with zero manual bookkeeping.

**Deliverable:** Owner opens the financial dashboard and sees an accurate P&L for the current month, a COGS variance table showing which ingredients are running over budget, and a 90-day cash flow chart that includes projected payables. All from real POS data. No spreadsheet reconciliation required.

**Duration:** 3–4 weeks

---

## Prerequisites
- Build 8 complete (real POS transaction data flowing)
- Odoo Accounting module enabled
- Accounting lead or bookkeeper available to validate chart of accounts

---

## Scope

- **Odoo Accounting setup** — enable module; import restaurant chart of accounts:
  - Revenue: Food Sales, Beverage Sales, Catering
  - COGS: Food Cost, Beverage Cost
  - OpEx: Labor, Rent, Utilities, Software, Bank Fees
  - Liability: Sales Tax Payable
  - Recurring journal entries for rent, insurance (manually seeded by Manager)
- **Revenue automation** — daily Celery job at 1am posts journal entries for all closed POS orders from the prior day:
  - Debit: Cash Clearing (for cash orders) / Card Clearing (for Stripe orders)
  - Credit: Food Sales / Sales Tax Payable
  - Stripe processing fees auto-recorded from Stripe payouts webhook (`POST /webhooks/stripe`)
- **Financial dashboard** (PWA) — three pages:
  - **Today**: gross sales, net sales (after discounts/comps), tax collected, projected cash position (cash on hand + expected Stripe payout)
  - **P&L**: MTD actual vs. prior period; revenue by category, COGS, gross profit, OpEx, net income; drill-click to see underlying transactions; period selector (week / month / quarter / YTD)
  - **Cash Flow**: 30/60/90-day chart; cash in = trailing 4-week avg daily sales; cash out = seeded payables (rent, insurance, recurring bills); alert banner when projected balance < configurable threshold
- **COGS variance** — weekly Celery job (Monday 6am):
  - Theoretical COGS = BOM quantities × units sold × current ingredient cost (from last PO)
  - Actual COGS = Odoo inventory movements (stock decrements from orders + adjustments + waste)
  - Variance % per ingredient; items > 5% variance highlighted in orange; > 10% flagged red
  - Results stored in `restauro.cogs_variance_snapshot`; accessible on P&L drill-down and dedicated COGS page

---

## Data models

| Model | Key fields |
|-------|-----------|
| `restauro.journal_entry_batch` | date, order_ids_json, odoo_move_ids_json, status, posted_at |
| `restauro.cogs_variance_snapshot` | week_start, product_id, theoretical_cost, actual_cost, variance_pct, flagged |
| `restauro.financial_obligation` | type, counterparty, amount, frequency, due_day, start_date, end_date, escalation_pct |

---

## API endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/finance/dashboard` | Today's financial snapshot |
| GET | `/api/finance/pnl` | P&L for a date range |
| GET | `/api/finance/cash-flow` | 30/60/90-day cash flow projection |
| GET | `/api/finance/cogs-variance` | Actual vs. theoretical COGS |
| POST | `/api/finance/obligations` | Create a recurring financial obligation |
| GET | `/api/finance/obligations` | List upcoming obligations |
| POST | `/webhooks/stripe` | Stripe payout reconciliation |

---

## Acceptance criteria

- [ ] Every closed POS order produces a correct journal entry in Odoo within 24 hours (next 1am job run)
- [ ] P&L dashboard matches manual spreadsheet reconciliation for a full test day (< 1% variance)
- [ ] Revenue category split (food vs. beverage) correct based on Odoo product category tags
- [ ] COGS variance: actual vs. theoretical computed weekly; ingredients > 5% variance highlighted
- [ ] Cash flow chart projects 90 days with seeded rent, projected sales, and known recurring bills
- [ ] Stripe payout webhook reconciles: payout amount matches sum of card orders minus fees
- [ ] Financial dashboard loads all cards < 2 seconds
- [ ] Drill-click on P&L line shows underlying order transactions
- [ ] Financial obligations seeded: rent entry shows on cash flow chart on correct due date
- [ ] Security: no raw card data stored; all financial data scoped to `tenant_id` + `restaurant_id`
- [ ] Pytest + Vitest green; coverage ≥ 70%

---

## Out of scope
Staff time clock, Gusto payroll, vendor invoice OCR, ACH payments, Avalara sales tax — Build 10. Customer profiles, review aggregation, loyalty, reservations — Build 11.

**Next:** `10-build-pay-everyone.md`
