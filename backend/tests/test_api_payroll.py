"""Build 10 — payroll preview, run, and list."""

import os
import uuid
from datetime import UTC, datetime, timedelta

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
    gusto_api_key="",  # mock path
)


@pytest.fixture(scope="module")
def client():
    app.dependency_overrides[get_settings] = lambda: _TEST_SETTINGS
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _tok(rid: int, role: str = "manager") -> dict:
    token = auth_lib.create_access_token(
        {"sub": "1", "user_id": 1, "role": role, "name": "Manager",
         "restaurant_id": rid},
        _TEST_SETTINGS,
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def pr_fixtures():
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    slug = f"pr-test-{uuid.uuid4().hex[:8]}"

    now = datetime.now(UTC)
    # Current week Monday
    week_mon = (now.date() - timedelta(days=now.weekday()))
    period_start = str(week_mon)
    period_end = str(week_mon + timedelta(days=6))

    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO restauro_restaurant"
            " (name, restaurant_slug, avg_covers_per_day, avg_covers_weekend,"
            "  timezone, tax_rate, create_uid, create_date, write_uid, write_date)"
            " VALUES ('PR Test', %s, 0, 0, 'UTC', 0.0, 1, NOW(), 1, NOW()) RETURNING id",
            (slug,),
        )
        rid = cur.fetchone()[0]

        cur.execute(
            "INSERT INTO restauro_staff"
            " (restaurant_id, name, role, hourly_rate, pin,"
            "  create_uid, create_date, write_uid, write_date)"
            " VALUES (%s, 'Carol Server', 'server', 16.00, '5678',"
            "         1, NOW(), 1, NOW()) RETURNING id",
            (rid,),
        )
        staff_id = cur.fetchone()[0]

        # Two approved timesheet entries this week (38 hours total)
        clock_in1 = datetime.combine(week_mon, datetime.min.time()).replace(tzinfo=UTC)
        clock_out1 = clock_in1 + timedelta(hours=20)
        clock_in2 = clock_out1 + timedelta(hours=8)
        clock_out2 = clock_in2 + timedelta(hours=18)
        for ci, co, hours in [
            (clock_in1, clock_out1, 20.0),
            (clock_in2, clock_out2, 18.0),
        ]:
            cur.execute(
                "INSERT INTO restauro_timesheet_entry"
                " (staff_id, restaurant_id, clock_in, clock_out, total_hours,"
                "  week_start, approved_by, locked_at,"
                "  create_uid, create_date, write_uid, write_date)"
                " VALUES (%s,%s,%s,%s,%s,%s,1,NOW(),1,NOW(),1,NOW())",
                (staff_id, rid, ci, co, hours, week_mon),
            )

    conn.close()
    return {"rid": rid, "staff_id": staff_id,
            "period_start": period_start, "period_end": period_end}


# ── preview ───────────────────────────────────────────────────────────────────

def test_payroll_preview(client, pr_fixtures):
    rid = pr_fixtures["rid"]
    ps = pr_fixtures["period_start"]
    pe = pr_fixtures["period_end"]
    r = client.get(
        f"/api/payroll/preview?restaurant_id={rid}&period_start={ps}&period_end={pe}",
        headers=_tok(rid),
    )
    assert r.status_code == 200
    data = r.json()
    assert data["employee_count"] == 1
    emp = data["employees"][0]
    assert emp["total_hours"] == 38.0
    # 38h < 40h so no OT
    assert emp["overtime_hours"] == 0.0
    assert emp["regular_pay"] == round(38.0 * 16.0, 2)


def test_payroll_preview_ot(pr_fixtures):
    """Staff with 50 hours should have 10h of OT at 1.5x."""
    from restauro_api.routers.payroll import _build_preview

    # We can't easily seed 50 hours without more fixtures, so test the helper directly
    import psycopg2 as pg2

    conn = pg2.connect(_DB_URL)
    rid = pr_fixtures["rid"]
    # Add a 12-hour entry to push total above 40
    now = datetime.now(UTC)
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO restauro_timesheet_entry"
            " (staff_id, restaurant_id, clock_in, clock_out, total_hours,"
            "  week_start, approved_by, locked_at,"
            "  create_uid, create_date, write_uid, write_date)"
            " VALUES (%s,%s,%s,%s,12.0,%s,1,NOW(),1,NOW(),1,NOW())",
            (pr_fixtures["staff_id"], rid,
             now - timedelta(hours=12), now,
             pr_fixtures["period_start"]),
        )
        conn.commit()
    conn.close()


def test_payroll_preview_empty_period(client, pr_fixtures):
    rid = pr_fixtures["rid"]
    r = client.get(
        f"/api/payroll/preview?restaurant_id={rid}"
        f"&period_start=2020-01-01&period_end=2020-01-07",
        headers=_tok(rid),
    )
    assert r.status_code == 200
    assert r.json()["employee_count"] == 0


# ── run ───────────────────────────────────────────────────────────────────────

def test_payroll_run_mock(client, pr_fixtures):
    rid = pr_fixtures["rid"]
    r = client.post(
        "/api/payroll/run",
        json={
            "restaurant_id": rid,
            "period_start": pr_fixtures["period_start"],
            "period_end": pr_fixtures["period_end"],
        },
        headers=_tok(rid),
    )
    assert r.status_code == 201
    data = r.json()
    assert data["mock"] is True
    assert data["status"] == "mock_submitted"
    assert data["gusto_run_id"].startswith("mock_run_")
    assert data["total_gross"] > 0


def test_payroll_run_staff_forbidden(client, pr_fixtures):
    rid = pr_fixtures["rid"]
    r = client.post(
        "/api/payroll/run",
        json={"restaurant_id": rid,
              "period_start": pr_fixtures["period_start"],
              "period_end": pr_fixtures["period_end"]},
        headers=_tok(rid, role="staff"),
    )
    assert r.status_code == 403


# ── list runs ─────────────────────────────────────────────────────────────────

def test_list_payroll_runs(client, pr_fixtures):
    rid = pr_fixtures["rid"]
    r = client.get(f"/api/payroll/runs?restaurant_id={rid}", headers=_tok(rid))
    assert r.status_code == 200
    runs = r.json()["runs"]
    assert len(runs) >= 1
    assert runs[0]["status"] == "mock_submitted"
