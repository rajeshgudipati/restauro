"""Tests for the onboarding engine (Build 12)."""

import os
import uuid

import pytest
from fastapi.testclient import TestClient

from restauro_api import auth as auth_lib
from restauro_api.config import Settings, get_settings
from restauro_api.main import app


def _uid() -> str:
    return uuid.uuid4().hex[:8]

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


def _tok(role: str = "owner") -> dict:
    token = auth_lib.create_access_token(
        {"user_id": 1, "role": role, "restaurant_id": 1},
        _TEST_SETTINGS,
    )
    return {"Authorization": f"Bearer {token}"}


# ── Chain tests ───────────────────────────────────────────────────────────────

def test_create_chain(client):
    slug = f"test-chain-{_uid()}"
    r = client.post(
        "/api/onboarding/chains",
        json={"name": "Test Chain", "chain_slug": slug, "plan": "starter"},
        headers=_tok("owner"),
    )
    assert r.status_code == 201
    assert r.json()["chain_slug"] == slug


def test_create_chain_duplicate_slug(client):
    slug = f"dup-chain-{_uid()}"
    client.post(
        "/api/onboarding/chains",
        json={"name": "Dup Chain", "chain_slug": slug},
        headers=_tok("owner"),
    )
    r = client.post(
        "/api/onboarding/chains",
        json={"name": "Dup Chain Again", "chain_slug": slug},
        headers=_tok("owner"),
    )
    assert r.status_code == 409


def test_create_chain_slug_with_space(client):
    r = client.post(
        "/api/onboarding/chains",
        json={"name": "Bad Slug", "chain_slug": "bad slug"},
        headers=_tok("owner"),
    )
    assert r.status_code == 422


def test_create_chain_requires_owner(client):
    r = client.post(
        "/api/onboarding/chains",
        json={"name": "X", "chain_slug": "x-slug-mgr"},
        headers=_tok("manager"),
    )
    assert r.status_code == 403


def test_list_chains(client):
    r = client.get("/api/onboarding/chains", headers=_tok("owner"))
    assert r.status_code == 200
    assert "chains" in r.json()


# ── Restaurant tests ──────────────────────────────────────────────────────────

def test_create_restaurant(client):
    slug = f"onboard-rest-{_uid()}"
    r = client.post(
        "/api/onboarding/restaurants",
        json={
            "name": "Onboard Test Restaurant",
            "restaurant_slug": slug,
            "seating_capacity": 60,
            "cuisine_type": "italian",
        },
        headers=_tok("owner"),
    )
    assert r.status_code == 201
    assert r.json()["restaurant_slug"] == slug


def test_create_restaurant_slug_with_space(client):
    r = client.post(
        "/api/onboarding/restaurants",
        json={"name": "X", "restaurant_slug": "bad slug"},
        headers=_tok("owner"),
    )
    assert r.status_code == 422


# ── Meal period tests ─────────────────────────────────────────────────────────

def _create_restaurant(client, label: str) -> int:
    slug = f"{label}-{_uid()}"
    r = client.post(
        "/api/onboarding/restaurants",
        json={"name": f"Test {label}", "restaurant_slug": slug, "seating_capacity": 50},
        headers=_tok("owner"),
    )
    assert r.status_code == 201
    return r.json()["id"]


def test_set_meal_periods(client):
    rid = _create_restaurant(client, "mp-set")
    r = client.post(
        f"/api/onboarding/restaurants/{rid}/meal-periods",
        json={
            "periods": [
                {
                    "name": "lunch",
                    "start_time": 11.5,
                    "end_time": 14.0,
                    "avg_covers_weekday": 80,
                    "avg_covers_weekend": 120,
                    "service_style": "plated",
                },
                {
                    "name": "dinner",
                    "start_time": 17.0,
                    "end_time": 22.0,
                    "avg_covers_weekday": 100,
                    "avg_covers_weekend": 150,
                    "service_style": "plated",
                },
            ]
        },
        headers=_tok("owner"),
    )
    assert r.status_code == 200
    assert r.json()["saved"] == 2


def test_set_meal_periods_replaces_existing(client):
    rid = _create_restaurant(client, "mp-replace")
    for periods in [
        [{"name": "lunch", "start_time": 11.0, "end_time": 14.0,
          "avg_covers_weekday": 50, "avg_covers_weekend": 70, "service_style": "plated"}],
        [{"name": "dinner", "start_time": 17.0, "end_time": 22.0,
          "avg_covers_weekday": 80, "avg_covers_weekend": 110, "service_style": "plated"}],
    ]:
        client.post(
            f"/api/onboarding/restaurants/{rid}/meal-periods",
            json={"periods": periods},
            headers=_tok("owner"),
        )
    r = client.get(
        f"/api/onboarding/restaurants/{rid}/serviceware",
        headers=_tok("owner"),
    )
    assert r.status_code == 200


