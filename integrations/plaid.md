# Plaid — Integration Setup

## What this does for Restauro
Enables restaurant operators to link their business bank accounts and initiate ACH payments
to vendors directly from Restauro, eliminating manual check-writing. Used in the vendor
payment workflow (Build 8): operator links bank → Restauro initiates ACH transfer on approved
POs → payment recorded in Odoo.

## First needed in
Build 8 — Vendor Payments & ACH

## Lead time to get access
- Sandbox: Immediate (no approval needed)
- Development: 1–3 business days after submitting the Development access form
- Production: 2–6 weeks — Plaid manually reviews each application. Requires: business
  description, use-case details, compliance review, and sometimes a live product demo.
  Start the Production application as soon as Build 7 is stable.

## Estimated cost
- Sandbox: Free
- Development: Free (up to 100 Items)
- Production: Varies by product. Auth (account/routing): ~$1.50 per Item linked.
  ACH Transfer (if using Plaid Transfer): ~0.25–0.50% per transfer, minimums apply.
  Contact Plaid sales for volume pricing — rates are negotiable above ~500 Items/month.

## Setup steps
1. Sign up at https://dashboard.plaid.com/signup.
2. In Dashboard → Team Settings → Keys: note the `client_id` and `secret` for Sandbox.
3. Install SDK: `pip install plaid-python` (FastAPI backend).
4. Implement Link token creation endpoint in FastAPI:
   `POST /plaid/create_link_token` → calls `link_token/create` with `products: ["auth"]`.
5. In the React PWA: load Plaid Link with the link token. On success, receive `public_token`.
6. Exchange `public_token` for `access_token` via FastAPI:
   `POST /plaid/exchange_token` → calls `item/public_token/exchange`.
7. Store `access_token` and `item_id` encrypted in the database, scoped per tenant + location.
8. To retrieve account/routing numbers: call `auth/get` with the `access_token`.
9. To initiate ACH: use Plaid Transfer (`transfer/create`) or pass routing/account numbers
   to your ACH processor (e.g. Stripe, Dwolla, or direct bank integration).
10. Apply for Development access: https://dashboard.plaid.com/overview/development.
11. Apply for Production access: https://dashboard.plaid.com/overview/production (do this early).

## Credentials needed
| Variable | Description |
|----------|-------------|
| `PLAID_CLIENT_ID` | Client ID from Plaid Dashboard → Team Settings |
| `PLAID_SECRET` | Environment-specific secret (Sandbox, Development, or Production) |
| `PLAID_ENV` | Environment: `sandbox`, `development`, or `production` |
| `PLAID_PRODUCTS` | Comma-separated products: `auth,transactions` |
| `PLAID_COUNTRY_CODES` | `US` |

## .env additions
```
PLAID_CLIENT_ID=
PLAID_SECRET=
PLAID_ENV=sandbox
PLAID_PRODUCTS=auth
PLAID_COUNTRY_CODES=US
```

## Gotchas / known issues
- Access tokens do not expire but can be invalidated if the user changes their bank password
  or revokes access. Handle `ITEM_LOGIN_REQUIRED` errors by re-running the Link flow.
- Plaid Sandbox uses hardcoded test credentials (username: `user_good`, password: `pass_good`).
  Development uses real institutions but in a non-production mode — some bank connections
  will fail because the institution is not fully supported.
- Production approval is not guaranteed. Plaid has rejected or delayed applications from
  fintech startups without a clear compliance posture. Have a backup plan (manual ACH via
  bank portal) for the launch period.
- Encrypt `access_token` at rest. It grants read access to the user's bank account — treat
  it like a password.
- Plaid Transfer (ACH initiation) requires separate underwriting approval from Plaid.
  If Transfer is not approved, use routing/account numbers with Stripe (payment intent with
  bank account source) or a direct ACH processor like Dwolla.
- Some banks (notably smaller credit unions) are not in Plaid's institution list. Provide a
  manual entry fallback for routing + account number.
- Webhook events for Transfer status changes (`transfer.events.sync`) require polling since
  Plaid does not push real-time webhooks for all ACH state transitions.

## Alternatives considered
Dwolla — cheaper for high-volume ACH but more complex to set up and lacks the bank-linking
UX that Plaid Link provides. Stripe ACH — simpler if already using Stripe, but requires the
customer to verify micro-deposits (2–3 day delay) unless using Plaid for instant verification.

## Docs
https://plaid.com/docs/
https://plaid.com/docs/auth/
https://plaid.com/docs/transfer/
https://plaid.com/docs/link/
