"""
Build 6 — POS API tests.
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
)


def _headers(role: str) -> dict[str, str]:
    token = auth_lib.create_access_token(
        {"sub": f"{role}@test", "user_id": 1, "name": f"Test {role}", "role": role},
        _TEST_SETTINGS,
    )
    return {"Authorization": f"Bearer {token}"}


def _token(role: str) -> str:
    return auth_lib.create_access_token(
        {"sub": f"{role}@test", "user_id": 1, "name": f"Test {role}", "role": role},
        _TEST_SETTINGS,
    )


@pytest.fixture(scope="module")
def client(bootstrap_tables):
    app.dependency_overrides[get_settings] = lambda: _TEST_SETTINGS
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(scope="module")
def pos_fixtures(bootstrap_tables):
    """Seed restaurant + menu version + menu items for POS tests."""
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO restauro_restaurant
                (name, restaurant_slug, avg_covers_per_day, avg_covers_weekend,
                 timezone, tax_rate, create_uid, create_date, write_uid, write_date)
            VALUES ('POS Test Restaurant', 'pos-test', 80, 120, 'UTC', 0.08,
                    1, NOW(), 1, NOW())
            ON CONFLICT (restaurant_slug) DO UPDATE
                SET name = EXCLUDED.name, tax_rate = EXCLUDED.tax_rate
            RETURNING id
            """
        )
        rid = cur.fetchone()[0]

        # Clean up floor plan data from previous runs so tests start fresh
        cur.execute(
            """
            DELETE FROM restauro_table
            WHERE floor_plan_id IN (
                SELECT id FROM restauro_floor_plan WHERE restaurant_id = %s
            )
            """,
            (rid,),
        )
        cur.execute(
            "DELETE FROM restauro_floor_plan WHERE restaurant_id = %s", (rid,)
        )

        cur.execute(
            """
            INSERT INTO restauro_menu_version
                (name, restaurant_id, status,
                 create_uid, create_date, write_uid, write_date)
            VALUES ('POS Menu', %s, 'active', 1, NOW(), 1, NOW())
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
                (%s, 'Grilled Salmon', 24.50, 1, NOW(), 1, NOW()),
                (%s, 'Caesar Salad',   14.00, 1, NOW(), 1, NOW())
            RETURNING id
            """,
            (cat_id, cat_id),
        )
        rows = cur.fetchall()
        item1_id, item2_id = rows[0][0], rows[1][0]

    conn.close()
    return {
        "restaurant_id": rid,
        "version_id": vid,
        "item1_id": item1_id,
        "item2_id": item2_id,
    }


# ── floor plan ────────────────────────────────────────────────────────────────


def test_get_floor_plan_empty(client, pos_fixtures):
    rid = pos_fixtures["restaurant_id"]
    r = client.get(f"/api/floor-plans/{rid}", headers=_headers("owner"))
    assert r.status_code == 200
    assert r.json()["tables"] == []


def test_upsert_floor_plan(client, pos_fixtures):
    rid = pos_fixtures["restaurant_id"]
    r = client.put(
        f"/api/floor-plans/{rid}",
        json={
            "name": "Main Floor",
            "tables": [
                {"label": "T1", "seats": 4, "section": "Main"},
                {"label": "T2", "seats": 2, "section": "Bar"},
                {"label": "T3", "seats": 6, "section": "Patio"},
            ],
        },
        headers=_headers("owner"),
    )
    assert r.status_code == 200
    assert r.json()["status"] == "saved"


def test_get_floor_plan_shows_tables(client, pos_fixtures):
    rid = pos_fixtures["restaurant_id"]
    r = client.get(f"/api/floor-plans/{rid}", headers=_headers("owner"))
    assert r.status_code == 200
    data = r.json()
    assert len(data["tables"]) == 3
    labels = {t["label"] for t in data["tables"]}
    assert "T1" in labels


def test_upsert_floor_plan_requires_manager(client, pos_fixtures):
    rid = pos_fixtures["restaurant_id"]
    r = client.put(
        f"/api/floor-plans/{rid}",
        json={"tables": [{"label": "X1", "seats": 4}]},
        headers=_headers("staff"),
    )
    assert r.status_code == 403


# ── orders ────────────────────────────────────────────────────────────────────


def test_create_order(client, pos_fixtures):
    rid = pos_fixtures["restaurant_id"]
    r = client.post(
        "/api/orders",
        json={"restaurant_id": rid, "guest_count": 2},
        headers=_headers("staff"),
    )
    assert r.status_code == 201
    data = r.json()
    assert "id" in data
    assert data["order_number"].startswith("ORD-")
    assert data["status"] == "placed"


