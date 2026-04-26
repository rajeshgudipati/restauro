# OpenTable / Resy — Integration Setup

## What this does for Restauro
Syncs reservation data from the restaurant's existing reservation platform into Restauro so
that: (a) front-of-house staff can see upcoming reservations on the KDS/host display,
(b) the NPS survey system can trigger post-visit SMS/email after a reservation is marked
complete, and (c) covers data feeds into the weekly AI digest. This file covers both
OpenTable and Resy since they serve the same purpose — a restaurant uses one or the other.

## First needed in
Build 9 — Guest Experience & Reservations

## Lead time to get access
**Both require partner applications — allow 4–8 weeks. Start at Build 7.**
- OpenTable: Restaurant must already be an OpenTable customer. Restauro must apply to the
  OpenTable Connect Partner Program. Review and approval takes 4–8 weeks.
- Resy: Restaurant must already be a Resy customer. Restauro must apply to Resy's API
  partner program. Similar timeline, 4–8 weeks.
Neither process is self-serve. Both require sales/partnership conversations.

## Estimated cost
- OpenTable Partner API: No public pricing; negotiated with OpenTable. May include a per-seat
  or per-reservation data fee. Clarify in the partner agreement.
- Resy API: No public pricing; negotiated with Resy (now owned by American Express).
- OpenTable restaurant subscription: ~$200–700/month (paid by the restaurant, not Restauro)
- Resy restaurant subscription: ~$250–600/month (paid by the restaurant, not Restauro)

## Setup steps — OpenTable
1. Confirm the restaurant is an active OpenTable customer and has an OpenTable RID (restaurant ID).
2. Apply to OpenTable Connect Partner Program:
   https://www.opentable.com/partners/connect
   Application requires: company info, use case, product demo, data handling policies.
3. After approval, OpenTable provides OAuth 2.0 credentials for the Connect API.
4. Implement OAuth flow: redirect restaurant manager to OpenTable consent screen.
   Scope: `restaurants.read`, `reservations.read`.
5. On callback, exchange code for tokens. Store `refresh_token` encrypted per tenant.
6. Core endpoints:
   - List reservations: `GET https://connect-api.opentable.com/v2/reservations`
     Parameters: `restaurant_id`, `date_from`, `date_to`
   - Reservation detail: `GET https://connect-api.opentable.com/v2/reservations/{id}`
   - Guest profile (if granted): `GET https://connect-api.opentable.com/v2/guests/{id}`
7. Poll for new/updated reservations every 5 minutes during service hours.

## Setup steps — Resy
1. Confirm the restaurant is an active Resy customer and note their Resy venue ID.
2. Contact Resy's technology partnership team via https://resy.com/partners.
   Submit a partnership inquiry describing Restauro's use case.
3. After approval, Resy provides API credentials (OAuth or API key, depending on agreement).
4. Core endpoints (Resy API is not publicly documented — docs provided post-approval):
   - Reservations list: typically `GET /api/v3/reservations` filtered by venue + date
   - Reservation detail with guest info
   - Resy may also provide webhooks for real-time reservation events
5. Map Resy `venue_id` to Restauro's `restaurant_id` per tenant.

## Credentials needed — OpenTable
| Variable | Description |
|----------|-------------|
| `OPENTABLE_CLIENT_ID` | OAuth 2.0 client ID from OpenTable Connect |
| `OPENTABLE_CLIENT_SECRET` | OAuth 2.0 client secret |
| `OPENTABLE_API_BASE_URL` | `https://connect-api.opentable.com` |
| `OPENTABLE_OAUTH_REDIRECT_URI` | OAuth callback URL |

## Credentials needed — Resy
| Variable | Description |
|----------|-------------|
| `RESY_API_KEY` | API key provided by Resy after approval |
| `RESY_API_BASE_URL` | Resy API base URL (provided post-approval) |
| `RESY_CLIENT_ID` | OAuth client ID (if Resy uses OAuth for your integration) |
| `RESY_CLIENT_SECRET` | OAuth client secret |

## .env additions
```
RESERVATION_PROVIDER=opentable
OPENTABLE_CLIENT_ID=
OPENTABLE_CLIENT_SECRET=
OPENTABLE_API_BASE_URL=https://connect-api.opentable.com
OPENTABLE_OAUTH_REDIRECT_URI=https://app.restauro.io/oauth/opentable/callback
RESY_API_KEY=
RESY_API_BASE_URL=
RESY_CLIENT_ID=
RESY_CLIENT_SECRET=
```

## Gotchas / known issues
- **A restaurant uses OpenTable or Resy, not both.** `RESERVATION_PROVIDER` controls which
  adapter is active per tenant. Build a clean adapter interface in FastAPI so switching is
  a config change, not a code change.
- Start partner applications at Build 7 — the 4–8 week window means you will miss the Build 9
  deadline if you wait until Build 9 development begins.
- OpenTable and Resy own the guest relationship — they restrict what guest data you can access.
  Phone numbers and email addresses for NPS triggers may not be available through the API.
  Clarify guest data access in the partner agreement before committing to the NPS trigger use
  case from reservation data.
- OpenTable has changed its partner program terms and pricing multiple times. Lock down the
  data access rights you need in the written agreement, not just in verbal conversations.
- Resy's API documentation is not public — it is provided under NDA post-approval. Build
  this integration strictly from the provided documentation; do not rely on community reverse-
  engineering as Resy changes endpoints without notice.
- If neither OpenTable nor Resy has approved Restauro by Build 9 launch, implement a manual
  reservation import (CSV or direct entry) as a fallback so the NPS trigger still works.
- OpenTable refresh tokens have a long TTL but can be revoked by the restaurant. Monitor
  for `401 Unauthorized` responses and trigger re-authorization flows proactively.
- Some restaurants use Square for Restaurants or Toast for reservations — neither has a
  meaningful third-party reservation API. For those customers, manual entry or CSV import is
  the only option.

## Alternatives considered
SevenRooms — growing adoption, has a developer API, but smaller market share than OpenTable.
Toast Tables — reservation system built into Toast POS; API access is limited. Yelp Waitlist —
covers walk-in waitlist but not advance reservations. For a future build, consider adding
SevenRooms as a third option if customer demand warrants it.

## Docs
https://www.opentable.com/partners/connect (OpenTable partner application)
https://resy.com/partners (Resy partnership inquiry)
