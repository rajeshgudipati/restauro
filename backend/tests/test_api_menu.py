"""
Build 2 — FastAPI endpoint tests.

Uses TestClient with a real JWT (known test secret) and overrides get_settings
so the endpoints hit the test database. Celery .delay() calls are patched to
avoid requiring a running broker during tests.
"""

import json
import os
from unittest.mock import MagicMock, patch

import psycopg2
import pytest
from fastapi.testclient import TestClient

from restauro_api import auth as auth_lib
from restauro_api.config import Settings, get_settings
from restauro_api.main import app

_DB_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://odoo:odoo@localhost:35432/restauro_dev",
)

_TEST_SETTINGS = Settings(
    database_url=_DB_URL,
    jwt_secret="test-jwt-secret-do-not-use-in-production",
    odoo_url="http://localhost:8069",
    redis_url=os.environ.get("REDIS_URL", "redis://localhost:36379/0"),
    anthropic_api_key="",
)


def _make_token(role: str, user_id: int = 1) -> str:
    return auth_lib.create_access_token(
        {
            "sub": f"{role}@test",
            "user_id": user_id,
            "name": f"Test {role.title()}",
            "role": role,
        },
        _TEST_SETTINGS,
    )


def _headers(role: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {_make_token(role)}"}


@pytest.fixture(scope="module")
def client(bootstrap_tables):
    app.dependency_overrides[get_settings] = lambda: _TEST_SETTINGS
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(scope="module")
def test_restaurant(bootstrap_tables):
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO restauro_restaurant
                (name, restaurant_slug, timezone,
                 create_uid, create_date, write_uid, write_date)
            VALUES ('API Test Restaurant', 'api-test-slug', 'UTC', 1, NOW(), 1, NOW())
            ON CONFLICT (restaurant_slug) DO UPDATE SET name = EXCLUDED.name
            RETURNING id
            """
        )
        rid = cur.fetchone()[0]
    conn.close()
    return rid


# ── /health ───────────────────────────────────────────────────────────────────


def test_health_returns_json_keys(client):
    resp = client.get("/health")
    assert resp.headers["content-type"].startswith("application/json")
    body = resp.json()
    assert "postgres" in body
    assert "redis" in body
    assert "odoo" in body


def test_health_postgres_ok(client):
    """Postgres must be reachable (it's always available in test environment)."""
    resp = client.get("/health")
    assert resp.json()["postgres"] == "ok"


# ── /api/auth/me ──────────────────────────────────────────────────────────────


def test_auth_me_returns_user_info(client):
    resp = client.get("/api/auth/me", headers=_headers("owner"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["role"] == "owner"
    assert body["login"] == "owner@test"


def test_auth_me_rejects_bad_token(client):
    resp = client.get("/api/auth/me", headers={"Authorization": "Bearer bad-token"})
    assert resp.status_code == 401


def test_auth_me_rejects_missing_token(client):
    resp = client.get("/api/auth/me")
    assert resp.status_code in (401, 403)


# ── POST /api/menu/intake ─────────────────────────────────────────────────────


def _fake_delay(intake_id):
    m = MagicMock()
    m.id = "fake-celery-task-id"
    return m


def test_submit_text_intake_accepted(client, test_restaurant):
    with patch("restauro_api.tasks.menu_intake.parse_menu_intake") as mock_task:
        mock_task.delay.side_effect = _fake_delay
        resp = client.post(
            "/api/menu/intake",
            data={
                "restaurant_id": test_restaurant,
                "input_type": "text",
                "raw_content": (
                    "STARTERS:\nCaesar Salad - $12.00\nSoup of the Day - $8.00\n"
                    "\nMAINS:\nGrilled Salmon - $28.00\n"
                ),
            },
            headers=_headers("owner"),
        )
    assert resp.status_code == 202
    body = resp.json()
    assert "intake_id" in body
    assert body["status"] == "pending"
    assert isinstance(body["intake_id"], int)


def test_submit_intake_requires_owner_or_manager(client, test_restaurant):
    with patch("restauro_api.tasks.menu_intake.parse_menu_intake") as mock_task:
        mock_task.delay.side_effect = _fake_delay
        resp = client.post(
            "/api/menu/intake",
            data={
                "restaurant_id": test_restaurant,
                "input_type": "text",
                "raw_content": "Some menu text here.",
            },
            headers=_headers("chef"),
        )
    assert resp.status_code == 403


def test_submit_text_intake_empty_content_rejected(client, test_restaurant):
    with patch("restauro_api.tasks.menu_intake.parse_menu_intake") as mock_task:
        mock_task.delay.side_effect = _fake_delay
        resp = client.post(
            "/api/menu/intake",
            data={
                "restaurant_id": test_restaurant,
                "input_type": "text",
                "raw_content": "   ",
            },
            headers=_headers("owner"),
        )
    assert resp.status_code == 422


# ── GET /api/menu/intake/{id}/status ─────────────────────────────────────────


@pytest.fixture(scope="module")
def intake_id(test_restaurant, bootstrap_tables):
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO restauro_menu_intake
                (restaurant_id, input_type, raw_content, status,
                 create_uid, create_date, write_uid, write_date)
            VALUES (%s, 'text', 'Test menu content here', 'pending', 1, NOW(), 1, NOW())
            RETURNING id
            """,
            (test_restaurant,),
        )
        iid = cur.fetchone()[0]
    conn.close()
    return iid


def test_get_intake_status(client, intake_id):
    resp = client.get(f"/api/menu/intake/{intake_id}/status", headers=_headers("owner"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["intake_id"] == intake_id
    assert "status" in body


def test_get_intake_status_404(client):
    resp = client.get("/api/menu/intake/999999/status", headers=_headers("owner"))
    assert resp.status_code == 404


# ── GET /api/menu/intake/{id}/validation ────────────────────────────────────


@pytest.fixture(scope="module")
def validated_intake_id(test_restaurant, bootstrap_tables):
    flags = [{"level": "info", "field": "root", "message": "No allergens declared"}]
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO restauro_menu_intake
                (restaurant_id, input_type, raw_content, parsed_json,
                 validation_score, validation_flags_json,
                 status, create_uid, create_date, write_uid, write_date)
            VALUES (%s, 'text', 'Menu text', %s, 85, %s,
                    'validated', 1, NOW(), 1, NOW())
            RETURNING id
            """,
            (test_restaurant, json.dumps({"categories": []}), json.dumps(flags)),
        )
        iid = cur.fetchone()[0]
    conn.close()
    return iid


def test_get_intake_validation(client, validated_intake_id):
    resp = client.get(
        f"/api/menu/intake/{validated_intake_id}/validation",
        headers=_headers("owner"),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "validated"
    assert body["score"] == 85
    assert isinstance(body["flags"], list)


# ── POST /api/menu/intake/{id}/approve ───────────────────────────────────────


@pytest.fixture(scope="module")
def approvable_intake_id(test_restaurant, bootstrap_tables):
    parsed = {
        "categories": [
            {
                "name": "Mains",
                "display_order": 0,
                "items": [
                    {
                        "name": "Pasta",
                        "description": "Delicious pasta dish",
                        "price": 18.0,
                        "allergens": [],
                        "dietary_flags": [],
                    }
                ],
            }
        ]
    }
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO restauro_menu_intake
                (restaurant_id, input_type, raw_content, parsed_json,
                 validation_score, status,
                 create_uid, create_date, write_uid, write_date)
            VALUES (%s, 'text', 'Menu text', %s, 90, 'validated', 1, NOW(), 1, NOW())
            RETURNING id
            """,
            (test_restaurant, json.dumps(parsed)),
        )
        iid = cur.fetchone()[0]
    conn.close()
    return iid


def test_approve_intake_creates_draft_version(client, approvable_intake_id):
    resp = client.post(
        f"/api/menu/intake/{approvable_intake_id}/approve",
        headers=_headers("owner"),
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "approved"
    assert isinstance(body["menu_version_id"], int)


def test_approve_intake_pending_returns_conflict(client, intake_id):
    resp = client.post(
        f"/api/menu/intake/{intake_id}/approve",
        headers=_headers("owner"),
    )
    assert resp.status_code == 409


# ── GET /api/menus ────────────────────────────────────────────────────────────


def test_list_menu_versions(client, test_restaurant):
    resp = client.get(
        f"/api/menus?restaurant_id={test_restaurant}",
        headers=_headers("owner"),
    )
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


# ── POST /api/menus/{id}/activate ────────────────────────────────────────────


@pytest.fixture(scope="module")
def draft_version_id(test_restaurant, bootstrap_tables):
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO restauro_menu_version
                (name, restaurant_id, status,
                 create_uid, create_date, write_uid, write_date)
            VALUES ('Test Draft Menu', %s, 'draft', 1, NOW(), 1, NOW())
            RETURNING id
            """,
            (test_restaurant,),
        )
        vid = cur.fetchone()[0]
    conn.close()
    return vid


def test_activate_draft_version(client, draft_version_id):
    resp = client.post(
        f"/api/menus/{draft_version_id}/activate",
        headers=_headers("owner"),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "active"
    assert body["version_id"] == draft_version_id


def test_activate_already_active_returns_conflict(client, draft_version_id):
    resp = client.post(
        f"/api/menus/{draft_version_id}/activate",
        headers=_headers("owner"),
    )
    assert resp.status_code == 409


def test_activate_requires_owner_role(client, draft_version_id):
    resp = client.post(
        f"/api/menus/{draft_version_id}/activate",
        headers=_headers("manager"),
    )
    assert resp.status_code == 403


def test_activate_nonexistent_version(client):
    resp = client.post("/api/menus/999999/activate", headers=_headers("owner"))
    assert resp.status_code == 404


# ── GET /menu/{slug} — public QR menu ────────────────────────────────────────


def test_public_menu_unknown_slug(client):
    resp = client.get("/menu/does-not-exist-xyz")
    assert resp.status_code == 404


def test_public_menu_renders_html(client, test_restaurant, draft_version_id):
    # draft_version_id was activated above — active version exists for this restaurant
    resp = client.get("/menu/api-test-slug")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "API Test Restaurant" in resp.text


# ── GET /api/menus/{id}/qr-code ──────────────────────────────────────────────


def test_qr_code_returns_png(client, draft_version_id):
    resp = client.get(
        f"/api/menus/{draft_version_id}/qr-code", headers=_headers("owner")
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"
    assert len(resp.content) > 100  # non-trivial PNG


def test_qr_code_nonexistent_version(client):
    resp = client.get("/api/menus/999999/qr-code", headers=_headers("owner"))
    assert resp.status_code == 404
