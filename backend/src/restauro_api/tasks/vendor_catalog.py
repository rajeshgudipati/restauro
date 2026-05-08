"""
VendorCatalogTask — Build 4.

Parses a CSV or PDF price list and stores quotes in restauro_vendor_price_quote.
Uses Claude when available; falls back to CSV-native parsing.
"""

import csv
import io
import json
import os
import re
import textwrap
from datetime import UTC, datetime

import psycopg2

from restauro_api.celery_app import app
from restauro_api.config import get_settings


def _conn():
    return psycopg2.connect(get_settings().database_url)


@app.task(
    name="tasks.vendor_catalog.parse_vendor_catalog", queue="ai_agents", bind=True
)
def parse_vendor_catalog(
    self,
    restaurant_id: int,
    vendor_name: str,
    vendor_email: str,
    filename: str,
    content_bytes: bytes,
) -> dict:
    settings = get_settings()
    conn = psycopg2.connect(settings.database_url)
    try:
        # Ensure vendor exists in res_partner (upsert by name+email)
        supplier_id = _upsert_vendor(conn, vendor_name, vendor_email)

        # Extract text from file
        text = _extract_text(filename, content_bytes)

        # Parse into structured quotes
        quotes = _parse_quotes(text, vendor_name)

        now = datetime.now(UTC)
        inserted = 0
        with conn.cursor() as cur:
            # Delete old quotes from this vendor for this restaurant
            cur.execute(
                "DELETE FROM restauro_vendor_price_quote"
                " WHERE restaurant_id = %s AND supplier_id = %s",
                (restaurant_id, supplier_id),
            )

            for q in quotes:
                if not q.get("ingredient_name") or q.get("quoted_price") is None:
                    continue
                cur.execute(
                    """
                    INSERT INTO restauro_vendor_price_quote
                        (restaurant_id, supplier_id, ingredient_name, sku,
                         quoted_price, unit, min_order_qty, lead_time_days,
                         source, quoted_at, is_locked,
                         create_uid, create_date, write_uid, write_date)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'upload',%s,false,1,%s,1,%s)
                    """,
                    (
                        restaurant_id,
                        supplier_id,
                        q["ingredient_name"],
                        q.get("sku", ""),
                        float(q["quoted_price"]),
                        q.get("unit", "each"),
                        float(q.get("min_order_qty", 1)),
                        int(q.get("lead_time_days", 1)),
                        now,
                        now,
                        now,
                    ),
                )
                inserted += 1
            conn.commit()
    finally:
        conn.close()

    return {
        "restaurant_id": restaurant_id,
        "vendor": vendor_name,
        "quotes_inserted": inserted,
    }


def _upsert_vendor(conn, vendor_name: str, vendor_email: str) -> int:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM res_partner WHERE name = %s LIMIT 1", (vendor_name,)
        )
        row = cur.fetchone()
        if row:
            return row[0]

        now = datetime.now(UTC)
        cur.execute(
            """
            INSERT INTO res_partner
                (name, email, supplier_rank, customer_rank,
                 create_uid, create_date, write_uid, write_date)
            VALUES (%s, %s, 1, 0, 1, %s, 1, %s)
            RETURNING id
            """,
            (vendor_name, vendor_email, now, now),
        )
        supplier_id = cur.fetchone()[0]
        conn.commit()
        return supplier_id


def _extract_text(filename: str, content: bytes) -> str:
    ext = (filename.rsplit(".", 1)[-1] if "." in filename else "").lower()
    if ext == "pdf":
        import pdfplumber  # noqa: PLC0415

        with pdfplumber.open(io.BytesIO(content)) as pdf:
            return "\n".join(page.extract_text() or "" for page in pdf.pages)
    # Default: treat as text/CSV
    return content.decode("utf-8", errors="replace")


def _parse_quotes(text: str, vendor_name: str) -> list[dict]:
    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    if api_key:
        try:
            return _claude_parse(text, vendor_name)
        except Exception:  # noqa: BLE001
            pass
    return _csv_parse(text)


def _claude_parse(text: str, vendor_name: str) -> list[dict]:
    import anthropic  # noqa: PLC0415

    system = textwrap.dedent("""
        You are a data extraction assistant. Extract a vendor price catalog from the
        provided text and return a JSON array of objects with these fields:
          ingredient_name (string, required)
          sku (string, optional)
          quoted_price (number, required — per-unit price)
          unit (string, e.g. "kg", "lb", "each", "case")
          min_order_qty (number, optional, default 1)
          lead_time_days (integer, optional, default 1)

        Return ONLY valid JSON array. No markdown fences, no explanation.
    """).strip()

    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY", ""))
    model = os.getenv("ANTHROPIC_MODEL_DEFAULT", "claude-sonnet-4-6")

    response = client.messages.create(
        model=model,
        max_tokens=4096,
        system=[
            {"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}
        ],
        messages=[
            {"role": "user", "content": f"Vendor: {vendor_name}\n\n{text[:20000]}"}
        ],
    )
    raw = response.content[0].text.strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    return json.loads(raw)


def _csv_parse(text: str) -> list[dict]:
    """
    Best-effort CSV parser. Expects headers to contain recognizable column names
    for description/name, price, and unit.
    """
    quotes = []
    try:
        reader = csv.DictReader(io.StringIO(text))
        for row in reader:
            lower_row = {k.lower().strip(): v.strip() for k, v in row.items() if k}
            name = (
                lower_row.get("description")
                or lower_row.get("item")
                or lower_row.get("product")
                or lower_row.get("name")
                or ""
            )
            price_raw = (
                lower_row.get("price")
                or lower_row.get("unit price")
                or lower_row.get("cost")
                or ""
            )
            unit = lower_row.get("unit") or lower_row.get("uom") or "each"
            sku = (
                lower_row.get("sku")
                or lower_row.get("item #")
                or lower_row.get("code")
                or ""
            )

            try:
                price = float(re.sub(r"[^\d.]", "", price_raw))
            except ValueError:
                continue

            if name and price > 0:
                quotes.append(
                    {
                        "ingredient_name": name,
                        "sku": sku,
                        "quoted_price": price,
                        "unit": unit,
                        "min_order_qty": float(lower_row.get("min qty", 1) or 1),
                        "lead_time_days": int(lower_row.get("lead time", 1) or 1),
                    }
                )
    except Exception:  # noqa: BLE001
        pass
    return quotes
