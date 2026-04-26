# Stripe — Integration Setup

## What this does for Restauro
Two distinct integrations: (a) Stripe Payments processes card-present and card-not-present
transactions from the browser-based POS; (b) Stripe Terminal handles in-person card readers
(BBPOS WisePOS E or Stripe Reader M2) at the counter. Webhooks (Build 8) handle payout
notifications, dispute alerts, and reconciliation events.

## First needed in
Build 6 — Payments (Stripe Payments, browser POS)
Build 7 — Terminal (Stripe Terminal, in-person readers)
Build 8 — Webhooks (payouts, disputes, reconciliation)

## Lead time to get access
Immediate for test mode. Live mode requires: business verification (EIN, business address,
bank account) — usually approved within 1–2 business days for established businesses.
Stripe Terminal hardware ships in 3–5 business days after account approval.

## Estimated cost
- Card payments: 2.7% + $0.05 per in-person swipe/tap; 2.9% + $0.30 for online/keyed
- Stripe Terminal readers: BBPOS WisePOS E ~$249 one-time; Stripe Reader M2 ~$59 one-time
- Webhooks: free
- No monthly fee

## Setup steps
1. Create a Stripe account at https://dashboard.stripe.com/register.
2. Complete business verification under Settings → Business Details.
3. Add a bank account for payouts under Settings → Bank accounts and scheduling.
4. In Dashboard → Developers → API Keys: note the Publishable Key and Secret Key.
   Test keys start with `pk_test_` / `sk_test_`; live keys start with `pk_live_` / `sk_live_`.
5. For Stripe Terminal: Dashboard → Terminal → Readers → Order hardware. Also enable Terminal
   in Dashboard → Settings → Terminal.
6. Create a webhook endpoint: Dashboard → Developers → Webhooks → Add endpoint.
   URL: `https://api.restauro.io/webhooks/stripe`. Select events:
   `payment_intent.succeeded`, `payment_intent.payment_failed`, `payout.paid`,
   `charge.dispute.created`, `charge.dispute.updated`.
7. Note the Webhook Signing Secret (starts with `whsec_`) — used to verify webhook payloads.
8. Install SDK: `pip install stripe` (FastAPI backend).
9. For React POS: `npm install @stripe/stripe-js @stripe/react-stripe-js`.
10. For Terminal: `npm install @stripe/terminal-js` (browser SDK) or use the React Native SDK.

## Credentials needed
| Variable | Description |
|----------|-------------|
| `STRIPE_SECRET_KEY` | Server-side secret key (`sk_live_...` or `sk_test_...`) |
| `STRIPE_PUBLISHABLE_KEY` | Client-side publishable key (`pk_live_...` or `pk_test_...`) |
| `STRIPE_WEBHOOK_SECRET` | Signing secret for webhook verification (`whsec_...`) |
| `STRIPE_TERMINAL_LOCATION_ID` | Terminal location ID per restaurant location |

## .env additions
```
STRIPE_SECRET_KEY=sk_live_...
STRIPE_PUBLISHABLE_KEY=pk_live_...
STRIPE_WEBHOOK_SECRET=whsec_...
STRIPE_TERMINAL_LOCATION_ID=tml_...
```

## Gotchas / known issues
- Never use the secret key in frontend code. The publishable key is the only key that belongs
  in the React/React Native bundle.
- Stripe Terminal connection tokens expire after 1 minute. The FastAPI backend must generate a
  fresh connection token every time the POS app initializes or reconnects a reader.
- BBPOS WisePOS E requires Wi-Fi; Stripe Reader M2 uses Bluetooth. Plan network layout for
  WisePOS E — it needs a dedicated SSID or VLAN for PCI compliance.
- Webhook signature verification is mandatory — always call `stripe.Webhook.construct_event()`
  with the raw request body (not parsed JSON) and the `STRIPE_WEBHOOK_SECRET`.
- Stripe processes payouts on a T+2 rolling basis by default. Restaurants may ask why funds
  are delayed — this is normal and configurable to daily payouts after 90 days of history.
- In test mode, use Stripe's test card numbers (4242 4242 4242 4242). Terminal has a physical
  test card for simulating reader interactions.
- Multi-location (multi-tenant) setup: create one Terminal Location per restaurant location.
  Store the `location_id` per tenant in your database, not in a single env var.
- Disputes (chargebacks): Stripe gives 7 days to respond. The Build 8 dispute webhook should
  trigger an alert to the restaurant manager immediately.

## Alternatives considered
Square — strong hardware ecosystem but weaker API flexibility. Chosen Stripe for better
developer experience, Terminal SDK quality, and webhook reliability.

## Docs
https://stripe.com/docs/api
https://stripe.com/docs/terminal/overview
https://stripe.com/docs/webhooks
https://stripe.com/docs/terminal/payments/connect-reader