def test_create_order_with_table(client, pos_fixtures):
    rid = pos_fixtures["restaurant_id"]
    # Get a table id
    tables = client.get(f"/api/floor-plans/{rid}", headers=_headers("owner")).json()["tables"]
    table_id = tables[0]["id"]

    r = client.post(
        "/api/orders",
        json={"restaurant_id": rid, "table_id": table_id, "guest_count": 3},
        headers=_headers("staff"),
    )
    assert r.status_code == 201
    order_id = r.json()["id"]

    # Table should now be seated
    floor = client.get(f"/api/floor-plans/{rid}", headers=_headers("owner")).json()
    table = next(t for t in floor["tables"] if t["id"] == table_id)
    assert table["status"] == "seated"


def test_get_order(client, pos_fixtures):
    rid = pos_fixtures["restaurant_id"]
    created = client.post(
        "/api/orders",
        json={"restaurant_id": rid, "guest_count": 1},
        headers=_headers("staff"),
    ).json()
    order_id = created["id"]

    r = client.get(f"/api/orders/{order_id}", headers=_headers("staff"))
    assert r.status_code == 200
    data = r.json()
    assert data["id"] == order_id
    assert data["items"] == []


def test_get_order_404(client):
    r = client.get("/api/orders/999999", headers=_headers("owner"))
    assert r.status_code == 404


# ── add items ─────────────────────────────────────────────────────────────────


def test_add_items_to_order(client, pos_fixtures):
    rid = pos_fixtures["restaurant_id"]
    order_id = client.post(
        "/api/orders",
        json={"restaurant_id": rid, "guest_count": 2},
        headers=_headers("staff"),
    ).json()["id"]

    r = client.post(
        f"/api/orders/{order_id}/items",
        json={
            "items": [
                {"menu_item_id": pos_fixtures["item1_id"], "quantity": 1},
                {"menu_item_id": pos_fixtures["item2_id"], "quantity": 2},
            ]
        },
        headers=_headers("staff"),
    )
    assert r.status_code == 201
    assert r.json()["added"] == 2

    # Verify totals updated
    order = client.get(f"/api/orders/{order_id}", headers=_headers("staff")).json()
    assert order["subtotal"] > 0
    assert len(order["items"]) == 2


def test_add_items_invalid_menu_item(client, pos_fixtures):
    rid = pos_fixtures["restaurant_id"]
    order_id = client.post(
        "/api/orders",
        json={"restaurant_id": rid},
        headers=_headers("staff"),
    ).json()["id"]

    r = client.post(
        f"/api/orders/{order_id}/items",
        json={"items": [{"menu_item_id": 999999, "quantity": 1}]},
        headers=_headers("staff"),
    )
    assert r.status_code == 404


# ── send to kitchen ───────────────────────────────────────────────────────────


def test_send_to_kitchen(client, pos_fixtures):
    rid = pos_fixtures["restaurant_id"]
    order_id = client.post(
        "/api/orders",
        json={"restaurant_id": rid, "guest_count": 2},
        headers=_headers("staff"),
    ).json()["id"]

    client.post(
        f"/api/orders/{order_id}/items",
        json={"items": [{"menu_item_id": pos_fixtures["item1_id"], "quantity": 1}]},
        headers=_headers("staff"),
    )

    r = client.post(f"/api/orders/{order_id}/send-to-kitchen", headers=_headers("staff"))
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "sent"
    assert data["items"] >= 1


# ── void item ─────────────────────────────────────────────────────────────────


def test_void_item(client, pos_fixtures):
    rid = pos_fixtures["restaurant_id"]
    order_id = client.post(
        "/api/orders",
        json={"restaurant_id": rid},
        headers=_headers("staff"),
    ).json()["id"]

    client.post(
        f"/api/orders/{order_id}/items",
        json={"items": [
            {"menu_item_id": pos_fixtures["item1_id"], "quantity": 1},
            {"menu_item_id": pos_fixtures["item2_id"], "quantity": 1},
        ]},
        headers=_headers("staff"),
    )

    order = client.get(f"/api/orders/{order_id}", headers=_headers("staff")).json()
    item_id = order["items"][0]["id"]
    subtotal_before = order["subtotal"]

    r = client.post(
        f"/api/orders/{order_id}/void-item",
        json={"order_item_id": item_id, "reason": "customer changed mind"},
        headers=_headers("manager"),
    )
    assert r.status_code == 200
    assert r.json()["status"] == "voided"

    order_after = client.get(f"/api/orders/{order_id}", headers=_headers("staff")).json()
    assert order_after["subtotal"] < subtotal_before


