# US Foods — Integration Setup

## What this does for Restauro
Provides vendor catalog and ingredient pricing data from US Foods, the second-largest
broadline foodservice distributor in the US. Same use case as Sysco: price comparison,
PO auto-population, and above-market-rate alerts in the procurement workflow.

## First needed in
Build 4 — Procurement & Price Shopping

## Lead time to get access
**API path: Months — same critical risk as Sysco.**
US Foods does have a developer program (`developer.usfoods.com`) that is more accessible than
Sysco's, but it still requires an application, review, and for the restaurant to be an existing
US Foods customer. Expect 4–12 weeks for approval. Access is not guaranteed.

**SFTP flat-file path: Available on request** — some US Foods divisions provide automated
catalog flat-file drops via SFTP for their larger customers. Ask the restaurant's US Foods
account rep. This is more accessible than Sysco's SFTP offering.

**CSV manual export: Available immediately** — US Foods customers can export their order
history and catalog from the US Foods MOXe portal.

## Estimated cost
- API access: No public pricing; embedded in account relationships
- SFTP: Free (if the account rep enables it)
- CSV import: Free on Restauro's side

## Setup steps — API path
1. Visit https://developer.usfoods.com and submit a partner application.
2. The restaurant must authorize Restauro to access their US Foods account via OAuth.
3. US Foods provisions sandbox access (limited catalog, no real pricing).
4. Endpoints (subject to change): `/catalog/items`, `/pricing/{customer_id}`, `/orders`.
5. Authenticate via OAuth 2.0 with `client_credentials` grant for server-to-server calls.
6. Implement incremental catalog sync — full catalog refresh is expensive; use
   `updated_since` parameters where available.
7. Map US Foods item codes to Odoo product records by UPC or item description.

## Setup steps — SFTP flat-file path
1. Restaurant operator contacts their US Foods account manager and requests automated
   catalog/pricing file delivery via SFTP.
2. US Foods provides SFTP credentials and a schedule (typically nightly or weekly drops).
3. Restauro sets up an SFTP polling job (Build 4):
   - Connect to SFTP with `paramiko` or `asyncssh`
   - Download new files matching the pattern `catalog_YYYYMMDD.csv` or similar
   - Parse and ingest into Odoo product catalog
   - Archive processed files to Cloudflare R2 for audit trail
4. Expected flat-file columns: Item#, GTIN/UPC, Description, Brand, Pack, Size, Unit,
   Price, Price Effective Date, Category, Allergen flags.

## Setup steps — CSV manual export (fallback)
1. Restaurant logs into US Foods MOXe: https://www.usfoods.com/moxe.
2. Navigate to My Products → Export to CSV.
3. Operator uploads CSV in Restauro's import UI.
4. Restauro maps and ingests (same importer as Sysco CSV, parameterized by distributor).

## Credentials needed — API path
| Variable | Description |
|----------|-------------|
| `USFOODS_CLIENT_ID` | OAuth 2.0 client ID from US Foods Developer Portal |
| `USFOODS_CLIENT_SECRET` | OAuth 2.0 client secret |
| `USFOODS_API_BASE_URL` | `https://api.usfoods.com/v1` (verify with developer portal) |
| `USFOODS_CUSTOMER_NUMBER` | Restaurant's US Foods account number |

## Credentials needed — SFTP path
| Variable | Description |
|----------|-------------|
| `USFOODS_SFTP_HOST` | SFTP hostname provided by US Foods |
| `USFOODS_SFTP_USERNAME` | SFTP username |
| `USFOODS_SFTP_PASSWORD` | SFTP password or path to private key |
| `USFOODS_SFTP_REMOTE_PATH` | Remote directory for catalog files |

## .env additions
```
USFOODS_INTEGRATION_MODE=csv
USFOODS_CLIENT_ID=
USFOODS_CLIENT_SECRET=
USFOODS_API_BASE_URL=https://api.usfoods.com/v1
USFOODS_CUSTOMER_NUMBER=
USFOODS_SFTP_HOST=
USFOODS_SFTP_USERNAME=
USFOODS_SFTP_PASSWORD=
USFOODS_SFTP_REMOTE_PATH=/catalog
```

## Gotchas / known issues
- **Same warning as Sysco: do not block Build 4 on API access.** CSV import ships first.
- US Foods pricing is customer-specific (negotiated). Treat `USFOODS_CUSTOMER_NUMBER` as a
  per-tenant configuration, not a global env var.
- The US Foods Developer Portal (`developer.usfoods.com`) API surface area and versioning
  are less stable than major tech APIs. Wrap all API calls in a thin adapter layer so changes
  can be isolated without touching business logic.
- SFTP files may have different formats per region/division. Build a flexible column mapper
  with a per-distributor configuration, not hardcoded column indices.
- US Foods and Sysco often carry the same products under different item numbers. When a
  restaurant uses both, match products by UPC/GTIN, not by distributor item number, to enable
  true cross-vendor price comparison.
- SFTP polling should be idempotent: track processed filenames to avoid double-ingestion if
  the same file is left on the server.

## Alternatives considered
Gordon Food Service (GFS) — has a more developer-friendly API and is common in the Midwest
and Southeast. Worth adding as a third distributor integration in Build 5 or later.
Performance Food Group (PFG) — primarily CSV/SFTP, no meaningful API access for third parties.

## Docs
https://developer.usfoods.com (US Foods Developer Portal)
https://www.usfoods.com/moxe (Customer portal for CSV exports)
