"""BOMExtractorAgent — extracts ingredient BOM for all items in a menu version."""

import json
import os
import textwrap
from datetime import UTC, datetime

import psycopg2

from restauro_api.agents.unit_normalizer import normalize_unit
from restauro_api.celery_app import app

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://odoo:odoo@localhost:35432/restauro_dev",
)

_BOM_SYSTEM = textwrap.dedent("""\
    You are a culinary ingredient analyst. Given a list of restaurant menu items,
    return a JSON object with this exact shape:
    {
      "items": [
        {
          "menu_item_id": <int>,
          "ingredients": [
            {
              "name": "<ingredient name>",
              "quantity_per_portion": <number>,
              "unit": "<canonical unit: g|ml|each|portion>",
              "wastage_factor": <1.0-1.5, default 1.0>,
              "confidence": <0.0-1.0>,
              "allergens": ["milk","eggs","fish","shellfish",
                            "tree_nuts","peanuts","wheat","soybeans","sesame"]
            }
          ]
        }
      ]
    }

    Rules:
    - Use only these canonical units: g, ml, each, portion
    - Convert common culinary units: oz->g (*28.35), fl_oz->ml (*29.57),
      cup->ml (*236.6), tbsp->ml (*14.79), tsp->ml (*4.93), lb->g (*453.6)
    - Non-convertible units ("pinch", "to taste"): set unit="each",
      quantity_per_portion=1, confidence<=0.4
    - confidence: 0.9 if very sure, 0.5-0.89 if uncertain, <0.5 if guessing
    - allergens: list only allergens present in the ingredient from the Big 9
    - Return ONLY valid JSON. No markdown fences, no explanation.
""")


def _local_bom_extract(items: list[dict]) -> list[dict]:
    """Deterministic fallback used in CI when no API key is set."""
    result = []
    for item in items:
        name = item["name"].lower()
        ingredients = []

        if any(w in name for w in ("salmon", "chicken", "steak", "beef", "pork")):
            ingredients.append(
                {
                    "name": item["name"].split()[0].title(),
                    "quantity_per_portion": 180,
                    "unit": "g",
                    "wastage_factor": 1.1,
                    "confidence": 0.6,
                    "allergens": [],
                }
            )
        if any(w in name for w in ("pasta", "risotto", "rice", "burger", "sandwich")):
            ingredients.append(
                {
                    "name": "Starch base",
                    "quantity_per_portion": 150,
                    "unit": "g",
                    "wastage_factor": 1.0,
                    "confidence": 0.5,
                    "allergens": (
                        ["wheat"] if any(w in name for w in ("pasta", "burger")) else []
                    ),
                }
            )
        if any(w in name for w in ("salad", "soup", "caesar", "green")):
            ingredients.append(
                {
                    "name": "Mixed greens",
                    "quantity_per_portion": 80,
                    "unit": "g",
                    "wastage_factor": 1.15,
                    "confidence": 0.65,
                    "allergens": [],
                }
            )

        if not ingredients:
            ingredients.append(
                {
                    "name": f"{item['name']} (generic)",
                    "quantity_per_portion": 200,
                    "unit": "g",
                    "wastage_factor": 1.0,
                    "confidence": 0.3,
                    "allergens": [],
                }
            )

        result.append({"menu_item_id": item["id"], "ingredients": ingredients})
    return result


