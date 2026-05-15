"""
Vendor Invoices — Build 10.

POST /api/invoices/upload     — upload PDF invoice, queue OCR
GET  /api/invoices            — list invoices
GET  /api/invoices/{id}       — invoice detail + line items
POST /api/invoices/{id}/approve — manager / owner approval
POST /webhooks/sendgrid-inbound — invoice email ingest (SendGrid Inbound Parse)
"""

import base64
import os
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel

from restauro_api.auth import require_role
from restauro_api.config import Settings, get_settings
from restauro_api.routers.pos import _conn

router = APIRouter(tags=["invoices"])


# ── schemas ───────────────────────────────────────────────────────────────────


class ApproveBody(BaseModel):
    restaurant_id: int


# ── helpers ───────────────────────────────────────────────────────────────────


def _save_file(settings: Settings, data: bytes, ext: str = "pdf") -> str:
    os.makedirs(settings.upload_dir, exist_ok=True)
    fname = f"{uuid.uuid4().hex}.{ext}"
    path = os.path.join(settings.upload_dir, fname)
    with open(path, "wb") as f:
        f.write(data)
    return path


def _queue_ocr(invoice_id: int) -> None:
    """Fire the OCR Celery task if the broker is reachable; silently skip otherwise."""
    try:
        from restauro_api.agents.invoice_ocr import run  # noqa: PLC0415

        run.delay(invoice_id)
    except Exception:  # noqa: BLE001
        pass


# ── POST /api/invoices/upload ─────────────────────────────────────────────────


@router.post("/api/invoices/upload", status_code=201)
async def upload_invoice(
    restaurant_id: int = Form(...),
    file: UploadFile = File(...),
    settings: Settings = Depends(get_settings),
    user: dict = Depends(require_role("owner", "manager")),
):
    data = await file.read()
    ext = (file.filename or "invoice.pdf").rsplit(".", 1)[-1].lower()
    file_path = _save_file(settings, data, ext)

    now = datetime.now(UTC)
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO restauro_vendor_invoice
                    (restaurant_id, source, raw_file_url, approval_status,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s,'upload',%s,'pending_extraction',1,%s,1,%s)
                RETURNING id
                """,
                (restaurant_id, file_path, now, now),
            )
            invoice_id = cur.fetchone()[0]
        conn.commit()
    finally:
        conn.close()

    _queue_ocr(invoice_id)
    return {"invoice_id": invoice_id, "status": "pending_extraction"}


# ── GET /api/invoices ─────────────────────────────────────────────────────────


@router.get("/api/invoices")
def list_invoices(
    restaurant_id: int = Query(...),
    status: str | None = Query(None),
    settings: Settings = Depends(get_settings),
    user: dict = Depends(require_role("owner", "manager")),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            sql = """
                SELECT id, source, invoice_number, vendor_name, invoice_date,
                       grand_total, extraction_method, confidence,
                       approval_status, create_date
                FROM restauro_vendor_invoice
                WHERE restaurant_id = %s
            """
            params: list = [restaurant_id]
            if status:
                sql += " AND approval_status = %s"
                params.append(status)
            sql += " ORDER BY create_date DESC"
            cur.execute(sql, params)
            rows = cur.fetchall()
    finally:
        conn.close()

    return {
        "invoices": [
            {
                "id": r[0],
                "source": r[1],
                "invoice_number": r[2],
                "vendor_name": r[3],
                "invoice_date": str(r[4]) if r[4] else None,
                "grand_total": float(r[5]) if r[5] else 0.0,
                "extraction_method": r[6],
                "confidence": float(r[7]) if r[7] else 0.0,
                "approval_status": r[8],
                "created_at": r[9].isoformat() if r[9] else None,
            }
            for r in rows
        ]
    }


# ── GET /api/invoices/{id} ────────────────────────────────────────────────────


@router.get("/api/invoices/{invoice_id}")
def get_invoice(
    invoice_id: int,
    restaurant_id: int = Query(...),
    settings: Settings = Depends(get_settings),
    user: dict = Depends(require_role("owner", "manager")),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, source, raw_file_url, invoice_number, vendor_name,
                       invoice_date, due_date, grand_total, extraction_method,
                       extraction_json, confidence, po_match_id, approval_status,
                       manager_approved_by, manager_approved_at,
                       owner_approved_by, owner_approved_at
                FROM restauro_vendor_invoice
                WHERE id=%s AND restaurant_id=%s
                """,
                (invoice_id, restaurant_id),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Invoice not found")

            cur.execute(
                """
                SELECT id, description, qty, unit_price, total,
                       matched_po_line_id, discrepancy_flag, discrepancy_pct
                FROM restauro_invoice_line_extraction
                WHERE vendor_invoice_id=%s
                ORDER BY id
                """,
                (invoice_id,),
            )
            lines = cur.fetchall()
    finally:
        conn.close()

    return {
        "id": row[0],
        "source": row[1],
        "raw_file_url": row[2],
        "invoice_number": row[3],
        "vendor_name": row[4],
        "invoice_date": str(row[5]) if row[5] else None,
        "due_date": str(row[6]) if row[6] else None,
        "grand_total": float(row[7]) if row[7] else 0.0,
        "extraction_method": row[8],
        "extraction_json": row[9],
        "confidence": float(row[10]) if row[10] else 0.0,
        "po_match_id": row[11],
        "approval_status": row[12],
        "manager_approved_by": row[13],
        "manager_approved_at": row[14].isoformat() if row[14] else None,
        "owner_approved_by": row[15],
        "owner_approved_at": row[16].isoformat() if row[16] else None,
        "line_items": [
            {
                "id": ln[0],
                "description": ln[1],
                "qty": float(ln[2]),
                "unit_price": float(ln[3]),
                "total": float(ln[4]),
                "matched_po_line_id": ln[5],
                "discrepancy_flag": ln[6],
                "discrepancy_pct": float(ln[7]),
            }
            for ln in lines
        ],
    }


