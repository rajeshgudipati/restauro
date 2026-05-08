"""
Restaurants — Build 7.

GET /api/restaurants   — list restaurants the caller can access
"""

import psycopg2
from fastapi import APIRouter, Depends

from restauro_api.auth import get_current_user
from restauro_api.config import Settings, get_settings

router = APIRouter(prefix="/api", tags=["restaurants"])


def _conn(settings: Settings):
    return psycopg2.connect(settings.database_url)


@router.get("/restaurants")
def list_restaurants(
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, name, restaurant_slug, timezone,
                       COALESCE(tax_rate, 0)
                FROM restauro_restaurant
                ORDER BY id
                """
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    return {
        "restaurants": [
            {
                "id": r[0],
                "name": r[1],
                "slug": r[2],
                "timezone": r[3],
                "tax_rate": float(r[4]),
            }
            for r in rows
        ]
    }