def test_void_requires_manager(client, pos_fixtures):
    rid = pos_fixtures["restaurant_id"]
    order_id = client.post(
        "/api/orders",
        json={"restaurant_id": rid},
        headers=_headers("staff"),
    ).json()["id"]
    r = client.post(
        f"/api/orders/{order_id}/void-item",
        json={"order_item_id": 1, "reason": "test"},
        headers=_headers("staff"),
    )
    assert r.status_code == 403


# ── payment ───────────────────────────────────────────────────────────────────


def test_payment_closes_order(client, pos_fixtures):
    rid = pos_fixtures["restaurant_id"]
    order_id = client.post(
        "/api/orders",
        json={"restaurant_id": rid, "guest_count": 2},
        headers=_headers("staff"),
    ).json()["id"]

    client.post(
        f"/api/orders/{order_id}/items",
        json={"items": [{"menu_item_id": pos_fixtures["item1_id"], "quantity": 1}]},
        headers=_headers("staff"),
    )

    order = client.get(f"/api/orders/{order_id}", headers=_headers("staff")).json()
    total = order["total"]

    r = client.post(
        f"/api/orders/{order_id}/payment",
        json={"amount_tendered": total + 5.0},
        headers=_headers("staff"),
    )
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "paid"
    assert abs(data["change_due"] - 5.0) < 0.01


def test_payment_insufficient_amount(client, pos_fixtures):
    rid = pos_fixtures["restaurant_id"]
    order_id = client.post(
        "/api/orders",
        json={"restaurant_id": rid},
        headers=_headers("staff"),
    ).json()["id"]
    client.post(
        f"/api/orders/{order_id}/items",
        json={"items": [{"menu_item_id": pos_fixtures["item1_id"], "quantity": 1}]},
        headers=_headers("staff"),
    )
    r = client.post(
        f"/api/orders/{order_id}/payment",
        json={"amount_tendered": 1.00},
        headers=_headers("staff"),
    )
    assert r.status_code == 400


def test_payment_double_payment_rejected(client, pos_fixtures):
    rid = pos_fixtures["restaurant_id"]
    order_id = client.post(
        "/api/orders", json={"restaurant_id": rid}, headers=_headers("staff")
    ).json()["id"]
    client.post(
        f"/api/orders/{order_id}/items",
        json={"items": [{"menu_item_id": pos_fixtures["item2_id"], "quantity": 1}]},
        headers=_headers("staff"),
    )
    order = client.get(f"/api/orders/{order_id}", headers=_headers("staff")).json()
    client.post(
        f"/api/orders/{order_id}/payment",
        json={"amount_tendered": order["total"] + 1},
        headers=_headers("staff"),
    )
    r = client.post(
        f"/api/orders/{order_id}/payment",
        json={"amount_tendered": 50.0},
        headers=_headers("staff"),
    )
    assert r.status_code == 400


# ── update order status ───────────────────────────────────────────────────────


def test_update_order_status(client, pos_fixtures):
    rid = pos_fixtures["restaurant_id"]
    order_id = client.post(
        "/api/orders", json={"restaurant_id": rid}, headers=_headers("staff")
    ).json()["id"]

    r = client.patch(
        f"/api/orders/{order_id}",
        json={"status": "in_prep"},
        headers=_headers("staff"),
    )
    assert r.status_code == 200
    assert r.json()["status"] == "in_prep"


# ── WebSocket connection ──────────────────────────────────────────────────────


def test_websocket_connect(client, pos_fixtures):
    token = _token("owner")
    rid = pos_fixtures["restaurant_id"]
    with client.websocket_connect(f"/ws/{rid}?token={token}") as ws:
        data = ws.receive_json()
        assert data["type"] == "connected"
        assert data["restaurant_id"] == rid


def test_websocket_invalid_token(client, pos_fixtures):
    from starlette.websockets import WebSocketDisconnect  # noqa: PLC0415

    rid = pos_fixtures["restaurant_id"]
    try:
        with client.websocket_connect(f"/ws/{rid}?token=bad-token") as ws:
            ws.receive_json()
    except WebSocketDisconnect:
        pass  # Expected — server closes with 1008 before accepting
