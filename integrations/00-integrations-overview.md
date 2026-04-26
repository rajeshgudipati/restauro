# Restauro — Integrations Overview

## Start These Applications NOW (Even If You Don't Need Them Yet)

The following integrations have long lead times for API access approval. Missing these deadlines
will block the builds they are required for. Submit applications immediately, regardless of
which build is currently in progress.

| Integration | Apply By | Needed In | Why It's Slow |
|-------------|----------|-----------|---------------|
| **Sysco API** | Build 1 | Build 4 | Enterprise contract + Sysco partnership review (3–6 months, not guaranteed) |
| **US Foods API** | Build 1 | Build 4 | Partner application + account review (4–12 weeks) |
| **Twilio A2P 10DLC** | Build 7 | Build 9 | Brand + Campaign registration + carrier approval (2–4 weeks) |
| **Gusto Partner Program** | Build 5 | Build 8 | Partner program review + integration certification (4–8 weeks) |
| **Plaid Production** | Build 6 | Build 8 | Manual production access review (2–6 weeks) |
| **TripAdvisor Content API** | Build 7 | Build 10 | Partnership application, not guaranteed (4–12 weeks) |
| **OpenTable Connect** | Build 7 | Build 9 | Partner program application (4–8 weeks) |
| **Resy Partner API** | Build 7 | Build 9 | Partnership application (4–8 weeks) |
| **Google OAuth Verification** | Build 7 | Build 9 | External OAuth consent screen verification (1–4 weeks) |

**Action**: Assign one person to own each of these applications. Track status weekly.
For Sysco and US Foods, start with the CSV fallback path — do not block Build 4 on API access.

---

## Full Integration Table

Sorted by first build needed.

| Integration | Purpose | First Build | Lead Time | Est. Monthly Cost | Priority |
|-------------|---------|-------------|-----------|-------------------|----------|
| [Odoo 17](odoo.md) | ERP backbone — inventory, purchasing, accounting | Build 1 | Immediate (self-hosted) | ~$40 infra | Critical |
| [Anthropic Claude](anthropic-claude.md) | AI agents — menu, procurement, NPS, digests | Build 1 | Immediate | $50–200/location | Critical |
| [Cloudflare R2](cloudflare-r2.md) | Object storage — photos, PDFs, images | Build 3 | Immediate | $5–30 | High |
| [USDA FoodData / Edamam](edamam-usda.md) | Nutrition data for menu items | Build 3 | Immediate / Same-day | Free / $99+ | Medium |
| [Sysco](sysco.md) | Vendor catalog + ingredient pricing | Build 4 | **Months (API); Immediate (CSV)** | Negotiated | High |
| [US Foods](usfoods.md) | Vendor catalog + ingredient pricing | Build 4 | **Weeks–Months (API); Immediate (CSV)** | Negotiated | High |
| [SendGrid](sendgrid.md) | Transactional email (POs, payroll, NPS surveys) | Build 4 | Immediate | $20–90 | High |
| [AWS Textract](aws-textract.md) | OCR for packing slips and invoices | Build 5 | Immediate | $15–25 | Medium |
| [Stripe Payments](stripe.md) | Card payments at browser POS | Build 6 | Immediate (test); 1–2 days (live) | 2.7% + $0.05/txn | Critical |
| [Stripe Terminal](stripe.md) | In-person card readers at counter | Build 7 | 1–2 days (approval); 3–5 days (hardware) | Reader hardware + txn fees | Critical |
| [Plaid](plaid.md) | Bank account linking + ACH for vendor payments | Build 8 | Immediate (sandbox); **2–6 weeks (production)** | ~$1.50/item linked | High |
| [Gusto](gusto.md) | Payroll processing + tax filings | Build 8 | Immediate (sandbox); **4–8 weeks (partner approval)** | $40–60/mo base + per-employee | High |
| [Avalara / TaxJar](avalara-taxjar.md) | Sales tax calculation + remittance filing | Build 8 | Immediate (TaxJar); 1–2 weeks (Avalara) | $19–200/month | High |
| [SendGrid Inbound Parse](sendgrid.md) | Vendor invoice email routing | Build 8 | Immediate (MX DNS changes) | Included in SendGrid plan | High |
| [Stripe Webhooks](stripe.md) | Payouts, disputes, reconciliation events | Build 8 | Immediate | Included in Stripe | High |
| [Google Business Profile](google-business-profile.md) | Read + respond to Google reviews | Build 9 | 1–4 weeks (OAuth verification) | Free (API) | Medium |
| [Yelp Fusion](yelp-fusion.md) | Read Yelp reviews (3 max without partner access) | Build 9 | Immediate (read); **Weeks–Months (respond)** | Free (read tier) | Medium |
| [Twilio](twilio.md) | SMS for NPS surveys, waitlist, reservations | Build 9 | Immediate (trial); **2–4 weeks (A2P 10DLC)** | ~$23/brand/month + SMS | High |
| [OpenTable](opentable-resy.md) | Reservation sync (if restaurant uses OpenTable) | Build 9 | **4–8 weeks** | Negotiated | Medium |
| [Resy](opentable-resy.md) | Reservation sync (if restaurant uses Resy) | Build 9 | **4–8 weeks** | Negotiated | Medium |
| [TripAdvisor](tripadvisor.md) | Read + respond to TripAdvisor reviews | Build 10 | **4–12 weeks (not guaranteed)** | Negotiated | Low–Medium |

