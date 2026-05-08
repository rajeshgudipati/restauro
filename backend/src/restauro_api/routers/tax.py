"""
Sales tax (Avalara / TaxJar) + remittance reports — Build 11.

GET  /api/tax/calendar                        Upcoming remittance deadlines
GET  /api/tax/remittance-report               Monthly remittance report list
POST /api/tax/remittance/{id}/mark-filed      Mark a period as filed
GET  /api/tax/product-codes                   List product → tax code mappings
PUT  /api/tax/product-codes/{code_id}         Update a mapping

When TAX_PROVIDER is unset (CI), mock rates and deadline data are returned.
"""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from restauro_api.auth import require_role
from restauro_api.config import Settings, get_settings
from restauro_api.routers.pos import _conn

router = APIRouter(prefix="/api/tax", tags=["tax"])

_MOCK_DEADLINES = [
    {
        "jurisdiction": "CA",
        "period_end": "2024-04-30",
        "due_date": "2024-05-20",
        "days_remaining": 12,
        "collected_amount": 0.0,
        "alert": False,
    }
]


class TaxCodeUpdateBody(BaseModel):
    avalara_tax_code: str = ""
    taxjar_tax_code: str = ""


@router.get("/calendar")
def tax_calendar(
    restaurant_id: int,
    current_user=Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    today = date.today()
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, jurisdiction, period_end, collected_amount
                FROM restauro_tax_remittance
                WHERE restaurant_id = %s AND status = 'pending'
                ORDER BY period_end
                """,
                (restaurant_id,),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    if not rows:
        return {"mock": not bool(settings.tax_provider), "deadlines": _MOCK_DEADLINES}

    deadlines = []
    for r in rows:
        rid, jurisdiction, p_end, amount = r
        next_month = p_end.month % 12 + 1
        next_year = p_end.year + (1 if p_end.month == 12 else 0)
        due = date(next_year, next_month, 20)
        days_remaining = (due - today).days
        deadlines.append({
            "id": rid,
            "jurisdiction": jurisdiction,
            "period_end": str(p_end),
            "due_date": str(due),
            "days_remaining": days_remaining,
            "collected_amount": float(amount or 0),
            "alert": days_remaining < 7,
        })

    return {"mock": False, "deadlines": deadlines}


@router.get("/remittance-report")
def remittance_report(
    restaurant_id: int,
    current_user=Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, jurisdiction, period_start, period_end,
                       collected_amount, rate_source, status, filed_at
                FROM restauro_tax_remittance
                WHERE restaurant_id = %s
                ORDER BY period_end DESC
                """,
                (restaurant_id,),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    return {
        "reports": [
            {
                "id": r[0],
                "jurisdiction": r[1],
                "period_start": str(r[2]) if r[2] else None,
                "period_end": str(r[3]) if r[3] else None,
                "collected_amount": float(r[4] or 0),
                "rate_source": r[5],
                "status": r[6],
                "filed_at": r[7].isoformat() if r[7] else None,
            }
            for r in rows
        ]
    }


@router.post("/remittance/{remittance_id}/mark-filed")
def mark_filed(
    remittance_id: int,
    restaurant_id: int,
    current_user=Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT restaurant_id FROM restauro_tax_remittance WHERE id = %s",
                (remittance_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(404, "Remittance record not found")
            if row[0] != restaurant_id:
                raise HTTPException(403, "Forbidden")
            cur.execute(
                "UPDATE restauro_tax_remittance"
                " SET status='filed', filed_at=NOW(), write_date=NOW()"
                " WHERE id=%s",
                (remittance_id,),
            )
        conn.commit()
    finally:
        conn.close()

    return {"id": remittance_id, "status": "filed"}


@router.get("/product-codes")
def list_product_codes(
    restaurant_id: int,
    current_user=Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, product_category_name, avalara_tax_code, taxjar_tax_code
                FROM restauro_product_tax_code
                WHERE restaurant_id = %s
                ORDER BY product_category_name
                """,
                (restaurant_id,),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    return {
        "product_codes": [
            {
                "id": r[0],
                "product_category_name": r[1],
                "avalara_tax_code": r[2],
                "taxjar_tax_code": r[3],
            }
            for r in rows
        ]
    }


@router.put("/product-codes/{code_id}")
def update_product_code(
    code_id: int,
    body: TaxCodeUpdateBody,
    restaurant_id: int,
    current_user=Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT restaurant_id FROM restauro_product_tax_code WHERE id = %s",
                (code_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(404, "Product tax code not found")
            if row[0] != restaurant_id:
                raise HTTPException(403, "Forbidden")
            cur.execute(
                "UPDATE restauro_product_tax_code"
                " SET avalara_tax_code=%s, taxjar_tax_code=%s, write_date=NOW()"
                " WHERE id=%s",
                (body.avalara_tax_code, body.taxjar_tax_code, code_id),
            )
        conn.commit()
    finally:
        conn.close()

    return {"id": code_id, "status": "updated"}
