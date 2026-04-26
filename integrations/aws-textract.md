# AWS Textract — Integration Setup

## What this does for Restauro
OCR service for extracting structured data from: (a) packing slip photos taken on the KDS
tablet during a receiving event (Build 5), and (b) vendor invoice PDFs received via email
(Build 8). Textract extracts tables and key-value pairs, reducing manual data entry for
receiving line items and invoice reconciliation.

## First needed in
Build 5 — Receiving & Inventory Reconciliation (packing slips)
Build 8 — Vendor Invoice Processing (invoice PDFs via Inbound Parse)

## Lead time to get access
Immediate — AWS account creation takes minutes. IAM credentials available immediately.

## Estimated cost
- `DetectDocumentText` (raw OCR, page-level): $0.0015/page
- `AnalyzeDocument` with FORMS (key-value pairs): $0.05/page
- `AnalyzeDocument` with TABLES (tabular data): $0.065/page
- `StartDocumentAnalysis` async (for multi-page PDFs): same rates + small overhead
- Estimated for 100 receiving events + 100 invoices/month: ~$15–25/month
- Free tier: 1,000 pages/month for first 3 months for `DetectDocumentText`;
  no free tier for TABLES or FORMS analysis

## Setup steps
1. Create an AWS account at https://aws.amazon.com if you don't have one.
2. In IAM: create a policy with the following permissions:
   ```json
   {
     "Version": "2012-10-17",
     "Statement": [{
       "Effect": "Allow",
       "Action": [
         "textract:DetectDocumentText",
         "textract:AnalyzeDocument",
         "textract:StartDocumentAnalysis",
         "textract:GetDocumentAnalysis"
       ],
       "Resource": "*"
     }]
   }
   ```
3. Create an IAM user `restauro-textract-service`, attach the policy, and generate
   Access Key ID + Secret Access Key.
4. Install SDK: `pip install boto3`.
5. For synchronous (single-page) analysis:
   ```python
   textract = boto3.client("textract", region_name="us-east-1")
   response = textract.analyze_document(
       Document={"Bytes": image_bytes},
       FeatureTypes=["TABLES", "FORMS"]
   )
   ```
6. For multi-page PDFs (async): upload the PDF to S3/R2 first, then call
   `start_document_analysis()` with the S3 bucket + key. Poll `get_document_analysis()`
   with the `JobId` until `JobStatus == "SUCCEEDED"`.
7. Parse Textract's block-level response into structured line items.
   The block graph (BLOCK → CELL → WORD) requires custom parsing logic — use the open-source
   `amazon-textract-response-parser` library to simplify.
8. Set up an AWS budget alert at $50/month to catch unexpected volume spikes.

## Credentials needed
| Variable | Description |
|----------|-------------|
| `AWS_ACCESS_KEY_ID` | IAM user access key (dedicated Textract service user) |
| `AWS_SECRET_ACCESS_KEY` | IAM user secret key |
| `AWS_DEFAULT_REGION` | AWS region, e.g. `us-east-1` |
| `AWS_TEXTRACT_ASYNC_BUCKET` | S3 bucket for async multi-page PDF processing |
| `AWS_TEXTRACT_SNS_ROLE_ARN` | (Optional) SNS role ARN for async job completion notifications |

## .env additions
```
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
AWS_DEFAULT_REGION=us-east-1
AWS_TEXTRACT_ASYNC_BUCKET=restauro-textract-temp
```

## Gotchas / known issues
- Textract's synchronous API (`analyze_document`) only accepts single-page documents or images.
  Multi-page PDFs must use the async API (`start_document_analysis`). Invoice PDFs are often
  multi-page — handle this case from day one.
- The async API requires the document to be in an S3 bucket in the same AWS region as
  the Textract API call. Cloudflare R2 is not an option for async input — you need an S3
  bucket specifically for this pipeline.
- Textract TABLES extraction accuracy degrades significantly on handwritten packing slips or
  low-contrast photos. Enforce minimum photo quality (brightness, angle) in the React Native
  camera UI on the KDS tablet.
- Textract does not understand restaurant-specific terminology. Post-process the extracted
  data with a Claude prompt to normalize item names, handle abbreviations, and match to Odoo
  product records. Claude vision can do this entire step (see "Alternatives" below).
- The `amazon-textract-response-parser` library (`pip install amazon-textract-response-parser`)
  is essential — parsing the raw block graph manually is error-prone and verbose.
- S3 bucket for async processing should have a lifecycle policy to delete files after 7 days —
  these are temporary processing files, not archival documents.
- Do not use the same AWS credentials as other AWS services. Keep Textract on a dedicated IAM
  user with least-privilege permissions.

## Alternatives considered
**Claude Vision (already integrated)** — can extract tables from packing slip images and
invoice PDFs in a single prompt, with better handling of non-standard formats and natural
language understanding of item descriptions. Simpler to integrate (no extra service). Cost is
higher per page at low volume (~$0.03–0.10/image at Sonnet-4 rates) but equivalent or cheaper
than Textract TABLES at moderate volume. **Recommendation: start with Claude Vision in Build 5;
add Textract in Build 8 if volume justifies the cost reduction and you need batch throughput.**

Google Cloud Document AI — comparable to Textract but requires a separate Google Cloud account.
No advantage here given the existing AWS footprint.

## Docs
https://docs.aws.amazon.com/textract/latest/dg/what-is.html
https://docs.aws.amazon.com/textract/latest/dg/async.html
https://github.com/aws-samples/amazon-textract-response-parser
https://aws.amazon.com/textract/pricing/
