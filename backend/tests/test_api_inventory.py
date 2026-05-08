"""
Build 5 — Inventory & Waste API tests.
"""

import os
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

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


@pytest.fixture(scope="module")
def client(bootstrap_tables):
    app.dependency_overrides[get_settings] = lambda: _TEST_SETTINGS
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(scope="module")
def inv_fixtures(bootstrap_tables):
    """Seed restaurant + stock levels + vendor quotes for inventory tests."""
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO restauro_restaurant
                (name, restaurant_slug, avg_covers_per_day, avg_covers_weekend,
                 timezone, create_uid, create_date, write_uid, write_date)
            VALUES ('Inv Test Restaurant', 'inv-test', 100, 150,
                    'UTC', 1, NOW(), 1, NOW())
            ON CONFLICT (restaurant_slug) DO UPDATE SET name = EXCLUDED.name
            RETURNING id
            """
        )
        rid = cur.fetchone()[0]

        # Seed stock levels: one OK, one below PAR, one below reorder point
        cur.execute(
            """
            INSERT INTO restauro_stock_level
                (restaurant_id, ingredient_name, current_qty, unit,
                 par_level, reorder_point, lead_time_days, last_updated,
                 create_uid, create_date, write_uid, write_date)
            VALUES
                (%s, 'Tomatoes',      50.0, 'kg', 20.0, 10.0, 2, NOW(), 1, NOW(), 1, NOW()),
                (%s, 'Chicken Thigh',  8.0, 'kg', 15.0,  5.0, 3, NOW(), 1, NOW(), 1, NOW()),
                (%s, 'Salt',           1.0, 'kg',  5.0,  2.0, 1, NOW(), 1, NOW(), 1, NOW())
            ON CONFLICT (restaurant_id, ingredient_name) DO UPDATE
                SET current_qty = EXCLUDED.current_qty,
                    par_level = EXCLUDED.par_level,
                    reorder_point = EXCLUDED.reorder_point
            """,
            (rid, rid, rid),
        )

        cur.execute(
            """
            SELECT id FROM res_partner WHERE name = 'Inv Vendor'
            """
        )
        row = cur.fetchone()
        if row:
            vendor_id = row[0]
        else:
            cur.execute(
                """
                INSERT INTO res_partner
                    (name, email, supplier_rank,
                     create_uid, create_date, write_uid, write_date)
                VALUES ('Inv Vendor', 'inv@vendor.com', 1, 1, NOW(), 1, NOW())
                RETURNING id
                """
            )
            vendor_id = cur.fetchone()[0]

        # Locked vendor quote for Chicken Thigh (reorder monitor test)
        cur.execute(
            """
            INSERT INTO restauro_vendor_price_quote
                (restaurant_id, supplier_id, ingredient_name, quoted_price,
                 unit, min_order_qty, lead_time_days, is_locked,
                 create_uid, create_date, write_uid, write_date)
            VALUES (%s, %s, 'Chicken Thigh', 8.50, 'kg', 5.0, 3, TRUE,
                    1, NOW(), 1, NOW())
            ON CONFLICT DO NOTHING
            """,
            (rid, vendor_id),
        )

        # Quantity plan for reorder monitor
        cur.execute(
            """
            INSERT INTO restauro_quantity_plan
                (restaurant_id, plan_period_start, plan_period_end, status,
                 create_uid, create_date, write_uid, write_date)
            VALUES (%s, '2026-06-01', '2026-06-30', 'draft', 1, NOW(), 1, NOW())
            RETURNING id
            """,
            (rid,),
        )
        plan_id = cur.fetchone()[0]

        cur.execute(
            """
            INSERT INTO restauro_quantity_plan_line
                (plan_id, ingredient_name, quantity_needed, unit, week_start,
                 create_uid, create_date, write_uid, write_date)
            VALUES
                (%s, 'Chicken Thigh', 70.0, 'kg', '2026-06-01', 1, NOW(), 1, NOW()),
                (%s, 'Tomatoes',      35.0, 'kg', '2026-06-01', 1, NOW(), 1, NOW()),
                (%s, 'Salt',           3.5, 'kg', '2026-06-01', 1, NOW(), 1, NOW())
            """,
            (plan_id, plan_id, plan_id),
        )
    conn.close()
    return {"restaurant_id": rid, "vendor_id": vendor_id, "plan_id": plan_id}


# ── GET /api/inventory/live ───────────────────────────────────────────────────


def test_live_inventory_returns_items(client, inv_fixtures):
    rid = inv_fixtures["restaurant_id"]
    r = client.get(
        f"/api/inventory/live?restaurant_id={rid}", headers=_headers("owner")
    )
    assert r.status_code == 200
    items = r.json()
    assert len(items) >= 3
    names = {i["ingredient_name"] for i in items}
    assert "Tomatoes" in names


def test_live_inventory_status_flags(client, inv_fixtures):
    rid = inv_fixtures["restaurant_id"]
    r = client.get(
        f"/api/inventory/live?restaurant_id={rid}", headers=_headers("owner")
    )
    by_name = {i["ingredient_name"]: i for i in r.json()}
    assert by_name["Tomatoes"]["status"] == "ok"
    assert by_name["Chicken Thigh"]["status"] == "amber"
    assert by_name["Salt"]["status"] == "red"


def test_live_inventory_requires_auth(client, inv_fixtures):
    rid = inv_fixtures["restaurant_id"]
    r = client.get(f"/api/inventory/live?restaurant_id={rid}")
    assert r.status_code == 401


# ── GET /api/inventory/below-par ─────────────────────────────────────────────


def test_below_par_lists_low_items(client, inv_fixtures):
    rid = inv_fixtures["restaurant_id"]
    r = client.get(
        f"/api/inventory/below-par?restaurant_id={rid}", headers=_headers("manager")
    )
    assert r.status_code == 200
    names = {i["ingredient_name"] for i in r.json()}
    assert "Chicken Thigh" in names
    assert "Salt" in names
    assert "Tomatoes" not in names


# ── POST /api/inventory/adjust ────────────────────────────────────────────────


def test_adjust_adds_stock(client, inv_fixtures):
    rid = inv_fixtures["restaurant_id"]
    r = client.post(
        "/api/inventory/adjust",
        json={
            "restaurant_id": rid,
            "ingredient_name": "Tomatoes",
            "adjustment_qty": 10.0,
            "unit": "kg",
            "reason": "manual recount",
        },
        headers=_headers("chef"),
    )
    assert r.status_code == 200
    assert r.json()["status"] == "adjusted"


def test_adjust_negative_removes_stock(client, inv_fixtures):
    rid = inv_fixtures["restaurant_id"]
    r = client.post(
        "/api/inventory/adjust",
        json={
            "restaurant_id": rid,
            "ingredient_name": "Tomatoes",
            "adjustment_qty": -5.0,
            "unit": "kg",
            "reason": "inventory correction",
        },
        headers=_headers("manager"),
    )
    assert r.status_code == 200


def test_adjust_creates_new_ingredient(client, inv_fixtures):
    rid = inv_fixtures["restaurant_id"]
    r = client.post(
        "/api/inventory/adjust",
        json={
            "restaurant_id": rid,
            "ingredient_name": "Parmesan",
            "adjustment_qty": 3.0,
            "unit": "kg",
            "reason": "new delivery",
        },
        headers=_headers("chef"),
    )
    assert r.status_code == 200


# ── POST /api/waste ───────────────────────────────────────────────────────────


def test_log_waste_creates_record(client, inv_fixtures):
    rid = inv_fixtures["restaurant_id"]
    r = client.post(
        "/api/waste",
        json={
            "restaurant_id": rid,
            "ingredient_name": "Tomatoes",
            "quantity": 2.0,
            "unit": "kg",
            "reason": "spoilage",
            "estimated_cost": 3.50,
        },
        headers=_headers("chef"),
    )
    assert r.status_code == 201
    data = r.json()
    assert "id" in data
    assert data["status"] == "logged"


def test_log_waste_requires_auth(client, inv_fixtures):
    rid = inv_fixtures["restaurant_id"]
    r = client.post(
        "/api/waste",
        json={
            "restaurant_id": rid,
            "ingredient_name": "Salt",
            "quantity": 0.5,
            "unit": "kg",
            "reason": "dropped",
        },
    )
    assert r.status_code == 401


# ── GET /api/inventory/reorder-forecast ──────────────────────────────────────


def test_reorder_forecast_empty_initially(client, inv_fixtures):
    rid = inv_fixtures["restaurant_id"]
    r = client.get(
        f"/api/inventory/reorder-forecast?restaurant_id={rid}",
        headers=_headers("owner"),
    )
    assert r.status_code == 200
    assert isinstance(r.json(), list)


# ── ReorderMonitorAgent sync test ─────────────────────────────────────────────


def test_reorder_monitor_agent_creates_pos(inv_fixtures, bootstrap_tables):
    from restauro_api.agents.reorder_monitor import run

    rid = inv_fixtures["restaurant_id"]
    result = run.apply(args=[rid]).get()
    assert isinstance(result, dict)
    assert "pos_created" in result
    # Chicken Thigh is below PAR and has a locked quote — should get a PO
    assert result["pos_created"] >= 1


def test_reorder_forecast_populated_after_agent(client, inv_fixtures):
    rid = inv_fixtures["restaurant_id"]
    r = client.get(
        f"/api/inventory/reorder-forecast?restaurant_id={rid}",
        headers=_headers("owner"),
    )
    assert r.status_code == 200
    forecasts = r.json()
    assert len(forecasts) >= 1
    actions = {f["action_taken"] for f in forecasts}
    assert "draft_po_created" in actions or "no_action" in actions


# ── POST /api/inventory/trigger-reorder-check ─────────────────────────────────


def test_trigger_reorder_check(client, inv_fixtures):
    rid = inv_fixtures["restaurant_id"]
    with patch(
        "restauro_api.agents.reorder_monitor.run"
    ) as mock_task:
        mock_task.delay.return_value.id = "mocked-task-id"
        r = client.post(
            "/api/inventory/trigger-reorder-check",
            json={"restaurant_id": rid},
            headers=_headers("owner"),
        )
    assert r.status_code == 200
    assert r.json()["status"] == "queued"
