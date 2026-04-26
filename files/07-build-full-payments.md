# Build 7 — Full Payments

**Goal:** Upgrade the cash-only POS from Build 6 to handle real card payments and every edge case a real restaurant shift encounters: split bills, tips, comps, discounts, and a full shift report the owner can take to their accountant.

**Deliverable:** Server splits a 4-person table's bill by seat, each person pays their share on Stripe (card or digital wallet), tip is captured, a $5 comp is applied with manager PIN, and the shift closes with a printable PDF report showing every transaction type.

**Duration:** 3 weeks

---

## Prerequisites
- Build 6 complete and running on real tables
- Stripe account with test keys (`STRIPE_SECRET_KEY`, `STRIPE_PUBLISHABLE_KEY`) in `.env`
- At least one test tablet with a modern browser (Chrome/Safari)

---

## Scope

- **Stripe Payment Intents (web)** — card payments via `stripe.js` in the browser; no hardware reader yet; test mode with Stripe test cards; capture confirmation before closing order; payment method: card or digital wallet (Apple Pay / Google Pay via Payment Request API)
- **Split bill by item** — server assigns specific items to each seat; each seat becomes a sub-order with its own total; each sub-order paid independently; partial payments tracked on `restauro.order.payment_splits_json`
- **Split bill by seat** — divide order total evenly across N seats; rounding handled (last seat absorbs $0.01 if needed)
- **Tip capture** — presented after card auth but before capture; options: 15 / 18 / 20 / 25% + custom amount + no tip; tip stored on `restauro.order.tip`; Stripe capture includes tip in total
- **Discounts** — percentage discount or fixed-dollar discount applied to order total; reason code required; logged to `restauro.audit_log`
- **Comps** — comp specific items (free); comps above `comp_threshold` (default $20, configurable) require Manager PIN; all comps logged with reason to `restauro.audit_log`; comp cost tracked against server for monthly review
- **Floor plan drag editor** — upgrade from Build 6 form-based setup: Manager can drag-and-drop table cards on a canvas; positions saved as `{x, y}` in `layout_json`; zoom in/out; section color coding; table shape (round/square/bar) selector
- **Full shift report** — at shift close: gross sales, net sales (after discounts/comps), tips collected by server, voids, comps (with reasons), tax collected, payment method breakdown (cash vs. card vs. digital wallet), top 5 items sold; exportable as PDF (html-to-pdf on backend)
- **HTML receipt** — itemized receipt with modifiers, subtotal, discount, tax, tip, total, payment method, server name, table number, timestamp; `mailto:` link to email customer (full SendGrid email receipt deferred to Build 9)

---

## Data models (extensions to Build 6)

| Model | Key fields (additions) |
|-------|-----------|
| `restauro.order` | + `tip`, `discount_amount`, `discount_type`, `payment_splits_json`, `stripe_payment_intent_id` |
| `restauro.order_item` | + `comped`, `comp_reason` |
| `restauro.shift` | + `card_total`, `digital_wallet_total`, `tips_total`, `comps_total`, `voids_total`, `report_pdf_url` |

No new Odoo models required — extensions only.

---

## API endpoints

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/orders/{id}/payment/intent` | Create Stripe Payment Intent |
| POST | `/api/orders/{id}/payment/confirm` | Confirm + capture Stripe payment |
| POST | `/api/orders/{id}/split-by-item` | Assign items to seats |
| POST | `/api/orders/{id}/split-by-seat` | Even split across N seats |
| POST | `/api/orders/{id}/tip` | Set tip amount |
| POST | `/api/orders/{id}/discount` | Apply discount (reason required) |
| POST | `/api/orders/{id}/comp-item` | Comp item (PIN for high-value) |
| GET | `/api/shifts/{id}/report` | Full shift report (JSON) |
| POST | `/api/shifts/{id}/report/pdf` | Generate PDF shift report |
| POST | `/api/floor-plans/{id}/layout` | Save drag-editor layout |
| POST | `/webhooks/stripe` | Stripe payment events |

---

## Acceptance criteria

- [ ] Stripe card payment: test card `4242 4242 4242 4242` charges correctly; payment intent captured before order closes
- [ ] Apple Pay / Google Pay button renders on supported devices and completes a test payment
- [ ] Split by item: 4-item order assigned 2 items each to 2 seats; each seat total correct; each charged independently
- [ ] Split by seat: 3-person even split; rounding absorbed by last seat; all three charges succeed
- [ ] Tip: 18% tip selected; Stripe capture total = subtotal + tax + tip (±$0.01)
- [ ] Discount (15%): applied correctly; logged to audit trail with reason
- [ ] Comp under $20: no PIN required; item marked free; appears in shift report comps column
- [ ] Comp over $20: Manager PIN required; blocked without correct PIN
- [ ] Floor plan drag editor: move 3 tables on canvas; save; reload; positions persist
- [ ] Shift report: all totals reconcile (sum of individual orders = shift totals) for a 10-order test shift
- [ ] PDF report generated and downloadable
- [ ] HTML receipt rendered correctly; mailto link pre-populates with order summary
- [ ] Pytest + Vitest green; coverage ≥ 65%

---

## Out of scope
React Native app, Stripe Terminal hardware reader, offline-first SQLite sync, KDS screen, thermal receipt printing — Build 8.

**Next:** `08-build-kds-mobile-pos.md`
