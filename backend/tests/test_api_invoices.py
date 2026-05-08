"""Build 10 — vendor invoice upload, OCR extraction, approval workflow."""

import io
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
        {"sub": "1", "user_id": 1, "role": role, "name": "Test User",
         "restaurant_id": rid},
        _TEST_SETTINGS,
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def inv_fixtures():
    conn = psycopg2.connect(_DB_URL)
    conn.autocommit = True
    slug = f"inv10-{uuid.uuid4().hex[:8]}"
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO restauro_restaurant"
            " (name, restaurant_slug, avg_covers_per_day, avg_covers_weekend,"
            "  timezone, tax_rate, create_uid, create_date, write_uid, write_date)"
            " VALUES ('Inv10 Test', %s, 0, 0, 'UTC', 0.0, 1, NOW(), 1, NOW()) RETURNING id",
            (slug,),
        )
        rid = cur.fetchone()[0]

        # Pre-seeded invoice (already extracted)
        cur.execute(
            "INSERT INTO restauro_vendor_invoice"
            " (restaurant_id, source, vendor_name, invoice_number,"
            "  invoice_date, grand_total, extraction_method, confidence,"
            "  approval_status, create_uid, create_date, write_uid, write_date)"
            " VALUES (%s, 'upload', 'Sysco Foods', 'INV-001',"
            "  NOW()::date, 350.00, 'fallback', 0.8,"
            "  'pending_review', 1, NOW(), 1, NOW()) RETURNING id",
            (rid,),
        )
        invoice_id = cur.fetchone()[0]

        # High-value invoice requiring owner approval
        cur.execute(
            "INSERT INTO restauro_vendor_invoice"
            " (restaurant_id, source, vendor_name, invoice_number,"
            "  invoice_date, grand_total, extraction_method, confidence,"
            "  approval_status, create_uid, create_date, write_uid, write_date)"
            " VALUES (%s, 'upload', 'Big Vendor', 'INV-002',"
            "  NOW()::date, 1200.00, 'fallback', 0.9,"
            "  'pending_review', 1, NOW(), 1, NOW()) RETURNING id",
            (rid,),
        )
        high_invoice_id = cur.fetchone()[0]

        # Line items for invoice_id
        cur.execute(
            "INSERT INTO restauro_invoice_line_extraction"
            " (vendor_invoice_id, description, qty, unit_price, total,"
            "  create_uid, create_date, write_uid, write_date)"
            " VALUES (%s, 'Chicken Breast 5kg', 2, 35.00, 70.00, 1, NOW(), 1, NOW()),"
            "        (%s, 'Olive Oil 1L x12', 1, 48.00, 48.00, 1, NOW(), 1, NOW())",
            (invoice_id, invoice_id),
        )

    conn.close()
    return {"rid": rid, "invoice_id": invoice_id, "high_invoice_id": high_invoice_id}


# ── list invoices ─────────────────────────────────────────────────────────────

def test_list_invoices(client, inv_fixtures):
    rid = inv_fixtures["rid"]
    r = client.get(f"/api/invoices?restaurant_id={rid}", headers=_tok(rid))
    assert r.status_code == 200
    invoices = r.json()["invoices"]
    assert len(invoices) >= 2


def test_list_invoices_filter_status(client, inv_fixtures):
    rid = inv_fixtures["rid"]
    r = client.get(
        f"/api/invoices?restaurant_id={rid}&status=pending_review",
        headers=_tok(rid),
    )
    assert r.status_code == 200
    for inv in r.json()["invoices"]:
        assert inv["approval_status"] == "pending_review"


# ── get invoice detail ────────────────────────────────────────────────────────

def test_get_invoice_detail(client, inv_fixtures):
    rid = inv_fixtures["rid"]
    iid = inv_fixtures["invoice_id"]
    r = client.get(f"/api/invoices/{iid}?restaurant_id={rid}", headers=_tok(rid))
    assert r.status_code == 200
    data = r.json()
    assert data["vendor_name"] == "Sysco Foods"
    assert len(data["line_items"]) == 2
    assert data["line_items"][0]["description"] == "Chicken Breast 5kg"


