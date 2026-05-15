"""
Public Signup — Build 13.

POST /api/auth/signup
  Creates: restauro_user + restauro_chain + restauro_restaurant in one transaction.
  Returns: JWT access + refresh tokens with chain_id and restaurant_id encoded.

This is the self-service onboarding path:
  /signup (web) → plan selection → wizard → POST here → JWT → /dashboard

Plan limits
-----------
starter    : 1 location
pro        : 5 locations
enterprise : unlimited

Password storage
----------------
Uses PBKDF2-HMAC-SHA256 (stdlib only, no extra dep).
login() in auth.py checks restauro_user FIRST, then falls back to Odoo.
"""

import hashlib
import logging
import re
import secrets
from datetime import UTC, datetime, timedelta

import psycopg2
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, field_validator

from restauro_api import auth as auth_lib
from restauro_api.config import Settings, get_settings
from restauro_api.tasks.tenant_provision import provision_odoo_tenant

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["signup"])

PLAN_LIMITS: dict[str, int | None] = {
    "starter": 1,
    "pro": 5,
    "enterprise": None,
}

PLAN_PRICES = {
    "starter": 149,
    "pro": 349,
    "enterprise": 0,
}


def _conn(s: Settings):
    return psycopg2.connect(s.database_url)


def _now():
    return datetime.now(UTC)


# ── Password helpers ──────────────────────────────────────────────────────────

def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000)
    return f"{salt}:{dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    parts = stored.split(":", 1)
    if len(parts) != 2:
        return False
    salt, dk_hex = parts
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000)
    return secrets.compare_digest(dk.hex(), dk_hex)


# ── Schema ────────────────────────────────────────────────────────────────────

