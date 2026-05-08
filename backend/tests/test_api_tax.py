"""Build 11 — tax calendar, remittance reports, and product tax codes."""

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
    tax_provider="",  # mock path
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
def tax_fixtures():
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    slug = f"tax-test-{uuid.uuid4().hex[:8]}"

    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO restauro_restaurant"
            " (name, restaurant_slug, avg_covers_per_day, avg_covers_weekend,"
            "  timezone, tax_rate, create_uid, create_date, write_uid, write_date)"
            " VALUES ('Tax Test', %s, 0, 0, 'UTC', 0.0, 1, NOW(), 1, NOW()) RETURNING id",
            (slug,),
        )
        rid = cur.fetchone()[0]

        cur.execute(
            """
            INSERT INTO restauro_tax_remittance
              (restaurant_id, jurisdiction, period_start, period_end,
               collected_amount, rate_source, status,
               create_uid, create_date, write_uid, write_date)
            VALUES (%s,'CA','2024-01-01','2024-01-31',1250.00,'mock','pending',
                    1,NOW(),1,NOW())
            RETURNING id
            """,
            (rid,),
        )
        remittance_id = cur.fetchone()[0]

        cur.execute(
            """
            INSERT INTO restauro_product_tax_code
              (restaurant_id, product_category_name, avalara_tax_code, taxjar_tax_code,
               create_uid, create_date, write_uid, write_date)
            VALUES (%s,'Food','SR_food','20010',1,NOW(),1,NOW())
            RETURNING id
            """,
            (rid,),
        )
        code_id = cur.fetchone()[0]

    conn.close()
    return {"rid": rid, "remittance_id": remittance_id, "code_id": code_id}


def test_tax_calendar_mock_when_empty(client):
    """Restaurant with no remittance records returns mock deadlines."""
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    slug = f"tax-empty-{uuid.uuid4().hex[:8]}"
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO restauro_restaurant"
            " (name, restaurant_slug, avg_covers_per_day, avg_covers_weekend,"
            "  timezone, tax_rate, create_uid, create_date, write_uid, write_date)"
            " VALUES ('Empty Tax', %s, 0, 0, 'UTC', 0.0, 1, NOW(), 1, NOW()) RETURNING id",
            (slug,),
        )
        fresh_rid = cur.fetchone()[0]
    conn.close()

    r = client.get(f"/api/tax/calendar?restaurant_id={fresh_rid}", headers=_tok(fresh_rid))
    assert r.status_code == 200
    data = r.json()
    assert data["mock"] is True
    assert len(data["deadlines"]) >= 1


def test_tax_calendar_with_real_data(client, tax_fixtures):
    rid = tax_fixtures["rid"]
    r = client.get(f"/api/tax/calendar?restaurant_id={rid}", headers=_tok(rid))
    assert r.status_code == 200
    data = r.json()
    assert data["mock"] is False
    assert len(data["deadlines"]) >= 1
    dl = data["deadlines"][0]
    assert dl["jurisdiction"] == "CA"
    assert "due_date" in dl
    assert "days_remaining" in dl


def test_remittance_report_shows_records(client, tax_fixtures):
    rid = tax_fixtures["rid"]
    r = client.get(f"/api/tax/remittance-report?restaurant_id={rid}", headers=_tok(rid))
    assert r.status_code == 200
    data = r.json()
    assert len(data["reports"]) >= 1
    rpt = data["reports"][0]
    assert rpt["collected_amount"] == 1250.0
    assert rpt["status"] == "pending"
    assert rpt["jurisdiction"] == "CA"


def test_mark_filed(client, tax_fixtures):
    rid = tax_fixtures["rid"]
    rem_id = tax_fixtures["remittance_id"]
    r = client.post(
        f"/api/tax/remittance/{rem_id}/mark-filed?restaurant_id={rid}",
        headers=_tok(rid),
    )
    assert r.status_code == 200
    assert r.json()["status"] == "filed"


def test_mark_filed_not_found(client, tax_fixtures):
    rid = tax_fixtures["rid"]
    r = client.post(
        f"/api/tax/remittance/99999/mark-filed?restaurant_id={rid}",
        headers=_tok(rid),
    )
    assert r.status_code == 404


def test_mark_filed_wrong_restaurant(client, tax_fixtures):
    rem_id = tax_fixtures["remittance_id"]
    r = client.post(
        f"/api/tax/remittance/{rem_id}/mark-filed?restaurant_id=9999",
        headers=_tok(9999),
    )
    assert r.status_code == 403


def test_list_product_codes(client, tax_fixtures):
    rid = tax_fixtures["rid"]
    r = client.get(f"/api/tax/product-codes?restaurant_id={rid}", headers=_tok(rid))
    assert r.status_code == 200
    data = r.json()
    assert len(data["product_codes"]) >= 1
    assert data["product_codes"][0]["avalara_tax_code"] == "SR_food"


def test_update_product_code(client, tax_fixtures):
    rid = tax_fixtures["rid"]
    code_id = tax_fixtures["code_id"]
    r = client.put(
        f"/api/tax/product-codes/{code_id}?restaurant_id={rid}",
        json={"avalara_tax_code": "SR_food_v2", "taxjar_tax_code": "20010v2"},
        headers=_tok(rid),
    )
    assert r.status_code == 200
    assert r.json()["status"] == "updated"

    # Verify the update persisted
    r2 = client.get(f"/api/tax/product-codes?restaurant_id={rid}", headers=_tok(rid))
    codes = r2.json()["product_codes"]
    updated = next(c for c in codes if c["id"] == code_id)
    assert updated["avalara_tax_code"] == "SR_food_v2"


def test_update_product_code_not_found(client, tax_fixtures):
    rid = tax_fixtures["rid"]
    r = client.put(
        f"/api/tax/product-codes/99999?restaurant_id={rid}",
        json={"avalara_tax_code": "X"},
        headers=_tok(rid),
    )
    assert r.status_code == 404


def test_generate_tax_remittance_task(tax_fixtures):
    from restauro_api.tasks.tax_remittance import generate_tax_remittance

    rid = tax_fixtures["rid"]
    result = generate_tax_remittance.apply(
        args=[rid, "2024-02-01", "2024-02-29"]
    ).get()
    assert result["restaurant_id"] == rid
    assert result["jurisdiction"] == "CA"
    assert "remittance_id" in result
    assert result["collected_amount"] >= 0


def test_reconcile_payments_task():
    from restauro_api.tasks.reconciliation import reconcile_payments

    result = reconcile_payments.apply().get()
    assert "reconciled" in result
    assert "flagged" in result
    assert "ran_at" in result
