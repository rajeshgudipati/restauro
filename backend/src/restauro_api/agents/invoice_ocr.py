"""
InvoiceOCRAgent — extracts line items from vendor invoices using Claude vision.

Build 10.  When ANTHROPIC_API_KEY is unset the agent falls back to a
rule-based extractor so CI tests and local dev work without credentials.

Confidence check: if extracted grand_total ≠ sum(line_items) within $0.01
the confidence is forced to 0 and status is set to 'needs_review'.
"""

import base64
import json
import os
import re
from datetime import UTC, datetime

import psycopg2

from restauro_api.celery_app import app
from restauro_api.config import get_settings


@app.task(name="agents.invoice_ocr", queue="ai_agents")
def run(invoice_id: int) -> dict:
    settings = get_settings()
    conn = psycopg2.connect(settings.database_url)

    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT raw_file_url, restaurant_id"
                " FROM restauro_vendor_invoice WHERE id=%s",
                (invoice_id,),
            )
            row = cur.fetchone()
            if not row:
                return {"error": "invoice not found"}
            file_path, restaurant_id = row

        if settings.anthropic_api_key and file_path and os.path.exists(file_path):
            extraction = _extract_with_claude(file_path, settings)
        else:
            extraction = _fallback_extraction(file_path)

        _apply_confidence_check(extraction)
        _save_extraction(conn, invoice_id, restaurant_id, extraction)
        conn.commit()
    finally:
        conn.close()

    return {
        "invoice_id": invoice_id,
        "method": extraction.get("method"),
        "confidence": extraction.get("confidence"),
        "line_items": len(extraction.get("line_items", [])),
    }


def _extract_with_claude(file_path: str, settings) -> dict:
    import anthropic  # noqa: PLC0415

    with open(file_path, "rb") as f:
        raw = f.read()
    b64 = base64.standard_b64encode(raw).decode()

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    prompt = (
        "Extract all invoice fields from this document and return ONLY valid JSON:\n"
        '{\n'
        '  "vendor_name": "string",\n'
        '  "invoice_number": "string",\n'
        '  "invoice_date": "YYYY-MM-DD or null",\n'
        '  "due_date": "YYYY-MM-DD or null",\n'
        '  "grand_total": float,\n'
        '  "confidence": float between 0 and 1,\n'
        '  "line_items": [\n'
        '    {"description": "string", "qty": float,'
        ' "unit_price": float, "total": float}\n'
        '  ]\n'
        '}\n'
        "Return only the JSON object, no other text."
    )

    try:
        response = client.messages.create(
            model=settings.anthropic_model_default,
            max_tokens=2048,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "document",
                            "source": {
                                "type": "base64",
                                "media_type": "application/pdf",
                                "data": b64,
                            },
                        },
                        {"type": "text", "text": prompt},
                    ],
                }
            ],
        )
        text = next(
            (b.text for b in response.content if hasattr(b, "text")), "{}"
        )
        # Strip markdown fences if present
        text = re.sub(r"^```(?:json)?\s*", "", text.strip())
        text = re.sub(r"\s*```$", "", text)
        data = json.loads(text)
        data["method"] = "claude"
        return data
    except Exception as exc:  # noqa: BLE001
        return _fallback_extraction(file_path, error=str(exc))