def test_get_invoice_not_found(client, inv_fixtures):
    rid = inv_fixtures["rid"]
    r = client.get(f"/api/invoices/99999?restaurant_id={rid}", headers=_tok(rid))
    assert r.status_code == 404


# ── upload ────────────────────────────────────────────────────────────────────

def test_upload_invoice(client, inv_fixtures):
    rid = inv_fixtures["rid"]
    pdf_bytes = b"%PDF-1.4 test invoice content"
    r = client.post(
        "/api/invoices/upload",
        data={"restaurant_id": rid},
        files={"file": ("test_invoice.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        headers=_tok(rid),
    )
    assert r.status_code == 201
    data = r.json()
    assert "invoice_id" in data
    assert data["status"] == "pending_extraction"


# ── OCR agent (fallback path) ─────────────────────────────────────────────────

def test_invoice_ocr_fallback(inv_fixtures):
    """Run the OCR agent synchronously using .apply() — tests fallback path."""
    from unittest.mock import patch

    from restauro_api.agents.invoice_ocr import run

    # Patch _queue_ocr so upload doesn't fire real Celery
    iid = inv_fixtures["invoice_id"]
    result = run.apply(args=[iid]).get()
    assert result["invoice_id"] == iid
    assert result["method"] in ("fallback", "claude")


# ── approval workflow ─────────────────────────────────────────────────────────

def test_manager_approves_low_value(client, inv_fixtures):
    rid = inv_fixtures["rid"]
    iid = inv_fixtures["invoice_id"]
    r = client.post(
        f"/api/invoices/{iid}/approve",
        json={"restaurant_id": rid},
        headers=_tok(rid, role="manager"),
    )
    assert r.status_code == 200
    assert r.json()["approval_status"] == "approved"


def test_manager_approves_high_value_needs_owner(client, inv_fixtures):
    rid = inv_fixtures["rid"]
    iid = inv_fixtures["high_invoice_id"]
    r = client.post(
        f"/api/invoices/{iid}/approve",
        json={"restaurant_id": rid},
        headers=_tok(rid, role="manager"),
    )
    assert r.status_code == 200
    assert r.json()["approval_status"] == "pending_owner_approval"


def test_owner_approves_high_value(client, inv_fixtures):
    rid = inv_fixtures["rid"]
    iid = inv_fixtures["high_invoice_id"]
    r = client.post(
        f"/api/invoices/{iid}/approve",
        json={"restaurant_id": rid},
        headers=_tok(rid, role="owner"),
    )
    assert r.status_code == 200
    assert r.json()["approval_status"] == "approved"


def test_approve_already_approved(client, inv_fixtures):
    rid = inv_fixtures["rid"]
    iid = inv_fixtures["invoice_id"]
    r = client.post(
        f"/api/invoices/{iid}/approve",
        json={"restaurant_id": rid},
        headers=_tok(rid, role="manager"),
    )
    assert r.status_code == 409


def test_staff_cannot_approve(client, inv_fixtures):
    rid = inv_fixtures["rid"]
    iid = inv_fixtures["invoice_id"]
    r = client.post(
        f"/api/invoices/{iid}/approve",
        json={"restaurant_id": rid},
        headers=_tok(rid, role="staff"),
    )
    assert r.status_code == 403


# ── sendgrid inbound ──────────────────────────────────────────────────────────

def test_sendgrid_inbound_webhook(client, inv_fixtures):
    import base64
    rid = inv_fixtures["rid"]
    pdf_b64 = base64.b64encode(b"%PDF-1.4 email invoice").decode()
    r = client.post(
        "/webhooks/sendgrid-inbound",
        json={
            "restaurant_id": rid,
            "attachments": [{"filename": "invoice.pdf", "content": pdf_b64}],
        },
    )
    assert r.status_code == 202
    assert r.json()["queued"] == 1
