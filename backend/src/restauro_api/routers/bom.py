"""
BOM (Bill of Materials) API — Build 3.

POST /api/bom/{version_id}/extract          — trigger BOM extraction
GET  /api/bom/{version_id}                  — full BOM with confirmation state
POST /api/bom/lines/{id}/confirm            — chef confirms a line
PUT  /api/bom/lines/{id}                    — chef adjusts qty / unit
DELETE /api/bom/lines/{id}                  — chef rejects / removes a line
POST /api/bom/{version_id}/confirm-all-high-confidence
GET  /api/menu-items/{id}/cost              — food cost breakdown
"""

from datetime import UTC, datetime

import psycopg2
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from restauro_api.auth import get_current_user, require_role
from restauro_api.config import Settings, get_settings

router = APIRouter(prefix="/api", tags=["bom"])

HIGH_CONFIDENCE_THRESHOLD = 0.85


def _conn(settings: Settings):
    return psycopg2.connect(settings.database_url)


# ── POST /api/bom/{version_id}/extract ────────────────────────────────────────


@router.post("/bom/{version_id}/extract", status_code=status.HTTP_202_ACCEPTED)
def trigger_bom_extraction(
    version_id: int,
    user: dict = Depends(require_role("owner", "manager", "chef")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id FROM restauro_menu_version WHERE id = %s",
                (version_id,),
            )
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Menu version not found")

            cur.execute("SELECT id FROM res_users WHERE id = %s", (user["user_id"],))
            uid = cur.fetchone()
            if not uid:
                cur.execute("SELECT id FROM res_users ORDER BY id LIMIT 1")
                uid = cur.fetchone()
            uid = uid[0]

            now = datetime.now(UTC)
            cur.execute(
                """
                INSERT INTO restauro_bom_extraction_run
                    (menu_version_id, triggered_by, started_at, status,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s, %s, %s, 'running', %s, %s, %s, %s)
                RETURNING id
                """,
                (version_id, uid, now, uid, now, uid, now),
            )
            run_id = cur.fetchone()[0]
            conn.commit()
    finally:
        conn.close()

    from restauro_api.agents.bom_extractor import extract_bom  # noqa: PLC0415

    task = extract_bom.delay(version_id, run_id)

    return {
        "menu_version_id": version_id,
        "run_id": run_id,
        "task_id": task.id,
        "status": "running",
    }


# ── GET /api/bom/{version_id} ─────────────────────────────────────────────────


@router.get("/bom/{version_id}")
def get_bom(
    version_id: int,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id FROM restauro_menu_version WHERE id = %s",
                (version_id,),
            )
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Menu version not found")

            cur.execute(
                """
                SELECT
                    bl.id, bl.menu_item_id, mi.name AS item_name,
                    bl.ingredient_name, bl.quantity_per_portion,
                    bl.unit, bl.wastage_factor, bl.net_quantity_per_portion,
                    bl.ai_confidence, bl.chef_confirmed, bl.confirmed_at
                FROM restauro_menu_bom_line bl
                JOIN restauro_menu_item mi ON mi.id = bl.menu_item_id
                WHERE bl.menu_version_id = %s
                ORDER BY bl.menu_item_id, bl.id
                """,
                (version_id,),
            )
            rows = cur.fetchall()

            # Get latest run status
            cur.execute(
                """
                SELECT status, total_items, confirmed_count, completed_at
                FROM restauro_bom_extraction_run
                WHERE menu_version_id = %s
                ORDER BY started_at DESC LIMIT 1
                """,
                (version_id,),
            )
            run = cur.fetchone()
    finally:
        conn.close()

    lines = [
        {
            "id": r[0],
            "menu_item_id": r[1],
            "item_name": r[2],
            "ingredient_name": r[3],
            "quantity_per_portion": r[4],
            "unit": r[5],
            "wastage_factor": r[6],
            "net_quantity_per_portion": r[7],
            "ai_confidence": r[8],
            "chef_confirmed": r[9],
            "confirmed_at": r[10].isoformat() if r[10] else None,
        }
        for r in rows
    ]

    total = len(lines)
    confirmed = sum(1 for ln in lines if ln["chef_confirmed"])
    high_confidence_pending = sum(
        1
        for ln in lines
        if not ln["chef_confirmed"] and ln["ai_confidence"] >= HIGH_CONFIDENCE_THRESHOLD
    )

    return {
        "menu_version_id": version_id,
        "extraction_status": run[0] if run else "not_started",
        "total_lines": total,
        "confirmed_lines": confirmed,
        "high_confidence_pending": high_confidence_pending,
        "lines": lines,
    }


# ── POST /api/bom/lines/{id}/confirm ─────────────────────────────────────────


@router.post("/bom/lines/{line_id}/confirm")
def confirm_bom_line(
    line_id: int,
    user: dict = Depends(require_role("owner", "manager", "chef")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id FROM restauro_menu_bom_line WHERE id = %s", (line_id,)
            )
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="BOM line not found")

            cur.execute("SELECT id FROM res_users WHERE id = %s", (user["user_id"],))
            uid = cur.fetchone()
            if not uid:
                cur.execute("SELECT id FROM res_users ORDER BY id LIMIT 1")
                uid = cur.fetchone()
            uid = uid[0]

            now = datetime.now(UTC)
            cur.execute(
                """
                UPDATE restauro_menu_bom_line
                SET chef_confirmed = true, confirmed_by = %s,
                    confirmed_at = %s, write_date = %s
                WHERE id = %s
                """,
                (uid, now, now, line_id),
            )
            conn.commit()
    finally:
        conn.close()

    return {"line_id": line_id, "chef_confirmed": True}


# ── PUT /api/bom/lines/{id} ───────────────────────────────────────────────────


class BomLineUpdate(BaseModel):
    ingredient_name: str | None = None
    quantity_per_portion: float | None = None
    unit: str | None = None
    wastage_factor: float | None = None


@router.put("/bom/lines/{line_id}")
def update_bom_line(
    line_id: int,
    body: BomLineUpdate,
    user: dict = Depends(require_role("owner", "manager", "chef")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT ingredient_name, quantity_per_portion, unit, wastage_factor
                FROM restauro_menu_bom_line WHERE id = %s
                """,
                (line_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="BOM line not found")

            from restauro_api.agents.unit_normalizer import (
                normalize_unit,  # noqa: PLC0415
            )

            name = body.ingredient_name or row[0]
            qty = (
                body.quantity_per_portion
                if body.quantity_per_portion is not None
                else row[1]
            )
            unit = normalize_unit(body.unit) if body.unit else row[2]
            wastage = (
                body.wastage_factor
                if body.wastage_factor is not None
                else float(row[3])
            )
            net_qty = qty * wastage

            now = datetime.now(UTC)
            cur.execute(
                """
                UPDATE restauro_menu_bom_line
                SET ingredient_name = %s, quantity_per_portion = %s,
                    unit = %s, wastage_factor = %s, net_quantity_per_portion = %s,
                    chef_confirmed = true, write_date = %s
                WHERE id = %s
                """,
                (name, qty, unit, wastage, net_qty, now, line_id),
            )
            conn.commit()
    finally:
        conn.close()

    return {
        "line_id": line_id,
        "ingredient_name": name,
        "quantity_per_portion": qty,
        "unit": unit,
        "wastage_factor": wastage,
        "net_quantity_per_portion": net_qty,
        "chef_confirmed": True,
    }


# ── DELETE /api/bom/lines/{id} ────────────────────────────────────────────────


@router.delete("/bom/lines/{line_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_bom_line(
    line_id: int,
    user: dict = Depends(require_role("owner", "manager", "chef")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id FROM restauro_menu_bom_line WHERE id = %s", (line_id,)
            )
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="BOM line not found")
            cur.execute("DELETE FROM restauro_menu_bom_line WHERE id = %s", (line_id,))
            conn.commit()
    finally:
        conn.close()


# ── POST /api/bom/{version_id}/confirm-all-high-confidence ───────────────────


@router.post("/bom/{version_id}/confirm-all-high-confidence")
def confirm_all_high_confidence(
    version_id: int,
    user: dict = Depends(require_role("owner", "manager", "chef")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM res_users WHERE id = %s", (user["user_id"],))
            uid = cur.fetchone()
            if not uid:
                cur.execute("SELECT id FROM res_users ORDER BY id LIMIT 1")
                uid = cur.fetchone()
            uid = uid[0]

            now = datetime.now(UTC)
            cur.execute(
                """
                UPDATE restauro_menu_bom_line
                SET chef_confirmed = true, confirmed_by = %s,
                    confirmed_at = %s, write_date = %s
                WHERE menu_version_id = %s
                  AND chef_confirmed = false
                  AND ai_confidence >= %s
                """,
                (uid, now, now, version_id, HIGH_CONFIDENCE_THRESHOLD),
            )
            count = cur.rowcount
            conn.commit()
    finally:
        conn.close()

    return {"confirmed_count": count}


# ── GET /api/menu-items/{id}/cost ─────────────────────────────────────────────


@router.get("/menu-items/{item_id}/cost")
def get_menu_item_cost(
    item_id: int,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, name, price FROM restauro_menu_item WHERE id = %s",
                (item_id,),
            )
            item = cur.fetchone()
            if not item:
                raise HTTPException(status_code=404, detail="Menu item not found")

            cur.execute(
                """
                SELECT bl.id, bl.ingredient_name,
                       bl.net_quantity_per_portion, bl.unit,
                       COALESCE(pt.standard_price, 0) AS unit_price,
                       bl.chef_confirmed
                FROM restauro_menu_bom_line bl
                LEFT JOIN product_product pp ON pp.id = bl.product_id
                LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
                WHERE bl.menu_item_id = %s
                ORDER BY bl.id
                """,
                (item_id,),
            )
            lines = cur.fetchall()
    finally:
        conn.close()

    selling_price = float(item[2]) if item[2] is not None else 0.0
    bom_lines = []
    total_cost = 0.0

    for row in lines:
        net_qty = float(row[2])
        unit_price = float(row[4])
        line_cost = net_qty * unit_price
        total_cost += line_cost
        bom_lines.append(
            {
                "line_id": row[0],
                "ingredient_name": row[1],
                "net_quantity_per_portion": net_qty,
                "unit": row[3],
                "unit_price": unit_price,
                "line_cost": round(line_cost, 4),
                "chef_confirmed": row[5],
            }
        )

    food_cost_pct = (
        round(total_cost / selling_price * 100, 2) if selling_price > 0 else None
    )
    above_target = food_cost_pct is not None and food_cost_pct > 30.0

    return {
        "item_id": item_id,
        "item_name": item[1],
        "selling_price": selling_price,
        "total_food_cost": round(total_cost, 4),
        "food_cost_pct": food_cost_pct,
        "above_target": above_target,
        "bom_lines": bom_lines,
    }


# ── GET /api/bom/{version_id}/run-status ─────────────────────────────────────


@router.get("/bom/{version_id}/run-status")
def get_run_status(
    version_id: int,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, status, total_items, confirmed_count,
                       started_at, completed_at, failure_reason
                FROM restauro_bom_extraction_run
                WHERE menu_version_id = %s
                ORDER BY started_at DESC LIMIT 1
                """,
                (version_id,),
            )
            row = cur.fetchone()
    finally:
        conn.close()

    if not row:
        return {"menu_version_id": version_id, "status": "not_started"}

    return {
        "menu_version_id": version_id,
        "run_id": row[0],
        "status": row[1],
        "total_items": row[2],
        "confirmed_count": row[3],
        "started_at": row[4].isoformat() if row[4] else None,
        "completed_at": row[5].isoformat() if row[5] else None,
        "failure_reason": row[6],
    }
