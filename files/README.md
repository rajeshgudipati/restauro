# Restauro — Build Sequence

An end-to-end, AI-assisted restaurant management platform. Odoo ERP backbone · FastAPI services · React PWA · React Native POS + KDS.

## Build philosophy

Each build ships a **working, usable feature** — not scaffolding. A real restaurant can get value from every build independently. Builds are ordered easy → complex: the first 5 prove the core AI supply chain loop; the last 5 add operations, finance, and intelligence.

> **Core idea:** Owner types their menu. AI infers every ingredient, sizes every order, shops every vendor, and reorders automatically. Chef cooks. Owner runs a better restaurant.

---

## 13-Build Sequence

| # | Name | What ships | Est. Duration |
|---|------|-----------|--------------|
| 1 | **Core Foundation** | Docker stack, Odoo, RBAC, supplier directory, product catalog infrastructure, Celery agent scaffold | 2–3 wks |
| 2 | **Menu Alive** | Text + PDF menu intake, AI validation, menu versions, live public QR menu, FastAPI + PWA scaffold | 3–4 wks |
| 3 | **Know Your Ingredients** | Photo + URL intake, AI BOM extraction, chef review UI, food cost % per item, allergen tagging | 3–4 wks |
| 4 | **Smart Procurement** | Menu calendar, quantity planning, vendor catalog upload + price comparison, PO generation + vendor email | 3–4 wks |
| 5 | **Nothing Runs Out** | Scan-in receiving, live inventory, waste log, nightly auto-reorder agent, non-food + cleaning supply automation | 4–5 wks |
| 6 | **Take the Order** | Browser POS, form-based floor plan, order entry + modifiers, kitchen WebSocket tickets, cash payment, shift open/close | 3 wks |
| 7 | **Full Payments** | Stripe web payments, split bill (by item + by seat), tip capture, discounts + comps with PIN, floor plan drag editor, PDF shift report | 3 wks |
| 8 | **KDS & Mobile POS** | React Native app, Stripe Terminal hardware, offline-first SQLite sync, KDS screen, thermal receipt printing | 4–5 wks |
| 9 | **Revenue Visibility** | Odoo Accounting setup, journal entries from POS orders, P&L dashboard, COGS variance, 90-day cash flow chart | 3–4 wks |
| 10 | **Invoice Processing + Staff Pay** | Staff time clock, tip pooling, vendor invoice OCR + email ingest, Gusto payroll | 3–4 wks |
| 11 | **Vendor Payments + Tax** | ACH via Plaid, payment scheduling, Avalara/TaxJar sales tax, monthly remittance reports, obligation alerts | 3–4 wks |
| 12 | **Know Your Customers** | Post-visit NPS via SMS, review inbox (Google + Yelp), AI response drafting, customer profiles, loyalty, reservations | 3–4 wks |
| 13 | **AI Brain** | Menu engineering matrix, weekly AI digest, natural language query ("Ask Restauro"), anomaly detection, TripAdvisor, recipe AI | 4–5 wks |

**Total estimate:** 41–56 weeks (10–14 months) for a 2–3 person team.

---

## Key design decisions

- **Menu-first:** Owner provides the menu. AI infers every ingredient, quantity, and vendor order. No manual ERP setup.
- **Humans approve, AI executes:** Every AI-generated action (PO, reorder, journal entry) lands in `draft` state — a human approves before anything reaches a vendor or bank.
- **Each build is independently shippable:** A restaurant can run on Build 5 (supply chain only) while Build 6 is in progress.
- **Start browser, upgrade to native:** Builds 6–7 ship a PWA POS to validate flows. Build 8 upgrades to React Native once flows are proven.
- **Payments before payroll:** Build 7 completes the customer payment loop; Builds 10–11 handle outbound money (payroll, vendor ACH, tax) only after the inbound picture is clear from Build 9.
- **Defer complexity to where it belongs:** Photo/URL intake and recipe AI intentionally deferred — photo/URL to Build 3 (shares Claude vision with BOM), recipe AI to Build 13 (shares the AI infrastructure already warm).

---

## ⚠️ Start-now integrations (long lead times)

Start these applications before you need them — some take weeks or months:

| Integration | Why urgent | Start no later than |
|-------------|-----------|-------------------|
| Twilio A2P 10DLC | US business SMS registration: 2–4 weeks mandatory | Start of Build 5 |
| Gusto partner program | Application + review required for payroll API | Start of Build 7 |
| OpenTable partner API | Application + approval; restaurant must be OpenTable customer | Start of Build 10 |
| Resy partner API | Application + approval | Start of Build 10 |
| TripAdvisor Content API | Application; approval not guaranteed | Start of Build 11 |
| Sysco / US Foods API | Enterprise relationship required; design for CSV fallback | Start of Build 3 |

---

## File structure

```
Restauro/
├── files/                          ← build docs (this folder)
│   ├── README.md                   ← you are here
│   ├── 00-pre-build.md
│   ├── 01-build-core-foundation.md
│   ├── 02-build-menu-alive.md
│   ├── 03-build-know-your-ingredients.md
│   ├── 04-build-smart-procurement.md
│   ├── 05-build-nothing-runs-out.md
│   ├── 06-build-take-the-order.md
│   ├── 07-build-full-payments.md
│   ├── 08-build-kds-mobile-pos.md
│   ├── 09-build-revenue-visibility.md
│   ├── 10-build-invoice-and-payroll.md
│   ├── 11-build-vendor-payments-tax.md
│   ├── 12-build-know-your-customers.md
│   └── 13-build-ai-brain.md
│
├── integrations/                   ← one setup doc per external service
│   ├── 00-integrations-overview.md
│   ├── anthropic-claude.md
│   ├── odoo.md
│   ├── stripe.md
│   ├── plaid.md
│   ├── gusto.md
│   ├── avalara-taxjar.md
│   ├── sysco.md
│   ├── usfoods.md
│   ├── sendgrid.md
│   ├── twilio.md
│   ├── cloudflare-r2.md
│   ├── aws-textract.md
│   ├── edamam-usda.md
│   ├── google-business-profile.md
│   ├── yelp-fusion.md
│   ├── tripadvisor.md
│   └── opentable-resy.md
│
├── restauro-mockups.html           ← 27-screen interactive UI mockup
└── restauro-system-design.html     ← system architecture diagram
```

---

## How to use these docs

Work builds in order. Do not start Build N until Build N−1's acceptance criteria are all green.

Each build doc contains: **goal · deliverable · prerequisites · scope · data models · API endpoints · acceptance criteria**.

Read the relevant `integrations/` doc before starting any build that introduces a new external service.
