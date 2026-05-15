"""
Seed supply product templates into Odoo via XML-RPC.

The supply_ratio_data.xml uses noupdate="1" so Odoo only loads it on first
install. Run this script whenever you need to re-seed the supply products
(e.g. after wiping the DB or in a freshly provisioned tenant DB).

Usage:
    uv run python scripts/seed_supply_products.py
    uv run python scripts/seed_supply_products.py --odoo-db restauro_wehop
"""

import argparse
import logging
import os
import sys
import xmlrpc.client

sys.path.insert(0, "src")

from restauro_api.config import get_settings

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger(__name__)

SUPPLY_PRODUCTS = [
    {
        "name": "Napkins",
        "supply_subcategory": "disposables",
        "storage_type": "ambient",
    },
    {
        "name": "Dinner Plates",
        "supply_subcategory": "smallwares",
        "storage_type": "ambient",
    },
    {
        "name": "Dinner Forks",
        "supply_subcategory": "smallwares",
        "storage_type": "ambient",
    },
    {
        "name": "Dinner Knives",
        "supply_subcategory": "smallwares",
        "storage_type": "ambient",
    },
    {
        "name": "Cleaning Solution",
        "supply_subcategory": "cleaning",
        "storage_type": "ambient",
    },
]


def seed_products(
    odoo_url: str,
    odoo_db: str,
    admin_login: str,
    admin_password: str,
) -> list[int]:
    common = xmlrpc.client.ServerProxy(f"{odoo_url}/xmlrpc/2/common")
    uid = common.authenticate(odoo_db, admin_login, admin_password, {})
    if not uid:
        log.error("authentication failed for db=%s login=%s", odoo_db, admin_login)
        return []

    models = xmlrpc.client.ServerProxy(f"{odoo_url}/xmlrpc/2/object")
    created_ids = []

    for product in SUPPLY_PRODUCTS:
        existing = models.execute_kw(
            odoo_db, uid, admin_password,
            "product.template",
            "search_read",
            [[["name", "=", product["name"]], ["is_supply", "=", True]]],
            {"fields": ["id", "name"], "limit": 1},
        )
        if existing:
            log.info("already exists: %s (id=%d)", product["name"], existing[0]["id"])
            continue

        pid = models.execute_kw(
            odoo_db, uid, admin_password,
            "product.template",
            "create",
            [{
                "name": product["name"],
                "type": "consu",
                "is_supply": True,
                "supply_subcategory": product["supply_subcategory"],
                "storage_type": product["storage_type"],
            }],
        )
        log.info("created: %s (id=%d)", product["name"], pid)
        created_ids.append(pid)

    return created_ids


def _chain_creds(settings, chain_id: int) -> tuple[str, str, str] | None:
    """Return (odoo_db, admin_login, admin_password) for a chain, or None."""
    import psycopg2

    conn = psycopg2.connect(settings.database_url)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT odoo_db, odoo_admin_login, odoo_admin_password"
                " FROM restauro_chain WHERE id = %s",
                (chain_id,),
            )
            row = cur.fetchone()
            return (row[0], row[1], row[2]) if row and row[0] else None
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed supply product templates")
    parser.add_argument(
        "--odoo-db",
        default=None,
        help="Target Odoo DB (defaults to ODOO_DB env var / restauro_dev)",
    )
    parser.add_argument(
        "--chain-id",
        type=int,
        default=None,
        help="Use this chain's per-tenant credentials (reads from restauro_chain)",
    )
    parser.add_argument(
        "--odoo-url",
        default="http://localhost:8069",
        help="Odoo XML-RPC base URL (default: http://localhost:8069 for local dev; "
             "use http://odoo:8069 when running inside Docker)",
    )
    args = parser.parse_args()

    os.environ["ODOO_URL"] = args.odoo_url
    get_settings.cache_clear()
    settings = get_settings()

    if args.chain_id:
        creds = _chain_creds(settings, args.chain_id)
        if not creds:
            log.error("chain_id=%d not found or not yet provisioned", args.chain_id)
            sys.exit(1)
        odoo_db, admin_login, admin_password = creds
    else:
        odoo_db = args.odoo_db or settings.odoo_db
        admin_login = settings.odoo_admin_login
        admin_password = settings.odoo_admin_password

    log.info("seeding supply products in db=%s", odoo_db)
    ids = seed_products(settings.odoo_url, odoo_db, admin_login, admin_password)
    log.info("done — %d product(s) created", len(ids))


if __name__ == "__main__":
    main()