---

## Integration Risk Summary

### Red: High Risk — Access Not Guaranteed or Multi-Month Delays
- **Sysco API** — Restricted to enterprise customers with $500K+/year spend. Do not plan for
  API access in any early build. Ship CSV import in Build 4; revisit API in Build 6+.
- **US Foods API** — Same pattern as Sysco. CSV + SFTP fallback is the real path.
- **TripAdvisor Content API** — Applications can be denied without explanation.
  Build 10 can ship without TripAdvisor if necessary; it is not on the critical path.
- **Gusto Partner Program** — Gusto declines integrations without a clear compliance story.
  Have a polished demo of the payroll workflow before applying.

### Yellow: Moderate Risk — Long Approval Windows, Not Blocked
- **Twilio A2P 10DLC** — Approval is virtually guaranteed if your use case is legitimate,
  but the carrier queue takes 2–4 weeks. Start at Build 7.
- **Plaid Production** — Usually approved within 2–6 weeks but can take longer for new
  companies without a track record. Sandbox works fine for all of Build 8 development.
- **OpenTable / Resy** — Access is tied to the restaurant already being a customer.
  You can only integrate for restaurants that are already OpenTable or Resy subscribers.
- **Google OAuth Verification** — Required before external users (restaurant owners) can
  authorize the Google Business Profile connection. 1–4 weeks once your privacy policy
  is in place.
- **Yelp Partner Program** — Needed only for review responses. Read-only access (3 reviews)
  works with the self-serve API key from day one.

### Green: No Significant Risk — Immediate Access
- Anthropic Claude API
- Cloudflare R2
- Stripe (Payments + Terminal)
- SendGrid (transactional + Inbound Parse)
- AWS Textract
- TaxJar (read-only; AutoFile is day-one)
- USDA FoodData Central
- Edamam (developer tier)
- Yelp Fusion (read-only)

---

## Environment Variable Inventory

All integration environment variables for a complete deployment:

