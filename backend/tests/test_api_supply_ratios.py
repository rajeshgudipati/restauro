"""
Tests for supply ratio CRUD endpoints.
"""

import pytest
from fastapi.testclient import TestClient

from restauro_api.main import app
from restauro_api.config import Settings, get_settings
from restauro_api.auth import get_current_user

import psycopg2
import os

TEST_DB_URL = os.environ.get(
    "DATABASE_URL", "postgresql://odoo:odoo@localhost:35432/restauro_dev"
)

TEST_SETTINGS = Settings(
    database_url=TEST_DB_URL,
    redis_url="redis://localhost:36379/0",
    jwt_secret="testsecret",
    odoo_url="http://localhost:8069",
    odoo_db="restauro_dev",
    odoo_master_password="x",
    odoo_admin_login="admin@restauro.local",
    odoo_admin_password="admin",
)

OWNER_USER = {"user_id": 1, "role": "owner", "restaurant_id": None}


@pytest.fixture(autouse=True)
def override_deps():
    app.dependency_overrides[get_settings] = lambda: TEST_SETTINGS
    app.dependency_overrides[get_current_user] = lambda: OWNER_USER
    yield
    app.dependency_overrides.clear()


@pytest.fixture(scope="module")
def db():
    conn = psycopg2.connect(TEST_DB_URL)
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture()
def restaurant_id(db):
    with db.cursor() as cur:
        cur.execute(
            """
            INSERT INTO restauro_restaurant
                (name, restaurant_slug, timezone,
                 create_uid, create_date, write_uid, write_date)
            VALUES ('SR Test Restaurant', 'sr-test-supply-ratios', 'UTC',
                    1, NOW(), 1, NOW())
            ON CONFLICT (restaurant_slug) DO UPDATE SET name = EXCLUDED.name
            RETURNING id
            """
        )
        rid = cur.fetchone()[0]
    yield rid
    with db.cursor() as cur:
        cur.execute("DELETE FROM restauro_supply_ratio WHERE restaurant_id = %s", (rid,))
        cur.execute("DELETE FROM restauro_restaurant WHERE id = %s", (rid,))


@pytest.fixture()
def product_id(db):
    # Use the first real supply product from the DB (seeded by supply_ratio_data.xml)
    with db.cursor() as cur:
        cur.execute(
            "SELECT id FROM product_template WHERE is_supply = TRUE ORDER BY id LIMIT 1"
        )
        row = cur.fetchone()
        assert row, "No supply products found — run scripts/seed_supply_products.py first"
    return row[0]


client = TestClient(app)


class TestListSupplyProducts:
    def test_returns_supply_items_only(self, db, product_id):
        resp = client.get("/api/supply-products")
        assert resp.status_code == 200
        items = resp.json()
        assert any(i["id"] == product_id for i in items)
        assert all(i.get("name") for i in items)

    def test_non_supply_product_excluded(self, db):
        with db.cursor() as cur:
            # Any product with is_supply=FALSE (standard Odoo products)
            cur.execute(
                "SELECT id FROM product_template WHERE is_supply = FALSE OR is_supply IS NULL LIMIT 1"
            )
            row = cur.fetchone()
            if not row:
                pytest.skip("No non-supply products in DB")
            non_supply_id = row[0]

        resp = client.get("/api/supply-products")
        ids = [i["id"] for i in resp.json()]
        assert non_supply_id not in ids


