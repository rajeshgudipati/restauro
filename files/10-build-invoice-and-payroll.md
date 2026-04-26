# Build 10 — Invoice Processing + Staff Pay

**Goal:** Staff get paid on time without a spreadsheet. Vendor invoices arrive by email and are extracted by AI in minutes. Every payment decision lands in front of a human before any money moves.

**Deliverable:** A vendor emails a PDF invoice → AI extracts every line item and matches it to the open PO → Manager approves in two clicks → bill created in Odoo. Separately: staff clock in/out all week → timesheets auto-compiled → Manager approves → payroll submitted to Gusto. No spreadsheet opened, no data re-entered.

**Duration:** 3–4 weeks

---

## Prerequisites
- Build 9 complete (Odoo Accounting active, chart of accounts in place)
- Gusto partner application approved — **start this at Build 7** (approval takes 2–4 weeks)
- SendGrid Inbound Parse configured for `invoices@{restaurantname}.com`
- AWS Textract credentials in `.env` (fallback for invoice OCR)
- Accounting lead or bookkeeper available to review first payroll run

---

## Scope

### Staff time clock + tip pooling
- **Time clock** — Staff clocks in/out via POS PIN entry; clock event stored as `restauro.timesheet_entry`; breaks tracked (paid vs. unpaid, configurable per jurisdiction); timesheet for the week auto-assembled from clock events; Manager reviews and approves weekly timesheets in PWA; approved timesheets are locked — edits require Manager override + audit log entry
- **Tip pooling** — configurable per restaurant: pool all tips / distribute by hours worked / keep with server; auto-calculated at shift close from `restauro.shift.tips_total`; amounts written to `restauro.tip_distribution` per server per shift; Manager can override with reason; full audit trail

### Vendor invoice OCR
- **Dual ingest path**:
  1. Email: vendors send invoices to `invoices@{restaurantname}.com`; SendGrid Inbound Parse webhook delivers to `POST /webhooks/sendgrid-inbound`; attachments extracted and queued for processing
  2. Manual upload: Manager uploads PDF via PWA
- **Extraction** — Claude vision attempts extraction first: returns `{vendor, invoice_number, invoice_date, due_date, line_items: [{description, qty, unit_price, total}], grand_total}`; if Claude confidence < 0.8 (self-assessed), falls back to AWS Textract; both results stored on `restauro.vendor_invoice` for audit
- **PO matching** — auto-match extracted invoice to open POs by: vendor + date window (±7 days) + amount proximity (±5%); matched line items linked to PO lines; qty or price discrepancies > 5% flagged red
- **Approval workflow** — Manager approves matched invoices; invoices above `invoice_owner_threshold` (default $500, configurable) additionally require Owner approval; on final approval: `account.move` (Vendor Bill) created in Odoo with correct account codes; status moves to `approved`

### Gusto payroll
- **Payroll compilation** — bi-weekly Celery job (configurable schedule): pulls approved, locked timesheets for the period; calculates regular hours, overtime (per-state rules: daily OT in CA, weekly OT elsewhere), tips, and any bonuses; compiles into Gusto-compatible payload
- **Payroll preview** — `GET /api/payroll/preview` shows Manager: hours per employee, gross pay, tips, estimated net; Manager must explicitly approve before submission
- **Submission** — `POST /api/payroll/run` submits to Gusto API; run ID stored; status polled via Gusto webhook (`POST /webhooks/gusto`); on completion: pay stubs retrieved from Gusto and emailed to each staff member via SendGrid

---

## Data models

| Model | Key fields |
|-------|-----------|
| `restauro.timesheet_entry` | staff_id, restaurant_id, clock_in, clock_out, break_minutes, paid_break, week_start, approved_by, locked |
| `restauro.tip_distribution` | staff_id, shift_id, gross_tips, distributed_tips, pool_method, calculated_at, override_by |
| `restauro.vendor_invoice` | restaurant_id, source (email/upload), raw_file_url, extraction_method (claude/textract), extraction_json, po_match_id, approval_status, manager_approved_by, owner_approved_by, odoo_move_id |
| `restauro.invoice_line_extraction` | vendor_invoice_id, description, qty, unit_price, total, matched_po_line_id, discrepancy_flag, discrepancy_pct |
| `restauro.payroll_run` | restaurant_id, period_start, period_end, gusto_run_id, status, total_gross, total_tips, submitted_at |