```
# Anthropic Claude
ANTHROPIC_API_KEY=
ANTHROPIC_DEFAULT_MODEL=claude-sonnet-4-5
ANTHROPIC_OPUS_MODEL=claude-opus-4-5
ANTHROPIC_HAIKU_MODEL=claude-haiku-4-5

# Odoo
ODOO_URL=
ODOO_DB=
ODOO_USERNAME=
ODOO_PASSWORD=

# Stripe
STRIPE_SECRET_KEY=
STRIPE_PUBLISHABLE_KEY=
STRIPE_WEBHOOK_SECRET=
STRIPE_TERMINAL_LOCATION_ID=

# Plaid
PLAID_CLIENT_ID=
PLAID_SECRET=
PLAID_ENV=sandbox
PLAID_PRODUCTS=auth
PLAID_COUNTRY_CODES=US

# Gusto
GUSTO_CLIENT_ID=
GUSTO_CLIENT_SECRET=
GUSTO_API_BASE_URL=https://api.gusto-demo.com
GUSTO_OAUTH_REDIRECT_URI=
GUSTO_WEBHOOK_SECRET=

# Tax (TaxJar or Avalara)
TAX_PROVIDER=taxjar
TAXJAR_API_KEY=
TAXJAR_ENVIRONMENT=sandbox
AVALARA_ACCOUNT_ID=
AVALARA_LICENSE_KEY=
AVALARA_ENVIRONMENT=sandbox

# Sysco
SYSCO_INTEGRATION_MODE=csv
SYSCO_API_BASE_URL=
SYSCO_CLIENT_ID=
SYSCO_CLIENT_SECRET=
SYSCO_CUSTOMER_ACCOUNT_ID=

# US Foods
USFOODS_INTEGRATION_MODE=csv
USFOODS_CLIENT_ID=
USFOODS_CLIENT_SECRET=
USFOODS_API_BASE_URL=
USFOODS_CUSTOMER_NUMBER=
USFOODS_SFTP_HOST=
USFOODS_SFTP_USERNAME=
USFOODS_SFTP_PASSWORD=
USFOODS_SFTP_REMOTE_PATH=

# SendGrid
SENDGRID_API_KEY=
SENDGRID_FROM_EMAIL=
SENDGRID_FROM_NAME=Restauro
SENDGRID_PO_TEMPLATE_ID=
SENDGRID_NPS_TEMPLATE_ID=
SENDGRID_PAYSTUB_TEMPLATE_ID=
SENDGRID_INBOUND_PARSE_WEBHOOK_KEY=

# Twilio
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_PHONE_NUMBER=
TWILIO_MESSAGING_SERVICE_SID=

# Cloudflare R2
CLOUDFLARE_ACCOUNT_ID=
R2_ACCESS_KEY_ID=
R2_SECRET_ACCESS_KEY=
R2_MEDIA_BUCKET=restauro-media-prod
R2_DOCS_BUCKET=restauro-docs-prod
R2_PUBLIC_URL=

# AWS Textract
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
AWS_DEFAULT_REGION=us-east-1
AWS_TEXTRACT_ASYNC_BUCKET=

# Nutrition
NUTRITION_PROVIDER=usda
USDA_API_KEY=
EDAMAM_APP_ID=
EDAMAM_APP_KEY=

# Google Business Profile
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_OAUTH_REDIRECT_URI=
GOOGLE_API_SCOPES=https://www.googleapis.com/auth/business.manage

# Yelp
YELP_API_KEY=
YELP_CLIENT_ID=
YELP_PARTNER_CLIENT_ID=
YELP_PARTNER_CLIENT_SECRET=

# TripAdvisor
TRIPADVISOR_API_KEY=
TRIPADVISOR_API_BASE_URL=https://api.content.tripadvisor.com/api/v1

# Reservations
RESERVATION_PROVIDER=opentable
OPENTABLE_CLIENT_ID=
OPENTABLE_CLIENT_SECRET=
OPENTABLE_API_BASE_URL=https://connect-api.opentable.com
OPENTABLE_OAUTH_REDIRECT_URI=
RESY_API_KEY=
RESY_API_BASE_URL=
RESY_CLIENT_ID=
RESY_CLIENT_SECRET=
```
