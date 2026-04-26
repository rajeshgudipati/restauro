# Edamam / USDA FoodData Central — Integration Setup

## What this does for Restauro
Provides nutritional information (calories, macros, allergens, dietary flags) for menu items.
This data powers the nutrition panel displayed to diners on the digital menu and is used by
the AI recipe suggestion agent to filter for dietary constraints. Two options are documented;
USDA FoodData Central is the recommended starting point.

## First needed in
Build 3 — Menu Management & Nutrition

## Lead time to get access
- USDA FoodData Central: Immediate, no sign-up required for basic use; optional API key
  (free, same-day) for higher rate limits
- Edamam: Immediate for Developer plan (free tier); Production access is same-day with a
  paid plan subscription

## Estimated cost
**USDA FoodData Central:**
- Completely free — no API key required for basic use
- Optional API key (still free): register at https://fdc.nal.usda.gov/api-guide to get
  higher rate limits (1,000 requests/hour vs. 30/hour without a key)

**Edamam Nutrition API:**
- Developer (free): 400 calls/month — only useful for initial prototyping
- Starter: $99/month for 10,000 calls/month
- Professional: $299/month for 100,000 calls/month
- Pay-per-use overages: ~$0.01/call above plan limit

**Recommendation: Start with USDA FoodData Central for all early builds. Add Edamam
only if you need recipe-level nutrition analysis (not just ingredient lookup) or if USDA's
coverage gaps become a problem.**

## Setup steps — USDA FoodData Central (recommended)
1. (Optional) Register for a free API key at https://fdc.nal.usda.gov/api-guide.
   Click "Get an API Key" → fill in name and email → key is emailed within minutes.
2. Install `httpx` or `requests` for API calls — no SDK exists.
3. Search for an ingredient: `GET https://api.nal.usda.gov/fdc/v1/foods/search?query=chicken+breast&api_key={USDA_API_KEY}`
4. Response includes `fdcId` for each food item. Use this to fetch full nutrient data:
   `GET https://api.nal.usda.gov/fdc/v1/food/{fdcId}?api_key={USDA_API_KEY}`
5. Key nutrients to extract: Energy (kcal), Protein, Total lipid (fat), Carbohydrates,
   Fiber, Sodium, and major allergen flags.
6. Cache nutritional data per ingredient in the Odoo product record — re-fetch only when
   the ingredient is added or the operator requests a refresh. USDA data is stable.
7. For recipe-level nutrition: sum up ingredient nutrients weighted by quantity/serving.
   FastAPI should have a `calculate_recipe_nutrition()` function that does this locally
   after fetching per-ingredient data from USDA.

## Setup steps — Edamam (if required)
1. Sign up at https://developer.edamam.com and create an application.
2. Note the `app_id` and `app_key` for the Nutrition Analysis API.
3. API endpoint: `POST https://api.edamam.com/api/nutrition-details`
   Body includes recipe ingredients as free-text strings (e.g., "200g chicken breast").
   Edamam parses the ingredient string and returns full nutritional breakdown.
4. This is Edamam's key advantage: recipe-level analysis from natural language ingredient lists.
5. Rate limit: respect the `X-RateLimit-Remaining` header.

## Credentials needed
| Variable | Description |
|----------|-------------|
| `USDA_API_KEY` | Free API key from https://fdc.nal.usda.gov/api-guide (optional but recommended) |
| `EDAMAM_APP_ID` | Edamam application ID (if using Edamam) |
| `EDAMAM_APP_KEY` | Edamam application key (if using Edamam) |
| `NUTRITION_PROVIDER` | Which provider is active: `usda` or `edamam` |

## .env additions
```
NUTRITION_PROVIDER=usda
USDA_API_KEY=
EDAMAM_APP_ID=
EDAMAM_APP_KEY=
```

## Gotchas / known issues
- USDA FoodData Central has multiple data sources per food item: SR Legacy, Foundation Foods,
  Branded Foods, and Survey (FNDDS). For generic ingredients (chicken, flour, butter), use
  SR Legacy or Foundation Foods — these have the most complete and standardized nutrient panels.
  Branded Foods entries often have incomplete data.
- USDA search results can return hundreds of matches for common ingredients. Build a
  disambiguation step: store the selected `fdcId` per product in Odoo so the mapping is
  confirmed once by a human (or the AI agent) and then reused.
- Serving size normalization: USDA nutrient values are per 100g. Recipe quantities may be in
  volume units (cups, tablespoons). You need a unit conversion layer for non-weight measures.
- USDA does not provide allergen flags in a structured format — you must infer allergens from
  ingredient category and description. Edamam does provide structured allergen and diet labels.
  If allergen labeling is a regulatory requirement for your restaurant customers, Edamam is
  worth the cost.
- Edamam's free Developer tier (400 calls/month) runs out in a day of active development.
  Use USDA for development and only switch to Edamam in staging with a paid plan.
- Neither service provides real-time data. Menu nutrition data is not updated automatically —
  build a "refresh nutrition data" button in the admin UI.

## Alternatives considered
Nutritionix API — good coverage and structured allergen data; free tier is more generous than
Edamam (~500 calls/day). Worth considering as an alternative to Edamam if allergen data is
needed without the Edamam cost. Open Food Facts — free and open-source but focused on packaged
products, poor coverage of raw ingredients.

## Docs
https://fdc.nal.usda.gov/api-guide
https://api.nal.usda.gov/fdc/v1/foods/search (USDA API reference)
https://developer.edamam.com/edamam-nutrition-api
