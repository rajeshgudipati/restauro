"""
Build 4 — Procurement API tests.
"""

import os
from datetime import date, timedelta
from unittest.mock import MagicMock, patch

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
def proc_fixtures(bootstrap_tables):
    """
    Create a full procurement test dataset:
    restaurant, menu version, BOM lines, vendor, price quotes, quantity plan.
    """
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        # Restaurant with covers
        cur.execute(
            """
            INSERT INTO restauro_restaurant
                (name, restaurant_slug, avg_covers_per_day, avg_covers_weekend,
                 timezone, create_uid, create_date, write_uid, write_date)
            VALUES ('Proc Test Restaurant', 'proc-test', 120, 180,
                    'UTC', 1, NOW(), 1, NOW())
            ON CONFLICT (restaurant_slug) DO UPDATE
                SET avg_covers_per_day = 120, avg_covers_weekend = 180
            RETURNING id
            """
        )
        rid = cur.fetchone()[0]

        # Active menu version
        cur.execute(
            """
            INSERT INTO restauro_menu_version
                (name, restaurant_id, status,
                 create_uid, create_date, write_uid, write_date)
            VALUES ('Proc Test Menu', %s, 'active', 1, NOW(), 1, NOW())
            RETURNING id
            """,
            (rid,),
        )
        vid = cur.fetchone()[0]

        # Menu category + items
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
            VALUES (%s, 'Chicken Dish', 18.00, 1, NOW(), 1, NOW())
            RETURNING id
            """,
            (cat_id,),
        )
        item_id = cur.fetchone()[0]

        # BOM lines (confirmed)
        for ingredient, qty, unit in [
            ("Chicken Breast", 0.25, "kg"),
            ("Olive Oil", 0.02, "L"),
            ("Roma Tomatoes", 0.15, "kg"),
        ]:
            cur.execute(
                """
                INSERT INTO restauro_menu_bom_line
                    (menu_version_id, menu_item_id, ingredient_name,
                     quantity_per_portion, unit, wastage_factor,
                     net_quantity_per_portion, ai_confidence, chef_confirmed,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s, %s, %s, %s, %s, 1.0, %s, 0.95, true,
                        1, NOW(), 1, NOW())
                """,
                (vid, item_id, ingredient, qty, unit, qty),
            )

        # Vendor + price quotes
        cur.execute(
            """
            INSERT INTO res_partner
                (name, email, supplier_rank, customer_rank,
                 create_uid, create_date, write_uid, write_date)
            VALUES ('Test Supplier Co', 'supplier@test.com', 1, 0,
                    1, NOW(), 1, NOW())
            RETURNING id
            """
        )
        vendor_id = cur.fetchone()[0]

        quote_ids = []
        for ingredient, price, unit in [
            ("Chicken Breast", 4.50, "kg"),
            ("Olive Oil", 8.75, "L"),
            ("Roma Tomatoes", 2.20, "kg"),
        ]:
            cur.execute(
                """
                INSERT INTO restauro_vendor_price_quote
                    (restaurant_id, supplier_id, ingredient_name,
                     quoted_price, unit, min_order_qty, lead_time_days,
                     source, quoted_at, is_locked,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s, %s, %s, %s, %s, 1, 2, 'upload', NOW(), false,
                        1, NOW(), 1, NOW())
                RETURNING id
                """,
                (rid, vendor_id, ingredient, price, unit),
            )
            quote_ids.append(cur.fetchone()[0])

        # A confirmed quantity plan with lines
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

        for ingredient, qty, unit in [
            ("Chicken Breast", 50.0, "kg"),
            ("Olive Oil", 4.0, "L"),
            ("Roma Tomatoes", 30.0, "kg"),
        ]:
            cur.execute(
                """
                INSERT INTO restauro_quantity_plan_line
                    (plan_id, ingredient_name, week_start, quantity_needed,
                     unit, current_stock, net_to_order,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s, %s, '2026-06-01', %s, %s, 0, %s,
                        1, NOW(), 1, NOW())
                """,
                (plan_id, ingredient, qty, unit, qty),
            )

    conn.close()
    return {
        "restaurant_id": rid,
        "version_id": vid,
        "vendor_id": vendor_id,
        "quote_ids": quote_ids,
        "plan_id": plan_id,
    }


# ── quantity plan ─────────────────────────────────────────────────────────────


def test_generate_quantity_plan_queues_task(client, proc_fixtures):
    rid = proc_fixtures["restaurant_id"]
    mock_task = MagicMock()
    mock_task.id = "test-task-123"

    with patch(
        "restauro_api.agents.quantity_planner.run.delay", return_value=mock_task
    ):
        r = client.post(
            "/api/quantity-plan/generate",
            json={
                "restaurant_id": rid,
                "date_from": "2026-07-01",
                "date_to": "2026-07-31",
            },
            headers=_headers("owner"),
        )

    assert r.status_code == 202
    data = r.json()
    assert data["task_id"] == "test-task-123"
    assert data["status"] == "queued"


def test_generate_plan_requires_owner_or_manager(client, proc_fixtures):
    rid = proc_fixtures["restaurant_id"]
    r = client.post(
        "/api/quantity-plan/generate",
        json={"restaurant_id": rid, "date_from": "2026-07-01", "date_to": "2026-07-31"},
        headers=_headers("chef"),
    )
    assert r.status_code == 403


def test_get_quantity_plan(client, proc_fixtures):
    plan_id = proc_fixtures["plan_id"]
    r = client.get(f"/api/quantity-plan/{plan_id}", headers=_headers("owner"))
    assert r.status_code == 200
    data = r.json()
    assert data["id"] == plan_id
    assert len(data["lines"]) == 3
    line = data["lines"][0]
    assert "ingredient_name" in line
    assert "quantity_needed" in line
    assert "net_to_order" in line


def test_get_quantity_plan_404(client):
    r = client.get("/api/quantity-plan/999999", headers=_headers("owner"))
    assert r.status_code == 404


# ── price comparison ──────────────────────────────────────────────────────────


def test_price_comparison_returns_quotes(client, proc_fixtures):
    rid = proc_fixtures["restaurant_id"]
    r = client.get(
        f"/api/procurement/price-comparison?restaurant_id={rid}",
        headers=_headers("owner"),
    )
    assert r.status_code == 200
    data = r.json()
    assert data["total_ingredients"] == 3
    ingredients = {row["ingredient_name"] for row in data["ingredients"]}
    assert "Chicken Breast" in ingredients


def test_price_comparison_flags_cheapest(client, proc_fixtures):
    rid = proc_fixtures["restaurant_id"]
    r = client.get(
        f"/api/procurement/price-comparison?restaurant_id={rid}",
        headers=_headers("owner"),
    )
    data = r.json()
    for row in data["ingredients"]:
        # Single vendor — only quote should be cheapest
        cheapest = [q for q in row["quotes"] if q["is_cheapest"]]
        assert len(cheapest) >= 1


def test_price_comparison_empty_restaurant(client):
    r = client.get(
        "/api/procurement/price-comparison?restaurant_id=999999",
        headers=_headers("owner"),
    )
    assert r.status_code == 200
    assert r.json()["total_ingredients"] == 0


# ── lock prices ───────────────────────────────────────────────────────────────


def test_lock_prices(client, proc_fixtures):
    rid = proc_fixtures["restaurant_id"]
    qids = proc_fixtures["quote_ids"]
    r = client.post(
        "/api/procurement/lock-prices",
        json={"restaurant_id": rid, "quote_ids": qids},
        headers=_headers("owner"),
    )
    assert r.status_code == 200
    data = r.json()
    assert data["locked_count"] == len(qids)
    assert data["status"] == "locked"


def test_lock_prices_reflects_in_comparison(client, proc_fixtures):
    rid = proc_fixtures["restaurant_id"]
    r = client.get(
        f"/api/procurement/price-comparison?restaurant_id={rid}",
        headers=_headers("owner"),
    )
    data = r.json()
    locked = [
        q
        for row in data["ingredients"]
        for q in row["quotes"]
        if q["is_locked"]
    ]
    assert len(locked) == 3


# ── generate POs ──────────────────────────────────────────────────────────────


def test_generate_pos_no_locked_returns_400(client, proc_fixtures):
    rid = proc_fixtures["restaurant_id"]
    plan_id = proc_fixtures["plan_id"]

    # Unlock all first
    client.post(
        "/api/procurement/lock-prices",
        json={"restaurant_id": rid, "quote_ids": []},
        headers=_headers("owner"),
    )

    r = client.post(
        "/api/procurement/generate-pos",
        json={
            "restaurant_id": rid,
            "plan_id": plan_id,
            "needed_by_date": "2026-06-28",
        },
        headers=_headers("owner"),
    )
    assert r.status_code == 400


def test_generate_pos_creates_draft_pos(client, proc_fixtures):
    rid = proc_fixtures["restaurant_id"]
    qids = proc_fixtures["quote_ids"]
    plan_id = proc_fixtures["plan_id"]

    # Re-lock quotes
    client.post(
        "/api/procurement/lock-prices",
        json={"restaurant_id": rid, "quote_ids": qids},
        headers=_headers("owner"),
    )

    r = client.post(
        "/api/procurement/generate-pos",
        json={
            "restaurant_id": rid,
            "plan_id": plan_id,
            "needed_by_date": "2026-06-28",
        },
        headers=_headers("owner"),
    )
    assert r.status_code == 201
    data = r.json()
    assert data["count"] >= 1
    assert data["status"] == "draft"
    assert len(data["po_ids"]) >= 1


def test_generate_pos_invalid_plan(client, proc_fixtures):
    rid = proc_fixtures["restaurant_id"]
    qids = proc_fixtures["quote_ids"]
    client.post(
        "/api/procurement/lock-prices",
        json={"restaurant_id": rid, "quote_ids": qids},
        headers=_headers("owner"),
    )
    r = client.post(
        "/api/procurement/generate-pos",
        json={
            "restaurant_id": rid,
            "plan_id": 999999,
            "needed_by_date": "2026-06-28",
        },
        headers=_headers("owner"),
    )
    assert r.status_code == 404


# ── list POs ──────────────────────────────────────────────────────────────────


def test_list_pos(client, proc_fixtures):
    rid = proc_fixtures["restaurant_id"]
    r = client.get(
        f"/api/procurement/pos?restaurant_id={rid}", headers=_headers("owner")
    )
    assert r.status_code == 200
    pos = r.json()
    assert len(pos) >= 1
    po = pos[0]
    assert "po_number" in po
    assert po["status"] == "draft"
    assert po["total_amount"] > 0


# ── approve PO ────────────────────────────────────────────────────────────────


def test_approve_po(client, proc_fixtures):
    rid = proc_fixtures["restaurant_id"]
    pos = client.get(
        f"/api/procurement/pos?restaurant_id={rid}", headers=_headers("owner")
    ).json()
    draft_pos = [p for p in pos if p["status"] == "draft"]
    assert draft_pos, "Need at least one draft PO"
    po_id = draft_pos[0]["id"]

    r = client.post(
        f"/api/procurement/pos/{po_id}/approve", headers=_headers("owner")
    )
    assert r.status_code == 200
    data = r.json()
    assert data["po_id"] == po_id
    assert data["status"] in ("approved", "sent")


def test_approve_already_approved_returns_400(client, proc_fixtures):
    rid = proc_fixtures["restaurant_id"]
    pos = client.get(
        f"/api/procurement/pos?restaurant_id={rid}", headers=_headers("owner")
    ).json()
    approved = [p for p in pos if p["status"] in ("approved", "sent")]
    if not approved:
        pytest.skip("No approved PO to test double-approve")
    po_id = approved[0]["id"]
    r = client.post(
        f"/api/procurement/pos/{po_id}/approve", headers=_headers("owner")
    )
    assert r.status_code == 400


def test_approve_po_404(client):
    r = client.post(
        "/api/procurement/pos/999999/approve", headers=_headers("owner")
    )
    assert r.status_code == 404


# ── manual receiving ──────────────────────────────────────────────────────────


def test_manual_receiving_against_approved_po(client, proc_fixtures):
    rid = proc_fixtures["restaurant_id"]
    pos = client.get(
        f"/api/procurement/pos?restaurant_id={rid}", headers=_headers("owner")
    ).json()
    approved = [p for p in pos if p["status"] in ("approved", "sent")]
    if not approved:
        pytest.skip("No approved PO for receiving test")
    po_id = approved[0]["id"]

    r = client.post(
        "/api/receiving/manual",
        json={
            "po_id": po_id,
            "lines": [
                {"ingredient_name": "Chicken Breast", "received_qty": 50.0, "unit": "kg"},
            ],
        },
        headers=_headers("manager"),
    )
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "received"
    assert "discrepancies" in data
    assert "has_discrepancies" in data


def test_manual_receiving_detects_discrepancy(client, proc_fixtures):
    """Receiving 50% less than ordered should flag a discrepancy."""
    rid = proc_fixtures["restaurant_id"]

    # Need a fresh approved PO — create one
    qids = proc_fixtures["quote_ids"]
    plan_id = proc_fixtures["plan_id"]
    client.post(
        "/api/procurement/lock-prices",
        json={"restaurant_id": rid, "quote_ids": qids},
        headers=_headers("owner"),
    )
    gen = client.post(
        "/api/procurement/generate-pos",
        json={
            "restaurant_id": rid,
            "plan_id": plan_id,
            "needed_by_date": "2026-07-15",
        },
        headers=_headers("owner"),
    ).json()
    po_id = gen["po_ids"][0]
    client.post(f"/api/procurement/pos/{po_id}/approve", headers=_headers("owner"))

    r = client.post(
        "/api/receiving/manual",
        json={
            "po_id": po_id,
            "lines": [
                # Receive only 1 kg when far more was ordered → discrepancy
                {"ingredient_name": "Chicken Breast", "received_qty": 1.0, "unit": "kg"},
            ],
        },
        headers=_headers("manager"),
    )
    assert r.status_code == 200
    data = r.json()
    assert data["has_discrepancies"] is True
    assert len(data["discrepancies"]) >= 1
    disc = data["discrepancies"][0]
    assert disc["ingredient_name"] == "Chicken Breast"
    assert disc["diff_pct"] < -5


def test_manual_receiving_draft_po_returns_400(client, proc_fixtures):
    rid = proc_fixtures["restaurant_id"]

    # Create a fresh draft PO (lock + generate, don't approve)
    qids = proc_fixtures["quote_ids"]
    plan_id = proc_fixtures["plan_id"]
    client.post(
        "/api/procurement/lock-prices",
        json={"restaurant_id": rid, "quote_ids": qids},
        headers=_headers("owner"),
    )
    gen = client.post(
        "/api/procurement/generate-pos",
        json={
            "restaurant_id": rid,
            "plan_id": plan_id,
            "needed_by_date": "2026-08-01",
        },
        headers=_headers("owner"),
    ).json()
    draft_po_id = gen["po_ids"][0]

    r = client.post(
        "/api/receiving/manual",
        json={
            "po_id": draft_po_id,
            "lines": [{"ingredient_name": "Chicken Breast", "received_qty": 10.0, "unit": "kg"}],
        },
        headers=_headers("manager"),
    )
    assert r.status_code == 400


# ── vendor delivery webhook ───────────────────────────────────────────────────


def test_vendor_delivery_confirm_webhook(client, proc_fixtures):
    rid = proc_fixtures["restaurant_id"]
    pos = client.get(
        f"/api/procurement/pos?restaurant_id={rid}", headers=_headers("owner")
    ).json()
    if not pos:
        pytest.skip("No POs to confirm")
    po_number = pos[0]["po_number"]

    r = client.post(
        "/webhooks/vendor-delivery-confirm",
        json={"po_number": po_number, "confirmed_date": "2026-06-25"},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["confirmed_date"] == "2026-06-25"
    assert data["status"] == "confirmed"


def test_vendor_delivery_confirm_unknown_po(client):
    r = client.post(
        "/webhooks/vendor-delivery-confirm",
        json={"po_number": "PO-DOES-NOT-EXIST", "confirmed_date": "2026-06-25"},
    )
    assert r.status_code == 404


# ── quantity planner agent (synchronous apply) ────────────────────────────────


def test_quantity_planner_agent_creates_plan(bootstrap_tables):
    """Run the QuantityPlannerAgent synchronously and verify plan lines."""
    from restauro_api.agents.quantity_planner import run  # noqa: PLC0415

    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO restauro_restaurant
                (name, restaurant_slug, avg_covers_per_day, avg_covers_weekend,
                 timezone, create_uid, create_date, write_uid, write_date)
            VALUES ('Agent Test Restaurant', 'agent-test', 120, 180,
                    'UTC', 1, NOW(), 1, NOW())
            ON CONFLICT (restaurant_slug) DO UPDATE
                SET avg_covers_per_day=120, avg_covers_weekend=180
            RETURNING id
            """
        )
        rid = cur.fetchone()[0]

        cur.execute(
            """
            INSERT INTO restauro_menu_version
                (name, restaurant_id, status,
                 create_uid, create_date, write_uid, write_date)
            VALUES ('Agent Test Menu', %s, 'active', 1, NOW(), 1, NOW())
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
            VALUES (%s, 'Test Cat', 10, 1, NOW(), 1, NOW())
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
            VALUES (%s, 'Test Item', 15.00, 1, NOW(), 1, NOW())
            RETURNING id
            """,
            (cat_id,),
        )
        item_id = cur.fetchone()[0]

        for ing, qty, unit in [("Flour", 0.2, "kg"), ("Eggs", 2.0, "each")]:
            cur.execute(
                """
                INSERT INTO restauro_menu_bom_line
                    (menu_version_id, menu_item_id, ingredient_name,
                     quantity_per_portion, unit, wastage_factor,
                     net_quantity_per_portion, ai_confidence, chef_confirmed,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s, %s, %s, %s, %s, 1.0, %s, 0.9, true,
                        1, NOW(), 1, NOW())
                """,
                (vid, item_id, ing, qty, unit, qty),
            )
    conn.close()

    result = run.apply(args=[rid, "2026-07-01", "2026-07-07"]).get()

    assert "plan_id" in result
    assert result["total_lines"] > 0
    assert result["restaurant_id"] == rid

    # Verify quantities are plausible: Flour = 0.2kg/portion / 2 items
    # × (5 weekdays×120 + 2 weekend×180) = 0.1 × 960 × 1.10 ≈ 105.6
    conn2 = psycopg2.connect(_DB_URL)
    with conn2.cursor() as cur:
        cur.execute(
            "SELECT ingredient_name, quantity_needed FROM restauro_quantity_plan_line"
            " WHERE plan_id = %s ORDER BY ingredient_name",
            (result["plan_id"],),
        )
        lines = {r[0]: float(r[1]) for r in cur.fetchall()}
    conn2.close()

    assert "Flour" in lines
    assert "Eggs" in lines
    # With safety buffer, both should be > 0
    assert lines["Flour"] > 0
    assert lines["Eggs"] > 0