class SignupRequest(BaseModel):
    # Plan
    plan: str = "starter"

    # Chain
    chain_name: str
    chain_slug: str
    industry_category: str = "fast_casual"
    currency: str = "USD"
    seed_demo: bool = False

    # First location (defaults to chain name for single-location operators)
    location_name: str = ""
    restaurant_slug: str = ""
    address: str = ""
    timezone: str = "America/New_York"
    seating_capacity: int = 40

    # Owner account
    owner_name: str
    owner_email: str
    owner_password: str

    @field_validator("plan")
    @classmethod
    def valid_plan(cls, v: str) -> str:
        if v not in PLAN_LIMITS:
            raise ValueError(f"plan must be one of {list(PLAN_LIMITS)}")
        return v

    @field_validator("chain_slug", "restaurant_slug")
    @classmethod
    def no_spaces(cls, v: str) -> str:
        if v and " " in v:
            raise ValueError("slug must not contain spaces")
        return v

    @field_validator("owner_password")
    @classmethod
    def strong_enough(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("password must be at least 8 characters")
        return v


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


# ── SQL helpers ───────────────────────────────────────────────────────────────

def _sql_create_chain(cur, body: "SignupRequest", chain_slug: str, trial_ends: datetime, now: datetime) -> int:
    cur.execute("""
        INSERT INTO restauro_chain
            (name, chain_slug, subdomain, plan, active, industry_category,
             trial_ends_at, create_uid, create_date, write_uid, write_date)
        VALUES (%s, %s, %s, %s, TRUE, %s, %s, 1, %s, 1, %s)
        RETURNING id
    """, (body.chain_name, chain_slug, chain_slug, body.plan,
          body.industry_category, trial_ends, now, now))
    return cur.fetchone()[0]


def _sql_create_restaurant(
    cur, location_name: str, restaurant_slug: str,
    body: "SignupRequest", chain_id: int, now: datetime,
) -> int:
    cur.execute("""
        INSERT INTO restauro_restaurant
            (name, restaurant_slug, address, timezone,
             seating_capacity, chain_id, onboarding_status, active,
             create_uid, create_date, write_uid, write_date)
        VALUES (%s, %s, %s, %s, %s, %s, 'draft', TRUE, 1, %s, 1, %s)
        RETURNING id
    """, (location_name, restaurant_slug, body.address, body.timezone,
          body.seating_capacity, chain_id, now, now))
    return cur.fetchone()[0]


# ── Route ─────────────────────────────────────────────────────────────────────

@router.post("/signup", status_code=201)
def signup(body: SignupRequest, settings: Settings = Depends(get_settings)):
    now = _now()
    trial_ends = now + timedelta(days=14)

    chain_slug = body.chain_slug or _slugify(body.chain_name)
    location_name = body.location_name or body.chain_name
    restaurant_slug = body.restaurant_slug or _slugify(location_name)

    # ── Step 1: create chain + restaurant + user in PostgreSQL ────────────────
    # Fast, reliable, returns immediately. The Odoo tenant is provisioned
    # asynchronously by a Celery task fired below.
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS restauro_user (
                    id             SERIAL PRIMARY KEY,
                    chain_id       INTEGER,
                    restaurant_id  INTEGER,
                    email          VARCHAR NOT NULL,
                    name           VARCHAR NOT NULL,
                    password_hash  VARCHAR NOT NULL,
                    role           VARCHAR NOT NULL DEFAULT 'owner',
                    is_active      BOOLEAN DEFAULT TRUE,
                    created_at     TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                    UNIQUE (email)
                )
            """)
            for stmt in [
                "ALTER TABLE restauro_chain ADD COLUMN IF NOT EXISTS subdomain VARCHAR",
                "ALTER TABLE restauro_chain ADD COLUMN IF NOT EXISTS industry_category VARCHAR",
                "ALTER TABLE restauro_chain ADD COLUMN IF NOT EXISTS logo_url VARCHAR",
                "ALTER TABLE restauro_chain ADD COLUMN IF NOT EXISTS trial_ends_at TIMESTAMP WITH TIME ZONE",
                "ALTER TABLE restauro_chain ADD COLUMN IF NOT EXISTS odoo_db VARCHAR",
                "ALTER TABLE restauro_chain ADD COLUMN IF NOT EXISTS odoo_admin_login VARCHAR",
                "ALTER TABLE restauro_chain ADD COLUMN IF NOT EXISTS odoo_admin_password VARCHAR",
                "ALTER TABLE restauro_restaurant ADD COLUMN IF NOT EXISTS chain_id INTEGER",
                "ALTER TABLE restauro_restaurant ADD COLUMN IF NOT EXISTS onboarding_status VARCHAR DEFAULT 'draft'",
            ]:
                cur.execute(stmt)

            cur.execute("SELECT id FROM restauro_user WHERE email = %s", (body.owner_email,))
            if cur.fetchone():
                raise HTTPException(status_code=409, detail="Email already registered")

            chain_id = _sql_create_chain(cur, body, chain_slug, trial_ends, now)
            restaurant_id = _sql_create_restaurant(
                cur, location_name, restaurant_slug, body, chain_id, now
            )

            password_hash = hash_password(body.owner_password)
            cur.execute("""
                INSERT INTO restauro_user
                    (chain_id, restaurant_id, email, name, password_hash, role)
                VALUES (%s, %s, %s, %s, %s, 'owner')
                RETURNING id
            """, (chain_id, restaurant_id, body.owner_email, body.owner_name, password_hash))
            user_id = cur.fetchone()[0]

            if body.seed_demo and restaurant_id:
                _seed_demo(cur, restaurant_id, now)

        conn.commit()
    except HTTPException:
        conn.rollback()
        raise
    except Exception as exc:
        conn.rollback()
        if "unique" in str(exc).lower():
            raise HTTPException(
                status_code=409,
                detail="Chain slug or restaurant slug already taken",
            ) from exc
        raise
    finally:
        conn.close()

    # ── Step 2: provision isolated Odoo tenant in the background ─────────────
    # Creates restauro_{chain_slug} database, installs restauro_core, stores
    # credentials on the chain record. Takes ~2 min; user gets JWT immediately.
    try:
        provision_odoo_tenant.delay(
            chain_id, chain_slug, body.owner_email, body.owner_password
        )
    except Exception as exc:
        log.warning(
            "signup: could not queue Odoo tenant provision for chain %d — %s",
            chain_id, exc,
        )

    payload = {
        "sub": body.owner_email,
        "user_id": user_id,
        "name": body.owner_name,
        "role": "owner",
        "chain_id": chain_id,
        "restaurant_id": restaurant_id,
    }
    return {
        "access_token": auth_lib.create_access_token(payload, settings),
        "refresh_token": auth_lib.create_refresh_token(payload, settings),
        "chain_id": chain_id,
        "restaurant_id": restaurant_id,
        "chain_slug": chain_slug,
        "plan": body.plan,
    }


def _seed_demo(cur, restaurant_id: int, now: datetime) -> None:
    """Insert a minimal sample dataset so the app has something to show."""
    # Sample menu version
    cur.execute("""
        INSERT INTO restauro_menu_version
            (name, restaurant_id, status, create_uid, create_date, write_uid, write_date)
        VALUES ('Sample Menu', %s, 'active', 1, %s, 1, %s)
        RETURNING id
    """, (restaurant_id, now, now))
    mv_id = cur.fetchone()[0]

    # Two categories
    for cat in ["Breakfast", "Beverages"]:
        cur.execute("""
            INSERT INTO restauro_menu_category
                (menu_version_id, name, display_order, create_uid, create_date, write_uid, write_date)
            VALUES (%s, %s, 10, 1, %s, 1, %s)
            RETURNING id
        """, (mv_id, cat, now, now))
        cat_id = cur.fetchone()[0]

        items = (
            [("Classic Eggs Benedict", 14.99), ("Avocado Toast", 12.50),
             ("Buttermilk Pancakes", 10.99)]
            if cat == "Breakfast"
            else [("Fresh Orange Juice", 4.99), ("Cold Brew Coffee", 5.50)]
        )
        for name, price in items:
            cur.execute("""
                INSERT INTO restauro_menu_item
                    (category_id, name, price, create_uid, create_date, write_uid, write_date)
                VALUES (%s, %s, %s, 1, %s, 1, %s)
            """, (cat_id, name, price, now, now))

    # Sample stock levels
    for ingredient, qty, unit in [
        ("Eggs", 120, "units"),
        ("All-Purpose Flour", 25, "kg"),
        ("Butter", 10, "kg"),
        ("Orange Juice", 20, "L"),
        ("Coffee Beans", 5, "kg"),
    ]:
        cur.execute("""
            INSERT INTO restauro_stock_level
                (restaurant_id, ingredient_name, current_qty, unit,
                 par_level, reorder_point, lead_time_days,
                 create_uid, create_date, write_uid, write_date)
            VALUES (%s, %s, %s, %s, %s, %s, 3, 1, %s, 1, %s)
            ON CONFLICT (restaurant_id, ingredient_name) DO NOTHING
        """, (restaurant_id, ingredient, qty, unit, qty * 0.3, qty * 0.2, now, now))