def _fallback_extraction(file_path: str | None, *, error: str = "") -> dict:
    """
    Rule-based fallback: reads plain-text PDF content and applies regexes.
    Works on simple invoices; returns confidence 0.5 to signal uncertainty.
    """
    text = ""
    if file_path and os.path.exists(file_path):
        try:
            import pdfplumber  # noqa: PLC0415

            with pdfplumber.open(file_path) as pdf:
                text = "\n".join(p.extract_text() or "" for p in pdf.pages)
        except Exception:  # noqa: BLE001
            pass

    vendor = _re_first(r"(?i)(?:from|vendor|supplier)[:\s]+(.+)", text) or "Unknown"
    inv_num = _re_first(r"(?i)invoice\s*#?\s*:?\s*([A-Z0-9\-]+)", text) or ""
    total_m = _re_first(r"(?i)(?:total|amount due)[:\s]*\$?([\d,]+\.?\d*)", text)
    grand_total = float(total_m.replace(",", "")) if total_m else 0.0

    # Try to find line items as `qty x description $price` patterns
    lines = []
    for m in re.finditer(
        r"(\d+(?:\.\d+)?)\s+x?\s*(.+?)\s+\$?([\d,]+\.\d{2})", text
    ):
        qty = float(m.group(1))
        desc = m.group(2).strip()
        total = float(m.group(3).replace(",", ""))
        unit_price = round(total / qty, 4) if qty else 0
        lines.append(
            {"description": desc, "qty": qty, "unit_price": unit_price, "total": total}
        )

    return {
        "vendor_name": vendor,
        "invoice_number": inv_num,
        "invoice_date": None,
        "due_date": None,
        "grand_total": grand_total,
        "confidence": 0.5,
        "line_items": lines,
        "method": "fallback",
        "fallback_error": error,
    }


def _re_first(pattern: str, text: str) -> str | None:
    m = re.search(pattern, text)
    return m.group(1).strip() if m else None


def _apply_confidence_check(extraction: dict) -> None:
    """Force confidence to 0 when line sum doesn't match grand_total."""
    grand = extraction.get("grand_total") or 0
    line_sum = sum(item.get("total", 0) for item in extraction.get("line_items", []))
    if extraction.get("line_items") and abs(line_sum - grand) > 0.01:
        extraction["confidence"] = 0.0
        extraction["confidence_overridden"] = True


def _save_extraction(
    conn, invoice_id: int, restaurant_id: int, extraction: dict
) -> None:
    now = datetime.now(UTC)
    method = extraction.get("method", "fallback")
    confidence = float(extraction.get("confidence") or 0)
    grand_total = float(extraction.get("grand_total") or 0)

    invoice_date = extraction.get("invoice_date")
    due_date = extraction.get("due_date")
    approval_status = "pending_review" if confidence >= 0.6 else "needs_review"

    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE restauro_vendor_invoice SET
                extraction_method   = %s,
                extraction_json     = %s,
                confidence          = %s,
                vendor_name         = %s,
                invoice_number      = %s,
                invoice_date        = %s,
                due_date            = %s,
                grand_total         = %s,
                approval_status     = %s,
                write_date          = %s
            WHERE id = %s
            """,
            (
                method,
                json.dumps(extraction),
                confidence,
                extraction.get("vendor_name"),
                extraction.get("invoice_number"),
                invoice_date or None,
                due_date or None,
                grand_total,
                approval_status,
                now,
                invoice_id,
            ),
        )

        # Upsert line items
        cur.execute(
            "DELETE FROM restauro_invoice_line_extraction WHERE vendor_invoice_id=%s",
            (invoice_id,),
        )
        for item in extraction.get("line_items", []):
            cur.execute(
                """
                INSERT INTO restauro_invoice_line_extraction
                    (vendor_invoice_id, description, qty, unit_price, total,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s,%s,%s,%s,%s,1,%s,1,%s)
                """,
                (
                    invoice_id,
                    item.get("description", ""),
                    item.get("qty", 1),
                    item.get("unit_price", 0),
                    item.get("total", 0),
                    now,
                    now,
                ),
            )

        # Try to auto-match to an open PO by amount proximity (±5%)
        if grand_total > 0:
            cur.execute(
                """
                SELECT id FROM restauro_procurement_po
                WHERE restaurant_id=%s AND status='sent'
                  AND ABS(total_amount - %s) / NULLIF(%s, 0) <= 0.05
                ORDER BY ABS(total_amount - %s) LIMIT 1
                """,
                (restaurant_id, grand_total, grand_total, grand_total),
            )
            po_row = cur.fetchone()
            if po_row:
                cur.execute(
                    "UPDATE restauro_vendor_invoice SET po_match_id=%s WHERE id=%s",
                    (po_row[0], invoice_id),
                )
