"""
Build 5 — Receiving API tests.
"""

import io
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
def recv_fixtures(bootstrap_tables):
    """Create restaurant + PO with lines for receiving tests."""
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO restauro_restaurant
                (name, restaurant_slug, avg_covers_per_day, avg_covers_weekend,
                 timezone, create_uid, create_date, write_uid, write_date)
            VALUES ('Recv Test', 'recv-test', 80, 120, 'UTC', 1, NOW(), 1, NOW())
            ON CONFLICT (restaurant_slug) DO UPDATE SET name = EXCLUDED.name
            RETURNING id
            """
        )
        rid = cur.fetchone()[0]

        cur.execute(
            """
            SELECT id FROM res_partner WHERE name = 'Recv Vendor'
            """
        )
        row = cur.fetchone()
        if row:
            vendor_id = row[0]
        else:
            cur.execute(
                """
                INSERT INTO res_partner
                    (name, email, supplier_rank, create_uid, create_date,
                     write_uid, write_date)
                VALUES ('Recv Vendor', 'recv@vendor.com', 1, 1, NOW(), 1, NOW())
                RETURNING id
                """
            )
            vendor_id = cur.fetchone()[0]

        cur.execute(
            """
            INSERT INTO restauro_procurement_po
                (restaurant_id, vendor_id, po_number, status, needed_by_date,
                 total_amount, create_uid, create_date, write_uid, write_date)
            VALUES (%s, %s, 'PO-TEST-RECV', 'approved', '2026-08-01',
                    150.00, 1, NOW(), 1, NOW())
            RETURNING id
            """,
            (rid, vendor_id),
        )
        po_id = cur.fetchone()[0]

        cur.execute(
            """
            INSERT INTO restauro_procurement_po_line
                (po_id, ingredient_name, quantity, unit, unit_price, total_price,
                 create_uid, create_date, write_uid, write_date)
            VALUES (%s, 'Chicken Breast', 10.0, 'kg', 12.50, 125.00, 1, NOW(), 1, NOW()),
                   (%s, 'Olive Oil',       2.0, 'L',   12.50,  25.00, 1, NOW(), 1, NOW())
            """,
            (po_id, po_id),
        )

        # Seed stock levels for inventory tests
        cur.execute(
            """
            INSERT INTO restauro_stock_level
                (restaurant_id, ingredient_name, current_qty, unit, par_level,
                 reorder_point, lead_time_days, last_updated,
                 create_uid, create_date, write_uid, write_date)
            VALUES
                (%s, 'Chicken Breast', 5.0, 'kg', 10.0, 3.0, 2, NOW(), 1, NOW(), 1, NOW()),
                (%s, 'Olive Oil',     20.0, 'L',   5.0, 2.0, 1, NOW(), 1, NOW(), 1, NOW())
            ON CONFLICT (restaurant_id, ingredient_name) DO UPDATE
                SET current_qty = EXCLUDED.current_qty,
                    par_level = EXCLUDED.par_level
            """,
            (rid, rid),
        )
    conn.close()
    return {"restaurant_id": rid, "po_id": po_id, "vendor_id": vendor_id}


# ── start session ─────────────────────────────────────────────────────────────


def test_start_session(client, recv_fixtures):
    rid = recv_fixtures["restaurant_id"]
    po_id = recv_fixtures["po_id"]
    r = client.post(
        "/api/receiving/start",
        json={"restaurant_id": rid, "po_id": po_id, "scan_method": "manual"},
        headers=_headers("chef"),
    )
    assert r.status_code == 201
    data = r.json()
    assert "id" in data
    assert data["status"] == "open"


def test_start_session_no_po(client, recv_fixtures):
    rid = recv_fixtures["restaurant_id"]
    r = client.post(
        "/api/receiving/start",
        json={"restaurant_id": rid, "scan_method": "barcode"},
        headers=_headers("manager"),
    )
    assert r.status_code == 201


def test_start_session_invalid_po(client, recv_fixtures):
    rid = recv_fixtures["restaurant_id"]
    r = client.post(
        "/api/receiving/start",
        json={"restaurant_id": rid, "po_id": 999999},
        headers=_headers("owner"),
    )
    assert r.status_code == 404


def test_start_session_staff_forbidden(client, recv_fixtures):
    rid = recv_fixtures["restaurant_id"]
    r = client.post(
        "/api/receiving/start",
        json={"restaurant_id": rid},
        headers=_headers("staff"),
    )
    assert r.status_code == 403


# ── scan items ────────────────────────────────────────────────────────────────


def test_scan_matched_no_discrepancy(client, recv_fixtures):
    rid = recv_fixtures["restaurant_id"]
    po_id = recv_fixtures["po_id"]
    # Start a session
    sess = client.post(
        "/api/receiving/start",
        json={"restaurant_id": rid, "po_id": po_id},
        headers=_headers("chef"),
    ).json()
    sid = sess["id"]

    r = client.post(
        f"/api/receiving/{sid}/scan",
        json={
            "ingredient_name": "Chicken Breast",
            "scanned_qty": 10.0,
            "unit": "kg",
        },
        headers=_headers("chef"),
    )
    assert r.status_code == 200
    data = r.json()
    assert data["matched"] is True
    assert data["discrepancy_flag"] is False
    assert data["expected_qty"] == 10.0


def test_scan_detects_discrepancy(client, recv_fixtures):
    rid = recv_fixtures["restaurant_id"]
    po_id = recv_fixtures["po_id"]
    sess = client.post(
        "/api/receiving/start",
        json={"restaurant_id": rid, "po_id": po_id},
        headers=_headers("chef"),
    ).json()
    sid = sess["id"]

    r = client.post(
        f"/api/receiving/{sid}/scan",
        json={
            "ingredient_name": "Chicken Breast",
            "scanned_qty": 7.0,
            "unit": "kg",
        },
        headers=_headers("chef"),
    )
    assert r.status_code == 200
    assert r.json()["discrepancy_flag"] is True


def test_scan_unknown_session(client):
    r = client.post(
        "/api/receiving/999999/scan",
        json={"ingredient_name": "Salt", "scanned_qty": 1.0, "unit": "kg"},
        headers=_headers("chef"),
    )
    assert r.status_code == 404


# ── packing slip OCR (no API key → empty extractions) ────────────────────────


def test_photo_ocr_no_api_key(client, recv_fixtures):
    rid = recv_fixtures["restaurant_id"]
    sess = client.post(
        "/api/receiving/start",
        json={"restaurant_id": rid},
        headers=_headers("chef"),
    ).json()
    sid = sess["id"]

    dummy_image = io.BytesIO(b"\xff\xd8\xff" + b"\x00" * 100)
    r = client.post(
        f"/api/receiving/{sid}/photo",
        files={"file": ("slip.jpg", dummy_image, "image/jpeg")},
        headers=_headers("chef"),
    )
    assert r.status_code == 200
    data = r.json()
    assert data["session_id"] == sid
    assert isinstance(data["extractions"], list)


# ── complete session ──────────────────────────────────────────────────────────


def test_complete_session_updates_stock(client, recv_fixtures):
    rid = recv_fixtures["restaurant_id"]
    po_id = recv_fixtures["po_id"]
    sess = client.post(
        "/api/receiving/start",
        json={"restaurant_id": rid, "po_id": po_id},
        headers=_headers("chef"),
    ).json()
    sid = sess["id"]

    # Scan items
    client.post(
        f"/api/receiving/{sid}/scan",
        json={"ingredient_name": "Chicken Breast", "scanned_qty": 10.0, "unit": "kg"},
        headers=_headers("chef"),
    )
    client.post(
        f"/api/receiving/{sid}/scan",
        json={"ingredient_name": "Olive Oil", "scanned_qty": 2.0, "unit": "L"},
        headers=_headers("chef"),
    )

    r = client.post(
        f"/api/receiving/{sid}/complete",
        headers=_headers("chef"),
    )
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "completed"
    assert data["scans"] == 2


def test_complete_session_short_delivery_creates_supp_po(client, recv_fixtures):
    rid = recv_fixtures["restaurant_id"]
    po_id = recv_fixtures["po_id"]
    # Start fresh approved PO
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO restauro_procurement_po
                (restaurant_id, vendor_id, po_number, status, needed_by_date,
                 create_uid, create_date, write_uid, write_date)
            VALUES (%s, %s, 'PO-SHORT-TEST', 'approved', '2026-09-01',
                    1, NOW(), 1, NOW())
            RETURNING id
            """,
            (rid, recv_fixtures["vendor_id"]),
        )
        short_po_id = cur.fetchone()[0]
        cur.execute(
            """
            INSERT INTO restauro_procurement_po_line
                (po_id, ingredient_name, quantity, unit,
                 create_uid, create_date, write_uid, write_date)
            VALUES (%s, 'Salmon', 5.0, 'kg', 1, NOW(), 1, NOW())
            """,
            (short_po_id,),
        )
    conn.close()

    sess = client.post(
        "/api/receiving/start",
        json={"restaurant_id": rid, "po_id": short_po_id},
        headers=_headers("chef"),
    ).json()
    sid = sess["id"]

    # Receive less than ordered → discrepancy
    client.post(
        f"/api/receiving/{sid}/scan",
        json={"ingredient_name": "Salmon", "scanned_qty": 3.0, "unit": "kg"},
        headers=_headers("chef"),
    )

    r = client.post(f"/api/receiving/{sid}/complete", headers=_headers("chef"))
    assert r.status_code == 200
    data = r.json()
    assert len(data["discrepancies"]) == 1
    assert data["supplemental_po_id"] is not None


def test_complete_already_closed_session(client, recv_fixtures):
    rid = recv_fixtures["restaurant_id"]
    sess = client.post(
        "/api/receiving/start",
        json={"restaurant_id": rid},
        headers=_headers("chef"),
    ).json()
    sid = sess["id"]
    client.post(f"/api/receiving/{sid}/complete", headers=_headers("chef"))
    # Second complete should 404
    r = client.post(f"/api/receiving/{sid}/complete", headers=_headers("chef"))
    assert r.status_code == 404
