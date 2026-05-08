"""MenuValidatorAgent — validates a parsed menu using Claude. (Build 2)"""

import json
import os
import re
import textwrap
from datetime import UTC, datetime

import anthropic
import psycopg2

from restauro_api.celery_app import app

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://odoo:odoo@localhost:35432/restauro_dev",
)

_VALIDATION_SYSTEM = textwrap.dedent("""\
    You are a menu quality auditor. Given a structured restaurant menu JSON,
    validate it and return a JSON object with exactly this shape:
    {
      "score": <integer 0-100>,
      "flags": [
        {"level": "error"|"warning"|"info", "field": "<path>", "message": "<text>"}
      ]
    }

    Validation rules (apply ALL):
    1. ERROR — any item price is null → flag as missing_price
    2. ERROR — two items in same category share a name (case-insensitive)
       → flag as duplicate_name
    3. WARNING — item description has fewer than 5 words (skip null descriptions)
    4. WARNING — item price > 3× average non-null price in its category
    5. INFO — no item in the entire menu mentions any allergen

    Scoring: start at 100. Deduct 15 per error, 5 per warning, 2 per info. Min 0.

    Return ONLY valid JSON. No markdown fences, no explanation.
""")


def _local_validate(parsed_json: str) -> tuple[int, list[dict]]:
    """Rule-based validation fallback (used in CI / when no API key is set)."""
    try:
        parsed = json.loads(parsed_json)
    except json.JSONDecodeError:
        return 0, [{"level": "error", "field": "root", "message": "Invalid JSON"}]

    flags: list[dict] = []
    score = 100
    has_any_allergen = False

    for cat in parsed.get("categories", []):
        cat_name = cat.get("name", "")
        items = cat.get("items", [])
        seen: dict[str, bool] = {}
        cat_prices = [i["price"] for i in items if i.get("price") is not None]
        cat_avg = sum(cat_prices) / len(cat_prices) if cat_prices else None

        for item in items:
            name = item.get("name", "")
            key = name.lower()

            if key in seen:
                flags.append(
                    {
                        "level": "error",
                        "field": f"{cat_name}.{name}",
                        "message": f"Duplicate item name: {name}",
                    }
                )
                score -= 15
            else:
                seen[key] = True

            if item.get("price") is None:
                flags.append(
                    {
                        "level": "error",
                        "field": f"{cat_name}.{name}.price",
                        "message": "Missing price",
                    }
                )
                score -= 15

            desc = item.get("description")
            if desc and len(desc.split()) < 5:
                flags.append(
                    {
                        "level": "warning",
                        "field": f"{cat_name}.{name}.description",
                        "message": "Description has fewer than 5 words",
                    }
                )
                score -= 5

            price = item.get("price")
            if cat_avg and price is not None and price > 3 * cat_avg:
                flags.append(
                    {
                        "level": "warning",
                        "field": f"{cat_name}.{name}.price",
                        "message": f"Price ${price:.2f} exceeds 3× category average",
                    }
                )
                score -= 5

            if item.get("allergens"):
                has_any_allergen = True

    if not has_any_allergen:
        flags.append(
            {
                "level": "info",
                "field": "root",
                "message": "No allergen information declared for any item",
            }
        )
        score -= 2

    return max(0, score), flags


def _claude_validate(parsed_json: str) -> tuple[int, list[dict]]:
    """Validate via Claude API with prompt caching on the rubric."""
    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    if not api_key:
        return _local_validate(parsed_json)

    model = os.getenv("ANTHROPIC_MODEL_DEFAULT", "claude-sonnet-4-6")
    client = anthropic.Anthropic(api_key=api_key)
    started = datetime.now(UTC)

    try:
        response = client.messages.create(
            model=model,
            max_tokens=2048,
            system=[
                {
                    "type": "text",
                    "text": _VALIDATION_SYSTEM,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            messages=[{"role": "user", "content": parsed_json[:16000]}],
        )
        latency_ms = int((datetime.now(UTC) - started).total_seconds() * 1000)

        raw = response.content[0].text.strip()
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
        result = json.loads(raw)

        _log_ai_call(
            agent_name="MenuValidatorAgent",
            model=model,
            prompt_tokens=response.usage.input_tokens,
            completion_tokens=response.usage.output_tokens,
            cache_hit=getattr(response.usage, "cache_read_input_tokens", 0) > 0,
            latency_ms=latency_ms,
        )

        return result["score"], result["flags"]
    except anthropic.APIError:
        return _local_validate(parsed_json)


def _log_ai_call(
    agent_name: str,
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
                    agent_name,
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
        pass  # logging must never crash the agent


@app.task(
    name="agents.validate_menu_intake",
    queue="ai_agents",
    bind=True,
    max_retries=2,
    default_retry_delay=10,
)
def validate_menu_intake(self, intake_id: int) -> dict:
    """Validate a parsed menu intake record using Claude."""
    conn = psycopg2.connect(DATABASE_URL)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT parsed_json FROM restauro_menu_intake WHERE id = %s",
                (intake_id,),
            )
            row = cur.fetchone()
    finally:
        conn.close()

    if not row or not row[0]:
        return {"intake_id": intake_id, "status": "failed", "reason": "no parsed JSON"}

    try:
        score, flags = _claude_validate(row[0])
        now = datetime.now(UTC)

        conn = psycopg2.connect(DATABASE_URL)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE restauro_menu_intake
                    SET status = 'validated',
                        validation_score = %s,
                        validation_flags_json = %s,
                        write_date = %s
                    WHERE id = %s
                    """,
                    (score, json.dumps(flags), now, intake_id),
                )
                conn.commit()
        finally:
            conn.close()

        return {"intake_id": intake_id, "status": "validated", "score": score}

    except Exception as exc:  # noqa: BLE001
        conn = psycopg2.connect(DATABASE_URL)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE restauro_menu_intake
                    SET status = 'failed', failure_reason = %s, write_date = NOW()
                    WHERE id = %s
                    """,
                    (str(exc)[:500], intake_id),
                )
                conn.commit()
        finally:
            conn.close()

        return {"intake_id": intake_id, "status": "failed", "reason": str(exc)}
