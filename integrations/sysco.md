# Sysco — Integration Setup

## What this does for Restauro
Provides vendor catalog data and real-time ingredient pricing so Restauro can run price
comparisons, auto-populate purchase orders, and flag when a line item is above market rate.
Sysco is the largest foodservice distributor in the US — most restaurants already have a
Sysco account, making this a high-value integration.

## First needed in
Build 4 — Procurement & Price Shopping

## Lead time to get access
**API path: Months to Never — this is a critical risk area.**
Sysco's customer-facing API (`developer.sysco.com`) is restricted to enterprise customers
with negotiated technology partnerships. There is no self-serve API key. Access requires:
- An existing Sysco enterprise account (typically $500K+/year spend)
- A formal technology partner application submitted to Sysco's IT/partnership team
- NDAs and a data use agreement
- Integration review and certification by Sysco's engineering team
This process takes 3–6 months minimum and is not guaranteed. Most SaaS vendors never get it.

**CSV fallback: Available immediately** — any Sysco customer can export their order guide
as a CSV or request a flat-file catalog from their Sysco account manager.

## Estimated cost
- API access: No public pricing — embedded in the enterprise contract negotiation
- CSV import: Free to implement on Restauro's side

## Setup steps — API path (if achievable)
1. Contact Sysco Partnership team via https://www.sysco.com/who-we-serve/technology-partners.
2. Submit a technology partner application describing Restauro's use case.
3. Sign NDA and data use agreement.
4. Sysco provisions sandbox credentials and shares API documentation (not public).
5. Implement OAuth 2.0 flow with Sysco's identity provider.
6. Endpoints (vary by contract): catalog search, pricing by customer account, order history.
7. Store credentials in Vault/AWS Secrets Manager — Sysco may rotate them on a schedule.

## Setup steps — CSV fallback path (recommended for all early builds)
1. Restaurant operator exports their Sysco Order Guide from the Sysco Shop portal
   (shop.sysco.com → My Products → Export).
2. Restauro provides an import UI: upload CSV → map columns → ingest into Odoo product catalog.
3. Expected CSV columns: Item#, Brand, Description, Pack/Size, Unit, Price, Category.
4. Set up a scheduled re-import prompt (weekly) so prices stay reasonably current.
5. Optionally: negotiate with Sysco account manager for an automated SFTP drop of the catalog
   in flat-file format. Some regional Sysco divisions support this; it is not universal.

## Credentials needed — API path only
| Variable | Description |
|----------|-------------|
| `SYSCO_API_BASE_URL` | Sysco API base URL (provided by Sysco, not public) |
| `SYSCO_CLIENT_ID` | OAuth 2.0 client ID |
| `SYSCO_CLIENT_SECRET` | OAuth 2.0 client secret |
| `SYSCO_CUSTOMER_ACCOUNT_ID` | The restaurant's Sysco customer account number |

## .env additions
```
SYSCO_API_BASE_URL=
SYSCO_CLIENT_ID=
SYSCO_CLIENT_SECRET=
SYSCO_CUSTOMER_ACCOUNT_ID=
SYSCO_INTEGRATION_MODE=csv
```

## Gotchas / known issues
- **Do not block Build 4 on Sysco API access.** Ship CSV import first; treat API as an
  enhancement if and when access is granted. This is the single most common mistake SaaS
  vendors make with broadline distributor integrations.
- Prices in the Sysco catalog are customer-specific (negotiated contract pricing). Two
  restaurants on Sysco may have different prices for the same SKU. Never cache a price
  from one account and apply it to another.
- Sysco SKUs and item numbers can change with resets (typically twice a year). Build a
  reconciliation step that flags items where the SKU no longer appears in the latest catalog.
- CSV exports from Sysco Shop do not include all metadata (e.g., nutritional info, allergens).
  For those fields, supplement with USDA FoodData Central data matched by ingredient name.
- If Sysco terminates or modifies the API agreement, you need the CSV fallback already working.
  Treat the API as a convenience layer on top of CSV, not the source of truth.
- Sysco's API documentation changes without notice outside the partner program.

## Alternatives considered
US Foods API — same problem (see `usfoods.md`). Gordon Food Service (GFS) has slightly more
accessible APIs for regional partners. Performance Food Group (PFG) — similar restrictions.
In practice, the CSV fallback is what ships in all early builds.

## Docs
https://www.sysco.com/who-we-serve/technology-partners (partnership inquiry)
https://shop.sysco.com (customer portal for CSV exports)
