# Google Business Profile — Integration Setup

## What this does for Restauro
Reads Google reviews for restaurant locations and posts AI-generated responses (reviewed and
approved by the restaurant manager). Part of the Build 9 reputation management module.
The AI response drafts come from the Claude agent; the operator approves or edits before
posting. Requires the restaurant to have claimed their Google Business Profile.

## First needed in
Build 9 — Reputation Management & Reviews

## Lead time to get access
- Google Cloud project + API enablement: Immediate
- OAuth consent screen verification: 1–3 days for "Internal" apps; for apps that
  will access data of external Google users (restaurant owners), the OAuth consent screen
  must be verified by Google — this takes 1–4 weeks. Start this early.
- Each restaurant must have claimed their Google Business Profile independently.

## Estimated cost
- Google Business Profile API: Free (no per-call charge as of 2024)
- Google Cloud project: Free for API enablement; standard Cloud billing account required

## Setup steps
1. Go to https://console.cloud.google.com and create a new project: `restauro-prod`.
2. Enable the required APIs:
   - Google Business Profile API (formerly My Business API)
   - Note: the API is found by searching "My Business" — it appears as several sub-APIs:
     `mybusiness.googleapis.com`, `businessprofileperformance.googleapis.com`
3. Configure the OAuth consent screen: APIs & Services → OAuth consent screen.
   - User type: External (since restaurant owners are external Google users)
   - App name: Restauro, support email, developer contact.
   - Scopes: `https://www.googleapis.com/auth/business.manage`
   - Add test users during development. Submit for verification before launch.
4. Create OAuth 2.0 credentials: APIs & Services → Credentials → Create Credentials →
   OAuth client ID. Application type: Web application.
   Authorized redirect URI: `https://app.restauro.io/oauth/google/callback`
5. Note the `client_id` and `client_secret`.
6. Implement the OAuth 2.0 authorization flow for each restaurant:
   - Redirect to Google's auth URL with `scope=https://www.googleapis.com/auth/business.manage`
   - On callback, exchange code for `access_token` and `refresh_token`
   - Store encrypted `refresh_token` per tenant
7. Use the access token to call the Business Profile API:
   - List accounts: `GET https://mybusinessaccountmanagement.googleapis.com/v1/accounts`
   - List locations: `GET https://mybusinessbusinessinformation.googleapis.com/v1/{parent}/locations`
   - List reviews: `GET https://mybusiness.googleapis.com/v4/{name}/reviews`
   - Reply to review: `PUT https://mybusiness.googleapis.com/v4/{name}/reviews/{reviewId}/reply`
8. Install Python client: `pip install google-auth google-auth-oauthlib google-api-python-client`

## Credentials needed
| Variable | Description |
|----------|-------------|
| `GOOGLE_CLIENT_ID` | OAuth 2.0 client ID from Google Cloud Console |
| `GOOGLE_CLIENT_SECRET` | OAuth 2.0 client secret |
| `GOOGLE_OAUTH_REDIRECT_URI` | OAuth callback URL |
| `GOOGLE_API_SCOPES` | `https://www.googleapis.com/auth/business.manage` |

## .env additions
```
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_OAUTH_REDIRECT_URI=https://app.restauro.io/oauth/google/callback
GOOGLE_API_SCOPES=https://www.googleapis.com/auth/business.manage
```

## Gotchas / known issues
- The Google Business Profile API has been reorganized multiple times. As of 2024, review
  management is split across multiple API endpoints (`mybusiness`, `mybusinessaccountmanagement`,
  `mybusinessbusinessinformation`). Check the current API reference — URLs above may drift.
- OAuth consent screen verification is required before any real restaurant owner can authorize
  Restauro. The verification process involves Google reviewing your app's OAuth scopes and
  privacy policy. Have a published privacy policy at `restauro.io/privacy` before submitting.
- Refresh tokens can be revoked by the restaurant owner at any time (via Google Account
  settings). Handle `invalid_grant` errors gracefully and prompt re-authorization.
- Google limits how often you can reply to reviews via API — do not automate responses
  without human approval. Google may flag accounts that post bulk identical responses as spam.
- `access_token` expires in 1 hour. Always use the `google-auth` library's automatic token
  refresh rather than storing access tokens long-term.
- A restaurant may have multiple Google Business Profile locations. Store the mapping of
  `location_name` (Google's identifier, e.g. `accounts/{id}/locations/{id}`) to Restauro's
  `restaurant_id` per tenant.
- The Business Profile API does not support bulk review fetching — you must paginate per
  location. For chains with many locations, this is a slow process; run as a background job.

## Alternatives considered
No direct alternatives — Google reviews are on Google's platform and the only way to manage
them programmatically is through this API. There are third-party reputation management APIs
(e.g., Birdeye, Podium) that aggregate review platforms, but they add cost and a dependency.

## Docs
https://developers.google.com/my-business/reference/rest
https://developers.google.com/identity/protocols/oauth2
https://support.google.com/business/answer/7107242 (claiming a Business Profile)
