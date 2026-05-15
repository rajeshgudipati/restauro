"""
Onboarding Engine — Build 12.

Guides a new user through:
  1. Create (or select) a chain
  2. Create a restaurant location linked to that chain
  3. Define meal periods (covers + service style per period)
  4. Auto-calculate serviceware / smallware requirements
  5. Confirm → mark onboarding complete

Endpoints
---------
GET  /api/onboarding/chains                         list chains
POST /api/onboarding/chains                         create chain
GET  /api/onboarding/chains/{chain_id}/restaurants  list restaurants in chain
POST /api/onboarding/restaurants                    create restaurant (linked to chain)
POST /api/onboarding/restaurants/{id}/meal-periods  save meal periods (replaces existing)
GET  /api/onboarding/restaurants/{id}/serviceware   calculate + return serviceware list
POST /api/onboarding/restaurants/{id}/confirm       mark onboarding complete
"""

import logging
import math
from datetime import UTC, datetime

import psycopg2
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from restauro_api import odoo_sync
from restauro_api.auth import require_role
from restauro_api.config import Settings, get_settings

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/onboarding", tags=["onboarding"])


def _conn(settings: Settings):
    return psycopg2.connect(settings.database_url)


# ── Request / Response schemas ────────────────────────────────────────────────

class ChainCreate(BaseModel):
    name: str
    chain_slug: str
    country: str | None = None
    plan: str = "starter"


class RestaurantCreate(BaseModel):
    chain_id: int | None = None
    name: str
    restaurant_slug: str
    address: str | None = None
    timezone: str = "America/New_York"
    seating_capacity: int = 0
    cuisine_type: str | None = None
    avg_covers_per_day: int = 0
    avg_covers_weekend: int = 0


class MealPeriodIn(BaseModel):
    name: str          # breakfast | brunch | lunch | dinner | continuous | late_night
    start_time: float  # 24h decimal, e.g. 11.5 = 11:30
    end_time: float
    avg_covers_weekday: int = 0
    avg_covers_weekend: int = 0
    service_style: str = "plated"  # plated | buffet | counter | takeout


class MealPeriodsSet(BaseModel):
    periods: list[MealPeriodIn]


# ── Helpers ───────────────────────────────────────────────────────────────────

def _now():
    return datetime.now(UTC)


