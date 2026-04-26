# Build 8 — KDS & Mobile POS

**Goal:** Upgrade the web POS to a native tablet app with offline capability and real card readers. Add a purpose-built Kitchen Display System on a dedicated screen. The restaurant now operates entirely on Restauro hardware — no paper tickets, no connectivity panic.

**Deliverable:** iPad POS takes a card payment with a physical Stripe reader. Kitchen sees tickets on a KDS screen. WiFi drops — orders keep working and sync when reconnected. Thermal receipt prints at the counter.

**Duration:** 4–5 weeks

---

## Prerequisites
- Build 7 complete and running on real tables
- React Native toolchain installed (bare React Native, not Expo)
- At least 1 test iPad + 1 Android tablet
- Stripe Terminal reader (BBPOS WisePOS E or Stripe Reader M2)
- Thermal receipt printer (Epson TM-m30 or Star TSP100)
- macOS required for iOS builds (Xcode 15+)

---

## Scope

- **React Native app scaffold** — `mobile/` with bare React Native; single binary; mode selector on login: POS or KDS based on device setting; iPad 10"+ landscape-first layout
- **Offline-first architecture** — local SQLite via `op-sqlite`; all POS actions write locally first then replicate to FastAPI via sync worker; exponential backoff retry; conflict resolution: server-authoritative; UI indicator: green/amber/red connectivity status
- **POS mode** — full port of Build 7 POS into React Native; floor plan, order entry, modifiers, send-to-kitchen, shift management; Zustand for state management
- **Stripe Terminal SDK** — `stripe-react-native` integration; BBPOS WisePOS E or Reader M2; connection token from backend; tip capture on reader; refund flow
- **Thermal receipt printer** — Star SDK or Epson SDK via native module; receipt format: logo, itemized list, modifiers, taxes, tips, totals, server name, table number
- **KDS mode** — full screen, dark background; WebSocket subscription to `orders:{restaurant_id}`; order cards by station or course; aging timer (0–10 min green → yellow → red flash); "All Day" view aggregates quantities across active orders; tap card → in_prep → ready; ready pushes back to server's POS
- **Offline test suite** — airplane mode test: POS accepts 5 orders; reconnect; all 5 sync with no data loss; conflict test: two tablets modify same order → server resolution consistent

---

## Data models (extensions)
No new Odoo models. Extensions to existing:
- `restauro.order` adds `device_id`, `sync_status` (synced/pending/conflict)
- SQLite local schema mirrors server models for offline queue

---

## API additions

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/stripe/terminal/connection-token` | Stripe Terminal connection token |
| POST | `/api/stripe/terminal/payment-intent` | Create payment intent for Terminal |
| GET | `/api/orders/sync?since=` | Pull server-side changes since timestamp |
| POST | `/api/orders/sync/push` | Push local offline queue batch |

---

## Acceptance criteria

- [ ] React Native app builds and installs on iOS (iPad) and Android tablet
- [ ] KDS mode: order appears on KDS screen < 1 second after "Send to kitchen" tap on POS
- [ ] Stripe Terminal: test card charge succeeds; tip captured on reader; receipt prints with correct totals
- [ ] Thermal receipt: logo, itemized items, modifiers, taxes, tips, totals, table number all present
- [ ] Offline: airplane mode → take 5 orders → reconnect → all 5 sync with no data loss
- [ ] Conflict resolution: 2 iPads modify same order simultaneously → server state wins consistently
- [ ] KDS aging: card flashes red after 10-minute threshold (configurable)
- [ ] "All Day" view shows correct aggregate counts across all open orders
- [ ] Shift report on mobile matches web report for the same shift
- [ ] WebSocket reconnects automatically with no manual intervention after 30-second network drop
- [ ] Load test: 20 concurrent orders across 5 tablets — no lag or lost WebSocket events
- [ ] Jest + Pytest green; coverage ≥ 65% on sync + POS code

---

## Out of scope
Financials, payroll, invoice processing — Build 9. App Store / Play Store submission — end of Build 8 or start of Build 9.

**Next:** `09-build-revenue-visibility.md`
