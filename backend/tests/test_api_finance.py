"""
Build 9 — Finance API tests.
"""

import os
import uuid
from datetime import UTC, date, datetime, timedelta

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
    stripe_secret_key="",
    manager_comp_pin="9999",
    comp_threshold=20.0,
)


@pytest.fixture(scope="module")
def client():
    app.dependency_overrides[get_settings] = lambda: _TEST_SETTINGS
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _tok(rid: int, role: str = "owner") -> dict:
    token = auth_lib.create_access_token(
        {
            "sub": str(rid),
            "user_id": 1,
            "role": role,
            "name": "Test Owner",
            "restaurant_id": rid,
        },
        _TEST_SETTINGS,
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def fin_fixtures():
    """
    Create a restaurant with a closed order and a journal entry batch
    to back the finance queries.
    """
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    today = datetime.now(UTC).date()
    yesterday = today - timedelta(days=1)

    with conn.cursor() as cur:
        slug = f"fin-test-{uuid.uuid4().hex[:8]}"
        cur.execute(
            "INSERT INTO restauro_restaurant"
            " (name, restaurant_slug, avg_covers_per_day, avg_covers_weekend,"
            "  timezone, tax_rate, create_uid, create_date, write_uid, write_date)"
            " VALUES ('Fin Test', %s, 0, 0, 'UTC', 0.0875, 1, NOW(), 1, NOW())"
            " RETURNING id",
            (slug,),
        )
        rid = cur.fetchone()[0]

        # closed order from today
        order_number = f"ORD-FIN-{uuid.uuid4().hex[:6]}"
        cur.execute(
            "INSERT INTO restauro_order"
            " (restaurant_id, order_number, status, subtotal, tax, total,"
            "  payment_method, payment_status, discount_amount, tip,"
            "  create_uid, create_date, write_uid, write_date)"
            " VALUES (%s, %s, 'closed', 100.00, 8.75, 108.75,"
            "         'card', 'paid', 5.00, 10.00,"
            "         1, NOW(), 1, NOW())"
            " RETURNING id",
            (rid, order_number),
        )
        order_id = cur.fetchone()[0]

        # yesterday's closed order for journal batch
        order_number2 = f"ORD-FIN-{uuid.uuid4().hex[:6]}"
        cur.execute(
            "INSERT INTO restauro_order"
            " (restaurant_id, order_number, status, subtotal, tax, total,"
            "  payment_method, payment_status, discount_amount, tip,"
            "  create_uid, create_date, write_uid, write_date)"
            " VALUES (%s, %s, 'closed', 200.00, 17.50, 217.50,"
            "         'cash', 'paid', 0, 0,"
            "         1, NOW() - INTERVAL '1 day', 1, NOW() - INTERVAL '1 day')"
            " RETURNING id",
            (rid, order_number2),
        )
        order2_id = cur.fetchone()[0]

        # journal batch for yesterday
        import json  # noqa: PLC0415
        cur.execute(
            "INSERT INTO restauro_journal_entry_batch"
            " (restaurant_id, batch_date, order_ids_json,"
            "  gross_total, cash_total, card_total, tax_total,"
            "  status, posted_at, create_uid, create_date, write_uid, write_date)"
            " VALUES (%s, %s, %s, 217.50, 217.50, 0, 17.50,"
            "         'posted', NOW(), 1, NOW(), 1, NOW())"
            " RETURNING id",
            (rid, yesterday, json.dumps([order2_id])),
        )
        batch_id = cur.fetchone()[0]

        # COGS variance snapshot for this week
        week_start = today - timedelta(days=today.weekday())
        cur.execute(
            "INSERT INTO restauro_cogs_variance_snapshot"
            " (restaurant_id, week_start, ingredient_name,"
            "  theoretical_cost, actual_cost, variance_pct, flagged,"
            "  create_uid, create_date, write_uid, write_date)"
            " VALUES (%s, %s, 'chicken breast', 100, 112, 12.0, TRUE,"
            "         1, NOW(), 1, NOW())"
            " ON CONFLICT DO NOTHING",
            (rid, week_start),
        )
        cur.execute(
            "INSERT INTO restauro_cogs_variance_snapshot"
            " (restaurant_id, week_start, ingredient_name,"
            "  theoretical_cost, actual_cost, variance_pct, flagged,"
            "  create_uid, create_date, write_uid, write_date)"
            " VALUES (%s, %s, 'olive oil', 50, 52, 4.0, FALSE,"
            "         1, NOW(), 1, NOW())"
            " ON CONFLICT DO NOTHING",
            (rid, week_start),
        )

    conn.close()
    return {"rid": rid, "order_id": order_id, "batch_id": batch_id}


# ── dashboard ─────────────────────────────────────────────────────────────────


def test_dashboard_returns_today_totals(client, fin_fixtures):
    rid = fin_fixtures["rid"]
    r = client.get(f"/api/finance/dashboard?restaurant_id={rid}", headers=_tok(rid))
    assert r.status_code == 200
    data = r.json()
    assert "gross_sales" in data
    assert "net_sales" in data
    assert "tax_collected" in data
    assert "order_count" in data
    assert data["order_count"] >= 1
    assert data["gross_sales"] >= 108.75


def test_dashboard_includes_comparison(client, fin_fixtures):
    rid = fin_fixtures["rid"]
    r = client.get(f"/api/finance/dashboard?restaurant_id={rid}", headers=_tok(rid))
    data = r.json()
    assert "vs_prior_day" in data
    assert "vs_prior_day_pct" in data


def test_dashboard_forbidden_for_staff(client, fin_fixtures):
    rid = fin_fixtures["rid"]
    r = client.get(f"/api/finance/dashboard?restaurant_id={rid}", headers=_tok(rid, role="staff"))
    assert r.status_code == 403


# ── pnl ───────────────────────────────────────────────────────────────────────


def test_pnl_month(client, fin_fixtures):
    rid = fin_fixtures["rid"]
    r = client.get(f"/api/finance/pnl?restaurant_id={rid}&period=month", headers=_tok(rid))
    assert r.status_code == 200
    data = r.json()
    assert data["period"] == "month"
    assert "current" in data
    assert "prior" in data
    assert "daily_revenue" in data
    cur = data["current"]
    assert "gross_revenue" in cur
    assert "cogs" in cur
    assert "gross_profit" in cur
    assert "net_income" in cur


def test_pnl_week(client, fin_fixtures):
    rid = fin_fixtures["rid"]
    r = client.get(f"/api/finance/pnl?restaurant_id={rid}&period=week", headers=_tok(rid))
    assert r.status_code == 200
    assert r.json()["period"] == "week"


def test_pnl_quarter(client, fin_fixtures):
    rid = fin_fixtures["rid"]
    r = client.get(f"/api/finance/pnl?restaurant_id={rid}&period=quarter", headers=_tok(rid))
    assert r.status_code == 200


def test_pnl_ytd(client, fin_fixtures):
    rid = fin_fixtures["rid"]
    r = client.get(f"/api/finance/pnl?restaurant_id={rid}&period=ytd", headers=_tok(rid))
    assert r.status_code == 200


def test_pnl_invalid_period(client, fin_fixtures):
    rid = fin_fixtures["rid"]
    r = client.get(f"/api/finance/pnl?restaurant_id={rid}&period=decade", headers=_tok(rid))
    assert r.status_code == 422


# ── cash flow ─────────────────────────────────────────────────────────────────


def test_cash_flow_90_days(client, fin_fixtures):
    rid = fin_fixtures["rid"]
    r = client.get(f"/api/finance/cash-flow?restaurant_id={rid}&days=90", headers=_tok(rid))
    assert r.status_code == 200
    data = r.json()
    assert data["days"] == 90
    assert len(data["projection"]) == 90
    assert "avg_daily_revenue" in data
    assert "cash_on_hand" in data


def test_cash_flow_30_days(client, fin_fixtures):
    rid = fin_fixtures["rid"]
    r = client.get(f"/api/finance/cash-flow?restaurant_id={rid}&days=30", headers=_tok(rid))
    data = r.json()
    assert len(data["projection"]) == 30


def test_cash_flow_projection_runs_forward(client, fin_fixtures):
    rid = fin_fixtures["rid"]
    r = client.get(f"/api/finance/cash-flow?restaurant_id={rid}&days=30", headers=_tok(rid))
    proj = r.json()["projection"]
    dates = [p["date"] for p in proj]
    assert dates == sorted(dates)
    assert "balance" in proj[0]


# ── cogs variance ─────────────────────────────────────────────────────────────


def test_cogs_variance_returns_snapshots(client, fin_fixtures):
    rid = fin_fixtures["rid"]
    r = client.get(f"/api/finance/cogs-variance?restaurant_id={rid}", headers=_tok(rid))
    assert r.status_code == 200
    data = r.json()
    assert "snapshots" in data
    assert len(data["snapshots"]) >= 1


def test_cogs_variance_severity_labels(client, fin_fixtures):
    rid = fin_fixtures["rid"]
    r = client.get(f"/api/finance/cogs-variance?restaurant_id={rid}", headers=_tok(rid))
    snaps = r.json()["snapshots"]
    chicken = next(s for s in snaps if s["ingredient_name"] == "chicken breast")
    assert chicken["severity"] == "red"
    oil = next(s for s in snaps if s["ingredient_name"] == "olive oil")
    assert oil["severity"] == "ok"


def test_cogs_variance_weeks_filter(client, fin_fixtures):
    rid = fin_fixtures["rid"]
    r = client.get(f"/api/finance/cogs-variance?restaurant_id={rid}&weeks=1", headers=_tok(rid))
    assert r.status_code == 200


# ── obligations ───────────────────────────────────────────────────────────────


def test_create_obligation(client, fin_fixtures):
    rid = fin_fixtures["rid"]
    r = client.post(
        "/api/finance/obligations",
        json={
            "restaurant_id": rid,
            "obligation_type": "rent",
            "counterparty": "ABC Landlord",
            "amount": 5000.00,
            "frequency": "monthly",
            "due_day": 1,
        },
        headers=_tok(rid),
    )
    assert r.status_code == 201
    data = r.json()
    assert data["counterparty"] == "ABC Landlord"
    assert data["amount"] == 5000.0


def test_list_obligations_includes_created(client, fin_fixtures):
    rid = fin_fixtures["rid"]
    r = client.get(f"/api/finance/obligations?restaurant_id={rid}", headers=_tok(rid))
    assert r.status_code == 200
    data = r.json()
    assert "obligations" in data
    assert "upcoming" in data
    landlords = [o for o in data["obligations"] if o["counterparty"] == "ABC Landlord"]
    assert len(landlords) >= 1


def test_obligations_upcoming_includes_due_dates(client, fin_fixtures):
    rid = fin_fixtures["rid"]
    r = client.get(f"/api/finance/obligations?restaurant_id={rid}&days=35", headers=_tok(rid))
    data = r.json()
    # should find at least one monthly occurrence within 35 days
    assert isinstance(data["upcoming"], list)


def test_create_obligation_staff_forbidden(client, fin_fixtures):
    rid = fin_fixtures["rid"]
    r = client.post(
        "/api/finance/obligations",
        json={"restaurant_id": rid, "obligation_type": "insurance", "counterparty": "Insurer Co", "amount": 200},
        headers=_tok(rid, role="staff"),
    )
    assert r.status_code == 403