def _calculate_serviceware(seating_capacity: int, periods: list[dict]) -> list[dict]:
    """
    Derive recommended serviceware quantities from seating capacity and meal periods.

    Rules:
    - Peak covers = max(avg_covers_weekday) across all active periods
    - Daily covers = sum(avg_covers_weekday) across all active periods
    - Service style drives multipliers (plated is most intensive)
    """
    if not periods:
        return []

    peak_covers = max((p["avg_covers_weekday"] for p in periods), default=0)
    daily_covers = sum(p["avg_covers_weekday"] for p in periods)
    cap = max(seating_capacity, peak_covers, 1)

    has_plated = any(p["service_style"] == "plated" for p in periods)
    has_buffet = any(p["service_style"] == "buffet" for p in periods)
    has_disposable = any(p["service_style"] in ("counter", "takeout") for p in periods)

    items: list[dict] = []

    if has_plated:
        # Plates cycle through 3 rounds simultaneously (on table / bused / washing)
        items += [
            {
                "item_name": "Dinner Plates (10–11\")",
                "item_category": "smallware",
                "is_reusable": True,
                "quantity_recommended": cap * 3,
                "quantity_minimum": cap * 2,
                "par_level": cap,
                "unit": "units",
                "calculation_basis": f"3× seating capacity ({cap}) for table/bus/dish cycle",
            },
            {
                "item_name": "Salad / Appetizer Plates (7–9\")",
                "item_category": "smallware",
                "is_reusable": True,
                "quantity_recommended": cap * 2,
                "quantity_minimum": cap,
                "par_level": cap,
                "unit": "units",
                "calculation_basis": f"2× seating capacity ({cap})",
            },
            {
                "item_name": "Bread / Dessert Plates (6–7\")",
                "item_category": "smallware",
                "is_reusable": True,
                "quantity_recommended": math.ceil(cap * 1.5),
                "quantity_minimum": cap,
                "par_level": cap,
                "unit": "units",
                "calculation_basis": f"1.5× seating capacity ({cap}), rounded up",
            },
            {
                "item_name": "Soup Bowls",
                "item_category": "smallware",
                "is_reusable": True,
                "quantity_recommended": cap * 2,
                "quantity_minimum": cap,
                "par_level": cap,
                "unit": "units",
                "calculation_basis": f"2× seating capacity ({cap})",
            },
            {
                "item_name": "Dinner Forks",
                "item_category": "flatware",
                "is_reusable": True,
                "quantity_recommended": cap * 3,
                "quantity_minimum": cap * 2,
                "par_level": cap,
                "unit": "units",
                "calculation_basis": f"3× seating capacity ({cap}): table + polishing reserve + wash cycle",
            },
            {
                "item_name": "Salad Forks",
                "item_category": "flatware",
                "is_reusable": True,
                "quantity_recommended": cap * 2,
                "quantity_minimum": cap,
                "par_level": cap,
                "unit": "units",
                "calculation_basis": f"2× seating capacity ({cap})",
            },
            {
                "item_name": "Dinner Knives",
                "item_category": "flatware",
                "is_reusable": True,
                "quantity_recommended": cap * 3,
                "quantity_minimum": cap * 2,
                "par_level": cap,
                "unit": "units",
                "calculation_basis": f"3× seating capacity ({cap})",
            },
            {
                "item_name": "Soup Spoons",
                "item_category": "flatware",
                "is_reusable": True,
                "quantity_recommended": cap * 2,
                "quantity_minimum": cap,
                "par_level": cap,
                "unit": "units",
                "calculation_basis": f"2× seating capacity ({cap})",
            },
            {
                "item_name": "Teaspoons",
                "item_category": "flatware",
                "is_reusable": True,
                "quantity_recommended": cap * 3,
                "quantity_minimum": cap * 2,
                "par_level": cap,
                "unit": "units",
                "calculation_basis": f"3× seating capacity ({cap}) — coffee service drives high rotation",
            },
            {
                "item_name": "Water Glasses",
                "item_category": "glassware",
                "is_reusable": True,
                "quantity_recommended": cap * 3,
                "quantity_minimum": cap * 2,
                "par_level": cap,
                "unit": "units",
                "calculation_basis": f"3× seating capacity ({cap})",
            },
            {
                "item_name": "Wine Glasses (all-purpose)",
                "item_category": "glassware",
                "is_reusable": True,
                "quantity_recommended": cap * 2,
                "quantity_minimum": cap,
                "par_level": cap,
                "unit": "units",
                "calculation_basis": f"2× seating capacity ({cap}); add specialty glasses if full wine program",
            },
            {
                "item_name": "Coffee / Tea Cups",
                "item_category": "smallware",
                "is_reusable": True,
                "quantity_recommended": cap * 2,
                "quantity_minimum": cap,
                "par_level": cap,
                "unit": "units",
                "calculation_basis": f"2× seating capacity ({cap})",
            },
            {
                "item_name": "Cloth Napkins",
                "item_category": "linen",
                "is_reusable": True,
                "quantity_recommended": daily_covers * 5,
                "quantity_minimum": daily_covers * 3,
                "par_level": daily_covers * 2,
                "unit": "units",
                "calculation_basis": (
                    f"5× daily covers ({daily_covers}) — accounts for turns, "
                    "linen service pickup cycle, and soiled reserve"
                ),
            },
        ]
        # Tablecloths based on number of tables (approx 4 seats each)
        tables = max(math.ceil(cap / 4), 1)
        items.append({
            "item_name": "Tablecloths",
            "item_category": "linen",
            "is_reusable": True,
            "quantity_recommended": tables * 3,
            "quantity_minimum": tables * 2,
            "par_level": tables,
            "unit": "units",
            "calculation_basis": (
                f"3× number of tables (≈{tables} at 4 seats each) — "
                "in use, soiled, and laundry cycle"
            ),
        })

    if has_buffet:
        items += [
            {
                "item_name": "Buffet Dinner Plates (large)",
                "item_category": "smallware",
                "is_reusable": True,
                "quantity_recommended": daily_covers * 2,
                "quantity_minimum": daily_covers,
                "par_level": peak_covers,
                "unit": "units",
                "calculation_basis": f"2× daily covers ({daily_covers}) for high turnover at buffet",
            },
            {
                "item_name": "Buffet Bowls / Pasta Bowls",
                "item_category": "smallware",
                "is_reusable": True,
                "quantity_recommended": daily_covers,
                "quantity_minimum": peak_covers,
                "par_level": peak_covers,
                "unit": "units",
                "calculation_basis": f"1× daily covers ({daily_covers})",
            },
        ]

    if has_disposable:
        items += [
            {
                "item_name": "Paper Napkins",
                "item_category": "disposable",
                "is_reusable": False,
                "quantity_recommended": daily_covers * 3,
                "quantity_minimum": daily_covers * 2,
                "par_level": daily_covers,
                "unit": "per day",
                "calculation_basis": f"3 napkins per cover × {daily_covers} daily covers",
            },
            {
                "item_name": "To-Go Containers (clamshell)",
                "item_category": "disposable",
                "is_reusable": False,
                "quantity_recommended": daily_covers,
                "quantity_minimum": math.ceil(daily_covers * 0.5),
                "par_level": math.ceil(daily_covers * 0.5),
                "unit": "per day",
                "calculation_basis": f"1 per takeout/counter cover; estimate at {daily_covers} per day",
            },
            {
                "item_name": "Disposable Cutlery Sets",
                "item_category": "disposable",
                "is_reusable": False,
                "quantity_recommended": daily_covers,
                "quantity_minimum": math.ceil(daily_covers * 0.5),
                "par_level": math.ceil(daily_covers * 0.5),
                "unit": "per day",
                "calculation_basis": "1 set per cover for counter/takeout service",
            },
        ]

    return items


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("/chains")
def list_chains(
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT c.id, c.name, c.chain_slug, c.plan,
                       COUNT(r.id) AS restaurant_count
                FROM restauro_chain c
                LEFT JOIN restauro_restaurant r ON r.chain_id = c.id
                GROUP BY c.id
                ORDER BY c.name
            """)
            rows = cur.fetchall()
    finally:
        conn.close()
    return {
        "chains": [
            {
                "id": r[0],
                "name": r[1],
                "chain_slug": r[2],
                "plan": r[3],
                "restaurant_count": r[4],
            }
            for r in rows
        ]
    }


@router.post("/chains", status_code=201)
def create_chain(
    body: ChainCreate,
    user: dict = Depends(require_role("owner")),
    settings: Settings = Depends(get_settings),
):
    if " " in body.chain_slug:
        raise HTTPException(status_code=422, detail="chain_slug must not contain spaces")
    now = _now()

    # Odoo-first: creates record via ORM so it appears in Odoo backend immediately
    chain_id = odoo_sync.create_chain(settings, {
        "name": body.name,
        "chain_slug": body.chain_slug,
        "subdomain": body.chain_slug,
        "plan": body.plan,
    })

    if chain_id:
        log.info("onboarding: chain %d created via Odoo", chain_id)
        return {"id": chain_id, "name": body.name, "chain_slug": body.chain_slug}

    # SQL fallback (Odoo unavailable)
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO restauro_chain
                    (name, chain_slug, plan, active,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s, %s, %s, TRUE, %s, %s, %s, %s)
                RETURNING id
            """, (
                body.name, body.chain_slug, body.plan,
                1, now, 1, now,
            ))
            chain_id = cur.fetchone()[0]
        conn.commit()
    except Exception as exc:
        conn.rollback()
        if "unique" in str(exc).lower():
            raise HTTPException(status_code=409, detail="chain_slug already exists")
        raise
    finally:
        conn.close()
    return {"id": chain_id, "name": body.name, "chain_slug": body.chain_slug}


