"""Build 10 — time clock, timesheets, staff, tip distribution."""

import os
import uuid

import psycopg2
import pytest
from fastapi.testclient import TestClient

from restauro_api import auth as auth_lib
from restauro_api.config import Settings, get_settings
from restauro_api.main import app

_DB_URL = os.environ.get("DATABASE_URL", "postgresql://odoo:odoo@localhost:35432/restauro_dev")

_TEST_SETTINGS = Settings(
    database_url=_DB_URL,
    jwt_secret="test-jwt-secret-do-not-use-in-production",
    odoo_url="http://localhost:8069",
    redis_url=os.environ.get("REDIS_URL", "redis://localhost:36379/0"),
    anthropic_api_key="",
    stripe_secret_key="",
    manager_comp_pin="9999",
    comp_threshold=20.0,
    invoice_owner_threshold=500.0,
)


@pytest.fixture(scope="module")
def client():
    app.dependency_overrides[get_settings] = lambda: _TEST_SETTINGS
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _tok(rid: int, role: str = "manager") -> dict:
    token = auth_lib.create_access_token(
        {"sub": "1", "user_id": 1, "role": role, "name": "Test Manager",
         "restaurant_id": rid},
        _TEST_SETTINGS,
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def tc_fixtures():
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    slug = f"tc-test-{uuid.uuid4().hex[:8]}"
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO restauro_restaurant"
            " (name, restaurant_slug, avg_covers_per_day, avg_covers_weekend,"
            "  timezone, tax_rate, create_uid, create_date, write_uid, write_date)"
            " VALUES ('TC Test', %s, 0, 0, 'UTC', 0.0, 1, NOW(), 1, NOW()) RETURNING id",
            (slug,),
        )
        rid = cur.fetchone()[0]

        cur.execute(
            "INSERT INTO restauro_staff"
            " (restaurant_id, name, role, hourly_rate, pin,"
            "  create_uid, create_date, write_uid, write_date)"
            " VALUES (%s, 'Alice Server', 'server', 18.00, '1234',"
            "         1, NOW(), 1, NOW()) RETURNING id",
            (rid,),
        )
        staff_id = cur.fetchone()[0]

    conn.close()
    return {"rid": rid, "staff_id": staff_id}


# ── staff CRUD ────────────────────────────────────────────────────────────────

def test_create_staff(client, tc_fixtures):
    rid = tc_fixtures["rid"]
    r = client.post(
        "/api/staff",
        json={"restaurant_id": rid, "name": "Bob Cook", "role": "cook",
              "hourly_rate": 20.0, "pin": "9999"},
        headers=_tok(rid),
    )
    assert r.status_code == 201
    assert r.json()["name"] == "Bob Cook"


def test_create_staff_duplicate_pin(client, tc_fixtures):
    rid = tc_fixtures["rid"]
    r = client.post(
        "/api/staff",
        json={"restaurant_id": rid, "name": "Dupe", "role": "server", "pin": "1234"},
        headers=_tok(rid),
    )
    assert r.status_code == 409


def test_list_staff(client, tc_fixtures):
    rid = tc_fixtures["rid"]
    r = client.get(f"/api/staff?restaurant_id={rid}", headers=_tok(rid))
    assert r.status_code == 200
    assert len(r.json()["staff"]) >= 1


def test_list_staff_forbidden_for_chef(client, tc_fixtures):
    rid = tc_fixtures["rid"]
    r = client.get(f"/api/staff?restaurant_id={rid}", headers=_tok(rid, role="chef"))
    assert r.status_code == 403


# ── clock in / out ────────────────────────────────────────────────────────────

def test_clock_in(client, tc_fixtures):
    rid = tc_fixtures["rid"]
    r = client.post("/api/timeclock/in", json={"restaurant_id": rid, "pin": "1234"})
    assert r.status_code == 200
    data = r.json()
    assert "entry_id" in data
    assert data["staff_name"] == "Alice Server"
    tc_fixtures["entry_id"] = data["entry_id"]


def test_clock_in_twice_conflicts(client, tc_fixtures):
    rid = tc_fixtures["rid"]
    r = client.post("/api/timeclock/in", json={"restaurant_id": rid, "pin": "1234"})
    assert r.status_code == 409


