# Yelp Fusion — Integration Setup

## What this does for Restauro
Reads Yelp reviews for restaurant locations as part of the Build 9 reputation management
module. Yelp Fusion API allows reading business information and reviews. Responding to Yelp
reviews via API requires Yelp Partner status — a separate application process that is distinct
from the Fusion API. This limitation must be clearly communicated to restaurant operators.

## First needed in
Build 9 — Reputation Management & Reviews

## Lead time to get access
- Yelp Fusion API (read-only): Immediate — create an app and get an API key same day
- Yelp Partner Program (review responses): Weeks to Months — separate application process;
  not guaranteed. Many third-party apps have been denied or left in limbo. Plan accordingly.

## Estimated cost
- Yelp Fusion API: Free tier allows 500 calls/day per API key
- Yelp Partner Program: pricing negotiated directly with Yelp; often requires revenue share
  or a minimum commitment for larger integrations

## Setup steps — Yelp Fusion API (read reviews)
1. Go to https://www.yelp.com/developers and sign in with a Yelp account.
2. Navigate to Manage App → Create New App.
   Fill in: App Name (Restauro), Industry (Technology), Contact email, Description.
3. Note the API Key (shown as "Client ID" in some views — use the API Key field).
4. Install SDK: `pip install yelpapi` or use `httpx` directly.
5. Search for a business by name + location:
   `GET https://api.yelp.com/v3/businesses/search?term=<name>&location=<address>`
   Note the `id` (Yelp business alias or ID).
6. Store the Yelp `business_id` per restaurant location in the database.
7. Fetch reviews:
   `GET https://api.yelp.com/v3/businesses/{id}/reviews`
   Returns the 3 most recent reviews. Note: **Yelp limits the Reviews endpoint to 3 reviews
   per business, regardless of how many reviews exist.** This is not a bug — it is intentional.
   Full review history requires Yelp Partner access.
8. Add `Authorization: Bearer {YELP_API_KEY}` header to all requests.
9. Sync reviews on a scheduled job (every 6 hours is reasonable given the 3-review limit).

## Setup steps — Yelp Partner Program (review responses)
1. Apply at https://www.yelp.com/developers/documentation/v3/partner_program.
2. Application requires: company information, use case description, estimated API volume,
   and a live product demo.
3. Yelp reviews applications manually. Timelines vary from a few weeks to several months.
   Some applications receive no response — follow up proactively.
4. If approved: Yelp provides OAuth credentials and access to the Response API endpoint:
   `POST https://api.yelp.com/v3/businesses/{id}/reviews/{review_id}/response`
5. Responses are posted as the business owner, not as Restauro — the restaurant must
   authorize Yelp access during onboarding.

## Credentials needed
| Variable | Description |
|----------|-------------|
| `YELP_API_KEY` | API key from https://www.yelp.com/developers/v3/manage_app |
| `YELP_CLIENT_ID` | Client ID (may be required alongside API key for some endpoints) |
| `YELP_PARTNER_CLIENT_ID` | Partner OAuth client ID (only if Partner Program approved) |
| `YELP_PARTNER_CLIENT_SECRET` | Partner OAuth client secret (only if Partner Program approved) |

## .env additions
```
YELP_API_KEY=
YELP_CLIENT_ID=
YELP_PARTNER_CLIENT_ID=
YELP_PARTNER_CLIENT_SECRET=
```

## Gotchas / known issues
- **The 3-review limit is a hard policy.** The Yelp Fusion API's `reviews` endpoint returns
  at most 3 reviews regardless of pagination. This is widely reported in developer forums and
  is not something you can work around without Partner access. Set expectations with operators:
  Restauro shows the latest 3 Yelp reviews, not the full history.
- Yelp's API Terms of Service prohibit displaying Yelp review content outside of the context
  of linking back to Yelp. Always include the `url` field (link to the full Yelp listing) when
  displaying reviews in Restauro's UI.
- The Yelp Fusion API has rate limits of 500 calls/day. For a deployment with 100 restaurants,
  each polling reviews once per 6 hours = 400 calls/day — tight. Request a rate limit increase
  from Yelp before scaling, or reduce polling frequency for inactive locations.
- Yelp's API occasionally returns `BUSINESS_NOT_FOUND` for valid businesses that exist on the
  web — this happens when a business's Yelp profile is in an unusual state. Handle gracefully.
- Do not attempt to scrape Yelp reviews as a workaround for the 3-review limit. Yelp actively
  detects and blocks scraping, and it violates the ToS. This could result in API key revocation.
- Yelp business IDs can change if a business is merged or reclaimed. Store both the `id` and
  `alias` fields and build a re-lookup mechanism that can find the updated ID by alias.
- Review responses via Partner API: there is no webhook for new reviews on Yelp. You must
  poll the reviews endpoint and detect new reviews by comparing to stored state.

## Alternatives considered
No direct alternatives for Yelp-specific reviews — reviews on Yelp can only be read via Yelp's
API. Third-party reputation platforms (Birdeye, ReviewTrackers) aggregate Yelp + Google +
TripAdvisor but add a subscription cost layer (~$100–300/location/month). Consider them only
if the native API integrations prove too limiting.

## Docs
https://docs.developer.yelp.com/docs/fusion-intro
https://docs.developer.yelp.com/reference/v3_business_reviews
https://www.yelp.com/developers/documentation/v3/partner_program
