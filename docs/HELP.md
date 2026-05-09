# Restauro — User Help Reference

> **Tip:** Every screen in Restauro has an On Screen Help panel. Click the **?** button in the bottom-right corner of any page to see context-specific tips for that screen.

---

## Table of Contents

1. [Getting Started](#getting-started)
2. [Menu Management](#menu-management)
3. [Procurement](#procurement)
4. [Inventory](#inventory)
5. [Point of Sale (POS)](#point-of-sale)
6. [Kitchen Display System](#kitchen-display-system)
7. [Staff & Timeclock](#staff--timeclock)
8. [Invoices](#invoices)
9. [Payroll](#payroll)
10. [Vendor Payments & Banking](#vendor-payments--banking)
11. [Tax](#tax)
12. [Finance & Reporting](#finance--reporting)
13. [Multi-Location Chains](#multi-location-chains)
14. [Roles & Permissions](#roles--permissions)
15. [Integrations Reference](#integrations-reference)

---

## Getting Started

### Logging In

Navigate to your Restauro URL and log in with your email and password. Credentials are managed through the Odoo ERP backend — contact your system administrator if you need your password reset.

After login you receive a short-lived access token (15 minutes) and a 30-day refresh token. The app automatically refreshes your session — you will not be logged out mid-shift.

### Dashboard

The dashboard shows:
- Open orders and seated tables right now
- Today's gross sales vs. your daily target
- Pending actions (invoices to approve, timesheets to sign off, low-stock items)
- Quick links to open a shift, view the kitchen display, or run payroll

---

## Menu Management

### Submitting a Menu (Menu Intake)

Go to **Menu → Menu Intake** to submit a new menu for AI parsing.

**Input options:**

| Option | Best for |
|---|---|
| Paste Text | Any plain-text menu; most accurate parse |
| Upload PDF | Existing printed or digital PDF menu (≤ 20 MB) |
| Upload Image | Photo of a printed menu or chalkboard (≤ 20 MB, JPEG/PNG/WebP) |
| Scrape URL | Menus on simple HTML pages — blocked on Toast, Square, Yelp, DoorDash |

After submitting, parsing runs in the background. You will be redirected to the validation review page automatically.

### Validation Review

The validation page shows:
- **Score (0–100):** How cleanly the parser extracted the menu. Above 80 is good.
- **Flags:** Warnings like missing allergen data or prices. Flags are informational — they do not block approval.
- **Parsed Menu:** The full extracted category/item tree. Verify names and prices here.

When the status reaches **validated**, click **Approve** to create a draft menu version.

> **Without ANTHROPIC_API_KEY:** The system uses a rule-based regex fallback. It reliably extracts categories, item names, and prices from structured plain text, but will not infer allergens or dietary flags.

### Menu Versions

Approved intakes become **draft** menu versions. Go to **Menu → Menu Versions** to manage them.

- **Activate:** Promotes a draft to active. The currently active version is automatically archived. Only Owners can activate.
- **QR Code:** Download a QR code PNG for the active version — link it to your public menu URL (`/menu/{slug}`).
- **Archived:** Old versions are kept for audit history but not served to guests.

### Bill of Materials (BOM)

Go to a menu version's BOM page to review ingredient requirements per menu item.

- **Chef Confirmation:** Each BOM line must be marked confirmed by a chef before inventory auto-deduction applies.
- **Net Quantity:** Enter the net cooked/trimmed quantity per portion, not raw purchase weight.
- **Units:** Must match your inventory units exactly (e.g., both in `kg` or both in `lb`).

---

## Procurement

### Menu Calendar

The procurement calendar shows planned orders, deliveries, and reorder alerts across all ingredients. Items below their reorder threshold appear highlighted.

### Price Comparison

Compare current prices across all your configured suppliers side by side. The lowest price per ingredient is highlighted. Create a purchase order directly from this view to lock in a price.

### Purchase Orders

Create and track POs from draft to received. Each PO gets a sequential number that ties back to vendor invoices during reconciliation.

**Partial receipts:** Record partial deliveries — remaining quantities stay open on the PO.

---

## Inventory

### Stock Levels

Real-time ingredient quantities on hand. Stock decrements automatically when an order is marked **served** (not when sent to kitchen).

**Manual adjustment:** Adjust quantities for waste, theft, or shrinkage. All adjustments are logged with your user ID and timestamp.

**Low stock:** Items below their reorder threshold are highlighted in red. Click to create a purchase order.

> **BOM required:** Inventory auto-deduction only works for menu items with confirmed BOM lines.

### Receiving

Log incoming deliveries against open purchase orders. Record temperature at receipt for HACCP compliance. Flag quantity or quality discrepancies to generate a vendor credit memo in Odoo.

### Waste Log

Record waste events by ingredient, quantity, and reason. Use consistent reason codes (Spoilage, Over-Prep, Drop, Theft) to enable trend analysis.

Waste is factored into the nightly COGS variance calculation.

---

## Point of Sale

### Floor Plan

The live floor plan shows all tables with color-coded status:

| Color | Status |
|---|---|
| Green | Open — ready to seat |
| Yellow | Seated — guests waiting to order |
| Blue | Ordered — food sent to kitchen |
| Purple | Served — food delivered to table |
| Red | Dirty — needs bussing |

Tap any table to open or view its current order.

### Floor Plan Editor

Drag tables to match your physical layout. Add tables by label and seat count before positioning. Sections (Main, Bar, Patio) group tables for reporting. Click **Save** — positions are not auto-saved.

### Order Entry

1. Tap an open table → **New Order** (or tap an existing occupied table)
2. Select menu items from the categorized menu grid
3. Add modifiers (extra, substitute, no) — price deltas apply automatically
4. Tap **Send to Kitchen** — tickets appear on the KDS immediately
5. Add more items later; tap Send to Kitchen again for each round

**Key actions:**

| Action | Who | Notes |
|---|---|---|
| Send to Kitchen | Any staff | Items not sent are invisible to the kitchen |
| Void Item | Owner / Manager | Removes item from bill; logged to audit trail |
| Comp Item | Any (PIN if > $20) | Sets item price to $0; stays in sales report |
| Apply Discount | Owner / Manager | Fixed $ or % discount; reason required |
| Set Tip | Any | Added to total before payment |
| Split by Seat | Any | Even split across N guests |
| Split by Item | Any | Each guest pays for their items |
| Record Payment | Any | Cash only in current build; validates amount ≥ total |

**Comp PIN:** Items above the comp threshold (default $20, set via `MANAGER_COMP_PIN` in `.env`) require a manager PIN. Default PIN is `1234`.

### Shift Management

Open a shift before starting service. Enter the starting cash in the drawer.

- One shift open per restaurant at a time
- Cash variance at close = closing cash − expected cash (sum of all cash orders)
- Variance > $5 is flagged for review
- Download a PDF shift report after closing

---

## Kitchen Display System

The KDS at `<your-url>/pos/kitchen` connects via WebSocket and receives tickets in real time — no refreshing needed.

**Ticket lifecycle:**
1. Server taps **Send to Kitchen** on POS → ticket appears on KDS
2. Cook taps a ticket item → `in_prep` (yellow)
3. Cook taps item again → `ready` (green)
4. All items ready → order auto-advances to **ready**; floor plan table turns purple
5. Server delivers food → marks order **served** on POS

**Offline:** If POS devices lose connectivity, orders queue locally and sync via the offline sync API when reconnected. The KDS receives them after sync.

**Connection indicator:** A red dot in the corner means the WebSocket is disconnected. Reload the page to reconnect.

---

## Staff & Timeclock

### Adding Staff

Go to **Staff → Timesheets → Add Staff Member**. Each staff member gets:
- A name and role (server, cook, bartender, host, manager)
- A 4-digit clock-in PIN
- An hourly rate (used for payroll calculations)

### Clocking In / Out

Staff use the timeclock terminal — no login required, just their PIN.

| Action | Endpoint |
|---|---|
| Clock in | `POST /api/timeclock/in` with `{"restaurant_id": 1, "pin": "4521"}` |
| Clock out | `POST /api/timeclock/out` |
| Start break | `POST /api/timeclock/break/start` |
| End break | `POST /api/timeclock/break/end` |

### Timesheet Approval

Managers review clock-in/out records at **Staff → Timesheets**.

- **Missed clock-out:** Entry shows as "open" — edit the clock-out time manually
- **Approval:** All entries must be approved before payroll inclusion
- **Tip Distribution:** After approving a shift, distribute pooled tips proportionally across server hours

---

## Invoices

### Invoice Inbox

Vendor invoices flow into the inbox in two ways:
1. **Manual upload** — drag-and-drop PDF or image on the Invoices page
2. **Email forwarding** — configure SendGrid inbound parse to auto-import forwarded invoice emails

The AI OCR agent automatically extracts:
- Vendor name
- Invoice number
- Invoice date and due date
- Grand total
- Individual line items

### Reviewing and Approving

Check the extracted fields against the physical invoice before approving. If OCR misread a field, click it to edit.

**Owner threshold:** Invoices above `INVOICE_OWNER_THRESHOLD` (default $500) require owner approval. Managers will see a 403 error when trying to approve large invoices.

**Odoo sync:** Approving creates a vendor bill (`account.move`) in Odoo automatically. If Odoo is unreachable at approval time, the approval still succeeds and the Odoo sync retries.

---

## Payroll

### Running Payroll

1. Go to **Payroll** and select the pay period start and end dates
2. Click **Preview** — review calculated hours and gross pay per employee
3. Fix any issues (unapproved timesheets, incorrect rates) before proceeding
4. Click **Run Payroll** to process

> **Approve timesheets first.** Unapproved timesheet entries are silently excluded from payroll.

**Gusto integration:** Set `GUSTO_API_KEY` in `.env` to sync payroll to Gusto automatically. Without a key, payroll runs in mock mode and stores records locally.

---

## Vendor Payments & Banking

### Linking a Bank Account

Go to **Payments → Vendor Payments → Link Bank Account**. This uses Plaid to verify your business checking account. Required before scheduling live ACH payments.

Set `PLAID_CLIENT_ID` and `PLAID_SECRET` in `.env`. Without these keys, bank linking runs in mock mode.

### Scheduling Payments

After approving an invoice, schedule an ACH payment from the Vendor Payments page. Enter the amount, scheduled date, and memo.

**Payment status lifecycle:**

| Status | Meaning |
|---|---|
| `mock_scheduled` | No payment provider configured — demo mode |
| `scheduled` | Queued for ACH transmission |
| `initiated` | ACH payment sent — cannot cancel via UI |
| `settled` | Funds confirmed received by vendor |
| `failed` | ACH rejected — review bank account details |
| `cancelled` | Cancelled before initiation |

**Payment providers:** Set `PAYMENT_PROVIDER=modern_treasury` or `PAYMENT_PROVIDER=stripe_ach` in `.env` to go live.

---

## Tax

### Tax Calendar

Shows upcoming sales tax filing deadlines. Due date = 20th of the month following each period end.

- Periods within 7 days of due date: amber
- Overdue periods: red

After submitting your state return, click **Mark Filed**. Restauro does not file on your behalf.

### Tax Remittance Report

Detailed breakdown of sales tax collected by period. Download as CSV for your tax preparer or state portal upload.

**Tax providers:**
- `TAX_PROVIDER=avalara` — Avalara AvaTax for real-time rate calculation
- `TAX_PROVIDER=taxjar` — TaxJar for automatic nexus tracking
- No key set → flat rate from the restaurant's `tax_rate` field

**Product tax codes:** Configure Avalara or TaxJar codes per product category on the Tax Codes sub-page to apply category-specific rates.

---

## Finance & Reporting

### Finance Dashboard

Today's snapshot: real-time revenue vs. target, COGS, gross margin, and obligations due in the next 30 days.

### P&L (Profit & Loss)

Period P&L with revenue, COGS by category (Food, Beverage, Paper), labor, and net income. Includes a period-over-period comparison toggle. Export as CSV.

**Labor benchmark:** 28–35% of revenue is typical for full-service restaurants.

### Cash Flow

13-week rolling projection. Past weeks show actuals; future weeks use historical averages and all scheduled vendor payments as outflows. Negative weeks highlight in red.

### COGS Variance

Compares theoretical COGS (BOM × units sold) to actual inventory consumption.

- Variance > 5% on a line item = investigate BOM accuracy, unrecorded waste, or theft
- Updated nightly by a Celery background task

---

## Multi-Location Chains

Each restaurant location has its own record in Odoo with a unique `id` and `slug`. All API calls and UI data are scoped to a single restaurant at a time.

**Switching locations:** Use the restaurant selector in the header. Your JWT stays the same — the `restaurant_id` context changes.

**Per-location isolation:**
- Floor plans, tables, and orders are per-location
- Menu versions are per-location (you can run different menus at each location)
- Staff, timeclock, and payroll are per-location
- Invoices and vendor payments are per-location
- Finance reports are per-location (consolidation across locations is a future build)

---

## Roles & Permissions

| Role | Level | Key permissions |
|---|---|---|
| Owner | 4 (highest) | All access including menu activation, payroll, tax filing, high-value invoice approval |
| Manager | 3 | Most operations except menu activation and high-value invoice approval |
| Chef | 2 | Kitchen display, BOM confirmation, inventory (stock levels, receiving, waste) |
| Staff | 1 | Timeclock only (clock in/out via PIN — no app login required) |

**RBAC enforcement:** Roles are set in Odoo Security Groups and encoded in the JWT. The API enforces them at the endpoint level — the UI hides unavailable actions, but the backend validates independently.

---

## Integrations Reference

| Integration | Purpose | Status without key |
|---|---|---|
| Anthropic Claude | Menu parsing, invoice OCR, BOM extraction | Rule-based fallback |
| Stripe | POS card payments, Stripe Terminal | Mock payments |
| Plaid | Bank account verification for ACH | Mock link flow |
| Modern Treasury | ACH vendor payment processing | Mock scheduled |
| Stripe ACH | Alternative ACH provider | Mock scheduled |
| Gusto | Payroll processing and tax filings | Local mock records |
| Avalara | Sales tax rate calculation | Flat rate from restaurant record |
| TaxJar | Sales tax calculation + nexus tracking | Flat rate from restaurant record |
| SendGrid | Inbound email → invoice auto-import | Manual upload only |
| Odoo ERP | All master data, accounting, RBAC | Local DB stubs in CI |
| Redis | WebSocket pub/sub, Celery broker | Required for KDS |
| PostgreSQL | Primary database (via Odoo) | Required for all features |

**Lead times for production:** Sysco/US Foods API access takes 3–6 months. Gusto partner onboarding 4–8 weeks. Plaid production approval 2–6 weeks. Plan accordingly before launch.

---

*Last updated: Build 11 (Vendor Payments + Tax). Update this document when adding new screens or changing existing functionality.*