# ── POST /api/invoices/{id}/approve ──────────────────────────────────────────


@router.post("/api/invoices/{invoice_id}/approve")
def approve_invoice(
    invoice_id: int,
    body: ApproveBody,
    settings: Settings = Depends(get_settings),
    user: dict = Depends(require_role("owner", "manager")),
):
    now = datetime.now(UTC)
    uid = user.get("user_id", 1)
    role = user.get("role", "staff")
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT grand_total, approval_status, manager_approved_by"
                " FROM restauro_vendor_invoice WHERE id=%s AND restaurant_id=%s",
                (invoice_id, body.restaurant_id),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Invoice not found")
            grand_total, approval_status, manager_approved = row
            grand_total = float(grand_total or 0)

            needs_owner = grand_total >= settings.invoice_owner_threshold

            if role == "manager":
                if approval_status not in (
                    "pending_review", "pending_extraction", "needs_review"
                ):
                    raise HTTPException(
                        status_code=409,
                        detail=f"Cannot approve from status {approval_status}",
                    )
                cur.execute(
                    """
                    UPDATE restauro_vendor_invoice
                       SET manager_approved_by=%s, manager_approved_at=%s,
                           approval_status=%s, write_date=%s
                     WHERE id=%s
                    """,
                    (uid, now,
                     "pending_owner_approval" if needs_owner else "approved",
                     now, invoice_id),
                )
            elif role == "owner":
                if approval_status not in (
                    "pending_review", "pending_owner_approval",
                    "pending_extraction", "needs_review"
                ):
                    raise HTTPException(
                        status_code=409,
                        detail=f"Cannot approve from status {approval_status}",
                    )
                cur.execute(
                    """
                    UPDATE restauro_vendor_invoice
                       SET owner_approved_by=%s, owner_approved_at=%s,
                           manager_approved_by=COALESCE(manager_approved_by,%s),
                           approval_status='approved', write_date=%s
                     WHERE id=%s
                    """,
                    (uid, now, uid, now, invoice_id),
                )

        conn.commit()
    finally:
        conn.close()

    if role == "owner" or not needs_owner:
        new_status = "approved"
    else:
        new_status = "pending_owner_approval"

    # Create Odoo Vendor Bill (account.move) on final approval
    odoo_move_id = None
    if new_status == "approved":
        odoo_move_id = _create_odoo_vendor_bill(
            invoice_id, settings, chain_id=user.get("chain_id")
        )

    return {
        "invoice_id": invoice_id,
        "approval_status": new_status,
        "odoo_move_id": odoo_move_id,
    }


