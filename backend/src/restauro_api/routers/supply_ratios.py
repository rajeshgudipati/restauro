"""
Supply Ratios — Build 1 (retrofitted with API endpoints).

GET    /api/supply-products                              — catalog of supply items
GET    /api/restaurants/{restaurant_id}/supply-ratios   — list ratios for a restaurant
POST   /api/restaurants/{restaurant_id}/supply-ratios   — create a ratio
PUT    /api/restaurants/{restaurant_id}/supply-ratios/{ratio_id} — update
DELETE /api/restaurants/{restaurant_id}/supply-ratios/{ratio_id} — delete

FastAPI and Odoo share the same Postgres DB, so writes here are immediately
visible in Odoo — no XML-RPC sync is required.
"""

from datetime import UTC, datetime

import psycopg2
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from restauro_api.auth import get_current_user, require_role
from restauro_api.config import Settings, get_settings

router = APIRouter(prefix="/api", tags=["supply-ratios"])


def _conn(settings: Settings):
    return psycopg2.connect(settings.database_url)


def _resolve_uid(cur, user_id: int) -> int:
    cur.execute("SELECT id FROM res_users WHERE id = %s", (user_id,))
    row = cur.fetchone()
    if not row:
        cur.execute("SELECT id FROM res_users ORDER BY id LIMIT 1")
        row = cur.fetchone()
    return row[0]


# ── schemas ───────────────────────────────────────────────────────────────────


class SupplyRatioBody(BaseModel):
    product_id: int
    ratio_per_cover: float = 0.0
    ratio_per_order: float = 0.0
    buffer_pct: float = 10.0
    notes: str = ""


class SupplyRatioUpdate(BaseModel):
    ratio_per_cover: float | None = None
    ratio_per_order: float | None = None
    buffer_pct: float | None = None
    notes: str | None = None


# ── GET /api/supply-products ──────────────────────────────────────────────────


@router.get("/supply-products")
def list_supply_products(
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id,
                       COALESCE(name->>'en_US', name->>'en', name::text) AS name,
                       supply_subcategory,
                       storage_type
                FROM product_template
                WHERE is_supply = TRUE
                ORDER BY name->>'en_US'
                """
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    return [
        {
            "id": r[0],
            "name": r[1],
            "supply_subcategory": r[2],
            "storage_type": r[3],
        }
        for r in rows
    ]


# ── GET /api/restaurants/{restaurant_id}/supply-ratios ───────────────────────


@router.get("/restaurants/{restaurant_id}/supply-ratios")
def list_supply_ratios(
    restaurant_id: int,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT sr.id, sr.product_id,
                       COALESCE(pt.name->>'en_US', pt.name->>'en', pt.name::text) AS product_name,
                       sr.ratio_per_cover, sr.ratio_per_order,
                       sr.buffer_pct, sr.notes,
                       sr.write_date
                FROM restauro_supply_ratio sr
                JOIN product_template pt ON pt.id = sr.product_id
                WHERE sr.restaurant_id = %s
                ORDER BY pt.name->>'en_US'
                """,
                (restaurant_id,),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    return [
        {
            "id": r[0],
            "product_id": r[1],
            "product_name": r[2],
            "ratio_per_cover": float(r[3] or 0),
            "ratio_per_order": float(r[4] or 0),
            "buffer_pct": float(r[5] or 0),
            "notes": r[6] or "",
            "write_date": r[7].isoformat() if r[7] else None,
        }
        for r in rows
    ]


# ── POST /api/restaurants/{restaurant_id}/supply-ratios ──────────────────────


@router.post(
    "/restaurants/{restaurant_id}/supply-ratios",
    status_code=status.HTTP_201_CREATED,
)
def create_supply_ratio(
    restaurant_id: int,
    body: SupplyRatioBody,
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    now = datetime.now(UTC)
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            # Verify restaurant exists
            cur.execute(
                "SELECT id FROM restauro_restaurant WHERE id = %s", (restaurant_id,)
            )
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Restaurant not found")

            # Verify product is a supply item
            cur.execute(
                "SELECT id FROM product_template WHERE id = %s AND is_supply = TRUE",
                (body.product_id,),
            )
            if not cur.fetchone():
                raise HTTPException(
                    status_code=422,
                    detail=f"product_id {body.product_id} is not a supply product",
                )

            # Guard against duplicates
            cur.execute(
                "SELECT id FROM restauro_supply_ratio WHERE restaurant_id = %s AND product_id = %s",
                (restaurant_id, body.product_id),
            )
            if cur.fetchone():
                raise HTTPException(
                    status_code=409,
                    detail="A supply ratio for this product already exists on this restaurant",
                )

            uid = _resolve_uid(cur, user["user_id"])
            cur.execute(
                """
                INSERT INTO restauro_supply_ratio
                    (restaurant_id, product_id, ratio_per_cover, ratio_per_order,
                     buffer_pct, notes, create_uid, create_date, write_uid, write_date)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    restaurant_id,
                    body.product_id,
                    body.ratio_per_cover,
                    body.ratio_per_order,
                    body.buffer_pct,
                    body.notes,
                    uid, now, uid, now,
                ),
            )
            ratio_id = cur.fetchone()[0]
        conn.commit()
    finally:
        conn.close()

    return {"id": ratio_id, "restaurant_id": restaurant_id, **body.model_dump()}


# ── PUT /api/restaurants/{restaurant_id}/supply-ratios/{ratio_id} ─────────────


@router.put("/restaurants/{restaurant_id}/supply-ratios/{ratio_id}")
def update_supply_ratio(
    restaurant_id: int,
    ratio_id: int,
    body: SupplyRatioUpdate,
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    now = datetime.now(UTC)
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=422, detail="No fields to update")

    set_clause = ", ".join(f"{col} = %s" for col in updates)
    values = list(updates.values()) + [now, restaurant_id, ratio_id]

    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                UPDATE restauro_supply_ratio
                SET {set_clause}, write_date = %s
                WHERE restaurant_id = %s AND id = %s
                RETURNING id
                """,
                values,
            )
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Supply ratio not found")
        conn.commit()
    finally:
        conn.close()

    return {"id": ratio_id, "restaurant_id": restaurant_id, **updates}


# ── DELETE /api/restaurants/{restaurant_id}/supply-ratios/{ratio_id} ──────────


@router.delete(
    "/restaurants/{restaurant_id}/supply-ratios/{ratio_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_supply_ratio(
    restaurant_id: int,
    ratio_id: int,
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM restauro_supply_ratio WHERE restaurant_id = %s AND id = %s RETURNING id",
                (restaurant_id, ratio_id),
            )
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Supply ratio not found")
        conn.commit()
    finally:
        conn.close()