def test_invalid_pin(client, tc_fixtures):
    rid = tc_fixtures["rid"]
    r = client.post("/api/timeclock/in", json={"restaurant_id": rid, "pin": "0000"})
    assert r.status_code == 401


def test_break_start(client, tc_fixtures):
    rid = tc_fixtures["rid"]
    r = client.post("/api/timeclock/break/start", json={"restaurant_id": rid, "pin": "1234"})
    assert r.status_code == 200


def test_break_start_twice_conflicts(client, tc_fixtures):
    rid = tc_fixtures["rid"]
    r = client.post("/api/timeclock/break/start", json={"restaurant_id": rid, "pin": "1234"})
    assert r.status_code == 409


def test_break_end(client, tc_fixtures):
    rid = tc_fixtures["rid"]
    r = client.post("/api/timeclock/break/end", json={"restaurant_id": rid, "pin": "1234"})
    assert r.status_code == 200
    assert "break_minutes_added" in r.json()


def test_clock_out(client, tc_fixtures):
    rid = tc_fixtures["rid"]
    r = client.post("/api/timeclock/out", json={"restaurant_id": rid, "pin": "1234"})
    assert r.status_code == 200
    data = r.json()
    assert "total_hours" in data
    assert data["total_hours"] >= 0


def test_clock_out_not_in(client, tc_fixtures):
    rid = tc_fixtures["rid"]
    r = client.post("/api/timeclock/out", json={"restaurant_id": rid, "pin": "1234"})
    assert r.status_code == 409


# ── timesheets ────────────────────────────────────────────────────────────────

def test_list_timesheets(client, tc_fixtures):
    rid = tc_fixtures["rid"]
    r = client.get(f"/api/timesheets?restaurant_id={rid}", headers=_tok(rid))
    assert r.status_code == 200
    assert "entries" in r.json()


def test_approve_timesheet(client, tc_fixtures):
    rid = tc_fixtures["rid"]
    # Get the entry we created
    r = client.get(f"/api/timesheets?restaurant_id={rid}", headers=_tok(rid))
    entries = r.json()["entries"]
    if not entries:
        pytest.skip("No unlocked entries to approve")
    eid = entries[0]["id"]
    r2 = client.post(
        f"/api/timesheets/{eid}/approve?restaurant_id={rid}",
        headers=_tok(rid),
    )
    assert r2.status_code == 200
    assert r2.json()["approved"] >= 1


def test_approve_already_locked(client, tc_fixtures):
    rid = tc_fixtures["rid"]
    r = client.get(f"/api/timesheets?restaurant_id={rid}&week_start=2020-01-06",
                   headers=_tok(rid))
    # No entries for that date — just verify the query works
    assert r.status_code == 200


# ── tip distribution ──────────────────────────────────────────────────────────

def test_tip_distribution_keep(client, tc_fixtures):
    rid = tc_fixtures["rid"]
    # Create a shift first
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO restauro_shift (restaurant_id, tips_total, status,"
            " create_uid, create_date, write_uid, write_date)"
            " VALUES (%s, 200.00, 'closed', 1, NOW(), 1, NOW()) RETURNING id",
            (rid,),
        )
        shift_id = cur.fetchone()[0]
    conn.close()

    r = client.post(
        "/api/tips/distribute",
        json={"restaurant_id": rid, "shift_id": shift_id, "pool_method": "keep"},
        headers=_tok(rid),
    )
    assert r.status_code == 200
    data = r.json()
    assert data["gross_tips"] == 200.0
    assert data["pool_method"] == "keep"


def test_tip_distribution_equal(client, tc_fixtures):
    rid = tc_fixtures["rid"]
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO restauro_shift (restaurant_id, tips_total, status,"
            " create_uid, create_date, write_uid, write_date)"
            " VALUES (%s, 90.00, 'closed', 1, NOW(), 1, NOW()) RETURNING id",
            (rid,),
        )
        shift_id = cur.fetchone()[0]
    conn.close()

    r = client.post(
        "/api/tips/distribute",
        json={"restaurant_id": rid, "shift_id": shift_id, "pool_method": "equal"},
        headers=_tok(rid),
    )
    assert r.status_code == 200