def _resolve_odoo_creds(
    settings: Settings, chain_id: int | None
) -> tuple[str, str, str]:
    """Return (odoo_db, admin_login, admin_password) for the given chain.

    Falls back to settings defaults when the chain has no provisioned tenant yet.
    """
    if chain_id:
        try:
            conn = _conn(settings)
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT odoo_db, odoo_admin_login, odoo_admin_password"
                        " FROM restauro_chain WHERE id = %s",
                        (chain_id,),
                    )
                    row = cur.fetchone()
            finally:
                conn.close()
            if row and row[0]:
                return row[0], row[1], row[2]
        except Exception:
            pass
    return settings.odoo_db, settings.odoo_admin_login, settings.odoo_admin_password


def _create_odoo_vendor_bill(
    invoice_id: int, settings: Settings, chain_id: int | None = None
) -> int | None:
    """Create account.move (Vendor Bill) in Odoo via XML-RPC. Non-fatal."""
    try:
        from restauro_api.odoo_client import OdooClient

        odoo_db, admin_login, admin_password = _resolve_odoo_creds(settings, chain_id)
        client = OdooClient(settings, db=odoo_db)
        if not client.ping():
            return None

        conn = _conn(settings)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT vendor_name, invoice_date, due_date, grand_total"
                    " FROM restauro_vendor_invoice WHERE id=%s",
                    (invoice_id,),
                )
                row = cur.fetchone()
        finally:
            conn.close()

        if not row:
            return None

        vendor_name, invoice_date, due_date, grand_total = row

        uid = client.authenticate(admin_login, admin_password)
        if not uid:
            return None

        move_vals = {
            "move_type": "in_invoice",
            "invoice_date": str(invoice_date) if invoice_date else None,
            "invoice_date_due": str(due_date) if due_date else None,
            "ref": f"restauro-invoice-{invoice_id}",
            "invoice_line_ids": [
                (0, 0, {
                    "name": f"Invoice #{invoice_id} — {vendor_name or 'Vendor'}",
                    "quantity": 1,
                    "price_unit": float(grand_total or 0),
                })
            ],
        }
        move_id = client.create(uid, admin_password, "account.move", move_vals)

        conn2 = _conn(settings)
        try:
            with conn2.cursor() as cur:
                cur.execute(
                    "UPDATE restauro_vendor_invoice SET odoo_move_id=%s WHERE id=%s",
                    (move_id, invoice_id),
                )
            conn2.commit()
        finally:
            conn2.close()

        return move_id
    except Exception:
        return None


# ── POST /webhooks/sendgrid-inbound ──────────────────────────────────────────


@router.post("/webhooks/sendgrid-inbound", status_code=202)
async def sendgrid_inbound(
    request_data: dict,
    settings: Settings = Depends(get_settings),
):
    """
    Handles SendGrid Inbound Parse webhook.  Expects a JSON body with
    attachments as base64-encoded content.  In production SendGrid sends
    multipart/form-data; this endpoint normalises it to the same DB flow.
    """
    attachments = request_data.get("attachments", [])
    restaurant_id = request_data.get("restaurant_id", 1)
    queued = []
    now = datetime.now(UTC)

    conn = _conn(settings)
    try:
        for att in attachments:
            name = att.get("filename", "invoice.pdf")
            content_b64 = att.get("content", "")
            data = base64.b64decode(content_b64) if content_b64 else b""
            ext = name.rsplit(".", 1)[-1].lower() if "." in name else "pdf"
            file_path = _save_file(settings, data, ext)

            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO restauro_vendor_invoice
                        (restaurant_id, source, raw_file_url, approval_status,
                         create_uid, create_date, write_uid, write_date)
                    VALUES (%s,'email',%s,'pending_extraction',1,%s,1,%s)
                    RETURNING id
                    """,
                    (restaurant_id, file_path, now, now),
                )
                invoice_id = cur.fetchone()[0]
                queued.append(invoice_id)
        conn.commit()
    finally:
        conn.close()

    for iid in queued:
        _queue_ocr(iid)

    return {"queued": len(queued), "invoice_ids": queued}
