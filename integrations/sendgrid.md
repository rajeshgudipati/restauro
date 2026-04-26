# SendGrid — Integration Setup

## What this does for Restauro
Two distinct uses: (a) Transactional email — sends PO confirmations to vendors, payroll pay
stubs to employees, NPS survey invitations, and system alerts starting in Build 4. (b) Inbound
Parse — receives vendor invoice emails forwarded to a Restauro address, parses the raw email
and attachments, and routes them into the invoice processing workflow (Build 8).

## First needed in
Build 4 — Procurement (transactional email)
Build 8 — Inbound Parse for vendor invoice routing

## Lead time to get access
Immediate — sign up and API keys are available within minutes. Domain authentication (DNS
changes) takes up to 48 hours to propagate but is usually complete in 1–4 hours.

## Estimated cost
- Free tier: 100 emails/day forever (sufficient for early development)
- Essentials: $19.95/month for up to 50,000 emails/month
- Pro: $89.95/month for up to 100,000 emails/month + dedicated IP + Inbound Parse
- Inbound Parse: included in Essentials and above; each inbound email counts as one outbound
  email toward your monthly volume

## Setup steps
1. Sign up at https://signup.sendgrid.com.
2. Complete account verification (check email for confirmation link).
3. Navigate to Settings → API Keys → Create API Key. Choose "Restricted Access":
   enable Mail Send (full), Inbound Parse (full), Template Engine (full).
4. Note the API key — shown only once.
5. **Domain authentication** (required before sending transactional email):
   Settings → Sender Authentication → Authenticate a Domain.
   Use `mail.restauro.io` (or your subdomain). Add the CNAME records to your DNS provider.
   Wait for verification (green checkmark in SendGrid dashboard).
6. **Sender identity**: Settings → Sender Authentication → Verify a Single Sender if domain
   auth is still pending. Use this only for initial development, not production.
7. Install SDK: `pip install sendgrid`.
8. Create email templates in Settings → Email API → Dynamic Templates. Use Handlebars syntax
   for variable substitution (e.g., `{{vendor_name}}`, `{{po_number}}`).
9. Note each template's `d-XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX` template ID.
10. **Inbound Parse setup** (Build 8):
    - Settings → Inbound Parse → Add Host & URL
    - Subdomain: `inbound.restauro.io` (must point MX record to `mx.sendgrid.net`)
    - Add MX record: `inbound.restauro.io MX 10 mx.sendgrid.net`
    - POST URL: `https://api.restauro.io/webhooks/sendgrid/inbound`
    - Enable "Check incoming emails for spam" and "POST the raw, full MIME message"

## Credentials needed
| Variable | Description |
|----------|-------------|
| `SENDGRID_API_KEY` | API key from SendGrid dashboard (`SG.xxx...`) |
| `SENDGRID_FROM_EMAIL` | Verified sender email, e.g. `noreply@restauro.io` |
| `SENDGRID_FROM_NAME` | Display name, e.g. `Restauro` |
| `SENDGRID_PO_TEMPLATE_ID` | Dynamic template ID for PO confirmation emails |
| `SENDGRID_NPS_TEMPLATE_ID` | Dynamic template ID for NPS survey emails |
| `SENDGRID_PAYSTUB_TEMPLATE_ID` | Dynamic template ID for payroll pay stubs |
| `SENDGRID_INBOUND_PARSE_WEBHOOK_KEY` | Secret used to verify Inbound Parse POST requests |

## .env additions
```
SENDGRID_API_KEY=SG.xxx...
SENDGRID_FROM_EMAIL=noreply@restauro.io
SENDGRID_FROM_NAME=Restauro
SENDGRID_PO_TEMPLATE_ID=d-...
SENDGRID_NPS_TEMPLATE_ID=d-...
SENDGRID_PAYSTUB_TEMPLATE_ID=d-...
SENDGRID_INBOUND_PARSE_WEBHOOK_KEY=
```

## Gotchas / known issues
- **Domain authentication is not optional for production.** Without it, emails land in spam
  and SendGrid will eventually suspend the account for high bounce rates. Do it in Build 4.
- The MX record for Inbound Parse (`mx.sendgrid.net`) on `inbound.restauro.io` must not
  conflict with your primary domain's MX records. Use a dedicated subdomain.
- Inbound Parse POSTs arrive as `multipart/form-data`, not JSON. The `email` field contains
  the full raw MIME message. Parse with Python's `email.parser` module, then extract
  attachments (invoice PDFs) from the MIME parts.
- Spam filtering on inbound parse: SendGrid may silently drop emails it classifies as spam
  before they reach your POST endpoint. Test with real vendor email domains, not Gmail.
- SendGrid's free tier (100/day) is too low for production even with a handful of restaurants
  sending daily POs. Budget for at least the Essentials plan at launch.
- Dynamic Templates use Handlebars. Escape curly braces in JSON content to avoid conflicts.
  Use `{{#if}}` blocks for conditional sections (e.g., notes field may be empty).
- Rate limit: 600 API requests/minute on Essentials. For bulk sends (e.g., NPS survey blast
  to all diners in a week), use the Batch API or stagger sends.
- Unsubscribe tracking is mandatory (CAN-SPAM). Use SendGrid's built-in unsubscribe groups
  for each email category (transactional vs. marketing).

## Alternatives considered
AWS SES — cheaper at volume (~$0.10/1,000 emails) but has no Inbound Parse equivalent and
requires more infrastructure to manage. Postmark — excellent deliverability for transactional
email but no inbound parse feature. Chosen SendGrid for the combination of transactional
sending + Inbound Parse in one service.

## Docs
https://docs.sendgrid.com/api-reference/mail-send/mail-send
https://docs.sendgrid.com/for-developers/parsing-email/setting-up-the-inbound-parse-webhook
https://docs.sendgrid.com/ui/sending-email/how-to-send-an-email-with-dynamic-templates