class TestCreateSupplyRatio:
    def test_create_ok(self, restaurant_id, product_id):
        resp = client.post(
            f"/api/restaurants/{restaurant_id}/supply-ratios",
            json={
                "product_id": product_id,
                "ratio_per_cover": 2.5,
                "buffer_pct": 10.0,
                "notes": "2-3 napkins per guest",
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["id"] > 0
        assert data["product_id"] == product_id
        assert data["ratio_per_cover"] == 2.5

    def test_duplicate_rejected(self, restaurant_id, product_id):
        client.post(
            f"/api/restaurants/{restaurant_id}/supply-ratios",
            json={"product_id": product_id, "ratio_per_cover": 1.0},
        )
        resp = client.post(
            f"/api/restaurants/{restaurant_id}/supply-ratios",
            json={"product_id": product_id, "ratio_per_cover": 2.0},
        )
        assert resp.status_code == 409

    def test_invalid_product_rejected(self, restaurant_id):
        resp = client.post(
            f"/api/restaurants/{restaurant_id}/supply-ratios",
            json={"product_id": 999999, "ratio_per_cover": 1.0},
        )
        assert resp.status_code == 422

    def test_missing_restaurant_rejected(self, product_id):
        resp = client.post(
            "/api/restaurants/999999/supply-ratios",
            json={"product_id": product_id, "ratio_per_cover": 1.0},
        )
        assert resp.status_code == 404


class TestListSupplyRatios:
    def test_returns_only_restaurant_ratios(self, db, restaurant_id, product_id):
        client.post(
            f"/api/restaurants/{restaurant_id}/supply-ratios",
            json={"product_id": product_id, "ratio_per_cover": 1.0},
        )
        resp = client.get(f"/api/restaurants/{restaurant_id}/supply-ratios")
        assert resp.status_code == 200
        items = resp.json()
        assert len(items) == 1
        assert items[0]["product_id"] == product_id
        assert items[0]["product_name"]  # joined field

    def test_empty_list_for_new_restaurant(self, restaurant_id):
        resp = client.get(f"/api/restaurants/{restaurant_id}/supply-ratios")
        assert resp.status_code == 200
        assert resp.json() == []


class TestUpdateSupplyRatio:
    def test_update_ok(self, restaurant_id, product_id):
        create_resp = client.post(
            f"/api/restaurants/{restaurant_id}/supply-ratios",
            json={"product_id": product_id, "ratio_per_cover": 1.0},
        )
        ratio_id = create_resp.json()["id"]
        resp = client.put(
            f"/api/restaurants/{restaurant_id}/supply-ratios/{ratio_id}",
            json={"ratio_per_cover": 3.0, "buffer_pct": 15.0},
        )
        assert resp.status_code == 200
        assert resp.json()["ratio_per_cover"] == 3.0

    def test_update_wrong_restaurant(self, restaurant_id, product_id):
        create_resp = client.post(
            f"/api/restaurants/{restaurant_id}/supply-ratios",
            json={"product_id": product_id, "ratio_per_cover": 1.0},
        )
        ratio_id = create_resp.json()["id"]
        resp = client.put(
            f"/api/restaurants/999999/supply-ratios/{ratio_id}",
            json={"ratio_per_cover": 9.0},
        )
        assert resp.status_code == 404

    def test_update_no_fields_rejected(self, restaurant_id, product_id):
        create_resp = client.post(
            f"/api/restaurants/{restaurant_id}/supply-ratios",
            json={"product_id": product_id, "ratio_per_cover": 1.0},
        )
        ratio_id = create_resp.json()["id"]
        resp = client.put(
            f"/api/restaurants/{restaurant_id}/supply-ratios/{ratio_id}",
            json={},
        )
        assert resp.status_code == 422


class TestDeleteSupplyRatio:
    def test_delete_ok(self, restaurant_id, product_id):
        create_resp = client.post(
            f"/api/restaurants/{restaurant_id}/supply-ratios",
            json={"product_id": product_id, "ratio_per_cover": 1.0},
        )
        ratio_id = create_resp.json()["id"]
        resp = client.delete(
            f"/api/restaurants/{restaurant_id}/supply-ratios/{ratio_id}"
        )
        assert resp.status_code == 204

        list_resp = client.get(f"/api/restaurants/{restaurant_id}/supply-ratios")
        assert all(i["id"] != ratio_id for i in list_resp.json())

    def test_delete_nonexistent(self, restaurant_id):
        resp = client.delete(
            f"/api/restaurants/{restaurant_id}/supply-ratios/999999"
        )
        assert resp.status_code == 404
