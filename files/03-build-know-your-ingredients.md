# Build 3 — Know Your Ingredients

**Goal:** Close the menu understanding loop. Chef can now submit a menu as a photo or URL (not just text/PDF), and for every dish on the approved menu, AI extracts every ingredient down to the gram. Chef reviews, adjusts, and confirms. Food cost % is live on every item. Allergens are flagged automatically.

**Deliverable:** Chef photographs a handwritten specials board → photo parsed and validated → BOM extracted for all dishes → chef reviews and confirms ingredients in the PWA → food cost % appears on every menu item. The kitchen now knows what it needs to cook the entire menu.

**Duration:** 3–4 weeks

---

## Prerequisites
- Build 2 complete (at least one active menu version in Odoo with `restauro.menu_item` records)
- Anthropic API key active (claude-sonnet-4 for BOM; claude-haiku-4 for classification tasks)
- R2/S3 bucket from Build 2 (photo storage)
- USDA FoodData Central API: free, no key needed

---

## Scope

### Extended menu intake (deferred from Build 2)
- **Photo upload** — `POST /api/menu/intake` extended to accept `image/*`; Claude vision extracts menu text from the image (handles menus on chalkboards, printed cards, handwritten specials); extracted text flows through the same validation pipeline as Build 2 text intake; image stored to R2 before processing
- **URL scraping** — `POST /api/menu/intake` extended to accept a URL; FastAPI fetches the page (requests + BeautifulSoup); extracts visible text; removes nav/footer boilerplate via regex heuristics; passes cleaned text to the existing parsing pipeline; note: anti-bot measures (Cloudflare, JS-rendered pages) may block scraping — document fallback (copy-paste) in error message

### BOM extraction
- **`BOMExtractorAgent`** — Claude receives all `restauro.menu_item` records for the active menu version; for each item, returns `{ingredients: [{name, quantity_per_portion, unit, wastage_factor, confidence: 0–1}]}`; unmatched ingredients auto-create `product.product` records in Odoo with `ai_generated=True`; uses prompt caching: restaurant context + menu items in cached block, per-item extraction in uncached suffix; batch processes all items in one call where possible
- **Confidence gating** — lines with `confidence < 0.5` are flagged for mandatory chef review (cannot be auto-confirmed); lines with `confidence ≥ 0.85` offered for "Confirm All" bulk approval; lines between 0.5–0.85 require individual review
- **Unit normalization** — `pint` library normalizes all units to a canonical set (g, ml, each, portion); conversion table covers common culinary units (oz → g, fl oz → ml, cup → ml, tbsp → ml, tsp → ml); non-standard units ("pinch", "handful") default to chef-defined quantity and are flagged for review

### Chef review UI
- **BOM review screen** (PWA) — grouped by menu item; each BOM line shows: ingredient name, qty, unit, AI confidence badge (green/amber/red), matched Odoo product; chef can: ✓ confirm, ✗ reject, or edit qty/unit inline; "Confirm All ≥ 85%" button for high-confidence lines; progress counter (X of Y items confirmed); cannot activate procurement until BOM is 100% reviewed

### Food cost + allergens
- **Food cost % engine** — computed on `restauro.menu_item`: `food_cost = Σ(bom_line.net_qty × product.last_purchase_price)`; `food_cost_pct = food_cost / price × 100`; recalculates on any BOM line change or price update; items above the cost target (default 30%, configurable per restaurant) flagged red in the menu editor; unit conversion via `pint` throughout
- **Allergen tagging** — `BOMExtractorAgent` also returns `{allergens: []}` per dish from the Big 9 (milk, eggs, fish, shellfish, tree nuts, peanuts, wheat, soybeans, sesame); stored on `restauro.menu_item.allergens_json`; shown on the public QR menu (Build 2 template updated); chef can override per item

---

## Data models

| Model | Key fields |
|-------|-----------|
| `restauro.menu_bom_line` | menu_version_id, menu_item_id, product_id, quantity_per_portion, unit, wastage_factor, net_quantity_per_portion, ai_confidence, chef_confirmed, confirmed_by, confirmed_at |
| `restauro.bom_extraction_run` | menu_version_id, triggered_by, started_at, completed_at, total_items, confirmed_count, status |

*`restauro.menu_item` gains: `food_cost`, `food_cost_pct`, `allergens_json` (computed/stored)*

---

