"""
Restaurants — Build 7 / 13.

GET /api/restaurants   — list restaurants the caller can access (chain-scoped)
GET /api/chain         — current chain details + plan limits
"""

import psycopg2
from fastapi import APIRouter, Depends

from restauro_api.auth import get_current_user
from restauro_api.config import Settings, get_settings

router = APIRouter(prefix="/api", tags=["restaurants"])

PLAN_LIMITS: dict[str, int | None] = {
    "starter": 1,
    "pro": 5,
    "enterprise": None,
}


def _conn(settings: Settings):
    return psycopg2.connect(settings.database_url)


@router.get("/restaurants")
def list_restaurants(
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    chain_id: int | None = user.get("chain_id")
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            # Add new columns if they don't exist yet (migration guard)
            for stmt in [
                "ALTER TABLE restauro_restaurant ADD COLUMN IF NOT EXISTS address TEXT",
                "ALTER TABLE restauro_restaurant ADD COLUMN IF NOT EXISTS seating_capacity INTEGER DEFAULT 0",
                "ALTER TABLE restauro_restaurant ADD COLUMN IF NOT EXISTS onboarding_status VARCHAR DEFAULT 'draft'",
                "ALTER TABLE restauro_restaurant ADD COLUMN IF NOT EXISTS chain_id INTEGER",
            ]:
                cur.execute(stmt)
            conn.commit()

            if chain_id:
                cur.execute(
                    """
                    SELECT id, name, restaurant_slug, timezone,
                           COALESCE(tax_rate, 0),
                           COALESCE(address, ''),
                           COALESCE(seating_capacity, 0),
                           COALESCE(onboarding_status, 'draft')
                    FROM restauro_restaurant
                    WHERE chain_id = %s
                    ORDER BY id
                    """,
                    (chain_id,),
                )
            else:
                cur.execute(
                    """
                    SELECT id, name, restaurant_slug, timezone,
                           COALESCE(tax_rate, 0),
                           COALESCE(address, ''),
                           COALESCE(seating_capacity, 0),
                           COALESCE(onboarding_status, 'draft')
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
                "address": r[5],
                "seating_capacity": r[6],
                "onboarding_status": r[7],
            }
            for r in rows
        ]
    }


@router.get("/chain")
def get_chain(
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    """Return the current user's chain details and plan limits."""
    chain_id: int | None = user.get("chain_id")
    if not chain_id:
        return {"chain": None}

    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            # Ensure columns exist
            for stmt in [
                "ALTER TABLE restauro_chain ADD COLUMN IF NOT EXISTS subdomain VARCHAR",
                "ALTER TABLE restauro_chain ADD COLUMN IF NOT EXISTS industry_category VARCHAR",
            ]:
                cur.execute(stmt)
            conn.commit()

            cur.execute(
                """
                SELECT id, name, chain_slug, COALESCE(subdomain, chain_slug),
                       COALESCE(plan, 'starter'), COALESCE(industry_category, ''),
                       logo_url
                FROM restauro_chain
                WHERE id = %s
                """,
                (chain_id,),
            )
            row = cur.fetchone()

            # Count current locations
            cur.execute(
                "SELECT COUNT(*) FROM restauro_restaurant WHERE chain_id = %s",
                (chain_id,),
            )
            location_count = cur.fetchone()[0]
    finally:
        conn.close()

    if not row:
        return {"chain": None}

    plan = row[4]
    limit = PLAN_LIMITS.get(plan)
    return {
        "chain": {
            "id": row[0],
            "name": row[1],
            "chain_slug": row[2],
            "subdomain": row[3],
            "plan": plan,
            "industry_category": row[5],
            "logo_url": row[6],
            "location_count": location_count,
            "location_limit": limit,
            "can_add_location": limit is None or location_count < limit,
        }
    }