---

## API endpoints

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/timeclock/in` | Staff clock in (PIN auth) |
| POST | `/api/timeclock/out` | Staff clock out |
| POST | `/api/timeclock/break/start` | Start break |
| POST | `/api/timeclock/break/end` | End break |
| GET | `/api/timesheets` | List timesheets (pending approval) |
| POST | `/api/timesheets/{id}/approve` | Lock and approve timesheet |
| GET | `/api/payroll/preview` | Preview next payroll run |
| POST | `/api/payroll/run` | Submit payroll to Gusto |
| POST | `/api/invoices/upload` | Upload invoice PDF |
| GET | `/api/invoices` | List invoices with extraction status |
| POST | `/api/invoices/{id}/approve` | Manager / Owner approve invoice |
| POST | `/webhooks/sendgrid-inbound` | Invoice email ingest |
| POST | `/webhooks/gusto` | Gusto payroll status events |

---

## Acceptance criteria

- [ ] Staff clock in/out via POS PIN; timesheet auto-assembled for the week from clock events
- [ ] Break tracking: paid vs. unpaid break time subtracted correctly from timesheet totals
- [ ] Approved timesheet is locked; edit attempt without override returns 403
- [ ] Tip pool (by hours): 3 servers, different hours, total tips distributed proportionally (verified manually)
- [ ] Tip pool (keep with server): each server keeps their own tips; calculation correct
- [ ] Invoice email ingest: vendor sends PDF to `invoices@...` → appears in invoice inbox with extracted data within 2 minutes
- [ ] Invoice upload: manually uploaded PDF → extraction complete in < 60 seconds
- [ ] OCR accuracy: ≥ 90% field extraction on 20 test invoices (mix of clean PDF, image scan, multi-page)
- [ ] Textract fallback triggered when Claude confidence < 0.8; fallback result visible in extraction audit field
- [ ] PO match: invoice within 5% of PO amount → auto-matched; discrepancy > 5% → flagged red
- [ ] High-value invoice (> $500): blocked from approval without Owner click; Manager-only approval returns 403
- [ ] On approval: `account.move` (Vendor Bill) created in Odoo with correct vendor, amount, and GL code
- [ ] Payroll preview: correct gross pay and overtime for a test employee with 50-hour week (CA rules: daily OT > 8h)
- [ ] Payroll submission: Gusto sandbox run submitted; run ID stored; pay stub email sent to test employee
- [ ] Pytest + Vitest green; coverage ≥ 70%

---

## Gaps to reach 10/10

| Dimension | Gap | What "10" looks like |
|-----------|-----|---------------------|
| **Ext. deps** | Gusto partner approval is not guaranteed and takes 2–4 weeks | Confirmed approval in hand before sprint starts; tested sandbox access with real API calls during Build 7 |
| **AI accuracy** | Invoice OCR on handwritten invoices or poor-quality scans is likely < 90% | Define a minimum image quality check (DPI, contrast) before attempting OCR; route poor-quality scans to a "manual entry required" queue with the image shown alongside the form |
| **AI accuracy** | Claude "confidence" in extraction is self-reported — not a calibrated probability | Add a deterministic confidence check: if extracted `grand_total` ≠ sum of `line_items` (within $0.01), override Claude confidence to 0 and force Textract fallback |
| **Scope** | Overtime rules are jurisdiction-specific; only CA daily OT is called out — other states have different rules | Integrate a payroll compliance library (e.g., `payroll-tax` or Gusto's own compliance API) rather than hard-coding state rules; flag the state for each restaurant at setup |
| **Scope** | Tip credit states (where tipped minimum wage differs from base) not handled | Add `tip_credit_eligible` flag to `restauro.staff`; payroll compilation checks for minimum wage guarantee per jurisdiction before submitting to Gusto |
| **Sequencing** | Build 11 (Vendor Payments) depends on invoices being approved here — if approval workflow is buggy, Build 11 has no bills to pay | Add an integration test at end of Build 10 acceptance: approve 3 test invoices → verify `account.move` records exist and are in `posted` state before Build 11 starts |

---

## Out of scope
ACH payments, payment scheduling, Avalara/TaxJar sales tax — Build 11. Customer profiles, review aggregation — Build 12.

**Next:** `11-build-vendor-payments-tax.md`
