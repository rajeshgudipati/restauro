# Cloudflare R2 — Integration Setup

## What this does for Restauro
Object storage for all binary assets: menu item photos, packing slip photos taken during
receiving, vendor invoice PDFs, receipt images, and weekly digest attachments. Chosen over
AWS S3 because R2 charges zero egress fees — a meaningful cost saving when serving menu
images to PWA and mobile clients at scale.

## First needed in
Build 3 — Menu Management & Media (menu photos)
Also used in Build 5 (packing slip photos), Build 8 (invoice PDFs), Build 9 (receipt images)

## Lead time to get access
Immediate — create a Cloudflare account and enable R2 in minutes. Requires a credit card to
enable R2 (even for free-tier usage).

## Estimated cost
- Storage: $0.015/GB/month (first 10 GB free)
- Class A operations (writes, lists): $4.50/million (first 1M free/month)
- Class B operations (reads): $0.36/million (first 10M free/month)
- **Egress: $0** (this is the key advantage over S3)
- Estimated for a 50-location deployment: ~$10–30/month

## Setup steps
1. Log in to https://dash.cloudflare.com and select your account.
2. Navigate to R2 Object Storage → Create Bucket.
   Create separate buckets per environment and per data type, or use prefixes:
   - `restauro-media-prod` (menu photos, public-readable)
   - `restauro-docs-prod` (invoices, packing slips, private)
3. For the media bucket: Settings → Public access → Allow Access (to serve images via CDN).
   Note the public URL: `https://<bucket-name>.<account-id>.r2.dev/<key>` or set a custom
   domain: Settings → Custom Domains → Connect a domain (e.g. `media.restauro.io`).
4. Create R2 API credentials: R2 → Manage API Tokens → Create API Token.
   Choose "Object Read & Write" for the service account. Note the Access Key ID and Secret.
5. R2 is S3-compatible. Configure the endpoint as:
   `https://<CLOUDFLARE_ACCOUNT_ID>.r2.cloudflarestorage.com`
6. Install the AWS SDK: `pip install boto3` (no Cloudflare-specific SDK needed).
7. Initialize the S3 client with the R2 endpoint and credentials:
   ```python
   import boto3
   s3 = boto3.client(
       "s3",
       endpoint_url=f"https://{CLOUDFLARE_ACCOUNT_ID}.r2.cloudflarestorage.com",
       aws_access_key_id=R2_ACCESS_KEY_ID,
       aws_secret_access_key=R2_SECRET_ACCESS_KEY,
       region_name="auto",
   )
   ```
8. Upload, download, and generate presigned URLs exactly as you would with AWS S3.
9. For React Native (packing slip photos): generate presigned PUT URLs from FastAPI and upload
   directly from the device — avoids routing binary data through FastAPI.

## Credentials needed
| Variable | Description |
|----------|-------------|
| `CLOUDFLARE_ACCOUNT_ID` | Cloudflare account ID (found in dashboard URL) |
| `R2_ACCESS_KEY_ID` | R2 API token Access Key ID |
| `R2_SECRET_ACCESS_KEY` | R2 API token Secret Access Key |
| `R2_MEDIA_BUCKET` | Bucket name for public media (menu photos) |
| `R2_DOCS_BUCKET` | Bucket name for private documents (invoices, packing slips) |
| `R2_PUBLIC_URL` | Public base URL for media bucket, e.g. `https://media.restauro.io` |

## .env additions
```
CLOUDFLARE_ACCOUNT_ID=
R2_ACCESS_KEY_ID=
R2_SECRET_ACCESS_KEY=
R2_MEDIA_BUCKET=restauro-media-prod
R2_DOCS_BUCKET=restauro-docs-prod
R2_PUBLIC_URL=https://media.restauro.io
```

## Gotchas / known issues
- R2 does not support S3 Object Lambda or S3 Event Notifications (SNS/SQS). If you need
  triggers on upload (e.g., run Textract after a packing slip upload), use R2 Event
  Notifications via Cloudflare Workers or poll from the FastAPI background worker instead.
- Presigned URLs from R2 expire like S3. For public media (menu images), use the public
  bucket URL directly — it's cacheable by Cloudflare's CDN without expiration.
- The `region_name` must be set to `"auto"` in boto3 when using R2. Any other region string
  will cause authentication failures.
- CORS must be configured on the bucket if the React PWA uploads directly from the browser.
  R2 → Bucket → Settings → CORS Policy — add your app's origin.
- Private buckets (invoice PDFs) require presigned URLs with expiration. Generate these
  server-side only. Never expose the R2 credentials to the client.
- R2 has a 5 GB maximum single object size (multipart uploads required for larger files —
  not relevant for restaurant use cases but good to know).
- Custom domain requires the domain to be proxied through Cloudflare (orange cloud on DNS).

## Alternatives considered
AWS S3 — industry standard, more ecosystem tooling, but egress fees add up at scale
(~$0.09/GB). Given that Restauro serves menu images to mobile clients continuously, egress
costs would dominate the storage bill. R2's S3 compatibility makes switching trivial if needed.

## Docs
https://developers.cloudflare.com/r2/
https://developers.cloudflare.com/r2/api/s3/api/
https://developers.cloudflare.com/r2/buckets/public-buckets/
https://developers.cloudflare.com/r2/buckets/event-notifications/
