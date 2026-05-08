"""
Receiving — Build 5.

POST /api/receiving/start           — start a receiving session
POST /api/receiving/{id}/scan       — submit barcode or manual scan
POST /api/receiving/{id}/photo      — packing slip OCR
POST /api/receiving/{id}/complete   — finalise; update stock
"""

import base64
import json
import re
from datetime import UTC, datetime

import psycopg2
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel

from restauro_api.auth import require_role
from restauro_api.config import Settings, get_settings

router = APIRouter(prefix="/api", tags=["receiving"])


def _conn(settings: Settings):
    return psycopg2.connect(settings.database_url)


# ── schemas ───────────────────────────────────────────────────────────────────


class StartSessionBody(BaseModel):
    restaurant_id: int
    po_id: int | None = None
    scan_method: str = "manual"  # barcode | manual | ocr


class ScanBody(BaseModel):
    barcode: str | None = None
    ingredient_name: str
    scanned_qty: float
    unit: str
    lot_number: str | None = None
    expiry_date: str | None = None  # YYYY-MM-DD


# ── POST /api/receiving/start ─────────────────────────────────────────────────


@router.post("/receiving/start", status_code=status.HTTP_201_CREATED)
def start_session(
    body: StartSessionBody,
    user: dict = Depends(require_role("owner", "manager", "chef")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            if body.po_id is not None:
                cur.execute(
                    "SELECT id FROM restauro_procurement_po WHERE id = %s",
                    (body.po_id,),
                )
                if not cur.fetchone():
                    raise HTTPException(status_code=404, detail="PO not found")
            uid = _resolve_uid(cur, user["user_id"])
            now = datetime.now(UTC)
            cur.execute(
                """
                INSERT INTO restauro_receiving_session
                    (restaurant_id, po_id, received_by, started_at, status,
                     scan_method, create_uid, create_date, write_uid, write_date)
                VALUES (%s,%s,%s,%s,'open',%s,%s,%s,%s,%s)
                RETURNING id
                """,
                (
                    body.restaurant_id,
                    body.po_id,
                    uid,
                    now,
                    body.scan_method,
                    uid,
                    now,
                    uid,
                    now,
                ),
            )
            session_id = cur.fetchone()[0]
            conn.commit()
    finally:
        conn.close()
    return {"id": session_id, "status": "open"}


# ── POST /api/receiving/{id}/scan ─────────────────────────────────────────────


@router.post("/receiving/{session_id}/scan")
def submit_scan(
    session_id: int,
    body: ScanBody,
    user: dict = Depends(require_role("owner", "manager", "chef")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, po_id FROM restauro_receiving_session"
                " WHERE id = %s AND status = 'open'",
                (session_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Open session not found")
            po_id = row[1]

            # Try to match to a PO line
            matched_po_line_id = None
            expected_qty = None
            if po_id:
                cur.execute(
                    """
                    SELECT id, quantity FROM restauro_procurement_po_line
                    WHERE po_id = %s AND LOWER(ingredient_name) = LOWER(%s)
                    LIMIT 1
                    """,
                    (po_id, body.ingredient_name),
                )
                po_line = cur.fetchone()
                if po_line:
                    matched_po_line_id = po_line[0]
                    expected_qty = float(po_line[1])

            # Barcode → product lookup
            product_id = None
            if body.barcode:
                cur.execute(
                    "SELECT id FROM product_template WHERE barcode = %s LIMIT 1",
                    (body.barcode,),
                )
                pt = cur.fetchone()
                if pt:
                    product_id = pt[0]

            discrepancy = (
                expected_qty is not None
                and abs(body.scanned_qty - expected_qty) > 0.001
            )

            uid = _resolve_uid(cur, user["user_id"])
            now = datetime.now(UTC)
            cur.execute(
                """
                INSERT INTO restauro_receiving_scan
                    (session_id, product_id, ingredient_name, scanned_qty, unit,
                     lot_number, expiry_date, matched_po_line_id, discrepancy_flag,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                RETURNING id
                """,
                (
                    session_id,
                    product_id,
                    body.ingredient_name,
                    body.scanned_qty,
                    body.unit,
                    body.lot_number,
                    body.expiry_date,
                    matched_po_line_id,
                    discrepancy,
                    uid,
                    now,
                    uid,
                    now,
                ),
            )
            scan_id = cur.fetchone()[0]
            conn.commit()
    finally:
        conn.close()

    return {
        "id": scan_id,
        "matched": matched_po_line_id is not None,
        "discrepancy_flag": discrepancy,
        "expected_qty": expected_qty,
    }


# ── POST /api/receiving/{id}/photo ────────────────────────────────────────────


@router.post("/receiving/{session_id}/photo")
async def packing_slip_ocr(
    session_id: int,
    file: UploadFile = File(...),
    user: dict = Depends(require_role("owner", "manager", "chef")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id FROM restauro_receiving_session"
                " WHERE id = %s AND status = 'open'",
                (session_id,),
            )
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Open session not found")
    finally:
        conn.close()

    content = await file.read()
    extractions = _ocr_packing_slip(content, settings)
    return {"session_id": session_id, "extractions": extractions}


# ── POST /api/receiving/{id}/complete ─────────────────────────────────────────


@router.post("/receiving/{session_id}/complete")
def complete_session(
    session_id: int,
    user: dict = Depends(require_role("owner", "manager", "chef")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, po_id, restaurant_id FROM restauro_receiving_session"
                " WHERE id = %s AND status = 'open'",
                (session_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Open session not found")
            po_id = row[1]
            restaurant_id = row[2]

            cur.execute(
                "SELECT id, ingredient_name, scanned_qty, unit, discrepancy_flag"
                " FROM restauro_receiving_scan WHERE session_id = %s",
                (session_id,),
            )
            scans = cur.fetchall()

            now = datetime.now(UTC)
            uid = _resolve_uid(cur, user["user_id"])

            for scan in scans:
                _upsert_stock(
                    cur, restaurant_id, scan[1], float(scan[2]), scan[3], uid, now
                )

            cur.execute(
                "UPDATE restauro_receiving_session"
                " SET status='completed', completed_at=%s, write_date=%s"
                " WHERE id=%s",
                (now, now, session_id),
            )
            if po_id:
                cur.execute(
                    "UPDATE restauro_procurement_po"
                    " SET status='received', write_date=%s WHERE id=%s",
                    (now, po_id),
                )

            discrepancies = [
                {
                    "ingredient_name": s[1],
                    "scanned_qty": float(s[2]),
                    "unit": s[3],
                }
                for s in scans
                if s[4]
            ]

            supplemental_po_id = None
            if discrepancies and po_id:
                supplemental_po_id = _create_supplemental_po(
                    cur, restaurant_id, po_id, discrepancies, uid, now
                )

            conn.commit()
    finally:
        conn.close()

    return {
        "status": "completed",
        "scans": len(scans),
        "discrepancies": discrepancies,
        "supplemental_po_id": supplemental_po_id,
    }


# ── helpers ───────────────────────────────────────────────────────────────────


def _upsert_stock(cur, restaurant_id, ingredient_name, qty, unit, uid, now):
    cur.execute(
        """
        INSERT INTO restauro_stock_level
            (restaurant_id, ingredient_name, current_qty, unit,
             last_updated, create_uid, create_date, write_uid, write_date)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (restaurant_id, ingredient_name)
        DO UPDATE SET
            current_qty = restauro_stock_level.current_qty + EXCLUDED.current_qty,
            unit = EXCLUDED.unit,
            last_updated = EXCLUDED.last_updated,
            write_date = EXCLUDED.write_date
        """,
        (restaurant_id, ingredient_name, qty, unit, now, uid, now, uid, now),
    )


def _create_supplemental_po(
    cur, restaurant_id, original_po_id, discrepancies, uid, now
):
    cur.execute(
        "SELECT vendor_id, needed_by_date FROM restauro_procurement_po WHERE id = %s",
        (original_po_id,),
    )
    orig = cur.fetchone()
    vendor_id = orig[0] if orig else None
    needed_by = orig[1] if orig else None

    cur.execute(
        "SELECT COALESCE(MAX(CAST(SUBSTRING(po_number FROM 4) AS INT)), 0) + 1"
        " FROM restauro_procurement_po WHERE po_number ~ '^PO-[0-9]+$'"
    )
    next_num = cur.fetchone()[0]
    po_number = f"PO-{next_num:04d}-SUPP"

    cur.execute(
        """
        INSERT INTO restauro_procurement_po
            (restaurant_id, vendor_id, po_number, status, needed_by_date,
             create_uid, create_date, write_uid, write_date)
        VALUES (%s,%s,%s,'draft',%s,%s,%s,%s,%s)
        RETURNING id
        """,
        (restaurant_id, vendor_id, po_number, needed_by, uid, now, uid, now),
    )
    supp_id = cur.fetchone()[0]

    for d in discrepancies:
        cur.execute(
            """
            INSERT INTO restauro_procurement_po_line
                (po_id, ingredient_name, quantity, unit,
                 create_uid, create_date, write_uid, write_date)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
            """,
            (
                supp_id, d["ingredient_name"], d["scanned_qty"],
                d["unit"], uid, now, uid, now,
            ),
        )

    return supp_id


def _ocr_packing_slip(content: bytes, settings: Settings) -> list[dict]:
    if not settings.anthropic_api_key:
        return []
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        b64 = base64.standard_b64encode(content).decode()
        resp = client.messages.create(
            model="claude-opus-4-5",
            max_tokens=1024,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/jpeg",
                                "data": b64,
                            },
                        },
                        {
                            "type": "text",
                            "text": (
                                "Extract all line items from this packing slip. "
                                "Return a JSON array only: "
                                "[{\"ingredient_name\": str,"
                                " \"quantity\": float, \"unit\": str}]"
                            ),
                        },
                    ],
                }
            ],
        )
        raw = resp.content[0].text.strip()
        m = re.search(r"\[.*\]", raw, re.DOTALL)
        if m:
            return json.loads(m.group())
    except anthropic.APIError:
        pass
    return []


def _resolve_uid(cur, user_id: int) -> int:
    cur.execute("SELECT id FROM res_users WHERE id = %s", (user_id,))
    row = cur.fetchone()
    if not row:
        cur.execute("SELECT id FROM res_users ORDER BY id LIMIT 1")
        row = cur.fetchone()
    return row[0]