def _chain_odoo_creds(settings: Settings, chain_id: int) -> tuple[str, str, str] | None:
    """Return (odoo_db, admin_login, admin_password) for a chain, or None."""
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT odoo_db, odoo_admin_login, odoo_admin_password "
                "FROM restauro_chain WHERE id = %s",
                (chain_id,),
            )
            row = cur.fetchone()
            if row and row[0]:
                return row[0], row[1], row[2]
    except Exception:
        pass
    finally:
        conn.close()
    return None


@router.post("/restaurants", status_code=201)
def create_restaurant(
    body: RestaurantCreate,
    user: dict = Depends(require_role("owner")),
    settings: Settings = Depends(get_settings),
):
    if " " in body.restaurant_slug:
        raise HTTPException(status_code=422, detail="restaurant_slug must not contain spaces")
    now = _now()

    # Route to the chain's isolated Odoo tenant (if provisioned)
    chain_id = body.chain_id or user.get("chain_id")
    creds = _chain_odoo_creds(settings, chain_id) if chain_id else None
    if creds:
        odoo_db, admin_login, admin_password = creds
        restaurant_id = odoo_sync.create_restaurant(
            settings,
            {
                "name": body.name,
                "restaurant_slug": body.restaurant_slug,
                "address": body.address or "",
                "timezone": body.timezone,
                "seating_capacity": body.seating_capacity,
                "chain_id": body.chain_id,
                "onboarding_status": "draft",
            },
            odoo_db=odoo_db,
            admin_login=admin_login,
            admin_password=admin_password,
        )
        if restaurant_id:
            log.info("onboarding: restaurant %d created in tenant %s", restaurant_id, odoo_db)
            return {"id": restaurant_id, "name": body.name, "restaurant_slug": body.restaurant_slug}

    # SQL fallback (Odoo unavailable)
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute("ALTER TABLE restauro_restaurant ADD COLUMN IF NOT EXISTS chain_id INTEGER")
            cur.execute("ALTER TABLE restauro_restaurant ADD COLUMN IF NOT EXISTS cuisine_type VARCHAR")
            cur.execute("ALTER TABLE restauro_restaurant ADD COLUMN IF NOT EXISTS onboarding_status VARCHAR DEFAULT 'draft'")
            cur.execute("""
                INSERT INTO restauro_restaurant
                    (name, restaurant_slug, address, timezone,
                     seating_capacity, avg_covers_per_day, avg_covers_weekend,
                     chain_id, cuisine_type, onboarding_status, active,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'draft', TRUE, %s, %s, %s, %s)
                RETURNING id
            """, (
                body.name, body.restaurant_slug, body.address, body.timezone,
                body.seating_capacity, body.avg_covers_per_day, body.avg_covers_weekend,
                body.chain_id, body.cuisine_type,
                1, now, 1, now,
            ))
            restaurant_id = cur.fetchone()[0]
        conn.commit()
    except Exception as exc:
        conn.rollback()
        if "unique" in str(exc).lower():
            raise HTTPException(status_code=409, detail="restaurant_slug already exists")
        raise
    finally:
        conn.close()
    return {"id": restaurant_id, "name": body.name, "restaurant_slug": body.restaurant_slug}


