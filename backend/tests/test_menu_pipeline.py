"""
Build 2 — menu parsing + validation pipeline tests.

Tasks run synchronously via .apply() — no broker required.
The regex parser and local validator run when ANTHROPIC_API_KEY is unset (CI path).
"""

import json
import os

import psycopg2

from restauro_api.agents.menu_validator import _local_validate, validate_menu_intake
from restauro_api.tasks.menu_intake import (
    _parse_with_claude,  # noqa: F401
    _regex_fallback_parse,
    _update_intake,  # noqa: F401
    parse_menu_intake,
)

DB_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://odoo:odoo@localhost:35432/restauro_dev",
)

SAMPLE_MENU = """
STARTERS:
Caesar Salad - $12.00
Soup of the Day - $8.00

MAINS:
Grilled Salmon - $28.00
Chicken Parmesan - $22.00
Veggie Burger - $18.00

DESSERTS:
Tiramisu - $9.00
Chocolate Lava Cake - $11.00
"""


def _item(name, desc, price, allergens=None, flags=None):
    return {
        "name": name,
        "description": desc,
        "price": price,
        "allergens": allergens or [],
        "dietary_flags": flags or [],
    }


def _menu(categories):
    return json.dumps({"categories": categories})


def _cat(name, items):
    return {"name": name, "items": items}


# ── Helpers ───────────────────────────────────────────────────────────────────


def _insert_restaurant(conn) -> int:
    import uuid  # noqa: PLC0415

    slug = f"pipeline-{uuid.uuid4().hex[:8]}"
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO restauro_restaurant
                (name, restaurant_slug, timezone,
                 create_uid, create_date, write_uid, write_date)
            VALUES ('Pipeline Test', %s, 'UTC', 1, NOW(), 1, NOW())
            RETURNING id
            """,
            (slug,),
        )
        rid = cur.fetchone()[0]
    conn.commit()
    return rid


def _insert_intake(conn, restaurant_id: int, content: str) -> int:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO restauro_menu_intake
                (restaurant_id, input_type, raw_content, status,
                 create_uid, create_date, write_uid, write_date)
            VALUES (%s, 'text', %s, 'pending', 1, NOW(), 1, NOW())
            RETURNING id
            """,
            (restaurant_id, content),
        )
        iid = cur.fetchone()[0]
    conn.commit()
    return iid


# ── Unit tests: regex parser ──────────────────────────────────────────────────


def test_regex_fallback_parses_categories():
    result = _regex_fallback_parse(SAMPLE_MENU)
    assert "categories" in result
    cat_names = [c["name"] for c in result["categories"]]
    assert any("Starter" in n or "STARTER" in n.upper() for n in cat_names)


def test_regex_fallback_extracts_prices():
    result = _regex_fallback_parse(SAMPLE_MENU)
    all_items = [i for c in result["categories"] for i in c["items"]]
    priced = [i for i in all_items if i["price"] is not None]
    assert len(priced) >= 5


def test_regex_fallback_empty_input():
    result = _regex_fallback_parse("")
    assert result == {"categories": []}


# ── Unit tests: local validator ───────────────────────────────────────────────


def test_local_validate_clean_menu():
    menu = _menu(
        [
            _cat(
                "Mains",
                [
                    _item("Pasta", "Fresh pasta with tomato sauce", 18.0, ["gluten"]),
                    _item(
                        "Salad",
                        "Mixed greens with vinaigrette",
                        14.0,
                        ["dairy"],
                        ["vegetarian"],
                    ),
                ],
            )
        ]
    )
    score, flags = _local_validate(menu)
    assert score >= 90
    assert not any(f["level"] == "error" for f in flags)


def test_local_validate_missing_price():
    menu = _menu(
        [
            _cat(
                "Mains",
                [
                    _item("Mystery Dish", "Something delicious here", None),
                ],
            )
        ]
    )
    score, flags = _local_validate(menu)
    errors = [f for f in flags if f["level"] == "error"]
    assert any("Missing price" in f["message"] for f in errors)
    assert score < 100


def test_local_validate_duplicate_name():
    menu = _menu(
        [
            _cat(
                "Drinks",
                [
                    _item("Lemonade", "Fresh squeezed lemonade", 5.0),
                    _item("Lemonade", "Sparkling lemonade variety", 5.0),
                ],
            )
        ]
    )
    score, flags = _local_validate(menu)
    errors = [f for f in flags if f["level"] == "error"]
    assert any("Duplicate" in f["message"] for f in errors)


def test_local_validate_short_description():
    menu = _menu(
        [
            _cat(
                "Starters",
                [
                    _item("Soup", "Hot soup", 8.0),
                ],
            )
        ]
    )
    score, flags = _local_validate(menu)
    warnings = [f for f in flags if f["level"] == "warning"]
    assert any("fewer than 5 words" in f["message"] for f in warnings)


