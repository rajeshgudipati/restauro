"""
Build 6 — Shifts API tests.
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


@pytest.fixture(scope="module")
def client(bootstrap_tables):
    app.dependency_overrides[get_settings] = lambda: _TEST_SETTINGS
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(scope="module")
def shift_restaurant(bootstrap_tables):
    """Seed a restaurant for shift tests."""
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO restauro_restaurant
                (name, restaurant_slug, avg_covers_per_day, avg_covers_weekend,
                 timezone, tax_rate, create_uid, create_date, write_uid, write_date)
            VALUES ('Shift Test Restaurant', 'shift-test', 60, 90, 'UTC', 0.09,
                    1, NOW(), 1, NOW())
            ON CONFLICT (restaurant_slug) DO UPDATE
                SET name = EXCLUDED.name
            RETURNING id
            """
        )
        rid = cur.fetchone()[0]
    conn.close()
    return {"restaurant_id": rid}


# ── open shift ────────────────────────────────────────────────────────────────


def test_open_shift(client, shift_restaurant):
    rid = shift_restaurant["restaurant_id"]
    r = client.post(
        "/api/shifts/open",
        json={"restaurant_id": rid, "opening_cash": 200.0},
        headers=_headers("manager"),
    )
    assert r.status_code == 200
    data = r.json()
    assert "id" in data
    assert data["status"] == "open"


def test_open_shift_default_cash(client, shift_restaurant):
    rid = shift_restaurant["restaurant_id"]
    r = client.post(
        "/api/shifts/open",
        json={"restaurant_id": rid},
        headers=_headers("staff"),
    )
    assert r.status_code == 200
    assert r.json()["status"] == "open"


# ── close shift ───────────────────────────────────────────────────────────────


def test_close_shift(client, shift_restaurant):
    rid = shift_restaurant["restaurant_id"]
    shift_id = client.post(
        "/api/shifts/open",
        json={"restaurant_id": rid, "opening_cash": 100.0},
        headers=_headers("manager"),
    ).json()["id"]

    r = client.post(
        f"/api/shifts/{shift_id}/close",
        json={"closing_cash": 105.0},
        headers=_headers("manager"),
    )
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "closed"
    assert "expected_cash" in data
    assert "variance" in data
    assert "variance_flagged" in data


def test_close_shift_not_found(client):
    r = client.post(
        "/api/shifts/999999/close",
        json={"closing_cash": 0.0},
        headers=_headers("manager"),
    )
    assert r.status_code == 404


def test_close_shift_already_closed(client, shift_restaurant):
    rid = shift_restaurant["restaurant_id"]
    shift_id = client.post(
        "/api/shifts/open",
        json={"restaurant_id": rid, "opening_cash": 50.0},
        headers=_headers("manager"),
    ).json()["id"]

    client.post(
        f"/api/shifts/{shift_id}/close",
        json={"closing_cash": 50.0},
        headers=_headers("manager"),
    )

    r = client.post(
        f"/api/shifts/{shift_id}/close",
        json={"closing_cash": 50.0},
        headers=_headers("manager"),
    )
    assert r.status_code == 400


# ── variance flagging ─────────────────────────────────────────────────────────


def test_variance_flagged_when_large(client, shift_restaurant):
    rid = shift_restaurant["restaurant_id"]
    shift_id = client.post(
        "/api/shifts/open",
        json={"restaurant_id": rid, "opening_cash": 200.0},
        headers=_headers("manager"),
    ).json()["id"]

    # Close with a $20 variance (> $5 threshold)
    r = client.post(
        f"/api/shifts/{shift_id}/close",
        json={"closing_cash": 220.0},
        headers=_headers("manager"),
    )
    assert r.status_code == 200
    data = r.json()
    assert data["variance_flagged"] is True


def test_variance_not_flagged_when_small(client, shift_restaurant):
    rid = shift_restaurant["restaurant_id"]
    shift_id = client.post(
        "/api/shifts/open",
        json={"restaurant_id": rid, "opening_cash": 100.0},
        headers=_headers("manager"),
    ).json()["id"]

    # No orders on this shift → expected_cash=0; close with 0.0 → variance=0
    r = client.post(
        f"/api/shifts/{shift_id}/close",
        json={"closing_cash": 0.0},
        headers=_headers("manager"),
    )
    assert r.status_code == 200
    assert r.json()["variance_flagged"] is False


# ── shift summary ─────────────────────────────────────────────────────────────


def test_get_shift_summary(client, shift_restaurant):
    rid = shift_restaurant["restaurant_id"]
    shift_id = client.post(
        "/api/shifts/open",
        json={"restaurant_id": rid, "opening_cash": 300.0},
        headers=_headers("manager"),
    ).json()["id"]

    r = client.get(f"/api/shifts/{shift_id}/summary", headers=_headers("staff"))
    assert r.status_code == 200
    data = r.json()
    assert data["id"] == shift_id
    assert data["status"] == "open"
    assert data["opening_cash"] == 300.0
    assert "order_count" in data
    assert "gross_sales" in data
    assert "cash_collected" in data


def test_get_shift_summary_not_found(client):
    r = client.get("/api/shifts/999999/summary", headers=_headers("staff"))
    assert r.status_code == 404


def test_get_shift_summary_after_close(client, shift_restaurant):
    rid = shift_restaurant["restaurant_id"]
    shift_id = client.post(
        "/api/shifts/open",
        json={"restaurant_id": rid, "opening_cash": 150.0},
        headers=_headers("manager"),
    ).json()["id"]

    client.post(
        f"/api/shifts/{shift_id}/close",
        json={"closing_cash": 150.0},
        headers=_headers("manager"),
    )

    r = client.get(f"/api/shifts/{shift_id}/summary", headers=_headers("staff"))
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "closed"
    assert data["closed_at"] is not None
