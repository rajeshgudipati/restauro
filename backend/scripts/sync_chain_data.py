"""
Sync chain (and restaurant) records into an already-provisioned per-tenant Odoo DB.

Run this once for any chain that was provisioned before the auto-sync was added
to the provision flow, or to re-sync after data changes.

Usage:
    uv run python scripts/sync_chain_data.py <chain_id>
    uv run python scripts/sync_chain_data.py 47   # eatout
    uv run python scripts/sync_chain_data.py 33   # WEHOP
    uv run python scripts/sync_chain_data.py 77   # tela
"""

import logging
import os
import sys
import xmlrpc.client

import psycopg2

sys.path.insert(0, "src")

from restauro_api.config import get_settings
from restauro_api.odoo_tenant import assign_owner_group, sync_chain_record

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger(__name__)


def sync_restaurants(
    settings,
    chain_id: int,
    odoo_db: str,
    admin_login: str,
    admin_password: str,
    odoo_chain_id: int,
) -> int:
    """Create restauro.restaurant records in the isolated Odoo DB. Returns count."""
    odoo_url = settings.odoo_url

    conn = psycopg2.connect(settings.database_url)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, name, restaurant_slug, address, timezone,"
                " seating_capacity, avg_covers_per_day, avg_covers_weekend"
                " FROM restauro_restaurant WHERE chain_id = %s AND active = TRUE",
                (chain_id,),
            )
            restaurants = cur.fetchall()
    finally:
        conn.close()

    if not restaurants:
        log.info("no active restaurants found for chain_id=%d", chain_id)
        return 0

    common = xmlrpc.client.ServerProxy(f"{odoo_url}/xmlrpc/2/common")
    uid = common.authenticate(odoo_db, admin_login, admin_password, {})
    if not uid:
        log.warning("sync_restaurants: auth failed for db=%s", odoo_db)
        return 0

    models = xmlrpc.client.ServerProxy(f"{odoo_url}/xmlrpc/2/object")
    created = 0

    for (rid, name, slug, address, tz, seats, covers_day, covers_wknd) in restaurants:
        existing = models.execute_kw(
            odoo_db, uid, admin_password,
            "restauro.restaurant", "search_read",
            [[["restaurant_slug", "=", slug]]],
            {"fields": ["id"], "limit": 1},
        )
        if existing:
            log.info("restaurant already exists: %s (id=%d)", name, existing[0]["id"])
            continue

        vals = {
            "name": name,
            "restaurant_slug": slug,
            "chain_id": odoo_chain_id,
            "active": True,
        }
        if address:
            vals["address"] = address
        if tz:
            vals["timezone"] = tz
        if seats:
            vals["seating_capacity"] = seats
        if covers_day:
            vals["avg_covers_per_day"] = covers_day
        if covers_wknd:
            vals["avg_covers_weekend"] = covers_wknd

        try:
            oid = models.execute_kw(
                odoo_db, uid, admin_password,
                "restauro.restaurant", "create", [vals],
            )
            log.info("created restaurant: %s (odoo id=%d)", name, oid)
            created += 1
        except Exception as exc:
            log.warning("failed to create restaurant %s — %s", name, exc)

    return created


def main() -> None:
    if len(sys.argv) < 2:  # noqa: PLR2004
        print(__doc__)
        sys.exit(1)

    chain_id = int(sys.argv[1])

    os.environ["ODOO_URL"] = "http://localhost:8069"
    get_settings.cache_clear()
    settings = get_settings()

    # Look up chain credentials
    conn = psycopg2.connect(settings.database_url)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT odoo_db, odoo_admin_login, odoo_admin_password, name"
                " FROM restauro_chain WHERE id = %s",
                (chain_id,),
            )
            row = cur.fetchone()
    finally:
        conn.close()

    if not row or not row[0]:
        log.error("chain_id=%d not found or not provisioned", chain_id)
        sys.exit(1)

    odoo_db, admin_login, admin_password, chain_name = row
    log.info("syncing chain_id=%d (%s) → db=%s", chain_id, chain_name, odoo_db)

    # 1. Ensure owner has the Restauro/Owner group
    assign_owner_group(settings.odoo_url, odoo_db, admin_login, admin_password)

    # 2. Create/locate chain record, store Odoo ID
    odoo_chain_id = sync_chain_record(
        settings, chain_id, odoo_db, admin_login, admin_password
    )
    if not odoo_chain_id:
        log.error("chain record sync failed")
        sys.exit(1)
    log.info("chain record: odoo id=%d", odoo_chain_id)

    # 3. Sync restaurant locations
    count = sync_restaurants(
        settings, chain_id, odoo_db, admin_login, admin_password, odoo_chain_id
    )
    log.info("synced %d restaurant(s)", count)
    log.info("done — open ERP link from the chain dashboard to verify")


if __name__ == "__main__":
    main()
