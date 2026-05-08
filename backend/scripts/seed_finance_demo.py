"""
Seed script: generate 90 days of realistic finance data for the Demo Restaurant.

Usage (from backend/):
    uv run python scripts/seed_finance_demo.py

Prints a Bearer token you can paste into the browser localStorage (or use
the printed restaurant_id to log in via the app with the demo credentials).
"""

import json
import os
import random
import sys
from datetime import UTC, date, datetime, timedelta

import psycopg2

sys.path.insert(0, "src")

from restauro_api import auth as auth_lib  # noqa: E402
from restauro_api.config import get_settings  # noqa: E402

settings = get_settings()
DB_URL = settings.database_url
RESTAURANT_ID = 1

# ── connect ───────────────────────────────────────────────────────────────────

conn = psycopg2.connect(DB_URL)
conn.autocommit = False


def run():
    with conn.cursor() as cur:
        seed_restaurant(cur)
        seed_menu(cur)
        order_ids = seed_orders(cur)
        seed_journal_batches(cur, order_ids)
        seed_cogs_variance(cur)
        seed_obligations(cur)

    conn.commit()
    conn.close()

    print_token()


# ── restaurant ────────────────────────────────────────────────────────────────

def seed_restaurant(cur):
    cur.execute(
        """
        UPDATE restauro_restaurant
           SET tax_rate = 0.0875,
               timezone = 'America/Chicago',
               name     = 'The Golden Spoon'
         WHERE id = %s
        """,
        (RESTAURANT_ID,),
    )
    print(f"[restaurant] id={RESTAURANT_ID} updated")


# ── menu ──────────────────────────────────────────────────────────────────────

MENU_ITEMS = [
    ("Grilled Salmon", 28.00),
    ("NY Strip Steak", 42.00),
    ("Caesar Salad", 14.00),
    ("Margherita Pizza", 18.00),
    ("Beef Tacos", 16.00),
    ("Veggie Burger", 15.00),
    ("Truffle Fries", 9.00),
    ("House Red Wine", 11.00),
    ("Craft Beer", 8.00),
    ("Espresso", 4.00),
]

_item_ids: list[int] = []


def seed_menu(cur):
    global _item_ids

    # check if there's already an active menu version for this restaurant
    cur.execute(
        "SELECT id FROM restauro_menu_version WHERE restaurant_id=%s AND status='active' LIMIT 1",
        (RESTAURANT_ID,),
    )
    row = cur.fetchone()
    if row:
        mv_id = row[0]
    else:
        cur.execute(
            "INSERT INTO restauro_menu_version (name, restaurant_id, status,"
            " create_uid, create_date, write_uid, write_date)"
            " VALUES ('Demo Menu', %s, 'active', 1, NOW(), 1, NOW()) RETURNING id",
            (RESTAURANT_ID,),
        )
        mv_id = cur.fetchone()[0]

    # category
    cur.execute(
        "SELECT id FROM restauro_menu_category WHERE menu_version_id=%s LIMIT 1",
        (mv_id,),
    )
    row = cur.fetchone()
    if row:
        cat_id = row[0]
    else:
        cur.execute(
            "INSERT INTO restauro_menu_category (menu_version_id, name,"
            " create_uid, create_date, write_uid, write_date)"
            " VALUES (%s, 'All Items', 1, NOW(), 1, NOW()) RETURNING id",
            (mv_id,),
        )
        cat_id = cur.fetchone()[0]

    # items
    _item_ids = []
    for name, price in MENU_ITEMS:
        cur.execute(
            "SELECT id FROM restauro_menu_item WHERE category_id=%s AND name=%s LIMIT 1",
            (cat_id, name),
        )
        row = cur.fetchone()
        if row:
            _item_ids.append(row[0])
        else:
            cur.execute(
                "INSERT INTO restauro_menu_item (category_id, name, price,"
                " create_uid, create_date, write_uid, write_date)"
                " VALUES (%s, %s, %s, 1, NOW(), 1, NOW()) RETURNING id",
                (cat_id, name, price),
            )
            _item_ids.append(cur.fetchone()[0])

    print(f"[menu] version={mv_id} cat={cat_id} items={len(_item_ids)}")


# ── orders ────────────────────────────────────────────────────────────────────

rng = random.Random(42)

DAILY_PATTERN = {
    0: 60,   # Mon
    1: 65,
    2: 70,
    3: 75,
    4: 110,  # Fri
    5: 130,  # Sat
    6: 90,   # Sun
}