## API endpoints

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/menu/intake` | Extended: now accepts `image/*` and URL in addition to text/PDF |
| POST | `/api/bom/{menu_version_id}/extract` | Trigger BOMExtractorAgent for all items |
| GET | `/api/bom/{menu_version_id}` | Full BOM with confidence + confirmation state |
| POST | `/api/bom/lines/{id}/confirm` | Chef confirms a single line |
| PUT | `/api/bom/lines/{id}` | Chef adjusts qty / unit |
| DELETE | `/api/bom/lines/{id}` | Chef rejects a line |
| POST | `/api/bom/{menu_version_id}/confirm-all-high-confidence` | Bulk confirm lines ≥ 85% |
| GET | `/api/menu-items/{id}/cost` | Food cost breakdown for one item |

---

## Acceptance criteria

- [ ] Photo intake: photograph of a printed 10-item menu → ≥ 80% of items extracted correctly (manual count)
- [ ] Photo intake: low-quality / dark photo → returns `{status: failed, reason: "image quality too low"}` with guidance to retake; no 500 error
- [ ] URL intake: publicly accessible restaurant menu URL → ≥ 70% of items extracted (lower bar; JS-rendered pages may partially fail — acceptable)
- [ ] URL scraping blocked by anti-bot → clear error message with copy-paste fallback suggestion; no unhandled exception
- [ ] BOMExtractorAgent generates ingredient lines for 100% of items in a 15-item test menu
- [ ] ≥ 85% of extracted ingredients matched to existing Odoo products or new products created correctly
- [ ] Confidence gating: lines < 0.5 flagged and blocked from bulk confirm; lines ≥ 0.85 eligible for bulk confirm
- [ ] "Confirm All" works: 8 high-confidence lines confirmed in one tap; persists on reload
- [ ] Food cost % recalculates within 2 seconds of any BOM line edit
- [ ] Items above 30% food cost threshold turn red in the menu editor
- [ ] Unit conversion: BOM line in oz, supplier price in lbs → food cost calculated correctly (verified with manual calc)
- [ ] Allergens populated for ≥ 90% of items in a test menu (manual check against known allergens)
- [ ] Allergens appear on the public QR menu (Build 2 template updated)
- [ ] All BOMExtractorAgent runs logged to `restauro.agent_run` with token count and latency
- [ ] Pytest + Vitest green; coverage ≥ 65%

---

## Gaps to reach 10/10

| Dimension | Gap | What "10" looks like |
|-----------|-----|---------------------|
| **AI accuracy** | BOM accuracy has never been validated against real restaurant menus — the 85% target is a guess | Run a pre-build experiment: feed 30 real menus from local restaurants to Claude; measure extraction accuracy; calibrate the acceptance threshold from real data before writing a line of code |
| **AI accuracy** | Claude returns non-standard units ("dash", "to taste", "as needed") — `pint` cannot convert these | Build an explicit unknown-unit handler: flag all non-convertible units as `requires_chef_input`; unit remains `null` in Odoo until chef fills it; never silently drop a line |
| **AI accuracy** | Allergen extraction from ingredient names (not dish descriptions) can miss hidden allergens (e.g., soy in teriyaki sauce) | Add a second-pass allergen check: after BOM lines are confirmed, run a targeted Claude call asking "what allergens could be present in these ingredients?" — flag discrepancies between dish-level and ingredient-level allergen sets |
| **Ext. deps** | URL scraping is inherently fragile; JS-rendered menus (e.g., Toast, Square Online) will fail silently | Maintain a list of known-unsupported domains; detect them early and show the copy-paste fallback before attempting the scrape |
| **Scope** | Chef review UI for a 100-item menu (full restaurant menu) becomes unusable with item-by-item scrolling | Add section filters (category jump, "show unconfirmed only", "show low confidence only") — design these in Build 3 even if full polish comes later |
| **Sequencing** | Build 4 uses the BOM to plan quantities — if BOM confidence is low and chef hasn't confirmed, procurement will be wrong | Add a hard gate in Build 4: `POST /api/procurement/plan` returns 400 if BOM confirmation < 100% for the active version |

---

## Out of scope
Recipe editor with formal steps and plating notes — deferred to Build 12. AI recipe suggestions and refinement — Build 13 (AI Brain). Nutrition lookup (USDA macros) — Build 13.

**Next:** `04-build-smart-procurement.md`
