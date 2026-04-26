# Build 6 — Take the Order

**Goal:** The restaurant takes its first real order through Restauro. A browser-based tablet POS handles the table-to-cash-payment flow. Every item sold decrements inventory in real time. Shift open/close replaces the paper tally.

**Deliverable:** Server seats a table on a tablet browser → enters order with modifiers → kitchen receives a WebSocket ticket → cash payment collected → inventory decremented → shift closed. End-to-end on a real table. No Stripe, no drag canvas yet — just the core flow working reliably.

**Duration:** 3 weeks

---

## Prerequisites
- Build 5 complete (inventory populated and live)
- At least one test tablet (iPad or Android 10"+)

---

## Scope

- **Floor plan setup** — Manager creates floor plan via form (no drag canvas yet): add tables with name, seat count, and section label; layout stored in `restauro.floor_plan.layout_json` as a simple ordered list; PWA renders a color-coded grid of table cards (grey=open, blue=seated, yellow=ordered, green=served, red=bill requested, purple=dirty); table status updates in real time via WebSocket
- **Order entry flow** — Server taps a table card → enters guest count → browses menu categories (from Odoo product catalog) → taps an item → modifier popup (`restauro.modifier_group`) → adds to order → "Send to kitchen" button pushes ticket via WebSocket
- **Kitchen display (browser)** — fullscreen browser page on the kitchen tablet; receives WebSocket events; shows order cards by arrival time; kitchen staff taps card to mark `in_prep` → `ready`; "ready" pushes notification back to server's screen
- **WebSocket infrastructure** — FastAPI `/ws/{restaurant_id}` with JWT auth; Redis pub/sub; channels: `orders`, `tables`, `alerts`; auto-reconnect on network drop
- **Order lifecycle** — `restauro.order` state machine: `placed → in_prep → ready → served → closed`; on `served`: FastAPI decrements BOM quantities from Odoo stock for all items in the order
- **Modifiers** — `restauro.modifier_group` + `restauro.modifier_option` (price_delta); modifier choices stored on `restauro.order_item.modifiers_json`
- **Cash payment only** — amount tendered entry; change-due calculation; order moves to `closed`; no Stripe yet
- **Shift management** — Server opens shift with opening cash count; all orders accumulate to the shift; shift close: enter closing cash, system computes expected cash, flags variance > $5; basic shift summary: order count, gross sales, cash collected, variance
- **Void flow** — Manager can void items before order closes; reason code required; voided items do NOT decrement inventory; logged to `restauro.audit_log`

---

## Data models

| Model | Key fields |
|-------|-----------|
| `restauro.floor_plan` | restaurant_id, name, layout_json |
| `restauro.table` | floor_plan_id, label, seats, section, status, current_order_id |
| `restauro.order` | restaurant_id, order_number, table_id, server_id, status, subtotal, tax, total, payment_status |
| `restauro.order_item` | order_id, menu_item_id, quantity, unit_price, modifiers_json, status, sent_at |
| `restauro.modifier_group` | menu_item_id, name, min_select, max_select |
| `restauro.modifier_option` | group_id, name, price_delta |
| `restauro.shift` | server_id, restaurant_id, opened_at, closed_at, opening_cash, closing_cash, expected_cash, variance |
| `restauro.audit_log` | actor_id, action, target_model, target_id, reason, timestamp |

---

## API endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET/PUT | `/api/floor-plans/{restaurant_id}` | Get / update floor plan |
| POST | `/api/orders` | Create new order |
| GET/PATCH | `/api/orders/{id}` | Fetch / update order |
| POST | `/api/orders/{id}/items` | Add items to order |
| POST | `/api/orders/{id}/send-to-kitchen` | Push items to kitchen via WebSocket |
| POST | `/api/orders/{id}/void-item` | Void item with reason code |
| POST | `/api/orders/{id}/payment` | Record cash payment |
| POST | `/api/shifts/open` | Open shift |
| POST | `/api/shifts/{id}/close` | Close shift |
| GET | `/api/shifts/{id}/summary` | Basic shift summary |
| WS | `/ws/{restaurant_id}` | Real-time order + table events |

---

## Acceptance criteria

- [ ] Floor plan setup: Manager adds 6 tables via form; grid renders; table status colors correct
- [ ] Table status updates in real time across two browser tabs without manual refresh
- [ ] Full order flow: seat table → add 3 items with modifiers → send to kitchen → WebSocket ticket appears on kitchen screen < 1 second
- [ ] Marking order `served`: Odoo inventory decrements correctly for all BOM ingredients of sold items
- [ ] Cash payment: amount tendered entered; change-due computed correctly; order closes
- [ ] Void: item voided before close → does NOT decrement inventory; appears in audit log with reason
- [ ] Shift open → take 5 orders → close shift → variance flagged when test cash count differs from expected by $10
- [ ] WebSocket reconnects automatically after a 10-second network drop (airplane mode test)
- [ ] Concurrent: 2 server tabs + 1 kitchen tab open simultaneously — orders flow without conflicts
- [ ] Tax calculation (configurable rate) applied correctly on each order
- [ ] Pytest + Vitest green; coverage ≥ 65%

---

## Out of scope
Stripe web payments, split billing, tips, discounts/comps, floor plan drag editor, full shift report with PDF — Build 7. React Native app, Stripe Terminal hardware — Build 8.

**Next:** `07-build-full-payments.md`
