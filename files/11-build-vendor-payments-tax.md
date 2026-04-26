# Build 11 — Vendor Payments + Tax

**Goal:** Every approved vendor bill gets paid on time via ACH. Sales tax is calculated correctly at the point of sale and reported monthly. The owner never misses a payment deadline.

**Deliverable:** Manager schedules ACH payment for an approved vendor bill → payment executes via Plaid → remittance email sent to vendor → transaction reconciled in Odoo. Monthly tax remittance report generated for the accountant. Rent due in 5 days → alert appears in the Owner dashboard before anyone forgets.

**Duration:** 3–4 weeks

---

## Prerequisites
- Build 10 complete (approved `account.move` vendor bills exist in Odoo)
- Plaid development account active; Modern Treasury account for ACH execution (or Stripe Treasury if Modern Treasury is not approved yet)
- Avalara or TaxJar developer account active; tax codes mapped to Odoo product categories
- Bank account linked via Plaid (sandbox in dev, live in production)

> ⚠️ **ACH compliance lead time:** Plaid + Modern Treasury requires bank relationship onboarding. Start this process at Build 8. If not approved by Build 11 start, use Stripe ACH as interim path (higher fees, simpler onboarding). Design for `payment_provider` enum so switching is a config change, not a code change.

---

## Scope

