"""
Build 4 — Menu Calendar API tests.
"""

import os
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
def cal_fixtures(bootstrap_tables):
    """Create a restaurant + active menu version for calendar tests."""
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO restauro_restaurant
                (name, restaurant_slug, avg_covers_per_day, avg_covers_weekend,
                 timezone, create_uid, create_date, write_uid, write_date)
            VALUES ('Cal Test Restaurant', 'cal-test', 100, 150,
                    'UTC', 1, NOW(), 1, NOW())
            ON CONFLICT (restaurant_slug) DO UPDATE SET name = EXCLUDED.name
            RETURNING id
            """
        )
        rid = cur.fetchone()[0]

        cur.execute(
            """
            INSERT INTO restauro_menu_version
                (name, restaurant_id, status,
                 create_uid, create_date, write_uid, write_date)
            VALUES ('Cal Test Menu', %s, 'active', 1, NOW(), 1, NOW())
            RETURNING id
            """,
            (rid,),
        )
        vid = cur.fetchone()[0]
    conn.close()
    return {"restaurant_id": rid, "version_id": vid}


# ── list ──────────────────────────────────────────────────────────────────────


def test_list_calendar_empty(client, cal_fixtures):
    rid = cal_fixtures["restaurant_id"]
    r = client.get(f"/api/menu/calendar?restaurant_id={rid}", headers=_headers("owner"))
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_list_calendar_requires_auth(client, cal_fixtures):
    rid = cal_fixtures["restaurant_id"]
    r = client.get(f"/api/menu/calendar?restaurant_id={rid}")
    assert r.status_code == 401


# ── create ────────────────────────────────────────────────────────────────────


def test_create_calendar_entry(client, cal_fixtures):
    rid = cal_fixtures["restaurant_id"]
    vid = cal_fixtures["version_id"]
    r = client.post(
        "/api/menu/calendar",
        json={
            "restaurant_id": rid,
            "menu_version_id": vid,
            "starts_on": "2026-06-01",
            "ends_on": "2026-06-30",
            "calendar_type": "regular",
            "priority": 10,
        },
        headers=_headers("owner"),
    )
    assert r.status_code == 201
    data = r.json()
    assert "id" in data
    assert data["status"] == "created"


def test_create_calendar_requires_manager_or_owner(client, cal_fixtures):
    rid = cal_fixtures["restaurant_id"]
    vid = cal_fixtures["version_id"]
    r = client.post(
        "/api/menu/calendar",
        json={
            "restaurant_id": rid,
            "menu_version_id": vid,
            "starts_on": "2026-07-01",
            "ends_on": "2026-07-31",
            "calendar_type": "regular",
        },
        headers=_headers("chef"),
    )
    assert r.status_code == 403


def test_create_calendar_invalid_version(client, cal_fixtures):
    rid = cal_fixtures["restaurant_id"]
    r = client.post(
        "/api/menu/calendar",
        json={
            "restaurant_id": rid,
            "menu_version_id": 999999,
            "starts_on": "2026-06-01",
            "ends_on": "2026-06-30",
        },
        headers=_headers("owner"),
    )
    assert r.status_code == 404


def test_create_calendar_holiday_type(client, cal_fixtures):
    rid = cal_fixtures["restaurant_id"]
    vid = cal_fixtures["version_id"]
    r = client.post(
        "/api/menu/calendar",
        json={
            "restaurant_id": rid,
            "menu_version_id": vid,
            "starts_on": "2026-07-04",
            "ends_on": "2026-07-04",
            "calendar_type": "holiday",
            "priority": 100,
        },
        headers=_headers("owner"),
    )
    assert r.status_code == 201


# ── list after create ─────────────────────────────────────────────────────────


def test_list_calendar_shows_entries(client, cal_fixtures):
    rid = cal_fixtures["restaurant_id"]
    r = client.get(f"/api/menu/calendar?restaurant_id={rid}", headers=_headers("owner"))
    assert r.status_code == 200
    entries = r.json()
    assert len(entries) >= 1
    entry = entries[0]
    assert "menu_version_id" in entry
    assert "calendar_type" in entry
    assert "starts_on" in entry


# ── update ────────────────────────────────────────────────────────────────────


def test_update_calendar_entry(client, cal_fixtures):
    rid = cal_fixtures["restaurant_id"]
    # Get first entry id
    entries = client.get(
        f"/api/menu/calendar?restaurant_id={rid}", headers=_headers("owner")
    ).json()
    entry_id = entries[0]["id"]

    r = client.put(
        f"/api/menu/calendar/{entry_id}",
        json={"priority": 20},
        headers=_headers("owner"),
    )
    assert r.status_code == 200
    assert r.json()["status"] == "updated"


def test_update_calendar_404(client):
    r = client.put(
        "/api/menu/calendar/999999",
        json={"priority": 5},
        headers=_headers("owner"),
    )
    assert r.status_code == 404


def test_update_no_fields_returns_no_change(client, cal_fixtures):
    rid = cal_fixtures["restaurant_id"]
    entries = client.get(
        f"/api/menu/calendar?restaurant_id={rid}", headers=_headers("owner")
    ).json()
    entry_id = entries[0]["id"]

    r = client.put(
        f"/api/menu/calendar/{entry_id}", json={}, headers=_headers("owner")
    )
    assert r.status_code == 200
    assert r.json()["status"] == "no_change"


# ── active menu ───────────────────────────────────────────────────────────────


def test_active_menu_returns_entry(client, cal_fixtures):
    rid = cal_fixtures["restaurant_id"]
    r = client.get(
        f"/api/menu/active?restaurant_id={rid}&date=2026-06-15",
        headers=_headers("owner"),
    )
    assert r.status_code == 200
    data = r.json()
    assert data["menu_version_id"] == cal_fixtures["version_id"]
    assert data["date"] == "2026-06-15"


def test_active_menu_no_entry(client, cal_fixtures):
    rid = cal_fixtures["restaurant_id"]
    r = client.get(
        f"/api/menu/active?restaurant_id={rid}&date=2020-01-01",
        headers=_headers("owner"),
    )
    assert r.status_code == 200
    assert r.json()["menu_version_id"] is None


def test_active_menu_priority_holiday_wins(client, cal_fixtures):
    """Holiday entry (priority=100) should win over regular (priority=10)."""
    rid = cal_fixtures["restaurant_id"]
    r = client.get(
        f"/api/menu/active?restaurant_id={rid}&date=2026-07-04",
        headers=_headers("owner"),
    )
    assert r.status_code == 200
    data = r.json()
    assert data["calendar_type"] == "holiday"


# ── delete ────────────────────────────────────────────────────────────────────


def test_delete_calendar_entry(client, cal_fixtures):
    rid = cal_fixtures["restaurant_id"]
    # Create a throwaway entry
    vid = cal_fixtures["version_id"]
    created = client.post(
        "/api/menu/calendar",
        json={
            "restaurant_id": rid,
            "menu_version_id": vid,
            "starts_on": "2026-09-01",
            "ends_on": "2026-09-30",
        },
        headers=_headers("owner"),
    ).json()
    entry_id = created["id"]

    r = client.delete(
        f"/api/menu/calendar/{entry_id}", headers=_headers("owner")
    )
    assert r.status_code == 204

    # Verify gone
    r2 = client.delete(
        f"/api/menu/calendar/{entry_id}", headers=_headers("owner")
    )
    assert r2.status_code == 404