def seed_orders(cur) -> dict[date, list[int]]:
    """Seed 90 days of orders, return {date: [order_ids]}."""
    today = datetime.now(UTC).date()
    order_by_date: dict[date, list[int]] = {}

    for offset in range(90, -1, -1):
        day = today - timedelta(days=offset)
        target_revenue = DAILY_PATTERN[day.weekday()]
        # add some noise
        target_revenue = int(target_revenue * rng.uniform(0.8, 1.3) * 100)

        day_orders: list[int] = []
        revenue_so_far = 0
        order_seq = 1

        while revenue_so_far < target_revenue:
            items_count = rng.randint(1, 4)
            items = rng.choices(list(zip(MENU_ITEMS, _item_ids)), k=items_count)

            subtotal = 0.0
            item_rows = []
            for (name, price), item_id in items:
                qty = rng.randint(1, 3)
                subtotal += price * qty
                item_rows.append((item_id, name, qty, price))

            discount = round(subtotal * rng.choice([0, 0, 0, 0.05, 0.10]), 2)
            subtotal_after = subtotal - discount
            tax = round(subtotal_after * 0.0875, 2)
            tip = round(subtotal_after * rng.choice([0, 0.15, 0.18, 0.20, 0.22]), 2)
            total = subtotal_after + tax + tip
            method = rng.choices(["cash", "card", "card", "card"], k=1)[0]

            order_ts = datetime.combine(day, datetime.min.time()).replace(
                tzinfo=UTC
            ) + timedelta(hours=rng.uniform(11, 22))

            order_num = f"ORD-DEMO-{day.strftime('%Y%m%d')}-{order_seq:03d}"
            cur.execute(
                """
                INSERT INTO restauro_order
                    (restaurant_id, order_number, status, subtotal, tax, total,
                     tip, discount_amount, payment_method, payment_status,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s,%s,'closed',%s,%s,%s,%s,%s,%s,'paid',1,%s,1,%s)
                RETURNING id
                """,
                (
                    RESTAURANT_ID, order_num,
                    round(subtotal_after, 2), tax, round(total, 2),
                    tip, discount,
                    method, order_ts, order_ts,
                ),
            )
            oid = cur.fetchone()[0]

            for item_id, name, qty, price in item_rows:
                cur.execute(
                    """
                    INSERT INTO restauro_order_item
                        (order_id, menu_item_id, item_name, quantity, unit_price,
                         status, create_uid, create_date, write_uid, write_date)
                    VALUES (%s,%s,%s,%s,%s,'served',1,%s,1,%s)
                    """,
                    (oid, item_id, name, qty, price, order_ts, order_ts),
                )

            day_orders.append(oid)
            revenue_so_far += int(total)
            order_seq += 1

        order_by_date[day] = day_orders

    print(f"[orders] seeded {sum(len(v) for v in order_by_date.values())} orders over 90 days")
    return order_by_date


# ── journal batches ───────────────────────────────────────────────────────────

def seed_journal_batches(cur, order_by_date: dict[date, list[int]]):
    count = 0
    for day, oids in order_by_date.items():
        cur.execute(
            """
            SELECT
                array_agg(id),
                COALESCE(SUM(total), 0),
                COALESCE(SUM(CASE WHEN payment_method='cash' THEN total ELSE 0 END), 0),
                COALESCE(SUM(CASE WHEN payment_method!='cash' THEN total ELSE 0 END), 0),
                COALESCE(SUM(tax), 0)
            FROM restauro_order
            WHERE id = ANY(%s)
            """,
            (oids,),
        )
        all_ids, gross, cash, card, tax = cur.fetchone()

        cur.execute(
            """
            INSERT INTO restauro_journal_entry_batch
                (restaurant_id, batch_date, order_ids_json,
                 gross_total, cash_total, card_total, tax_total,
                 status, posted_at, create_uid, create_date, write_uid, write_date)
            VALUES (%s,%s,%s,%s,%s,%s,%s,'posted',NOW(),1,NOW(),1,NOW())
            ON CONFLICT (restaurant_id, batch_date) DO UPDATE SET
                order_ids_json = EXCLUDED.order_ids_json,
                gross_total    = EXCLUDED.gross_total,
                cash_total     = EXCLUDED.cash_total,
                card_total     = EXCLUDED.card_total,
                tax_total      = EXCLUDED.tax_total,
                status         = 'posted'
            """,
            (RESTAURANT_ID, day, json.dumps(all_ids),
             float(gross), float(cash), float(card), float(tax)),
        )
        count += 1

    print(f"[journal] seeded {count} daily batches")