@router.post("/restaurants/{restaurant_id}/meal-periods", status_code=200)
def set_meal_periods(
    restaurant_id: int,
    body: MealPeriodsSet,
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    now = _now()
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            # Ensure table exists
            cur.execute("""
                CREATE TABLE IF NOT EXISTS restauro_meal_period (
                    id                   SERIAL PRIMARY KEY,
                    restaurant_id        INTEGER NOT NULL,
                    name                 VARCHAR NOT NULL,
                    start_time           NUMERIC(6,3) DEFAULT 0,
                    end_time             NUMERIC(6,3) DEFAULT 0,
                    avg_covers_weekday   INTEGER DEFAULT 0,
                    avg_covers_weekend   INTEGER DEFAULT 0,
                    service_style        VARCHAR DEFAULT 'plated',
                    is_active            BOOLEAN DEFAULT TRUE,
                    create_uid           INTEGER,
                    create_date          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                    write_uid            INTEGER,
                    write_date           TIMESTAMP WITH TIME ZONE
                )
            """)
            # Replace all periods for this restaurant
            cur.execute(
                "DELETE FROM restauro_meal_period WHERE restaurant_id = %s",
                (restaurant_id,),
            )
            for p in body.periods:
                cur.execute("""
                    INSERT INTO restauro_meal_period
                        (restaurant_id, name, start_time, end_time,
                         avg_covers_weekday, avg_covers_weekend, service_style, is_active,
                         create_uid, create_date, write_uid, write_date)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE, %s, %s, %s, %s)
                """, (
                    restaurant_id, p.name, p.start_time, p.end_time,
                    p.avg_covers_weekday, p.avg_covers_weekend, p.service_style,
                    1, now, 1, now,
                ))
            # Update restaurant avg_covers from sum of periods
            total_weekday = sum(p.avg_covers_weekday for p in body.periods)
            total_weekend = sum(p.avg_covers_weekend for p in body.periods)
            cur.execute("""
                UPDATE restauro_restaurant
                SET avg_covers_per_day = %s,
                    avg_covers_weekend = %s,
                    onboarding_status = 'meal_periods',
                    write_uid = %s, write_date = %s
                WHERE id = %s
            """, (total_weekday, total_weekend, 1, now, restaurant_id))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return {"saved": len(body.periods)}


@router.get("/restaurants/{restaurant_id}/serviceware")
def get_serviceware(
    restaurant_id: int,
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT seating_capacity FROM restauro_restaurant WHERE id = %s",
                (restaurant_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Restaurant not found")
            seating_capacity = row[0] or 0

            # Try to load stored meal periods
            cur.execute("SELECT to_regclass('public.restauro_meal_period')")
            table_exists = cur.fetchone()[0] is not None
            periods: list[dict] = []
            if table_exists:
                cur.execute("""
                    SELECT name, avg_covers_weekday, avg_covers_weekend, service_style
                    FROM restauro_meal_period
                    WHERE restaurant_id = %s AND is_active = TRUE
                """, (restaurant_id,))
                periods = [
                    {
                        "name": r[0],
                        "avg_covers_weekday": r[1],
                        "avg_covers_weekend": r[2],
                        "service_style": r[3],
                    }
                    for r in cur.fetchall()
                ]

            # Fallback: default to a single plated dinner period using seating_capacity
            if not periods:
                periods = [{
                    "name": "dinner",
                    "avg_covers_weekday": seating_capacity,
                    "avg_covers_weekend": seating_capacity,
                    "service_style": "plated",
                }]

    finally:
        conn.close()

    items = _calculate_serviceware(seating_capacity, periods)
    return {"restaurant_id": restaurant_id, "serviceware": items}


@router.post("/restaurants/{restaurant_id}/serviceware/confirm", status_code=200)
def confirm_serviceware(
    restaurant_id: int,
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    """
    Persist the calculated serviceware list to restauro_serviceware_requirement
    and advance onboarding_status to 'serviceware'.
    """
    # Re-use GET to compute items
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT seating_capacity FROM restauro_restaurant WHERE id = %s",
                (restaurant_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Restaurant not found")
            seating_capacity = row[0] or 0

            cur.execute("SELECT to_regclass('public.restauro_meal_period')")
            table_exists = cur.fetchone()[0] is not None
            periods: list[dict] = []
            if table_exists:
                cur.execute("""
                    SELECT name, avg_covers_weekday, avg_covers_weekend, service_style
                    FROM restauro_meal_period
                    WHERE restaurant_id = %s AND is_active = TRUE
                """, (restaurant_id,))
                periods = [
                    {
                        "name": r[0],
                        "avg_covers_weekday": r[1],
                        "avg_covers_weekend": r[2],
                        "service_style": r[3],
                    }
                    for r in cur.fetchall()
                ]
            if not periods:
                periods = [{
                    "name": "dinner",
                    "avg_covers_weekday": seating_capacity,
                    "avg_covers_weekend": seating_capacity,
                    "service_style": "plated",
                }]

            items = _calculate_serviceware(seating_capacity, periods)
            now = _now()

            # Ensure target table exists
            cur.execute("""
                CREATE TABLE IF NOT EXISTS restauro_serviceware_requirement (
                    id                   SERIAL PRIMARY KEY,
                    restaurant_id        INTEGER NOT NULL,
                    item_name            VARCHAR NOT NULL,
                    item_category        VARCHAR NOT NULL,
                    is_reusable          BOOLEAN DEFAULT TRUE,
                    quantity_recommended INTEGER DEFAULT 0,
                    quantity_minimum     INTEGER DEFAULT 0,
                    par_level            INTEGER DEFAULT 0,
                    unit                 VARCHAR DEFAULT 'units',
                    calculation_basis    TEXT,
                    confirmed            BOOLEAN DEFAULT FALSE,
                    confirmed_at         TIMESTAMP WITH TIME ZONE,
                    confirmed_by         INTEGER,
                    create_uid           INTEGER,
                    create_date          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                    write_uid            INTEGER,
                    write_date           TIMESTAMP WITH TIME ZONE
                )
            """)

            # Replace any existing calculated requirements
            cur.execute(
                "DELETE FROM restauro_serviceware_requirement WHERE restaurant_id = %s",
                (restaurant_id,),
            )
            for item in items:
                cur.execute("""
                    INSERT INTO restauro_serviceware_requirement
                        (restaurant_id, item_name, item_category, is_reusable,
                         quantity_recommended, quantity_minimum, par_level, unit,
                         calculation_basis, confirmed,
                         create_uid, create_date, write_uid, write_date)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,FALSE,%s,%s,%s,%s)
                """, (
                    restaurant_id,
                    item["item_name"], item["item_category"], item["is_reusable"],
                    item["quantity_recommended"], item["quantity_minimum"],
                    item["par_level"], item["unit"],
                    item["calculation_basis"],
                    1, now, 1, now,
                ))

            cur.execute("""
                UPDATE restauro_restaurant
                SET onboarding_status = 'serviceware',
                    write_uid = %s, write_date = %s
                WHERE id = %s
            """, (1, now, restaurant_id))

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    return {"saved": len(items)}


@router.post("/restaurants/{restaurant_id}/confirm", status_code=200)
def confirm_onboarding(
    restaurant_id: int,
    user: dict = Depends(require_role("owner")),
    settings: Settings = Depends(get_settings),
):
    now = _now()
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE restauro_restaurant
                SET onboarding_status = 'complete',
                    write_uid = %s, write_date = %s
                WHERE id = %s
                RETURNING id, name, restaurant_slug
            """, (1, now, restaurant_id))
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Restaurant not found")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return {"id": row[0], "name": row[1], "slug": row[2], "status": "complete"}
