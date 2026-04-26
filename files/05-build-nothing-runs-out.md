# Build 5 — Nothing Runs Out

**Goal:** Close the supply loop. Deliveries are scanned in (not manually typed). The nightly AI agent checks what's running low against the upcoming menu and fires purchase orders before anyone notices a shortage. Non-food supplies and cleaning products are managed by the same pipeline.

**Deliverable:** Restaurant runs 2 full weeks with zero manually placed orders. The system reorders automatically. The only human step is a one-click PO approval.

**Duration:** 4–5 weeks

---

## Prerequisites
- Build 4 complete (POs being generated + emailed to vendors)
- At least one delivery cycle completed via manual receiving

---

## Scope

- **Scan-in receiving** — tablet PWA camera scans barcodes; auto-matches to open PO lines; manual qty fallback for unscanned items; discrepancy flags in real time; "Short delivery" flow auto-generates supplemental PO for the difference
- **Packing slip OCR** — photo of delivery packing slip → Claude vision extracts line items (product name, qty, unit); pre-fills the receiving session; chef reviews before confirming
- **Live inventory dashboard** — PWA page: current stock per ingredient with PAR bar; amber = below PAR, red = below reorder point; last updated timestamp; manual adjust with reason code
- **Waste log** — `restauro.waste_log`: Chef logs waste from PWA (reason: spoilage/overprep/dropped/expired); deducts from Odoo stock; appears in waste cost report
- **Expiry alerts** — daily Celery job flags items within N days of expiry (default 3); pushes to alert feed
- **`ReorderMonitorAgent`** — nightly Celery job at 2am:
  - `days_of_stock = current_stock / daily_avg_consumption`
  - if `days_of_stock ≤ lead_time + safety_days` → re-run PriceShopperAgent (use cached quotes < 24h) → create draft PO → notify Manager
  - Looks 14 days ahead in menu calendar for surge events; pre-orders for them
  - Menu transitions: items only on expiring menu NOT reordered; new menu items trigger first-ever PO
- **`restauro.reorder_forecast`** — per-ingredient: projected_stock, projected_need, days_to_stockout, action_taken
- **Non-food + cleaning automation** — same reorder loop applies; supplies use `restauro.supply_ratio` × projected weekly covers; sourced from separate supply vendors
- **`restauro.receiving_session`** + **`restauro.receiving_scan`** — session groups a delivery; scans are per item; completed session confirms Odoo stock.picking + updates cost_history

---

## Data models

| Model | Key fields |
|-------|-----------|
| `restauro.receiving_session` | restaurant_id, po_id, received_by, started_at, completed_at, status, scan_method |
| `restauro.receiving_scan` | session_id, product_id, scanned_qty, unit, lot_number, expiry_date, matched_po_line_id, discrepancy_flag |
| `restauro.waste_log` | restaurant_id, product_id, quantity, unit, reason, recorded_by, timestamp, estimated_cost |
| `restauro.reorder_forecast` | product_id, forecast_date, projected_stock, projected_need, days_to_stockout, suggested_order_qty, action_taken |

---

## API endpoints

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/receiving/start` | Start a receiving session |
| POST | `/api/receiving/{id}/scan` | Submit a barcode or manual scan |
| POST | `/api/receiving/{id}/photo` | Upload packing slip photo for OCR |
| POST | `/api/receiving/{id}/complete` | Finalize; update Odoo stock |
| GET | `/api/inventory/live` | Current stock levels |
| GET | `/api/inventory/below-par` | Items below PAR |
| POST | `/api/inventory/adjust` | Manual adjustment with reason |
| POST | `/api/waste` | Log waste event |
| GET | `/api/inventory/reorder-forecast` | Upcoming reorder needs |
| POST | `/api/inventory/trigger-reorder-check` | Manual run of ReorderMonitorAgent |

---

## Acceptance criteria

- [ ] Barcode scan on a tablet correctly matches 8/10 common grocery/food barcodes to PO lines
- [ ] Short delivery (intentionally receive 3 of 5 lbs): discrepancy flagged; supplemental PO offered; manager approves → vendor emailed
- [ ] Packing slip photo: Claude correctly extracts ≥ 80% of line items from a test slip
- [ ] ReorderMonitorAgent runs on schedule at 2am; creates draft POs for items within lead-time window
- [ ] Holiday surge: Mother's Day event on calendar → salmon and produce pre-ordered 12 days out
- [ ] Menu transition (swap menus in calendar): items only on old menu NOT reordered; new menu items trigger first PO
- [ ] Non-food supplies (napkins, cleaning) appear in reorder forecast and generate POs
- [ ] Waste log deducts from Odoo inventory; cost impact shows in waste report
- [ ] Expiry alert fires (test by setting shelf_life_days = 1 on a demo product)
- [ ] 14-day test run: zero manual PO creation required
- [ ] Pytest + Vitest green; coverage ≥ 65%

---

## Out of scope
Order entry, POS, inventory decrement from customer orders — Build 6. Live Sysco/US Foods APIs — future (currently using uploaded catalogs).

**Next:** `06-build-take-the-order.md`
