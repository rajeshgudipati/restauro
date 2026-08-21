"""
Seed default supply ratios for a restaurant.

Idempotent — skips any product that already has a ratio for the restaurant.

Usage:
    uv run python scripts/seed_supply_ratios.py --restaurant-id 500
    uv run python scripts/seed_supply_ratios.py --restaurant-slug eatout
    uv run python scripts/seed_supply_ratios.py --all-complete
"""

import argparse
import logging
import os
import sys
from datetime import UTC, datetime

import psycopg2

sys.path.insert(0, "src")
from restauro_api.config import get_settings

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger(__name__)

# Default ratios to seed — keyed by supply_subcategory / product name
DEFAULT_RATIOS = [
    {
        "product_name": "Napkins",
        "ratio_per_cover": 2.5,
        "ratio_per_order": 0.0,
        "buffer_pct": 10.0,
        "notes": "2–3 napkins per guest; 2.5 average",
    },
    {
        "product_name": "Dinner Plates",
        "ratio_per_cover": 1.0,
        "ratio_per_order": 0.0,
        "buffer_pct": 10.0,
        "notes": "",
    },
    {
        "product_name": "Dinner Forks",
        "ratio_per_cover": 1.0,
        "ratio_per_order": 0.0,
        "buffer_pct": 10.0,
        "notes": "",
    },
    {
        "product_name": "Dinner Knives",
        "ratio_per_cover": 1.0,
        "ratio_per_order": 0.0,
        "buffer_pct": 10.0,
        "notes": "",
    },
    {
        "product_name": "Cleaning Solution",
        "ratio_per_cover": 0.05,
        "ratio_per_order": 0.0,
        "buffer_pct": 15.0,
        "notes": "~0.05 units per cover; bump buffer for compliance",
    },
]


def seed_for_restaurant(cur, restaurant_id: int, admin_uid: int) -> int:
    now = datetime.now(UTC)
    created = 0
    for ratio in DEFAULT_RATIOS:
        # Odoo 17 stores translated char fields as jsonb
        cur.execute(
            """SELECT id FROM product_template
               WHERE (name->>'en_US' = %s OR name->>'en' = %s) AND is_supply = TRUE""",
            (ratio["product_name"], ratio["product_name"]),
        )
        row = cur.fetchone()
        if not row:
            log.warning("  skipping — product not found: %s", ratio["product_name"])
            continue
        product_id = row[0]

        cur.execute(
            "SELECT id FROM restauro_supply_ratio WHERE restaurant_id = %s AND product_id = %s",
            (restaurant_id, product_id),
        )
        if cur.fetchone():
            log.info("  already exists: %s", ratio["product_name"])
            continue

        cur.execute(
            """
            INSERT INTO restauro_supply_ratio
                (restaurant_id, product_id, ratio_per_cover, ratio_per_order,
                 buffer_pct, notes, create_uid, create_date, write_uid, write_date)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                restaurant_id,
                product_id,
                ratio["ratio_per_cover"],
                ratio["ratio_per_order"],
                ratio["buffer_pct"],
                ratio["notes"],
                admin_uid, now, admin_uid, now,
            ),
        )
        log.info("  created: %s (product_id=%d)", ratio["product_name"], product_id)
        created += 1
    return created


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed default supply ratios")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--restaurant-id", type=int, help="Seed a single restaurant by ID")
    group.add_argument("--restaurant-slug", help="Seed a single restaurant by slug")
    group.add_argument(
        "--all-complete",
        action="store_true",
        help="Seed all restaurants with onboarding_status=complete",
    )
    args = parser.parse_args()

    settings = get_settings()
    conn = psycopg2.connect(settings.database_url)
    try:
        with conn.cursor() as cur:
            # Resolve admin UID
            cur.execute("SELECT id FROM res_users ORDER BY id LIMIT 1")
            admin_uid = cur.fetchone()[0]

            if args.restaurant_id:
                restaurant_ids = [args.restaurant_id]
            elif args.restaurant_slug:
                cur.execute(
                    "SELECT id FROM restauro_restaurant WHERE restaurant_slug = %s",
                    (args.restaurant_slug,),
                )
                row = cur.fetchone()
                if not row:
                    log.error("No restaurant found with slug=%s", args.restaurant_slug)
                    sys.exit(1)
                restaurant_ids = [row[0]]
            else:
                cur.execute(
                    "SELECT id, name FROM restauro_restaurant WHERE onboarding_status = 'complete'"
                )
                restaurant_ids = [r[0] for r in cur.fetchall()]
                log.info("Found %d complete restaurants", len(restaurant_ids))

            total = 0
            for rid in restaurant_ids:
                cur.execute("SELECT name FROM restauro_restaurant WHERE id = %s", (rid,))
                row = cur.fetchone()
                if not row:
                    log.warning("Restaurant id=%d not found, skipping", rid)
                    continue
                log.info("Seeding restaurant: %s (id=%d)", row[0], rid)
                total += seed_for_restaurant(cur, rid, admin_uid)

        conn.commit()
        log.info("Done — %d ratio(s) created across %d restaurant(s)", total, len(restaurant_ids))
    finally:
        conn.close()


if __name__ == "__main__":
    main()
