"""
Menu intake parsing task.

Workflow:
  1. Read raw_content or download from raw_content_url (PDF).
  2. Extract text (pdfplumber for PDF, passthrough for text).
  3. Ask Claude to parse into structured JSON.
  4. Write parsed_json back to restauro_menu_intake row.
  5. Kick off MenuValidatorAgent as the next step.
"""

import io
import json
import os
import re
import textwrap
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse

import httpx
import pdfplumber
import psycopg2

from restauro_api.celery_app import app

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://odoo:odoo@localhost:35432/restauro_dev",
)


def _extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """Extract plain text from PDF bytes using pdfplumber."""
    text_parts: list[str] = []
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
    return "\n".join(text_parts)


def _parse_with_claude(text: str) -> dict:
    """
    Call the Claude API to convert raw menu text into structured JSON.
    Returns dict with keys: categories (list).
    Falls back to a best-effort regex parse if Claude is unavailable.
    """
    import anthropic

    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    if not api_key:
        return _regex_fallback_parse(text)

    client = anthropic.Anthropic(api_key=api_key)
    model = os.getenv("ANTHROPIC_MODEL_DEFAULT", "claude-sonnet-4-6")

    system = textwrap.dedent("""\
        You are a menu parser. Given raw restaurant menu text, extract it into
        structured JSON exactly matching this schema:
        {
          "categories": [
            {
              "name": "string",
              "display_order": integer,
              "items": [
                {
                  "name": "string",
                  "description": "string or null",
                  "price": number or null,
                  "allergens": ["string"],
                  "dietary_flags": ["string"]
                }
              ]
            }
          ]
        }
        Rules:
        - Preserve all item names exactly as written.
        - Price must be a number (no currency symbols). Null if missing.
        - allergens and dietary_flags are arrays; empty array if none mentioned.
        - dietary_flags values: vegan, vegetarian, gluten-free, dairy-free, nut-free.
        - Return ONLY valid JSON. No markdown fences, no explanation.
    """)

    try:
        started = datetime.now(UTC)
        response = client.messages.create(
            model=model,
            max_tokens=4096,
            system=[
                {
                    "type": "text",
                    "text": system,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            messages=[{"role": "user", "content": text[:20000]}],
        )
        latency_ms = int((datetime.now(UTC) - started).total_seconds() * 1000)

        raw = response.content[0].text.strip()

        # Strip markdown code fences if Claude included them anyway
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)

        parsed = json.loads(raw)

        # Log to ai_suggestion
        _log_ai_call(
            agent_name="MenuParserAgent",
            model=model,
            prompt_tokens=response.usage.input_tokens,
            completion_tokens=response.usage.output_tokens,
            cache_hit=getattr(response.usage, "cache_read_input_tokens", 0) > 0,
            latency_ms=latency_ms,
        )

        return parsed
    except anthropic.APIError:
        return _regex_fallback_parse(text)


def _regex_fallback_parse(text: str) -> dict:
    """Minimal regex parse when Claude is not available (CI/test path)."""
    categories: list[dict] = []
    current: dict | None = None
    order = 0

    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        # Heuristic: ALL CAPS or ending with ':' → category header
        if line.isupper() or (line.endswith(":") and len(line) < 60):
            current = {
                "name": line.rstrip(":").title(),
                "display_order": order,
                "items": [],
            }
            categories.append(current)
            order += 1
        else:
            if current is None:
                current = {"name": "General", "display_order": 0, "items": []}
                categories.append(current)
            # Try to extract price
            price_match = re.search(r"\$?([\d]+\.[\d]{2})", line)
            price = float(price_match.group(1)) if price_match else None
            name = re.sub(r"\$?[\d]+\.[\d]{2}", "", line).strip(" .-")
            if name:
                current["items"].append(
                    {
                        "name": name,
                        "description": None,
                        "price": price,
                        "allergens": [],
                        "dietary_flags": [],
                    }
                )

    return {"categories": categories}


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
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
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
        pass  # logging failure must never crash the task


def _update_intake(intake_id: int, **kwargs) -> None:
    """Write arbitrary fields back to restauro_menu_intake."""
    if not kwargs:
        return
    conn = psycopg2.connect(DATABASE_URL)
    try:
        cols = ", ".join(f"{k} = %s" for k in kwargs)
        vals = list(kwargs.values())
        vals.append(datetime.now(UTC))
        vals.append(intake_id)
        with conn.cursor() as cur:
            cur.execute(
                f"UPDATE restauro_menu_intake"
                f" SET {cols}, write_date = %s WHERE id = %s",
                vals,
            )
            conn.commit()
    finally:
        conn.close()


@app.task(
    name="tasks.parse_menu_intake",
    queue="ai_agents",
    bind=True,
    max_retries=2,
    default_retry_delay=10,
)
def parse_menu_intake(self, intake_id: int) -> dict:
    """
    Parse a menu intake record and populate parsed_json.
    Called after POST /api/menu/intake creates the DB row.
    """
    conn = psycopg2.connect(DATABASE_URL)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT input_type, raw_content, raw_content_url
                FROM restauro_menu_intake WHERE id = %s
                """,
                (intake_id,),
            )
            row = cur.fetchone()
    finally:
        conn.close()

    if not row:
        return {"status": "failed", "reason": "intake not found"}

    input_type, raw_content, raw_content_url = row

    # ── Update status to 'parsed' (in-progress) ──────────────────────────────
    _update_intake(intake_id, status="parsed")

    try:
        # ── Extract text ──────────────────────────────────────────────────────
        if input_type == "pdf":
            if not raw_content_url:
                raise ValueError("PDF intake missing raw_content_url")
            parsed_url = urlparse(raw_content_url)
            if parsed_url.scheme == "file":
                pdf_bytes = Path(parsed_url.path).read_bytes()
            else:
                pdf_bytes = httpx.get(raw_content_url, timeout=30).content
            text = _extract_text_from_pdf(pdf_bytes)
            if not text.strip():
                raise ValueError("PDF produced no extractable text")
        else:
            text = raw_content or ""
            if not text.strip():
                raise ValueError("Text intake is empty")

        # ── Parse with Claude (or regex fallback) ────────────────────────────
        parsed = _parse_with_claude(text)
        parsed_json = json.dumps(parsed)

        _update_intake(intake_id, status="parsed", parsed_json=parsed_json)

        # ── Hand off to validator ─────────────────────────────────────────────
        from restauro_api.agents.menu_validator import (
            validate_menu_intake,  # noqa: PLC0415
        )

        validate_menu_intake.delay(intake_id)

        return {"intake_id": intake_id, "status": "parsed"}

    except Exception as exc:  # noqa: BLE001
        _update_intake(intake_id, status="failed", failure_reason=str(exc)[:500])
        return {"intake_id": intake_id, "status": "failed", "reason": str(exc)}