def test_local_validate_no_allergens_flag():
    menu = _menu(
        [
            _cat(
                "Mains",
                [
                    _item("Burger", "Classic beef patty with lettuce", 16.0),
                ],
            )
        ]
    )
    score, flags = _local_validate(menu)
    info_flags = [f for f in flags if f["level"] == "info"]
    assert any("allergen" in f["message"].lower() for f in info_flags)


def test_local_validate_price_outlier():
    # With 3 bases at $10 and 1 outlier at $100:
    # avg=(30+100)/4=32.5, 3×avg=97.5, 100>97.5 ✓
    menu = _menu(
        [
            _cat(
                "Wines",
                [
                    _item(
                        "House Red", "Smooth and fruity table wine", 10.0, ["sulfites"]
                    ),
                    _item(
                        "House White",
                        "Crisp and refreshing white wine",
                        10.0,
                        ["sulfites"],
                    ),
                    _item("Rose", "Light and dry summer rose wine", 10.0, ["sulfites"]),
                    _item(
                        "Grand Cru",
                        "Exceptional vintage bordeaux selection",
                        100.0,
                        ["sulfites"],
                    ),
                ],
            )
        ]
    )
    score, flags = _local_validate(menu)
    warnings = [f for f in flags if f["level"] == "warning"]
    has_outlier = any(
        "3×" in f["message"]
        or "3x" in f["message"].lower()
        or "average" in f["message"].lower()
        for f in warnings
    )
    assert has_outlier


def test_local_validate_invalid_json():
    score, flags = _local_validate("not json at all")
    assert score == 0
    assert any(f["level"] == "error" for f in flags)


# ── Integration tests: Celery tasks ──────────────────────────────────────────


def test_parse_menu_intake_text(bootstrap_tables):
    conn = psycopg2.connect(DB_URL)
    try:
        rid = _insert_restaurant(conn)
        iid = _insert_intake(conn, rid, SAMPLE_MENU)
    finally:
        conn.close()

    result = parse_menu_intake.apply(args=[iid]).get()
    assert result["intake_id"] == iid
    assert result["status"] == "parsed"

    conn = psycopg2.connect(DB_URL)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT parsed_json, status FROM restauro_menu_intake WHERE id = %s",
                (iid,),
            )
            row = cur.fetchone()
    finally:
        conn.close()

    assert row is not None
    # Status may be 'parsed' (validate task queued) since no worker runs in tests.
    assert row[1] in ("parsed", "validated")
    parsed = json.loads(row[0])
    assert "categories" in parsed
    assert len(parsed["categories"]) > 0


def test_validate_menu_intake_task(bootstrap_tables):
    parsed_menu = _menu(
        [
            _cat(
                "Lunch",
                [
                    _item(
                        "Club Sandwich",
                        "Triple-decker with turkey and bacon",
                        14.0,
                        ["gluten", "dairy"],
                    ),
                    _item(
                        "Greek Salad",
                        "Cucumber tomato olive feta",
                        12.0,
                        ["dairy"],
                        ["vegetarian"],
                    ),
                ],
            )
        ]
    )
    conn = psycopg2.connect(DB_URL)
    try:
        rid = _insert_restaurant(conn)
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO restauro_menu_intake
                    (restaurant_id, input_type, raw_content, parsed_json,
                     status, create_uid, create_date, write_uid, write_date)
                VALUES (%s, 'text', '', %s, 'parsed', 1, NOW(), 1, NOW())
                RETURNING id
                """,
                (rid, parsed_menu),
            )
            iid = cur.fetchone()[0]
        conn.commit()
    finally:
        conn.close()

    result = validate_menu_intake.apply(args=[iid]).get()
    assert result["intake_id"] == iid
    assert result["status"] == "validated"
    assert isinstance(result["score"], int)
    assert 0 <= result["score"] <= 100

    conn = psycopg2.connect(DB_URL)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT status, validation_score, validation_flags_json
                FROM restauro_menu_intake WHERE id = %s
                """,
                (iid,),
            )
            row = cur.fetchone()
    finally:
        conn.close()

    assert row[0] == "validated"
    assert row[1] == result["score"]
    assert isinstance(json.loads(row[2]), list)


def test_parse_intake_empty_text_fails(bootstrap_tables):
    conn = psycopg2.connect(DB_URL)
    try:
        rid = _insert_restaurant(conn)
        iid = _insert_intake(conn, rid, "")
    finally:
        conn.close()

    result = parse_menu_intake.apply(args=[iid]).get()
    assert result["status"] == "failed"
    assert "reason" in result

    conn = psycopg2.connect(DB_URL)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT status FROM restauro_menu_intake WHERE id = %s", (iid,))
            row = cur.fetchone()
    finally:
        conn.close()

    assert row[0] == "failed"


def test_validate_intake_missing_record(bootstrap_tables):
    result = validate_menu_intake.apply(args=[999999]).get()
    assert result["status"] == "failed"
