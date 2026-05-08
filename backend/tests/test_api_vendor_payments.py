"""Build 11 — vendor ACH payment scheduling."""

import os
import uuid
from datetime import date, timedelta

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
    payment_provider="",  # mock path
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
def vp_rid():
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    slug = f"vp-test-{uuid.uuid4().hex[:8]}"
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO restauro_restaurant"
            " (name, restaurant_slug, avg_covers_per_day, avg_covers_weekend,"
            "  timezone, tax_rate, create_uid, create_date, write_uid, write_date)"
            " VALUES ('VP Test', %s, 0, 0, 'UTC', 0.0, 1, NOW(), 1, NOW()) RETURNING id",
            (slug,),
        )
        rid = cur.fetchone()[0]
    conn.close()
    return rid


def _payload(rid: int, days: int = 7) -> dict:
    return {
        "restaurant_id": rid,
        "bill_id": 1001,
        "vendor_id": 1,
        "amount": 450.00,
        "scheduled_date": str(date.today() + timedelta(days=days)),
        "method": "ach",
    }


def test_schedule_payment_mock(client, vp_rid):
    r = client.post("/api/payments/schedule", json=_payload(vp_rid), headers=_tok(vp_rid))
    assert r.status_code == 201
    data = r.json()
    assert data["mock"] is True
    assert data["status"] == "mock_scheduled"
    assert data["amount"] == 450.00
    assert "id" in data


def test_list_upcoming_payments(client, vp_rid):
    r = client.get(f"/api/payments/upcoming?restaurant_id={vp_rid}", headers=_tok(vp_rid))
    assert r.status_code == 200
    data = r.json()
    assert "payments" in data
    assert len(data["payments"]) >= 1
    assert data["payments"][0]["method"] == "ach"


def test_cancel_payment(client, vp_rid):
    r = client.post("/api/payments/schedule", json=_payload(vp_rid, days=14), headers=_tok(vp_rid))
    ps_id = r.json()["id"]

    r = client.delete(f"/api/payments/{ps_id}?restaurant_id={vp_rid}", headers=_tok(vp_rid))
    assert r.status_code == 200
    assert r.json()["status"] == "cancelled"


def test_cancel_nonexistent_payment(client, vp_rid):
    r = client.delete(f"/api/payments/99999?restaurant_id={vp_rid}", headers=_tok(vp_rid))
    assert r.status_code == 404


def test_cancel_wrong_restaurant(client, vp_rid):
    r = client.post("/api/payments/schedule", json=_payload(vp_rid, days=21), headers=_tok(vp_rid))
    ps_id = r.json()["id"]

    r = client.delete(f"/api/payments/{ps_id}?restaurant_id=9999", headers=_tok(9999))
    assert r.status_code == 403


def test_plaid_webhook(client):
    r = client.post(
        "/api/webhooks/plaid",
        json={"webhook_type": "TRANSACTIONS", "webhook_code": "SYNC_UPDATES_AVAILABLE"},
    )
    assert r.status_code == 200
    assert r.json()["received"] is True
    assert r.json()["webhook_type"] == "TRANSACTIONS"


def test_modern_treasury_webhook(client):
    r = client.post(
        "/api/webhooks/modern-treasury",
        json={
            "event_type": "payment_order.status_updated",
            "data": {"id": "mt-pay-abc123", "status": "settled"},
        },
    )
    assert r.status_code == 200
    assert r.json()["received"] is True


def test_schedule_staff_forbidden(client, vp_rid):
    r = client.post(
        "/api/payments/schedule",
        json=_payload(vp_rid),
        headers=_tok(vp_rid, role="staff"),
    )
    assert r.status_code == 403


def test_cancelled_payment_excluded_from_upcoming(client, vp_rid):
    r = client.post("/api/payments/schedule", json=_payload(vp_rid, days=30), headers=_tok(vp_rid))
    ps_id = r.json()["id"]
    client.delete(f"/api/payments/{ps_id}?restaurant_id={vp_rid}", headers=_tok(vp_rid))

    r = client.get(f"/api/payments/upcoming?restaurant_id={vp_rid}", headers=_tok(vp_rid))
    ids = [p["id"] for p in r.json()["payments"]]
    assert ps_id not in ids