# ── cogs variance snapshots ───────────────────────────────────────────────────

INGREDIENTS = [
    ("chicken breast",   12.0,  0.02),   # 2% over on avg
    ("beef tenderloin",  40.0,  0.08),   # 8% over — flagged orange
    ("salmon fillet",    22.0,  0.13),   # 13% over — flagged red
    ("olive oil",         8.0, -0.01),   # 1% under — ok
    ("roma tomatoes",     3.5,  0.04),
    ("mozzarella",        9.0,  0.06),   # 6% — orange
    ("pasta (dry)",       2.5,  0.02),
    ("heavy cream",       4.0,  0.11),   # 11% — red
]


def seed_cogs_variance(cur):
    today = datetime.now(UTC).date()
    count = 0
    for w in range(12):
        week_mon = today - timedelta(days=today.weekday() + 7 * (w + 1))
        for ingredient, unit_cost, drift in INGREDIENTS:
            theoretical = round(unit_cost * rng.uniform(80, 120), 4)
            variance_pct = round(drift * 100 + rng.uniform(-2, 2), 2)
            actual = round(theoretical * (1 + variance_pct / 100), 4)
            flagged = abs(variance_pct) > 5

            cur.execute(
                """
                INSERT INTO restauro_cogs_variance_snapshot
                    (restaurant_id, week_start, ingredient_name,
                     theoretical_cost, actual_cost, variance_pct, flagged,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s,%s,%s,%s,%s,%s,%s,1,NOW(),1,NOW())
                ON CONFLICT (restaurant_id, week_start, ingredient_name)
                DO UPDATE SET
                    theoretical_cost = EXCLUDED.theoretical_cost,
                    actual_cost      = EXCLUDED.actual_cost,
                    variance_pct     = EXCLUDED.variance_pct,
                    flagged          = EXCLUDED.flagged
                """,
                (RESTAURANT_ID, week_mon, ingredient,
                 theoretical, actual, variance_pct, flagged),
            )
            count += 1

    print(f"[cogs] seeded {count} variance snapshots across 12 weeks")


# ── obligations ───────────────────────────────────────────────────────────────

OBLIGATIONS = [
    ("rent",        "Harbor Properties LLC",    8_500, "monthly",  1),
    ("insurance",   "AmTrust Commercial",         420, "monthly",  5),
    ("utilities",   "City Power & Gas",           380, "monthly", 15),
    ("software",    "Toast POS",                  299, "monthly",  1),
    ("software",    "Restauro SaaS",              199, "monthly",  1),
    ("loan",        "First National Bank",      1_250, "monthly",  20),
    ("maintenance", "CleanRight Services",        350, "monthly",  10),
]


def seed_obligations(cur):
    start = date(2025, 1, 1)

    # clear existing for clean demo
    cur.execute(
        "DELETE FROM restauro_financial_obligation WHERE restaurant_id=%s",
        (RESTAURANT_ID,),
    )

    for obl_type, counterparty, amount, freq, due_day in OBLIGATIONS:
        cur.execute(
            """
            INSERT INTO restauro_financial_obligation
                (restaurant_id, obligation_type, counterparty, amount,
                 frequency, due_day, start_date,
                 create_uid, create_date, write_uid, write_date)
            VALUES (%s,%s,%s,%s,%s,%s,%s,1,NOW(),1,NOW())
            """,
            (RESTAURANT_ID, obl_type, counterparty, amount, freq, due_day, start),
        )

    print(f"[obligations] seeded {len(OBLIGATIONS)} recurring obligations")


# ── token ─────────────────────────────────────────────────────────────────────

def print_token():
    token = auth_lib.create_access_token(
        {
            "sub": "1",
            "user_id": 1,
            "role": "owner",
            "name": "Demo Owner",
            "restaurant_id": RESTAURANT_ID,
        },
        settings,
    )
    print()
    print("=" * 60)
    print(f"Restaurant ID : {RESTAURANT_ID}  (The Golden Spoon)")
    print(f"Bearer token  :")
    print(f"  {token}")
    print()
    print("Paste into browser DevTools → Application → Local Storage:")
    print(f'  localStorage.setItem("access_token", "{token}")')
    print("=" * 60)


if __name__ == "__main__":
    run()
