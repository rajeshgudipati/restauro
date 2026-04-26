# Build 12 — Know Your Customers

**Goal:** Every guest who walks in has a profile. Reviews from Google and Yelp flow into a single inbox with AI-drafted responses. A survey SMS goes out 2 hours after every meal. Loyal customers earn points. Reservations sync from OpenTable and Resy.

**Deliverable:** A diner pays, opts in with their phone number, gets an SMS survey 2 hours later, leaves a 5-star Google review, and earns loyalty points — all tracked in a single customer profile without any manual staff action.

**Duration:** 3–4 weeks

---

## Prerequisites
- Build 11 complete (POS collecting phone/email at checkout)
- Accounts active: Twilio (with A2P 10DLC registration complete — start 4 weeks early), SendGrid, Google Cloud project with Business Profile API, Yelp Fusion API key
- Restaurant Google Business Profile and Yelp page claimed and verified
- OpenTable or Resy partner application approved (start 6+ weeks early)

---

## Scope

- **Customer profiles** — `restauro.customer`: email, phone (primary keys), name, dob, dietary restrictions, favorite items (computed), total visits, total spend, lifetime value, VIP flag, churn risk score; consent flags for SMS/email/marketing; created/matched at POS checkout
- **Review aggregation** — Celery job polls every 2 hours: Google Business Profile API, Yelp Fusion API; each review stored in `restauro.review` with source, rating, body, author, posted_at
- **Claude sentiment extraction** — every new review → Claude returns `{sentiment, topics[], mentioned_dishes[], mentioned_staff[], urgency_score, key_phrases[]}`; stored on review; used for filtering and alerts
- **AI-drafted responses** — Claude generates response matching configured restaurant tone (warm/professional/playful/apologetic); Manager reviews, edits, publishes via PWA (which calls Google/Yelp API to post); track response rate + avg response time
- **Review alerts** — rating ≤ 2 or health/safety keywords ("sick", "food poisoning", "dirty") → immediate push notification + email to Owner and Manager
- **Post-visit NPS survey** — after POS checkout with phone captured and opt-in given, Celery job queues: SMS via Twilio (configurable delay, default 2 hours); short PWA landing page captures 0–10 score + comment; NPS calculated weekly; detractors trigger manager follow-up workflow; responses correlated by server and items ordered
- **Loyalty program** — configurable points (default: 1 pt per $1 spent); redemption tiers (e.g., 100 pts = $5 off); enrollment via POS prompt at checkout; points accrue on order close; birthday reward: email + SMS 7 days before DOB with reward code; referral tracking via UTM tokens
- **Reservations** — `restauro.reservation`: bidirectional sync with OpenTable/Resy APIs; unified calendar (day/week view in PWA); walk-in queue: tablet at host stand to add walk-ins and assign tables; waitlist: SMS notification when table ready
- **Review unified inbox** (PWA) — all sources in one list; filter by sentiment, source, urgency; one-click draft + publish response; response rate KPI

---

## Data models

| Model | Key fields |
|-------|-----------|
| `restauro.customer` | email, phone, name, dob, total_visits, total_spend, lifetime_value, vip_flag, churn_risk_score, sms_consent, email_consent |
| `restauro.review` | source, external_id, rating, title, body, author, posted_at, sentiment, topics_json, urgency_score, drafted_response, published_response |
| `restauro.nps_survey` | customer_id, sent_at, score, comment, server_id, items_ordered_json, responded_at |
| `restauro.loyalty_program` | restaurant_id, points_per_dollar, redemption_rules_json |
| `restauro.loyalty_transaction` | customer_id, type (earn/redeem), points, order_id, created_at |
| `restauro.reservation` | customer_id, party_size, date, time, source, status, special_requests, table_id |
| `restauro.waitlist_entry` | customer_id, party_size, added_at, notified_at, seated_at |

---

## API endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/customers` | List / search customers |
| GET | `/api/customers/{id}` | Customer profile |
| GET | `/api/reviews` | Unified review inbox |
| POST | `/api/reviews/{id}/draft-response` | Claude-drafted response |
| POST | `/api/reviews/{id}/publish-response` | Post to Google/Yelp |
| POST | `/api/nps/send` | Send NPS survey (triggered by job) |
| GET | `/api/nps/results` | NPS trend |
| POST | `/api/loyalty/enroll` | Enroll customer |
| POST | `/api/loyalty/redeem` | Redeem points |
| GET | `/api/reservations` | Unified reservation list |
| POST | `/api/reservations` | Create walk-in/internal reservation |
| POST | `/webhooks/opentable` | OpenTable events |
| POST | `/webhooks/resy` | Resy events |
| POST | `/webhooks/twilio/sms` | Inbound SMS for NPS replies |

---

## Acceptance criteria

- [ ] Customer profile auto-created from POS checkout; second visit with same phone → matched, not duplicated
- [ ] Google and Yelp reviews appear in unified inbox within 2 hours of being posted
- [ ] Claude sentiment tagging: ≥ 90% accuracy on a 50-review test batch
- [ ] Negative review (≤ 2 stars) triggers push notification to Owner within 5 minutes
- [ ] AI-drafted response passes manual review for tone on 10 test reviews
- [ ] NPS survey: 5 test checkouts with opt-in phone → surveys sent via SMS 2 hours later
- [ ] NPS responses captured; promoters/detractors calculated correctly
- [ ] Loyalty points accrue on paid order; redemption applies discount at POS
- [ ] Birthday reward: test DOB set to tomorrow → email + SMS fire 7 days before
- [ ] OpenTable/Resy reservations appear in unified calendar; changes sync bidirectionally
- [ ] Walk-in queue: add walk-in on tablet → waitlist SMS fires when table marked ready
- [ ] GDPR/CCPA: customer data export + deletion flows implemented
- [ ] Pytest + Vitest green; coverage ≥ 70%

---

## Out of scope
Menu engineering analytics, weekly AI digest, natural language query, anomaly detection, TripAdvisor — Build 13.

**Next:** `13-build-ai-brain.md`