### ACH payments via Plaid
- **Bank account link** — Owner links restaurant bank account via Plaid Link flow; Plaid access token stored encrypted at rest; account balance readable for cash flow checks
- **Payment scheduling** — `restauro.payment_schedule`: Manager selects approved bills → sets payment date (respects vendor net-30/60 terms) → system batches by bank → weekly payment run (Friday, configurable); cancel/reschedule up to T−1
- **ACH execution** — Modern Treasury (or Stripe Treasury fallback) executes the transfer; `payment_schedule.status` progresses: `scheduled → initiated → settled | failed`; ACH failure (NSF, invalid account) triggers alert to Owner + Manager with retry prompt
- **Remittance** — on settlement: remittance email sent to vendor via SendGrid (amount, invoice #, payment date, bank reference number); Odoo bill marked as `paid`; `account.move.payment_id` stored for reconciliation
- **Reconciliation** — daily Celery job matches Plaid transaction feed to `restauro.payment_schedule`; unmatched transactions flagged in the reconciliation queue for Manager review

### Sales tax via Avalara / TaxJar
- **POS integration** — at order creation (`POST /api/orders`), call Avalara/TaxJar to calculate tax rate for the restaurant address + item category (food, alcohol, packaged goods taxed differently); rate cached 24h per jurisdiction + category to minimize API calls; calculated tax written to `restauro.order.tax`
- **Tax code mapping** — `restauro.product_tax_code` table maps Odoo product categories to Avalara/TaxJar tax codes (e.g., food = `SR_food`, alcohol = `SR_alcohol`); Manager sets codes in PWA at setup; validation job warns on unmapped categories
- **Monthly remittance report** — Celery job on 1st of month: aggregates `restauro.order.tax` by jurisdiction for the prior month; generates `restauro.tax_remittance` record; CSV export for accountant submission; displays in PWA with "Filed" checkbox for tracking
- **Tax calendar** — `GET /api/tax/calendar`: lists upcoming remittance deadlines by jurisdiction with days-remaining countdown; flagged in Owner alert feed when < 7 days to due date

### Financial obligation payments
- **One-click obligation payment** — obligations seeded in Build 9 (rent, insurance, etc.) now get a "Pay via ACH" button; creates `payment_schedule` with the obligation amount and counterparty bank details (manually entered by Owner); sends remittance to counterparty
- **Escalation** — `restauro.financial_obligation.escalation_pct` applied automatically on anniversary date; new amount written to obligation; Owner notified

---

## Data models

| Model | Key fields |
|-------|-----------|
| `restauro.payment_schedule` | bill_id, vendor_id, amount, method (ach/card/check), scheduled_date, executed_at, status, plaid_transaction_id, modern_treasury_payment_id, remittance_sent |
| `restauro.bank_account` | restaurant_id, plaid_item_id, plaid_access_token_encrypted, account_name, account_mask, last_balance, balance_updated_at |
| `restauro.product_tax_code` | product_category_id, avalara_tax_code, taxjar_tax_code |
| `restauro.tax_remittance` | jurisdiction, period_start, period_end, collected_amount, rate_source (avalara/taxjar), report_url, filed_at, status |

---

## API endpoints

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/bank/link` | Initiate Plaid Link flow |
| GET | `/api/bank/balance` | Current bank balance |
| POST | `/api/payments/schedule` | Schedule a vendor payment |
| GET | `/api/payments/upcoming` | Upcoming scheduled payments |
| DELETE | `/api/payments/{id}` | Cancel a scheduled payment |
| GET | `/api/tax/calendar` | Tax deadlines by jurisdiction |
| GET | `/api/tax/remittance-report` | Monthly remittance report |
| POST | `/api/tax/remittance/{id}/mark-filed` | Mark a period as filed |
| GET | `/api/tax/product-codes` | List product tax code mappings |
| PUT | `/api/tax/product-codes/{id}` | Update a tax code mapping |
| POST | `/webhooks/plaid` | Plaid transaction + webhook events |
| POST | `/webhooks/modern-treasury` | Modern Treasury payment status |

---

## Acceptance criteria

- [ ] Plaid Link flow completes in sandbox; bank account linked; masked account number visible in PWA
- [ ] ACH payment scheduled for an approved bill; executes on scheduled date in Plaid sandbox; `status` moves to `settled`
- [ ] ACH failure (Plaid sandbox test): NSF simulation → alert fires to Owner + Manager; payment not retried automatically
- [ ] Remittance email sent to vendor on settlement with correct invoice reference and amount
- [ ] Odoo bill marked `paid` after ACH settles; reconciliation job matches transaction within 24 hours
- [ ] Vendor net-30 terms: system prevents scheduling payment before the due date without Manager override
- [ ] Tax rate calculated at POS: food items use food rate, alcohol items use alcohol rate (verified against Avalara/TaxJar expected rates for restaurant's address)
- [ ] Tax rate cached: second order within 24h does not trigger a new Avalara API call (verify via log)
- [ ] Monthly tax report: aggregated correctly for a test month of 50 orders across 2 tax categories
- [ ] CSV tax report exportable and readable in Excel
- [ ] Tax deadline alert: jurisdiction with due date in 5 days → appears in Owner alert feed
- [ ] Rent obligation: "Pay via ACH" button schedules payment; remittance sent to counterparty email
- [ ] Escalation: set `escalation_pct = 5`; advance date by 1 year → obligation amount increases by 5%
- [ ] `payment_provider` enum: switching from `modern_treasury` to `stripe_ach` is a `.env` change only (no code change)
- [ ] Pytest + Vitest green; coverage ≥ 70%

---

## Gaps to reach 10/10

| Dimension | Gap | What "10" looks like |
|-----------|-----|---------------------|
| **Ext. deps** | Plaid + Modern Treasury bank onboarding can take weeks; no sandbox → production path without compliance review | Confirmed live bank access in hand before sprint; Stripe ACH configured as a tested fallback with the `payment_provider` switch proven to work end-to-end |
| **Ext. deps** | Avalara/TaxJar nexus rules: restaurant with catering in a second state suddenly has tax obligations in that state | Add a nexus alert: when a new delivery address is detected outside the home state, flag for Owner review before charging tax |
| **AI accuracy** | Tax code mapping is manual — an unmapped product category silently falls back to 0% tax | Add a validation job that runs nightly: any `restauro.order` line with `tax = 0` for a category that should be taxed → flag in the reconciliation queue |
| **Scope** | ACH reversal / return codes (R01–R85) have different handling requirements — only NSF (R01) is currently designed | Build a return code handler: R01 (NSF) → alert + retry prompt; R02 (account closed) → alert + block future payments to that account; R10 (unauthorized) → alert + escalate to Owner |
| **Scope** | Multi-jurisdiction monthly filing has different due dates per state (20th in CA, 25th in TX, etc.) | Source jurisdiction due dates from Avalara/TaxJar filing calendar API rather than hardcoding; this is available in both APIs |
| **Sequencing** | Build 12 (Know Your Customers) does not depend on this build — but Build 13 (AI Brain) cash flow chart requires payment data | Ensure `restauro.payment_schedule` and `restauro.tax_remittance` are queryable by the analytics read-replica before Build 13 starts |

---

## Out of scope
Customer profiles, review aggregation, loyalty, reservations — Build 12.

**Next:** `12-build-know-your-customers.md`
