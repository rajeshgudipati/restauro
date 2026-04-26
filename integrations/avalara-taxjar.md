# Avalara / TaxJar — Integration Setup

## What this does for Restauro
Calculates the correct sales tax rate at POS checkout based on the restaurant's jurisdiction,
item type (food, alcohol, prepared food — taxed differently by state), and transaction date.
Also handles monthly/quarterly tax remittance filing so operators don't have to file manually
in each state they operate in. This file covers both options — choose one.

## First needed in
Build 8 — Tax Compliance

## Lead time to get access
- TaxJar: Immediate (free trial, paid plans available same day)
- Avalara: 1–2 weeks for onboarding (sales call, account provisioning, AvaTax sandbox setup)

## Estimated cost
**TaxJar:**
- Starter: ~$19/month (up to 200 transactions/month) — fine for a single location
- Professional: ~$99/month (up to 1,000 transactions/month)
- Premium: custom pricing for multi-state filing automation
- AutoFile (remittance): additional $25–75/state/month depending on filing frequency

**Avalara AvaTax:**
- No public pricing — negotiated by volume. Roughly $50–200/month for small deployments.
- AutoFile / Returns: billed separately, typically $20–60/return/state
- Better value at scale (50+ locations); higher cost for small deployments

**Recommendation:** Start with TaxJar for simplicity and cost. Migrate to Avalara if/when
Restauro serves chains operating in 10+ states simultaneously.

## Setup steps — TaxJar
1. Sign up at https://app.taxjar.com/sign_up.
2. Activate a state nexus under Account → States with Nexus.
3. Go to Account → API Access → Generate API Token.
4. Install SDK: `pip install taxjar`.
5. At checkout: call `taxjar.taxes_for_order()` with the restaurant address, customer address
   (use restaurant address for dine-in), line items with product tax codes.
   Use TaxJar product tax codes: `31000` (food & groceries), `41000` (prepared food),
   `51010` (beer/wine/spirits) — critical to get right.
6. Record each transaction via `taxjar.create_order()` so TaxJar can generate AutoFile reports.
7. Set up AutoFile in the TaxJar dashboard for each state with nexus.

## Setup steps — Avalara AvaTax
1. Contact Avalara sales: https://www.avalara.com/us/en/get-started.html.
2. After provisioning, access the Admin Console and note your `account_id` and `license_key`.
3. Install SDK: `pip install Avalara`.
4. Create a company record in AvaTax Admin Console with the restaurant's address.
5. At checkout: call `CreateTransaction` with `type: SalesOrder` for tax calculation,
   then `CommitTransaction` after payment to record it.
6. Use Avalara tax codes: `FR020100` (prepared food), `FR020200` (candy), `AL040000` (alcohol).
7. Enable Avalara Returns in the Admin Console for automated filing.

## Credentials needed
| Variable | Description |
|----------|-------------|
| `TAXJAR_API_KEY` | TaxJar API token (if using TaxJar) |
| `TAXJAR_ENVIRONMENT` | `production` or `sandbox` |
| `AVALARA_ACCOUNT_ID` | Avalara account number (if using Avalara) |
| `AVALARA_LICENSE_KEY` | Avalara license key |
| `AVALARA_ENVIRONMENT` | `sandbox` or `production` |
| `TAX_PROVIDER` | Which provider is active: `taxjar` or `avalara` |

## .env additions
```
TAX_PROVIDER=taxjar
TAXJAR_API_KEY=
TAXJAR_ENVIRONMENT=sandbox
AVALARA_ACCOUNT_ID=
AVALARA_LICENSE_KEY=
AVALARA_ENVIRONMENT=sandbox
```

## Gotchas / known issues
- Prepared food is taxed differently than grocery food in almost every US state — and the rules
  differ by state. "Prepared food" generally means food sold heated or with utensils. Get this
  wrong and you're under-collecting tax, which is the restaurant's liability.
- Alcohol tax codes vary by state and by beverage type (beer vs. wine vs. spirits). Always use
  the correct product tax code, not a generic food code.
- TaxJar's sandbox environment (`api.sandbox.taxjar.com`) returns different rates than
  production — don't validate rates in staging and assume they match production.
- Avalara requires a "commit" step after payment confirmation. If you only call CreateTransaction
  without CommitTransaction, the transaction is in "Uncommitted" state and may not appear in
  AutoFile reports.
- Nexus registration is a legal step — the restaurant (not Restauro) must register with each
  state's tax authority before Avalara/TaxJar can file on their behalf. Restauro can surface
  this requirement in the onboarding flow but cannot do it for the restaurant.
- Both services have rate limits. At high-volume POS, cache tax rates by zip code + item type
  with a 24-hour TTL to reduce API calls.

## Alternatives considered
Manual rate lookup tables — too error-prone and require constant maintenance as rates change.
Stripe Tax — integrates natively with Stripe payments but is less specialized for restaurant
tax codes (food/alcohol categories). Could be viable if Stripe is already the payment processor.

## Docs
https://developers.taxjar.com/api/reference/
https://developer.avalara.com/api-reference/avatax/rest/v2/
https://www.taxjar.com/product-tax-codes/
