"""
Inventory — Build 5.

GET  /api/inventory/live                   — current stock levels
GET  /api/inventory/below-par              — items below PAR level
POST /api/inventory/adjust                 — manual stock adjustment
POST /api/waste                            — log waste event
GET  /api/inventory/reorder-forecast       — upcoming reorder needs
POST /api/inventory/trigger-reorder-check  — queue ReorderMonitorAgent
"""

from datetime import UTC, datetime

import psycopg2
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel

from restauro_api.agents.reorder_monitor import run as reorder_run
from restauro_api.auth import get_current_user, require_role
from restauro_api.config import Settings, get_settings

router = APIRouter(prefix="/api", tags=["inventory"])


def _conn(settings: Settings):
    return psycopg2.connect(settings.database_url)


# ── schemas ───────────────────────────────────────────────────────────────────


class AdjustBody(BaseModel):
    restaurant_id: int
    ingredient_name: str
    adjustment_qty: float  # positive = add stock, negative = remove
    unit: str
    reason: str


class WasteBody(BaseModel):
    restaurant_id: int
    ingredient_name: str
    quantity: float
    unit: str
    reason: str  # spoilage | overprep | dropped | expired
    estimated_cost: float = 0.0


class TriggerReorderBody(BaseModel):
    restaurant_id: int


# ── GET /api/inventory/live ───────────────────────────────────────────────────


@router.get("/inventory/live")
def get_live_inventory(
    restaurant_id: int,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT ingredient_name, current_qty, unit,
                       par_level, reorder_point, last_updated
                FROM restauro_stock_level
                WHERE restaurant_id = %s
                ORDER BY ingredient_name
                """,
                (restaurant_id,),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    result = []
    for r in rows:
        current = float(r[1])
        par = float(r[3]) if r[3] else 0.0
        reorder = float(r[4]) if r[4] else 0.0
        if current <= reorder:
            stock_status = "red"
        elif par > 0 and current <= par:
            stock_status = "amber"
        else:
            stock_status = "ok"
        result.append(
            {
                "ingredient_name": r[0],
                "current_qty": current,
                "unit": r[2],
                "par_level": par,
                "reorder_point": reorder,
                "status": stock_status,
                "last_updated": r[5].isoformat() if r[5] else None,
            }
        )
    return result


# ── GET /api/inventory/below-par ─────────────────────────────────────────────


@router.get("/inventory/below-par")
def get_below_par(
    restaurant_id: int,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT ingredient_name, current_qty, unit, par_level, reorder_point
                FROM restauro_stock_level
                WHERE restaurant_id = %s AND current_qty <= par_level
                ORDER BY current_qty / NULLIF(par_level, 0)
                """,
                (restaurant_id,),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    return [
        {
            "ingredient_name": r[0],
            "current_qty": float(r[1]),
            "unit": r[2],
            "par_level": float(r[3]) if r[3] else 0.0,
            "reorder_point": float(r[4]) if r[4] else 0.0,
        }
        for r in rows
    ]


# ── POST /api/inventory/adjust ────────────────────────────────────────────────


@router.post("/inventory/adjust")
def adjust_stock(
    body: AdjustBody,
    user: dict = Depends(require_role("owner", "manager", "chef")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            uid = _resolve_uid(cur, user["user_id"])
            now = datetime.now(UTC)
            cur.execute(
                """
                INSERT INTO restauro_stock_level
                    (restaurant_id, ingredient_name, current_qty, unit,
                     last_updated, create_uid, create_date, write_uid, write_date)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (restaurant_id, ingredient_name)
                DO UPDATE SET
                    current_qty = restauro_stock_level.current_qty
                        + EXCLUDED.current_qty,
                    last_updated = EXCLUDED.last_updated,
                    write_date = EXCLUDED.write_date
                """,
                (
                    body.restaurant_id,
                    body.ingredient_name,
                    body.adjustment_qty,
                    body.unit,
                    now,
                    uid,
                    now,
                    uid,
                    now,
                ),
            )
            conn.commit()
    finally:
        conn.close()
    return {"status": "adjusted"}


# ── POST /api/waste ───────────────────────────────────────────────────────────


@router.post("/waste", status_code=status.HTTP_201_CREATED)
def log_waste(
    body: WasteBody,
    user: dict = Depends(require_role("owner", "manager", "chef")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            uid = _resolve_uid(cur, user["user_id"])
            now = datetime.now(UTC)
            cur.execute(
                """
                INSERT INTO restauro_waste_log
                    (restaurant_id, ingredient_name, quantity, unit, reason,
                     recorded_by, timestamp, estimated_cost,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                RETURNING id
                """,
                (
                    body.restaurant_id,
                    body.ingredient_name,
                    body.quantity,
                    body.unit,
                    body.reason,
                    uid,
                    now,
                    body.estimated_cost,
                    uid,
                    now,
                    uid,
                    now,
                ),
            )
            waste_id = cur.fetchone()[0]

            # Deduct from live stock (floor at 0)
            cur.execute(
                """
                UPDATE restauro_stock_level
                SET current_qty = GREATEST(0, current_qty - %s),
                    write_date = %s, last_updated = %s
                WHERE restaurant_id = %s AND ingredient_name = %s
                """,
                (body.quantity, now, now, body.restaurant_id, body.ingredient_name),
            )
            conn.commit()
    finally:
        conn.close()
    return {"id": waste_id, "status": "logged"}


# ── GET /api/inventory/reorder-forecast ──────────────────────────────────────


@router.get("/inventory/reorder-forecast")
def get_reorder_forecast(
    restaurant_id: int,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT ingredient_name, forecast_date, projected_stock,
                       projected_need, days_to_stockout,
                       suggested_order_qty, action_taken
                FROM restauro_reorder_forecast
                WHERE restaurant_id = %s
                ORDER BY days_to_stockout ASC, forecast_date
                """,
                (restaurant_id,),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    return [
        {
            "ingredient_name": r[0],
            "forecast_date": r[1].isoformat() if r[1] else None,
            "projected_stock": float(r[2]) if r[2] else 0.0,
            "projected_need": float(r[3]) if r[3] else 0.0,
            "days_to_stockout": float(r[4]) if r[4] else 0.0,
            "suggested_order_qty": float(r[5]) if r[5] else 0.0,
            "action_taken": r[6],
        }
        for r in rows
    ]


# ── POST /api/inventory/trigger-reorder-check ─────────────────────────────────


@router.post("/inventory/trigger-reorder-check")
def trigger_reorder_check(
    body: TriggerReorderBody,
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    task = reorder_run.delay(body.restaurant_id)
    return {"task_id": task.id, "status": "queued"}


# ── helpers ───────────────────────────────────────────────────────────────────


def _resolve_uid(cur, user_id: int) -> int:
    cur.execute("SELECT id FROM res_users WHERE id = %s", (user_id,))
    row = cur.fetchone()
    if not row:
        cur.execute("SELECT id FROM res_users ORDER BY id LIMIT 1")
        row = cur.fetchone()
    return row[0]