# ── Serviceware tests ─────────────────────────────────────────────────────────

def test_get_serviceware_with_plated_periods(client):
    rid = _create_restaurant(client, "sw-plated")
    client.post(
        f"/api/onboarding/restaurants/{rid}/meal-periods",
        json={
            "periods": [{
                "name": "dinner",
                "start_time": 17.0,
                "end_time": 22.0,
                "avg_covers_weekday": 80,
                "avg_covers_weekend": 120,
                "service_style": "plated",
            }]
        },
        headers=_tok("owner"),
    )
    r = client.get(
        f"/api/onboarding/restaurants/{rid}/serviceware",
        headers=_tok("owner"),
    )
    assert r.status_code == 200
    items = r.json()["serviceware"]
    assert len(items) > 0
    names = [i["item_name"] for i in items]
    assert 'Dinner Plates (10–11")' in names
    assert "Cloth Napkins" in names
    assert "Dinner Forks" in names


def test_get_serviceware_with_takeout_periods(client):
    rid = _create_restaurant(client, "sw-takeout")
    client.post(
        f"/api/onboarding/restaurants/{rid}/meal-periods",
        json={
            "periods": [{
                "name": "continuous",
                "start_time": 10.0,
                "end_time": 22.0,
                "avg_covers_weekday": 100,
                "avg_covers_weekend": 150,
                "service_style": "takeout",
            }]
        },
        headers=_tok("owner"),
    )
    r = client.get(
        f"/api/onboarding/restaurants/{rid}/serviceware",
        headers=_tok("owner"),
    )
    assert r.status_code == 200
    items = r.json()["serviceware"]
    names = [i["item_name"] for i in items]
    assert "Paper Napkins" in names
    assert "To-Go Containers (clamshell)" in names


def test_serviceware_quantity_scales_with_capacity(client):
    uid = _uid()
    r50 = client.post(
        "/api/onboarding/restaurants",
        json={"name": "Cap 50", "restaurant_slug": f"cap-50-{uid}", "seating_capacity": 50},
        headers=_tok("owner"),
    )
    r100 = client.post(
        "/api/onboarding/restaurants",
        json={"name": "Cap 100", "restaurant_slug": f"cap-100-{uid}", "seating_capacity": 100},
        headers=_tok("owner"),
    )
    rid50 = r50.json()["id"]
    rid100 = r100.json()["id"]

    for rid, covers in [(rid50, 50), (rid100, 100)]:
        client.post(
            f"/api/onboarding/restaurants/{rid}/meal-periods",
            json={"periods": [{
                "name": "dinner", "start_time": 17.0, "end_time": 22.0,
                "avg_covers_weekday": covers, "avg_covers_weekend": covers,
                "service_style": "plated",
            }]},
            headers=_tok("owner"),
        )

    sw50 = client.get(
        f"/api/onboarding/restaurants/{rid50}/serviceware",
        headers=_tok("owner"),
    ).json()["serviceware"]
    sw100 = client.get(
        f"/api/onboarding/restaurants/{rid100}/serviceware",
        headers=_tok("owner"),
    ).json()["serviceware"]

    plates50 = next(i for i in sw50 if i["item_name"] == 'Dinner Plates (10–11")')
    plates100 = next(i for i in sw100 if i["item_name"] == 'Dinner Plates (10–11")')
    assert plates100["quantity_recommended"] == plates50["quantity_recommended"] * 2


def test_confirm_serviceware(client):
    rid = _create_restaurant(client, "sw-confirm")
    client.post(
        f"/api/onboarding/restaurants/{rid}/meal-periods",
        json={"periods": [{
            "name": "dinner", "start_time": 17.0, "end_time": 22.0,
            "avg_covers_weekday": 60, "avg_covers_weekend": 90,
            "service_style": "plated",
        }]},
        headers=_tok("owner"),
    )
    r = client.post(
        f"/api/onboarding/restaurants/{rid}/serviceware/confirm",
        headers=_tok("owner"),
    )
    assert r.status_code == 200
    assert r.json()["saved"] > 0


def test_confirm_onboarding(client):
    rid = _create_restaurant(client, "onboard-final")
    r = client.post(
        f"/api/onboarding/restaurants/{rid}/confirm",
        headers=_tok("owner"),
    )
    assert r.status_code == 200
    assert r.json()["status"] == "complete"
