"""
Build 7 — Payments, tips, discounts, comps, splits, shift report tests.
"""

import os

import psycopg2
import pytest
from fastapi.testclient import TestClient

from restauro_api import auth as auth_lib
from restauro_api.config import Settings, get_settings
from restauro_api.main import app

_DB_URL = os.environ.get(
    "DATABASE_URL", "postgresql://odoo:odoo@localhost:35432/restauro_dev"
)

_TEST_SETTINGS = Settings(
    database_url=_DB_URL,
    jwt_secret="test-jwt-secret-do-not-use-in-production",
    odoo_url="http://localhost:8069",
    redis_url=os.environ.get("REDIS_URL", "redis://localhost:36379/0"),
    anthropic_api_key="",
    stripe_secret_key="",  # CI — uses mock path
    manager_comp_pin="9999",
    comp_threshold=20.0,
)


def _headers(role: str) -> dict[str, str]:
    token = auth_lib.create_access_token(
        {"sub": f"{role}@test", "user_id": 1, "name": f"Test {role}", "role": role},
        _TEST_SETTINGS,
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def client(bootstrap_tables):
    app.dependency_overrides[get_settings] = lambda: _TEST_SETTINGS
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(scope="module")
def pay_fixtures(bootstrap_tables):
    """Seed restaurant + menu version + items for payment tests."""
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO restauro_restaurant
                (name, restaurant_slug, avg_covers_per_day, avg_covers_weekend,
                 timezone, tax_rate, create_uid, create_date, write_uid, write_date)
            VALUES ('Pay Test Restaurant', 'pay-test', 60, 80, 'UTC', 0.10,
                    1, NOW(), 1, NOW())
            ON CONFLICT (restaurant_slug) DO UPDATE
                SET name = EXCLUDED.name, tax_rate = EXCLUDED.tax_rate
            RETURNING id
            """
        )
        rid = cur.fetchone()[0]

        cur.execute(
            """
            INSERT INTO restauro_menu_version
                (name, restaurant_id, status,
                 create_uid, create_date, write_uid, write_date)
            VALUES ('Pay Menu', %s, 'active', 1, NOW(), 1, NOW())
            RETURNING id
            """,
            (rid,),
        )
        vid = cur.fetchone()[0]

        cur.execute(
            """
            INSERT INTO restauro_menu_category
                (menu_version_id, name, display_order,
                 create_uid, create_date, write_uid, write_date)
            VALUES (%s, 'Mains', 10, 1, NOW(), 1, NOW())
            RETURNING id
            """,
            (vid,),
        )
        cat_id = cur.fetchone()[0]

        cur.execute(
            """
            INSERT INTO restauro_menu_item
                (category_id, name, price,
                 create_uid, create_date, write_uid, write_date)
            VALUES
                (%s, 'Steak',  30.00, 1, NOW(), 1, NOW()),
                (%s, 'Pasta',  18.00, 1, NOW(), 1, NOW()),
                (%s, 'Salad',   8.00, 1, NOW(), 1, NOW())
            RETURNING id
            """,
            (cat_id, cat_id, cat_id),
        )
        rows = cur.fetchall()
        steak_id, pasta_id, salad_id = rows[0][0], rows[1][0], rows[2][0]

    conn.close()
    return {
        "restaurant_id": rid,
        "steak_id": steak_id,
        "pasta_id": pasta_id,
        "salad_id": salad_id,
    }


def _make_order_with_items(client, pay_fixtures, item_ids: list[int]) -> int:
    rid = pay_fixtures["restaurant_id"]
    order_id = client.post(
        "/api/orders",
        json={"restaurant_id": rid},
        headers=_headers("staff"),
    ).json()["id"]
    client.post(
        f"/api/orders/{order_id}/items",
        json={"items": [{"menu_item_id": i, "quantity": 1} for i in item_ids]},
        headers=_headers("staff"),
    )
    return order_id


# ── tip ───────────────────────────────────────────────────────────────────────


def test_set_tip(client, pay_fixtures):
    order_id = _make_order_with_items(client, pay_fixtures, [pay_fixtures["steak_id"]])
    order_before = client.get(f"/api/orders/{order_id}", headers=_headers("staff")).json()

    r = client.post(
        f"/api/orders/{order_id}/tip",
        json={"amount": 5.00},
        headers=_headers("staff"),
    )
    assert r.status_code == 200
    data = r.json()
    assert data["tip"] == 5.0
    assert data["total"] == pytest.approx(order_before["total"] + 5.0, abs=0.01)


def test_tip_updates_order_total(client, pay_fixtures):
    order_id = _make_order_with_items(client, pay_fixtures, [pay_fixtures["pasta_id"]])
    client.post(f"/api/orders/{order_id}/tip", json={"amount": 3.60},
                headers=_headers("staff"))
    order = client.get(f"/api/orders/{order_id}", headers=_headers("staff")).json()
    assert order["tip"] == pytest.approx(3.60, abs=0.01)


def test_tip_negative_rejected(client, pay_fixtures):
    order_id = _make_order_with_items(client, pay_fixtures, [pay_fixtures["salad_id"]])
    r = client.post(f"/api/orders/{order_id}/tip", json={"amount": -1},
                    headers=_headers("staff"))
    assert r.status_code == 400


# ── discount ──────────────────────────────────────────────────────────────────


def test_apply_fixed_discount(client, pay_fixtures):
    order_id = _make_order_with_items(
        client, pay_fixtures, [pay_fixtures["steak_id"], pay_fixtures["pasta_id"]]
    )
    order_before = client.get(f"/api/orders/{order_id}", headers=_headers("staff")).json()

    r = client.post(
        f"/api/orders/{order_id}/discount",
        json={"discount_type": "fixed", "discount_amount": 5.00,
              "reason": "loyalty reward"},
        headers=_headers("manager"),
    )
    assert r.status_code == 200
    data = r.json()
    assert data["discount_amount"] == 5.0
    assert data["total"] < order_before["total"]


def test_apply_pct_discount(client, pay_fixtures):
    order_id = _make_order_with_items(client, pay_fixtures, [pay_fixtures["steak_id"]])
    order_before = client.get(f"/api/orders/{order_id}", headers=_headers("staff")).json()

    r = client.post(
        f"/api/orders/{order_id}/discount",
        json={"discount_type": "pct", "discount_amount": 10.0,
              "reason": "employee discount"},
        headers=_headers("manager"),
    )
    assert r.status_code == 200
    assert r.json()["total"] < order_before["total"]


def test_discount_requires_manager(client, pay_fixtures):
    order_id = _make_order_with_items(client, pay_fixtures, [pay_fixtures["salad_id"]])
    r = client.post(
        f"/api/orders/{order_id}/discount",
        json={"discount_type": "fixed", "discount_amount": 2.0, "reason": "test"},
        headers=_headers("staff"),
    )
    assert r.status_code == 403


def test_discount_invalid_type_rejected(client, pay_fixtures):
    order_id = _make_order_with_items(client, pay_fixtures, [pay_fixtures["salad_id"]])
    r = client.post(
        f"/api/orders/{order_id}/discount",
        json={"discount_type": "flat", "discount_amount": 2.0, "reason": "test"},
        headers=_headers("manager"),
    )
    assert r.status_code == 400


# ── comp item ─────────────────────────────────────────────────────────────────


def test_comp_low_value_no_pin(client, pay_fixtures):
    """Salad ($8) is under comp_threshold ($20) — no PIN needed."""
    order_id = _make_order_with_items(client, pay_fixtures, [pay_fixtures["salad_id"]])
    order = client.get(f"/api/orders/{order_id}", headers=_headers("staff")).json()
    salad_item_id = order["items"][0]["id"]
    total_before = order["total"]

    r = client.post(
        f"/api/orders/{order_id}/comp-item",
        json={"order_item_id": salad_item_id, "reason": "spilled on customer"},
        headers=_headers("staff"),
    )
    assert r.status_code == 200
    assert r.json()["status"] == "comped"
    assert r.json()["total"] < total_before


def test_comp_high_value_requires_pin(client, pay_fixtures):
    """Steak ($30) exceeds comp_threshold ($20) — PIN required."""
    order_id = _make_order_with_items(client, pay_fixtures, [pay_fixtures["steak_id"]])
    order = client.get(f"/api/orders/{order_id}", headers=_headers("staff")).json()
    steak_item_id = order["items"][0]["id"]

    # Wrong PIN
    r = client.post(
        f"/api/orders/{order_id}/comp-item",
        json={"order_item_id": steak_item_id, "reason": "error",
              "manager_pin": "0000"},
        headers=_headers("staff"),
    )
    assert r.status_code == 403


def test_comp_high_value_correct_pin(client, pay_fixtures):
    """Steak ($30) with correct PIN (9999 per test settings) is comped."""
    order_id = _make_order_with_items(client, pay_fixtures, [pay_fixtures["steak_id"]])
    order = client.get(f"/api/orders/{order_id}", headers=_headers("staff")).json()
    steak_item_id = order["items"][0]["id"]

    r = client.post(
        f"/api/orders/{order_id}/comp-item",
        json={"order_item_id": steak_item_id, "reason": "quality issue",
              "manager_pin": "9999"},
        headers=_headers("staff"),
    )
    assert r.status_code == 200
    assert r.json()["status"] == "comped"


# ── split by seat ─────────────────────────────────────────────────────────────


def test_split_by_seat(client, pay_fixtures):
    order_id = _make_order_with_items(
        client, pay_fixtures,
        [pay_fixtures["steak_id"], pay_fixtures["pasta_id"]]
    )
    order = client.get(f"/api/orders/{order_id}", headers=_headers("staff")).json()
    total = order["total"]

    r = client.post(
        f"/api/orders/{order_id}/split-by-seat",
        json={"seat_count": 2},
        headers=_headers("staff"),
    )
    assert r.status_code == 200
    data = r.json()
    assert len(data["splits"]) == 2
    assert abs(sum(data["splits"]) - total) < 0.02


def test_split_by_seat_rounding_absorbed_by_last(client, pay_fixtures):
    order_id = _make_order_with_items(
        client, pay_fixtures, [pay_fixtures["steak_id"]]
    )
    order = client.get(f"/api/orders/{order_id}", headers=_headers("staff")).json()
    total = order["total"]

    r = client.post(
        f"/api/orders/{order_id}/split-by-seat",
        json={"seat_count": 3},
        headers=_headers("staff"),
    )
    assert r.status_code == 200
    splits = r.json()["splits"]
    assert abs(sum(splits) - total) < 0.02


def test_split_by_seat_requires_at_least_2(client, pay_fixtures):
    order_id = _make_order_with_items(client, pay_fixtures, [pay_fixtures["salad_id"]])
    r = client.post(
        f"/api/orders/{order_id}/split-by-seat",
        json={"seat_count": 1},
        headers=_headers("staff"),
    )
    assert r.status_code == 400


# ── split by item ─────────────────────────────────────────────────────────────


def test_split_by_item(client, pay_fixtures):
    order_id = _make_order_with_items(
        client, pay_fixtures,
        [pay_fixtures["steak_id"], pay_fixtures["pasta_id"]]
    )
    order = client.get(f"/api/orders/{order_id}", headers=_headers("staff")).json()
    item1_id, item2_id = order["items"][0]["id"], order["items"][1]["id"]

    r = client.post(
        f"/api/orders/{order_id}/split-by-item",
        json={"assignments": [
            {"order_item_id": item1_id, "seat": 1},
            {"order_item_id": item2_id, "seat": 2},
        ]},
        headers=_headers("staff"),
    )
    assert r.status_code == 200
    splits = r.json()["splits"]
    assert "1" in splits
    assert "2" in splits
    assert splits["1"] != splits["2"]


# ── Stripe mock payment intent + confirm ─────────────────────────────────────


def test_payment_intent_mock(client, pay_fixtures):
    order_id = _make_order_with_items(client, pay_fixtures, [pay_fixtures["steak_id"]])

    r = client.post(
        f"/api/orders/{order_id}/payment/intent",
        json={"payment_method": "card"},
        headers=_headers("staff"),
    )
    assert r.status_code == 200
    data = r.json()
    assert data["mock"] is True
    assert data["payment_intent_id"].startswith("pi_mock_")
    assert "client_secret" in data


def test_payment_confirm_mock(client, pay_fixtures):
    order_id = _make_order_with_items(client, pay_fixtures, [pay_fixtures["pasta_id"]])

    intent = client.post(
        f"/api/orders/{order_id}/payment/intent",
        json={"payment_method": "card"},
        headers=_headers("staff"),
    ).json()

    r = client.post(
        f"/api/orders/{order_id}/payment/confirm",
        json={"payment_intent_id": intent["payment_intent_id"],
              "payment_method": "card"},
        headers=_headers("staff"),
    )
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "paid"
    assert data["payment_method"] == "card"


def test_payment_intent_already_paid_rejected(client, pay_fixtures):
    order_id = _make_order_with_items(client, pay_fixtures, [pay_fixtures["salad_id"]])
    intent = client.post(
        f"/api/orders/{order_id}/payment/intent",
        json={}, headers=_headers("staff")
    ).json()
    client.post(
        f"/api/orders/{order_id}/payment/confirm",
        json={"payment_intent_id": intent["payment_intent_id"]},
        headers=_headers("staff"),
    )
    r = client.post(
        f"/api/orders/{order_id}/payment/intent",
        json={}, headers=_headers("staff")
    )
    assert r.status_code == 400


# ── floor plan layout ─────────────────────────────────────────────────────────


def test_save_layout(client, pay_fixtures):
    rid = pay_fixtures["restaurant_id"]
    # Create floor plan first
    client.put(
        f"/api/floor-plans/{rid}",
        json={"tables": [{"label": "A1", "seats": 4}]},
        headers=_headers("manager"),
    )
    floor = client.get(f"/api/floor-plans/{rid}", headers=_headers("staff")).json()
    table_id = floor["tables"][0]["id"]

    r = client.post(
        f"/api/floor-plans/{rid}/layout",
        json={"positions": [{"table_id": table_id, "x": 100.0, "y": 200.0,
                              "shape": "round"}]},
        headers=_headers("manager"),
    )
    assert r.status_code == 200
    assert r.json()["updated"] == 1

    # Verify position persisted
    floor2 = client.get(f"/api/floor-plans/{rid}", headers=_headers("staff")).json()
    tbl = next(t for t in floor2["tables"] if t["id"] == table_id)
    assert tbl["x"] == pytest.approx(100.0)
    assert tbl["y"] == pytest.approx(200.0)
    assert tbl["shape"] == "round"


# ── restaurants list ──────────────────────────────────────────────────────────


def test_list_restaurants(client, pay_fixtures):
    r = client.get("/api/restaurants", headers=_headers("owner"))
    assert r.status_code == 200
    data = r.json()
    assert len(data["restaurants"]) >= 1
    names = [r["name"] for r in data["restaurants"]]
    assert any("Pay Test" in n for n in names)


# ── shift report ──────────────────────────────────────────────────────────────


def test_shift_report(client, pay_fixtures):
    rid = pay_fixtures["restaurant_id"]
    # Open a shift
    shift_id = client.post(
        "/api/shifts/open",
        json={"restaurant_id": rid, "opening_cash": 0.0},
        headers=_headers("manager"),
    ).json()["id"]

    # Create + pay an order linked to this shift
    order_id = client.post(
        "/api/orders",
        json={"restaurant_id": rid, "shift_id": shift_id},
        headers=_headers("staff"),
    ).json()["id"]
    client.post(
        f"/api/orders/{order_id}/items",
        json={"items": [{"menu_item_id": pay_fixtures["steak_id"], "quantity": 1}]},
        headers=_headers("staff"),
    )
    intent = client.post(
        f"/api/orders/{order_id}/payment/intent",
        json={"payment_method": "card"},
        headers=_headers("staff"),
    ).json()
    client.post(
        f"/api/orders/{order_id}/payment/confirm",
        json={"payment_intent_id": intent["payment_intent_id"],
              "payment_method": "card"},
        headers=_headers("staff"),
    )

    r = client.get(f"/api/shifts/{shift_id}/report", headers=_headers("manager"))
    assert r.status_code == 200
    data = r.json()
    assert data["shift_id"] == shift_id
    assert data["order_count"] == 1
    assert data["gross_sales"] > 0
    assert "top_items" in data
    assert "payment_breakdown" in data


def test_shift_report_not_found(client):
    r = client.get("/api/shifts/999999/report", headers=_headers("manager"))
    assert r.status_code == 404


def test_shift_report_pdf(client, pay_fixtures):
    rid = pay_fixtures["restaurant_id"]
    shift_id = client.post(
        "/api/shifts/open",
        json={"restaurant_id": rid, "opening_cash": 0.0},
        headers=_headers("manager"),
    ).json()["id"]

    r = client.post(
        f"/api/shifts/{shift_id}/report/pdf",
        headers=_headers("manager"),
    )
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert len(r.content) > 100
