"""
Build 8 — KDS list, per-item status, sync pull/push, Stripe Terminal tests.
"""

import os
import uuid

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


@pytest.fixture(scope="module")
def client():
    app.dependency_overrides[get_settings] = lambda: _TEST_SETTINGS
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _tok(role: str = "owner") -> dict:
    token = auth_lib.create_access_token(
        {"sub": "1", "user_id": 1, "role": role, "name": "Test User"},
        _TEST_SETTINGS,
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def kds_fixtures():
    """
    Create a restaurant, floor plan, menu version, and two orders
    (one in_prep, one placed) for KDS tests.
    """
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        slug = f"kds-test-{uuid.uuid4().hex[:8]}"
        cur.execute(
            "INSERT INTO restauro_restaurant"
            " (name, restaurant_slug, avg_covers_per_day, avg_covers_weekend,"
            "  timezone, tax_rate,"
            "  create_uid, create_date, write_uid, write_date)"
            " VALUES ('KDS Test', %s, 0, 0, 'UTC', 0.0,"
            "         1, NOW(), 1, NOW()) RETURNING id",
            (slug,),
        )
        rid = cur.fetchone()[0]

        # menu version + category + item
        cur.execute(
            "INSERT INTO restauro_menu_version (name, restaurant_id, status,"
            " create_uid, create_date, write_uid, write_date)"
            " VALUES ('v1', %s, 'active', 1, NOW(), 1, NOW()) RETURNING id",
            (rid,),
        )
        mv_id = cur.fetchone()[0]
        cur.execute(
            "INSERT INTO restauro_menu_category (menu_version_id, name,"
            " create_uid, create_date, write_uid, write_date)"
            " VALUES (%s, 'Mains', 1, NOW(), 1, NOW()) RETURNING id",
            (mv_id,),
        )
        cat_id = cur.fetchone()[0]
        cur.execute(
            "INSERT INTO restauro_menu_item (category_id, name, price,"
            " create_uid, create_date, write_uid, write_date)"
            " VALUES (%s, 'Burger', 12.00, 1, NOW(), 1, NOW()) RETURNING id",
            (cat_id,),
        )
        item_id = cur.fetchone()[0]

        # order in_prep
        cur.execute(
            "INSERT INTO restauro_order (restaurant_id, order_number, status,"
            " subtotal, tax, total, payment_status,"
            " create_uid, create_date, write_uid, write_date)"
            " VALUES (%s, 'KDS-001', 'in_prep', 12.00, 0, 12.00, 'pending',"
            " 1, NOW(), 1, NOW()) RETURNING id",
            (rid,),
        )
        order_prep_id = cur.fetchone()[0]
        cur.execute(
            "INSERT INTO restauro_order_item (order_id, menu_item_id, item_name,"
            " quantity, unit_price, status, sent_at,"
            " create_uid, create_date, write_uid, write_date)"
            " VALUES (%s, %s, 'Burger', 1, 12.00, 'in_prep', NOW(),"
            " 1, NOW(), 1, NOW()) RETURNING id",
            (order_prep_id, item_id),
        )
        order_item_id = cur.fetchone()[0]

        # order placed (not in_prep)
        cur.execute(
            "INSERT INTO restauro_order (restaurant_id, order_number, status,"
            " subtotal, tax, total, payment_status,"
            " create_uid, create_date, write_uid, write_date)"
            " VALUES (%s, 'KDS-002', 'placed', 12.00, 0, 12.00, 'pending',"
            " 1, NOW(), 1, NOW()) RETURNING id",
            (rid,),
        )
        order_placed_id = cur.fetchone()[0]

    conn.close()
    yield {
        "restaurant_id": rid,
        "menu_item_id": item_id,
        "order_prep_id": order_prep_id,
        "order_item_id": order_item_id,
        "order_placed_id": order_placed_id,
    }

    # cleanup
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(
            "DELETE FROM restauro_order_item WHERE order_id IN"
            " (SELECT id FROM restauro_order WHERE restaurant_id = %s)",
            (rid,),
        )
        cur.execute("DELETE FROM restauro_order WHERE restaurant_id = %s", (rid,))
        cur.execute(
            "DELETE FROM restauro_menu_item WHERE category_id IN"
            " (SELECT id FROM restauro_menu_category WHERE menu_version_id = %s)",
            (mv_id,),
        )
        cur.execute(
            "DELETE FROM restauro_menu_category WHERE menu_version_id = %s",
            (mv_id,),
        )
        cur.execute("DELETE FROM restauro_menu_version WHERE id = %s", (mv_id,))
        cur.execute("DELETE FROM restauro_restaurant WHERE id = %s", (rid,))
    conn.close()


# ── list orders ───────────────────────────────────────────────────────────────


def test_list_orders_returns_all(client, kds_fixtures):
    rid = kds_fixtures["restaurant_id"]
    r = client.get(f"/api/orders?restaurant_id={rid}", headers=_tok())
    assert r.status_code == 200
    orders = r.json()["orders"]
    assert len(orders) >= 2


def test_list_orders_filter_status(client, kds_fixtures):
    rid = kds_fixtures["restaurant_id"]
    r = client.get(f"/api/orders?restaurant_id={rid}&status=in_prep", headers=_tok())
    assert r.status_code == 200
    orders = r.json()["orders"]
    assert all(o["status"] == "in_prep" for o in orders)
    assert any(o["order_number"] == "KDS-001" for o in orders)


def test_list_orders_includes_items_and_sent_at(client, kds_fixtures):
    rid = kds_fixtures["restaurant_id"]
    r = client.get(f"/api/orders?restaurant_id={rid}&status=in_prep", headers=_tok())
    assert r.status_code == 200
    order = next(
        o for o in r.json()["orders"] if o["order_number"] == "KDS-001"
    )
    assert len(order["items"]) >= 1
    assert order["items"][0]["item_name"] == "Burger"
    assert order["sent_at"] is not None


def test_list_orders_no_status_filter_returns_placed(client, kds_fixtures):
    rid = kds_fixtures["restaurant_id"]
    r = client.get(f"/api/orders?restaurant_id={rid}", headers=_tok())
    assert r.status_code == 200
    numbers = [o["order_number"] for o in r.json()["orders"]]
    assert "KDS-002" in numbers


# ── per-item status update ────────────────────────────────────────────────────


def test_update_item_status_to_ready(client, kds_fixtures):
    order_id = kds_fixtures["order_prep_id"]
    item_id = kds_fixtures["order_item_id"]
    r = client.patch(
        f"/api/orders/{order_id}/items/{item_id}",
        json={"status": "ready"},
        headers=_tok(),
    )
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ready"
    # All items ready → order auto-advances
    assert data["order_ready"] is True


def test_update_item_invalid_status(client, kds_fixtures):
    order_id = kds_fixtures["order_prep_id"]
    item_id = kds_fixtures["order_item_id"]
    r = client.patch(
        f"/api/orders/{order_id}/items/{item_id}",
        json={"status": "voided"},
        headers=_tok(),
    )
    assert r.status_code == 400


def test_update_item_not_found(client, kds_fixtures):
    r = client.patch(
        "/api/orders/999999/items/999999",
        json={"status": "ready"},
        headers=_tok(),
    )
    assert r.status_code == 404


# ── sync pull ─────────────────────────────────────────────────────────────────


def test_sync_pull_returns_orders(client, kds_fixtures):
    rid = kds_fixtures["restaurant_id"]
    r = client.get(
        f"/api/orders/sync?restaurant_id={rid}&since=2000-01-01T00:00:00Z",
        headers=_tok(),
    )
    assert r.status_code == 200
    data = r.json()
    assert "orders" in data
    assert len(data["orders"]) >= 2


def test_sync_pull_future_since_returns_empty(client, kds_fixtures):
    rid = kds_fixtures["restaurant_id"]
    r = client.get(
        f"/api/orders/sync?restaurant_id={rid}&since=2099-01-01T00:00:00Z",
        headers=_tok(),
    )
    assert r.status_code == 200
    assert r.json()["orders"] == []


def test_sync_pull_invalid_since(client, kds_fixtures):
    rid = kds_fixtures["restaurant_id"]
    r = client.get(
        f"/api/orders/sync?restaurant_id={rid}&since=not-a-date",
        headers=_tok(),
    )
    assert r.status_code == 400


def test_sync_pull_order_fields(client, kds_fixtures):
    rid = kds_fixtures["restaurant_id"]
    r = client.get(
        f"/api/orders/sync?restaurant_id={rid}&since=2000-01-01T00:00:00Z",
        headers=_tok(),
    )
    orders = r.json()["orders"]
    first = orders[0]
    for key in ("id", "order_number", "status", "payment_status",
                "total", "updated_at", "device_id", "sync_status"):
        assert key in first


# ── sync push ─────────────────────────────────────────────────────────────────


def test_sync_push_creates_order(client, kds_fixtures):
    rid = kds_fixtures["restaurant_id"]
    item_id = kds_fixtures["menu_item_id"]
    local_id = f"offline-{uuid.uuid4()}"
    r = client.post(
        "/api/orders/sync/push",
        json={
            "orders": [
                {
                    "device_id": "ipad-001",
                    "local_order_id": local_id,
                    "restaurant_id": rid,
                    "guest_count": 2,
                    "items": [{"menu_item_id": item_id, "quantity": 1}],
                }
            ]
        },
        headers=_tok(),
    )
    assert r.status_code == 200
    data = r.json()
    assert data["count"] == 1
    assert data["synced"][0]["created"] is True
    assert data["synced"][0]["local_id"] == local_id
    assert data["synced"][0]["server_id"] > 0


def test_sync_push_idempotent(client, kds_fixtures):
    rid = kds_fixtures["restaurant_id"]
    item_id = kds_fixtures["menu_item_id"]
    local_id = f"offline-{uuid.uuid4()}"
    payload = {
        "orders": [
            {
                "device_id": "ipad-002",
                "local_order_id": local_id,
                "restaurant_id": rid,
                "guest_count": 1,
                "items": [{"menu_item_id": item_id, "quantity": 1}],
            }
        ]
    }
    r1 = client.post("/api/orders/sync/push", json=payload, headers=_tok())
    r2 = client.post("/api/orders/sync/push", json=payload, headers=_tok())
    assert r1.status_code == 200
    assert r2.status_code == 200
    s1 = r1.json()["synced"][0]["server_id"]
    s2 = r2.json()["synced"][0]["server_id"]
    # Same server_id — no duplicate
    assert s1 == s2
    assert r2.json()["synced"][0]["created"] is False


def test_sync_push_empty_batch(client, kds_fixtures):
    r = client.post(
        "/api/orders/sync/push", json={"orders": []}, headers=_tok()
    )
    assert r.status_code == 200
    assert r.json()["count"] == 0


# ── Stripe Terminal ───────────────────────────────────────────────────────────


def test_terminal_connection_token_mock(client):
    r = client.post("/api/stripe/terminal/connection-token", headers=_tok())
    assert r.status_code == 200
    data = r.json()
    assert data["secret"] == "mock_connection_token"
    assert data["mock"] is True


def test_terminal_payment_intent_mock(client, kds_fixtures):
    order_id = kds_fixtures["order_placed_id"]
    r = client.post(
        "/api/stripe/terminal/payment-intent",
        json={"order_id": order_id},
        headers=_tok(),
    )
    assert r.status_code == 200
    data = r.json()
    assert data["payment_intent_id"].startswith("pi_terminal_mock_")
    assert data["mock"] is True
    assert data["amount"] > 0


def test_terminal_payment_intent_order_not_found(client):
    r = client.post(
        "/api/stripe/terminal/payment-intent",
        json={"order_id": 999999},
        headers=_tok(),
    )
    assert r.status_code == 404
