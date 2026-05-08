"""
Shifts — Build 6.

POST /api/shifts/open        — open a shift
POST /api/shifts/{id}/close  — close shift
GET  /api/shifts/{id}/summary — shift summary
"""

from datetime import UTC, datetime

import psycopg2
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from restauro_api.auth import get_current_user
from restauro_api.config import Settings, get_settings

router = APIRouter(prefix="/api", tags=["shifts"])


def _conn(settings: Settings):
    return psycopg2.connect(settings.database_url)


class OpenShiftBody(BaseModel):
    restaurant_id: int
    opening_cash: float = 0.0


class CloseShiftBody(BaseModel):
    closing_cash: float


@router.post("/shifts/open")
def open_shift(
    body: OpenShiftBody,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            uid = _resolve_uid(cur, user["user_id"])
            now = datetime.now(UTC)
            cur.execute(
                """
                INSERT INTO restauro_shift
                    (restaurant_id, server_id, opened_at, status, opening_cash,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s,%s,%s,'open',%s,%s,%s,%s,%s)
                RETURNING id
                """,
                (body.restaurant_id, uid, now, body.opening_cash,
                 uid, now, uid, now),
            )
            shift_id = cur.fetchone()[0]
            conn.commit()
    finally:
        conn.close()
    return {"id": shift_id, "status": "open"}


@router.post("/shifts/{shift_id}/close")
def close_shift(
    shift_id: int,
    body: CloseShiftBody,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, status FROM restauro_shift WHERE id = %s",
                (shift_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Shift not found")
            if row[1] == "closed":
                raise HTTPException(status_code=400, detail="Shift already closed")

            # Sum all cash collected in this shift
            cur.execute(
                """
                SELECT COALESCE(SUM(amount_tendered), 0)
                FROM restauro_order
                WHERE shift_id = %s AND payment_status = 'paid'
                """,
                (shift_id,),
            )
            expected_cash = float(cur.fetchone()[0])
            variance = round(body.closing_cash - expected_cash, 2)
            now = datetime.now(UTC)

            cur.execute(
                """
                UPDATE restauro_shift
                SET status='closed', closed_at=%s, closing_cash=%s,
                    expected_cash=%s, variance=%s, write_date=%s
                WHERE id=%s
                """,
                (now, body.closing_cash, expected_cash, variance, now, shift_id),
            )
            conn.commit()
    finally:
        conn.close()

    return {
        "id": shift_id,
        "status": "closed",
        "expected_cash": expected_cash,
        "closing_cash": body.closing_cash,
        "variance": variance,
        "variance_flagged": abs(variance) > 5.0,
    }


@router.get("/shifts/{shift_id}/summary")
def get_shift_summary(
    shift_id: int,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, status, opened_at, closed_at, opening_cash,
                       closing_cash, expected_cash, variance
                FROM restauro_shift WHERE id = %s
                """,
                (shift_id,),
            )
            shift = cur.fetchone()
            if not shift:
                raise HTTPException(status_code=404, detail="Shift not found")

            cur.execute(
                """
                SELECT COUNT(*),
                       COALESCE(SUM(total), 0),
                       COALESCE(SUM(amount_tendered), 0)
                FROM restauro_order
                WHERE shift_id = %s AND status = 'closed'
                """,
                (shift_id,),
            )
            stats = cur.fetchone()
    finally:
        conn.close()

    return {
        "id": shift[0],
        "status": shift[1],
        "opened_at": shift[2].isoformat() if shift[2] else None,
        "closed_at": shift[3].isoformat() if shift[3] else None,
        "opening_cash": float(shift[4]) if shift[4] else 0.0,
        "closing_cash": float(shift[5]) if shift[5] else None,
        "expected_cash": float(shift[6]) if shift[6] else 0.0,
        "variance": float(shift[7]) if shift[7] else 0.0,
        "order_count": stats[0],
        "gross_sales": float(stats[1]),
        "cash_collected": float(stats[2]),
    }


def _resolve_uid(cur, user_id: int) -> int:
    cur.execute("SELECT id FROM res_users WHERE id = %s", (user_id,))
    row = cur.fetchone()
    if not row:
        cur.execute("SELECT id FROM res_users ORDER BY id LIMIT 1")
        row = cur.fetchone()
    return row[0]
