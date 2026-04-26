# TripAdvisor — Integration Setup

## What this does for Restauro
Reads and responds to TripAdvisor reviews for restaurant locations as part of Build 10's
extended reputation management coverage. TripAdvisor is especially important for restaurants
with significant tourist traffic. Both reading and responding to reviews require TripAdvisor
Content API access, which is application-gated and not self-serve.

## First needed in
Build 10 — Extended Reputation Management

## Lead time to get access
**Weeks to Months — start this application as early as Build 8.**
TripAdvisor Content API requires an application and approval. The process involves:
- Submitting a partner application describing your use case
- A review period by TripAdvisor's partnership team
- Potential follow-up calls and product demos
- API access is not guaranteed — TripAdvisor has declined applications from legitimate SaaS
  vendors without explanation. Have a contingency plan.
Timeline: 4–12 weeks from application to access, if approved.

## Estimated cost
- TripAdvisor Content API: Free tier exists for limited access; commercial use requires a
  partnership agreement. Pricing is negotiated — typically based on volume of API calls and
  revenue share for bookings driven through TripAdvisor links.
- Responding to reviews may be included in the partnership agreement or require a separate
  tier — clarify this in the application.

## Setup steps
1. Apply for TripAdvisor Content API access:
   https://www.tripadvisor.com/developers
   Fill in the partnership inquiry form with: company details, use case (restaurant
   reputation management SaaS), expected monthly API volume, product URL/demo.
2. Monitor your email for follow-up from TripAdvisor's business development team.
   Expect a 2–4 week wait before any response.
3. If approved, TripAdvisor provides:
   - An API key (`TRIPADVISOR_API_KEY`)
   - Documentation for the Content API v3 endpoints
   - Rate limit specifications
4. Install `httpx` or `requests` — no official Python SDK.
5. Core endpoints (verify with your specific API agreement — not all endpoints are available
   to all partners):
   - Location search: `GET https://api.content.tripadvisor.com/api/v1/location/search?query={name}&language=en&key={API_KEY}`
   - Location reviews: `GET https://api.content.tripadvisor.com/api/v1/location/{locationId}/reviews?language=en&key={API_KEY}`
   - Management responses (if granted): `POST https://api.content.tripadvisor.com/api/v1/location/{locationId}/reviews/{reviewId}/managementResponse`
6. Store TripAdvisor `locationId` per restaurant in the database after the initial search.
7. Schedule review polling every 12 hours — TripAdvisor review volume is lower than Google.
8. For management responses: the restaurant owner must authorize Restauro to post responses
   on their behalf. The authorization model may be API-key-based (restaurant provides their
   owner credentials) or OAuth depending on your partnership tier.

## Credentials needed
| Variable | Description |
|----------|-------------|
| `TRIPADVISOR_API_KEY` | API key provided by TripAdvisor after partner approval |
| `TRIPADVISOR_API_BASE_URL` | `https://api.content.tripadvisor.com/api/v1` |

## .env additions
```
TRIPADVISOR_API_KEY=
TRIPADVISOR_API_BASE_URL=https://api.content.tripadvisor.com/api/v1
```

## Gotchas / known issues
- **API access is not guaranteed.** TripAdvisor has historically been restrictive about who
  gets Content API access. The developer.tripadvisor.com documentation is publicly visible
  but that does not mean you will be approved. Do not commit to Build 10 TripAdvisor coverage
  in customer-facing marketing until you have confirmed API access.
- Start the application process at Build 8 (even though TripAdvisor is a Build 10 feature).
  The 4–12 week approval window means you may not have access by the time Build 10 ships if
  you apply at Build 10.
- TripAdvisor Content API rate limits are strict and vary by partner tier. Implement
  exponential backoff and respect `Retry-After` headers.
- Unlike Google and Yelp, TripAdvisor's review content may have stricter display guidelines
  in the API terms. Read the partnership agreement carefully before displaying review text
  in Restauro's UI — you may be required to link to TripAdvisor for full review content.
- Management response authorization may require the restaurant owner to log into TripAdvisor
  Management Center and explicitly grant API access. Build a clear onboarding step for this.
- If the Content API application is denied, the only fallback is manual review monitoring
  (operator reads TripAdvisor directly) or a third-party aggregator (Birdeye, etc.).
- TripAdvisor's API versioning is not consistent — the v3 Content API coexists with older
  v2 endpoints that may or may not be available to new partners.

## Alternatives considered
Third-party reputation aggregators (Birdeye, ReviewTrackers, Podium) — these have pre-existing
TripAdvisor partnerships and can provide review data without requiring Restauro to go through
the TripAdvisor approval process. However, they add $100–300/location/month in cost. Consider
this path as a fallback if the TripAdvisor direct API application is denied.

## Docs
https://www.tripadvisor.com/developers (partner application)
https://tripadvisor-content-api.readme.io/reference/overview (API reference — may require login)
