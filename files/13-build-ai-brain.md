# Build 13 — AI Brain

**Goal:** The platform becomes self-explaining and self-managing. Every Monday, a 500-word AI report tells the owner exactly what happened last week and what to do about it. The owner can ask any business question in plain English and get a chart back in seconds. The system flags anomalies before the owner notices them.

**Deliverable:** Owner asks "Which server had the highest average check last Saturday?" and gets a correct answer in < 5 seconds. Monday 7am: AI digest arrives in email. A revenue drop is flagged before the owner opens the app.

**Duration:** 4–5 weeks

---

## Prerequisites
- Build 12 complete (minimum 4 weeks of real POS + review + NPS data)
- TripAdvisor Content API approved (start application during Build 10)
- Postgres read-replica configured for analytics queries

---

## Scope

- **Menu engineering matrix** (PWA) — weekly materialized view: items plotted on Star/Plow Horse/Puzzle/Dog quadrants (X: contribution margin, Y: sales volume); drill-down per quadrant; Claude-generated "why this item is here" + "suggested action" per item; recomputed weekly via Celery
- **Combo analysis** — market-basket analysis: items frequently ordered together; surfaces to POS as upsell prompts ("customers who ordered X also love Y"); `restauro.menu_combo_insight` with support, confidence, lift scores
- **Per-item analytics** — reorder rate (% of customers who order item on return visit); time-of-day / day-of-week demand heatmaps; seasonality trends; price elasticity stub (A/B pricing deferred to Phase 3)
- **TripAdvisor reviews** — add TripAdvisor Content API to review aggregation; sentiment and draft-response pipeline same as Build 12 Google/Yelp flow
- **Anomaly detection** — nightly Celery job (rule-based + Claude-assisted):
  - Revenue dropped > 20% vs same day last week
  - Food cost % spiked > 5 points vs trailing 4 weeks
  - Void/comp rate for a server > 3× peer average
  - Specific ingredient usage spike (potential theft or waste)
  - Sudden negative-review cluster on a specific dish
  - Anomalies pushed to alert feed with Claude-generated plain-English explanation
- **Weekly AI digest** — Celery job Monday 7am; Claude receives structured brief (prior-week performance, YoY comparison, top/bottom items, review summary, financial highlights, upcoming calendar events); returns 400–600 word report: 1 headline, 3 wins, 3 concerns, 3 recommended actions each with rationale; delivered via SendGrid email + PWA push notification + saved to `restauro.ai_digest` archive
- **Natural language query — "Ask Restauro"** — `POST /api/ai/query`: owner types question → Claude generates a structured query plan (SQL against read-only analytics replica OR Odoo API calls) → backend executes → returns plain-English answer + optional chart or table; read-only enforced; queries capped at 1,000 rows; every query logged to `restauro.ai_query_log`
- **Recipe editor + AI suggestions** — deferred from Build 3: formal recipe steps, plating notes, AI recipe suggestions from inventory, AI recipe refinement ("make this vegan", "reduce cost 15%")
- **Nutrition lookup** — deferred from Build 3: USDA FoodData Central calories and macros per menu item; displayed on QR menu with allergens
- **Executive dashboard complete** — Owner home screen: live revenue vs. last week, covers vs. forecast, avg check, food cost %, labor cost %, reviews today with sentiment, cash position; prioritized alert feed (negative review > below-PAR > invoice due > payroll > tax due > cash threshold); AI digest card; quick actions (Ask Restauro, approve invoices, respond to reviews)

---

## Data models

| Model | Key fields |
|-------|-----------|
| `restauro.menu_performance_snapshot` | menu_item_id, week_start, units_sold, contribution_margin, quadrant, reorder_rate |
| `restauro.menu_combo_insight` | item_a_id, item_b_id, support, confidence, lift, computed_at |
| `restauro.anomaly` | type, description, severity, detected_at, claude_explanation, acknowledged_by, acknowledged_at |
| `restauro.ai_digest` | restaurant_id, generated_at, week_start, content_md, delivered_email, delivered_push |
| `restauro.ai_query_log` | user_id, question_text, query_plan_json, result_json, answer_text, latency_ms, created_at |
| `restauro.recipe` | menu_item_id, yield_qty, yield_unit, prep_time_min, cook_time_min, plating_notes |
| `restauro.recipe_step` | recipe_id, step_number, instruction |

---

## API endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/analytics/menu-matrix` | Star/Dog matrix data |
| GET | `/api/analytics/combos` | Combo analysis results |
| GET | `/api/analytics/reorder-rate` | Per-item reorder rate |
| GET | `/api/analytics/item-heatmap/{id}` | Time-of-day demand heatmap |
| GET | `/api/anomalies` | List anomalies |
| POST | `/api/ai/digest/generate` | Generate digest (internal) |
| GET | `/api/ai/digest/latest` | Latest AI digest |
| POST | `/api/ai/query` | Natural language query |
| GET | `/api/reviews` | Updated: now includes TripAdvisor |
| POST | `/api/ai/suggest-recipes` | AI recipe suggestions from inventory |
| POST | `/api/ai/refine-recipe` | AI recipe refinement |
| POST | `/api/nutrition/analyze` | USDA nutrition lookup |

---

## Acceptance criteria

- [ ] Menu matrix renders with correct quadrant assignments from ≥ 4 weeks of POS data
- [ ] Combo analysis surfaces ≥ 5 statistically significant pairings from test data
- [ ] TripAdvisor reviews appear in unified inbox alongside Google and Yelp
- [ ] Anomaly detection: 3 planted anomalies (revenue drop, food cost spike, server void spike) all detected and flagged overnight
- [ ] Weekly digest: generated every Monday 7am; email delivered; correct prior-week data in report; disclaimer visible on any financial estimates
- [ ] Natural language query: correctly answers 10 of 12 test questions spanning revenue, COGS, server performance, item rankings
- [ ] Query execution is read-only: attempt to UPDATE via natural language query returns graceful error
- [ ] "Ask Restauro" response time < 5 seconds for typical questions
- [ ] Executive dashboard loads all cards < 2 seconds
- [ ] Alert feed correctly prioritizes: negative review shows above below-PAR item
- [ ] Multi-location: if restaurant has 2 locations, both appear in owner dashboard (roll-up view)
- [ ] AI recipe suggestion returns ≥ 3 valid dishes with ingredient lists and estimated food cost
- [ ] Nutrition data populated on ≥ 5 test items via USDA lookup; displayed on QR menu
- [ ] Pytest + Vitest green; coverage ≥ 75%
- [ ] All Build 13 features load-tested: 500 reviews ingested, 50 NPS responses, digest generated — no timeouts

---

## End-of-project deliverables

At the end of Build 13, Restauro v1 is feature-complete:
1. All services deployed to production (Terraform-based, Build 11+)
2. Mobile apps (POS + KDS) published to App Store and Play Store
3. Full OpenAPI documentation
4. User guides: Owner, Manager, Chef, Staff
5. Admin runbook: deployments, backups, secret rotation, scaling, incident response
6. Security audit checklist completed
7. Data backup and recovery drill passed
8. Demo tenant seeded for sales onboarding

**Restauro is complete.**
