"""Build 11 — bank account linking and balance."""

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
    plaid_client_id="",
    payment_provider="",
    tax_provider="",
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
def bank_rid():
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    slug = f"bank-test-{uuid.uuid4().hex[:8]}"
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO restauro_restaurant"
            " (name, restaurant_slug, avg_covers_per_day, avg_covers_weekend,"
            "  timezone, tax_rate, create_uid, create_date, write_uid, write_date)"
            " VALUES ('Bank Test', %s, 0, 0, 'UTC', 0.0, 1, NOW(), 1, NOW()) RETURNING id",
            (slug,),
        )
        rid = cur.fetchone()[0]
    conn.close()
    return rid


def test_bank_link_returns_mock_token(client, bank_rid):
    r = client.post(f"/api/bank/link?restaurant_id={bank_rid}", headers=_tok(bank_rid))
    assert r.status_code == 200
    data = r.json()
    assert data["mock"] is True
    assert "link_token" in data
    assert data["link_token"] == "link-sandbox-mock-token-restauro"


def test_bank_link_exchange_stores_account(client, bank_rid):
    r = client.post(
        "/api/bank/link/exchange",
        json={
            "restaurant_id": bank_rid,
            "public_token": "public-sandbox-abc123",
            "account_name": "Business Checking",
            "account_mask": "4321",
        },
        headers=_tok(bank_rid),
    )
    assert r.status_code == 201
    data = r.json()
    assert data["mock"] is True
    assert data["status"] == "linked"
    assert data["account_mask"] == "4321"
    assert "bank_account_id" in data


def test_bank_balance_after_link(client, bank_rid):
    r = client.get(f"/api/bank/balance?restaurant_id={bank_rid}", headers=_tok(bank_rid))
    assert r.status_code == 200
    data = r.json()
    assert data["mock"] is True
    assert data["balance"] == 10_000.0


def test_bank_balance_no_account_mock(client):
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    slug = f"bank-empty-{uuid.uuid4().hex[:8]}"
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO restauro_restaurant"
            " (name, restaurant_slug, avg_covers_per_day, avg_covers_weekend,"
            "  timezone, tax_rate, create_uid, create_date, write_uid, write_date)"
            " VALUES ('Empty Bank', %s, 0, 0, 'UTC', 0.0, 1, NOW(), 1, NOW()) RETURNING id",
            (slug,),
        )
        fresh_rid = cur.fetchone()[0]
    conn.close()

    r = client.get(f"/api/bank/balance?restaurant_id={fresh_rid}", headers=_tok(fresh_rid))
    assert r.status_code == 200
    assert r.json()["mock"] is True
    assert r.json()["balance"] == 10_000.0


def test_bank_link_staff_forbidden(client, bank_rid):
    r = client.post(
        f"/api/bank/link?restaurant_id={bank_rid}", headers=_tok(bank_rid, role="staff")
    )
    assert r.status_code == 403


def test_bank_exchange_idempotent(client, bank_rid):
    """Second exchange replaces the first — only one account per restaurant."""
    r = client.post(
        "/api/bank/link/exchange",
        json={
            "restaurant_id": bank_rid,
            "public_token": "public-sandbox-xyz999",
            "account_name": "Savings",
            "account_mask": "8888",
        },
        headers=_tok(bank_rid),
    )
    assert r.status_code == 201
    assert r.json()["account_mask"] == "8888"

    r2 = client.get(f"/api/bank/balance?restaurant_id={bank_rid}", headers=_tok(bank_rid))
    assert r2.json()["account_mask"] == "8888"
