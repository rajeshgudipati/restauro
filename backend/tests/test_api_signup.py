"""Tests for public signup endpoint (Build 13)."""

import os
import uuid

import pytest
from fastapi.testclient import TestClient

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


def _uid() -> str:
    return uuid.uuid4().hex[:8]


def _signup_payload(uid: str, plan: str = "starter", seed_demo: bool = False) -> dict:
    return {
        "plan": plan,
        "chain_name": f"Test Chain {uid}",
        "chain_slug": f"test-chain-{uid}",
        "industry_category": "fast_casual",
        "currency": "USD",
        "seed_demo": seed_demo,
        "location_name": f"Test Location {uid}",
        "restaurant_slug": f"test-loc-{uid}",
        "address": "123 Main St",
        "timezone": "America/New_York",
        "seating_capacity": 50,
        "owner_name": "Test Owner",
        "owner_email": f"owner-{uid}@example.com",
        "owner_password": "securepass123",
    }


# ── Happy-path tests ──────────────────────────────────────────────────────────

def test_signup_starter_plan(client):
    uid = _uid()
    r = client.post("/api/auth/signup", json=_signup_payload(uid, "starter"))
    assert r.status_code == 201
    data = r.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["plan"] == "starter"
    assert data["chain_id"] > 0
    assert data["restaurant_id"] > 0


def test_signup_pro_plan(client):
    uid = _uid()
    r = client.post("/api/auth/signup", json=_signup_payload(uid, "pro"))
    assert r.status_code == 201
    assert r.json()["plan"] == "pro"


def test_signup_enterprise_plan(client):
    uid = _uid()
    r = client.post("/api/auth/signup", json=_signup_payload(uid, "enterprise"))
    assert r.status_code == 201
    assert r.json()["plan"] == "enterprise"


def test_signup_jwt_contains_chain_and_restaurant(client):
    import base64, json
    uid = _uid()
    r = client.post("/api/auth/signup", json=_signup_payload(uid))
    assert r.status_code == 201
    token = r.json()["access_token"]
    payload = json.loads(base64.b64decode(token.split(".")[1] + "==").decode())
    assert payload["chain_id"] == r.json()["chain_id"]
    assert payload["restaurant_id"] == r.json()["restaurant_id"]
    assert payload["role"] == "owner"


def test_signup_with_seed_demo(client):
    uid = _uid()
    r = client.post("/api/auth/signup", json=_signup_payload(uid, seed_demo=True))
    assert r.status_code == 201


def test_signup_single_location_name_defaults_to_chain(client):
    uid = _uid()
    payload = _signup_payload(uid)
    payload.pop("location_name")
    payload.pop("restaurant_slug")
    r = client.post("/api/auth/signup", json=payload)
    assert r.status_code == 201


# ── Duplicate / validation tests ──────────────────────────────────────────────

def test_signup_duplicate_email_rejected(client):
    uid = _uid()
    payload = _signup_payload(uid)
    client.post("/api/auth/signup", json=payload)
    # Same email, different slugs
    payload2 = _signup_payload(_uid())
    payload2["owner_email"] = payload["owner_email"]
    r = client.post("/api/auth/signup", json=payload2)
    assert r.status_code == 409


def test_signup_duplicate_chain_slug_rejected(client):
    uid = _uid()
    payload = _signup_payload(uid)
    client.post("/api/auth/signup", json=payload)
    payload2 = _signup_payload(_uid())
    payload2["chain_slug"] = payload["chain_slug"]
    payload2["restaurant_slug"] = f"diff-loc-{_uid()}"
    r = client.post("/api/auth/signup", json=payload2)
    assert r.status_code == 409


def test_signup_invalid_plan_rejected(client):
    uid = _uid()
    payload = _signup_payload(uid)
    payload["plan"] = "gold"
    r = client.post("/api/auth/signup", json=payload)
    assert r.status_code == 422


def test_signup_short_password_rejected(client):
    uid = _uid()
    payload = _signup_payload(uid)
    payload["owner_password"] = "short"
    r = client.post("/api/auth/signup", json=payload)
    assert r.status_code == 422


def test_signup_slug_with_space_rejected(client):
    uid = _uid()
    payload = _signup_payload(uid)
    payload["chain_slug"] = "bad slug"
    r = client.post("/api/auth/signup", json=payload)
    assert r.status_code == 422


# ── Login-after-signup test ───────────────────────────────────────────────────

def test_login_with_signup_credentials(client):
    uid = _uid()
    payload = _signup_payload(uid)
    r = client.post("/api/auth/signup", json=payload)
    assert r.status_code == 201

    login_r = client.post("/api/auth/login", json={
        "login": payload["owner_email"],
        "password": payload["owner_password"],
    })
    assert login_r.status_code == 200
    data = login_r.json()
    assert "access_token" in data
    # JWT should carry chain_id and restaurant_id from local user table
    import base64, json
    token_payload = json.loads(
        base64.b64decode(data["access_token"].split(".")[1] + "==").decode()
    )
    assert token_payload["chain_id"] == r.json()["chain_id"]