def _claude_bom_extract(items: list[dict]) -> list[dict]:
    """Extract BOM via Claude with prompt caching on the rubric."""
    import re  # noqa: PLC0415

    import anthropic  # noqa: PLC0415

    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    if not api_key:
        return _local_bom_extract(items)

    model = os.getenv("ANTHROPIC_MODEL_DEFAULT", "claude-sonnet-4-6")
    client = anthropic.Anthropic(api_key=api_key)

    user_content = json.dumps(
        {
            "menu_items": [
                {"id": i["id"], "name": i["name"], "description": i.get("description")}
                for i in items
            ]
        }
    )

    try:
        started = datetime.now(UTC)
        response = client.messages.create(
            model=model,
            max_tokens=4096,
            system=[
                {
                    "type": "text",
                    "text": _BOM_SYSTEM,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            messages=[{"role": "user", "content": user_content[:32000]}],
        )
        latency_ms = int((datetime.now(UTC) - started).total_seconds() * 1000)

        raw = response.content[0].text.strip()
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
        result = json.loads(raw)

        _log_extraction(
            model=model,
            prompt_tokens=response.usage.input_tokens,
            completion_tokens=response.usage.output_tokens,
            cache_hit=getattr(response.usage, "cache_read_input_tokens", 0) > 0,
            latency_ms=latency_ms,
        )
        return result["items"]
    except anthropic.APIError:
        return _local_bom_extract(items)


def _log_extraction(
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    cache_hit: bool,
    latency_ms: int,
) -> None:
    try:
        conn = psycopg2.connect(DATABASE_URL)
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM res_users ORDER BY id LIMIT 1")
            uid = cur.fetchone()[0]
            now = datetime.now(UTC)
            cur.execute(
                """
                INSERT INTO restauro_ai_suggestion
                    (agent_name, model, prompt_tokens, completion_tokens,
                     cache_hit, latency_ms,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    "BOMExtractorAgent",
                    model,
                    prompt_tokens,
                    completion_tokens,
                    cache_hit,
                    latency_ms,
                    uid,
                    now,
                    uid,
                    now,
                ),
            )
            conn.commit()
        conn.close()
    except Exception:  # noqa: BLE001
        pass


def _update_run(run_id: int, run_status: str, reason: str = "") -> None:
    try:
        conn = psycopg2.connect(DATABASE_URL)
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE restauro_bom_extraction_run
                SET status = %s, failure_reason = %s,
                    completed_at = NOW(), write_date = NOW()
                WHERE id = %s
                """,
                (run_status, reason, run_id),
            )
            conn.commit()
        conn.close()
    except Exception:  # noqa: BLE001
        pass


@app.task(name="agents.bom_extractor", queue="ai_agents", bind=True, max_retries=2)
def extract_bom(self, menu_version_id: int, run_id: int) -> dict:
    """Extract BOM for all items in a menu version."""
    conn = psycopg2.connect(DATABASE_URL)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT mi.id, mi.name, mi.description
                FROM restauro_menu_item mi
                JOIN restauro_menu_category mc ON mc.id = mi.category_id
                WHERE mc.menu_version_id = %s
                ORDER BY mc.display_order, mi.name
                """,
                (menu_version_id,),
            )
            items = [
                {"id": r[0], "name": r[1], "description": r[2]} for r in cur.fetchall()
            ]
    finally:
        conn.close()

    if not items:
        _update_run(run_id, "failed", "No menu items found for this version")
        return {"status": "failed", "reason": "No menu items"}

    try:
        extracted = _claude_bom_extract(items)
        now = datetime.now(UTC)

        conn = psycopg2.connect(DATABASE_URL)
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM res_users ORDER BY id LIMIT 1")
                uid = cur.fetchone()[0]

                cur.execute(
                    "DELETE FROM restauro_menu_bom_line WHERE menu_version_id = %s",
                    (menu_version_id,),
                )

                inserted = 0
                for item_bom in extracted:
                    item_id = item_bom["menu_item_id"]
                    for line in item_bom.get("ingredients", []):
                        unit = normalize_unit(line.get("unit", "g"))
                        cur.execute(
                            """
                            INSERT INTO restauro_menu_bom_line
                                (menu_version_id, menu_item_id, ingredient_name,
                                 quantity_per_portion, unit, wastage_factor,
                                 net_quantity_per_portion, ai_confidence,
                                 chef_confirmed,
                                 create_uid, create_date, write_uid, write_date)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, false,
                                    %s, %s, %s, %s)
                            """,
                            (
                                menu_version_id,
                                item_id,
                                line["name"],
                                line["quantity_per_portion"],
                                unit,
                                line.get("wastage_factor", 1.0),
                                line["quantity_per_portion"]
                                * line.get("wastage_factor", 1.0),
                                line["confidence"],
                                uid,
                                now,
                                uid,
                                now,
                            ),
                        )
                        inserted += 1

                cur.execute(
                    """
                    UPDATE restauro_bom_extraction_run
                    SET status = 'completed', completed_at = %s,
                        total_items = %s, write_date = %s
                    WHERE id = %s
                    """,
                    (now, inserted, now, run_id),
                )
                conn.commit()
        finally:
            conn.close()

        return {
            "status": "completed",
            "menu_version_id": menu_version_id,
            "lines_created": inserted,
        }

    except Exception as exc:  # noqa: BLE001
        _update_run(run_id, "failed", str(exc)[:500])
        return {"status": "failed", "reason": str(exc)}
