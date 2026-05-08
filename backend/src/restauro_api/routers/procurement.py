"""
Procurement API — Build 4.

POST /api/quantity-plan/generate       — run QuantityPlannerAgent
GET  /api/quantity-plan/{id}           — plan details with lines
POST /api/vendor-catalog/upload        — upload CSV/PDF catalog
GET  /api/procurement/price-comparison — price comparison results
POST /api/procurement/lock-prices      — lock vendor selections
POST /api/procurement/generate-pos     — generate draft POs
GET  /api/procurement/pos              — list AI-generated POs
POST /api/procurement/pos/{id}/approve — approve + email vendor
POST /api/receiving/manual             — manual receiving against PO
POST /webhooks/vendor-delivery-confirm — vendor confirms delivery date
"""

import os
from datetime import UTC, date, datetime, timedelta

import psycopg2
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel

from restauro_api.auth import get_current_user, require_role
from restauro_api.config import Settings, get_settings

router = APIRouter(tags=["procurement"])


def _conn(settings: Settings):
    return psycopg2.connect(settings.database_url)


def _resolve_uid(cur, user_id: int) -> int:
    cur.execute("SELECT id FROM res_users WHERE id = %s", (user_id,))
    row = cur.fetchone()
    if not row:
        cur.execute("SELECT id FROM res_users ORDER BY id LIMIT 1")
        row = cur.fetchone()
    return row[0]


# ── POST /api/quantity-plan/generate ─────────────────────────────────────────


class PlanGenerateRequest(BaseModel):
    date_from: str  # YYYY-MM-DD
    date_to: str


@router.post("/api/quantity-plan/generate", status_code=status.HTTP_202_ACCEPTED)
def generate_quantity_plan(
    body: PlanGenerateRequest,
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    from restauro_api.agents.quantity_planner import run as run_planner  # noqa: PLC0415

    task = run_planner.delay(user["restaurant_id"], body.date_from, body.date_to)
    return {
        "task_id": task.id,
        "status": "queued",
        "date_from": body.date_from,
        "date_to": body.date_to,
    }


# ── GET /api/quantity-plan/{id} ───────────────────────────────────────────────


@router.get("/api/quantity-plan/{plan_id}")
def get_quantity_plan(
    plan_id: int,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, plan_period_start, plan_period_end, status
                FROM restauro_quantity_plan
                WHERE id = %s AND restaurant_id = %s
                """,
                (plan_id, user["restaurant_id"]),
            )
            plan = cur.fetchone()
            if not plan:
                raise HTTPException(status_code=404, detail="Plan not found")

            cur.execute(
                """
                SELECT id, ingredient_name, week_start, quantity_needed,
                       unit, current_stock, net_to_order
                FROM restauro_quantity_plan_line
                WHERE plan_id = %s
                ORDER BY week_start, ingredient_name
                """,
                (plan_id,),
            )
            lines = cur.fetchall()
    finally:
        conn.close()

    return {
        "id": plan[0],
        "plan_period_start": plan[1].isoformat() if plan[1] else None,
        "plan_period_end": plan[2].isoformat() if plan[2] else None,
        "status": plan[3],
        "lines": [
            {
                "id": r[0],
                "ingredient_name": r[1],
                "week_start": r[2].isoformat() if r[2] else None,
                "quantity_needed": float(r[3]),
                "unit": r[4],
                "current_stock": float(r[5]),
                "net_to_order": float(r[6]),
            }
            for r in lines
        ],
    }


# ── POST /api/vendor-catalog/upload ──────────────────────────────────────────


@router.post("/api/vendor-catalog/upload", status_code=status.HTTP_202_ACCEPTED)
async def upload_vendor_catalog(
    vendor_name: str = Form(...),
    vendor_email: str = Form(...),
    file: UploadFile = File(...),
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    content = await file.read()
    filename = file.filename or ""

    from restauro_api.tasks.vendor_catalog import parse_vendor_catalog  # noqa: PLC0415

    task = parse_vendor_catalog.delay(
        restaurant_id=user["restaurant_id"],
        vendor_name=vendor_name,
        vendor_email=vendor_email,
        filename=filename,
        content_bytes=content,
    )
    return {"task_id": task.id, "status": "queued", "vendor": vendor_name}


# ── GET /api/procurement/price-comparison ────────────────────────────────────


@router.get("/api/procurement/price-comparison")
def get_price_comparison(
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    """
    Returns a table of ingredients × vendors showing quoted prices.
    Green = cheapest per ingredient (is_cheapest flag).
    """
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT q.id, q.ingredient_name, q.quoted_price, q.unit,
                       q.min_order_qty, q.lead_time_days, q.is_locked,
                       COALESCE(p.name, q.ingredient_name) AS vendor_name,
                       p.id AS vendor_id, p.email AS vendor_email
                FROM restauro_vendor_price_quote q
                LEFT JOIN res_partner p ON p.id = q.supplier_id
                WHERE q.restaurant_id = %s
                ORDER BY q.ingredient_name, q.quoted_price
                """,
                (user["restaurant_id"],),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    # Group by ingredient and flag cheapest
    from collections import defaultdict  # noqa: PLC0415

    by_ingredient: dict = defaultdict(list)
    for r in rows:
        by_ingredient[r[1]].append(r)

    result = []
    for ingredient, quotes in by_ingredient.items():
        min_price = min(q[2] for q in quotes)
        result.append(
            {
                "ingredient_name": ingredient,
                "quotes": [
                    {
                        "quote_id": q[0],
                        "vendor_name": q[7],
                        "vendor_id": q[8],
                        "vendor_email": q[9],
                        "quoted_price": float(q[2]),
                        "unit": q[3],
                        "min_order_qty": float(q[4]),
                        "lead_time_days": q[5],
                        "is_locked": q[6],
                        "is_cheapest": float(q[2]) == min_price,
                    }
                    for q in quotes
                ],
            }
        )

    return {"ingredients": result, "total_ingredients": len(result)}


# ── POST /api/procurement/lock-prices ────────────────────────────────────────


class LockPricesRequest(BaseModel):
    quote_ids: list[int]


@router.post("/api/procurement/lock-prices")
def lock_prices(
    body: LockPricesRequest,
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            # Clear existing locks for this restaurant
            cur.execute(
                "UPDATE restauro_vendor_price_quote"
                " SET is_locked = false WHERE restaurant_id = %s",
                (user["restaurant_id"],),
            )
            # Lock selected quotes
            if body.quote_ids:
                cur.execute(
                    """
                    UPDATE restauro_vendor_price_quote
                    SET is_locked = true, write_date = %s
                    WHERE id = ANY(%s) AND restaurant_id = %s
                    """,
                    (datetime.now(UTC), body.quote_ids, user["restaurant_id"]),
                )
            conn.commit()
    finally:
        conn.close()

    return {"locked_count": len(body.quote_ids), "status": "locked"}


# ── POST /api/procurement/generate-pos ───────────────────────────────────────


class GeneratePosRequest(BaseModel):
    plan_id: int
    needed_by_date: str  # YYYY-MM-DD


@router.post("/api/procurement/generate-pos", status_code=status.HTTP_201_CREATED)
def generate_pos(
    body: GeneratePosRequest,
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    """
    Groups locked quotes by vendor and creates draft POs backed by plan lines.
    Respects min_order_qty per quote. Back-calculates order date from
    needed_by_date - lead_time_days.
    """
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            # Validate plan belongs to restaurant
            cur.execute(
                "SELECT id FROM restauro_quantity_plan"
                " WHERE id = %s AND restaurant_id = %s",
                (body.plan_id, user["restaurant_id"]),
            )
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Plan not found")

            # Get locked quotes
            cur.execute(
                """
                SELECT q.id, q.ingredient_name, q.supplier_id,
                       q.quoted_price, q.unit, q.min_order_qty, q.lead_time_days,
                       COALESCE(p.name, q.ingredient_name) AS vendor_name,
                       p.email AS vendor_email
                FROM restauro_vendor_price_quote q
                LEFT JOIN res_partner p ON p.id = q.supplier_id
                WHERE q.restaurant_id = %s AND q.is_locked = true
                """,
                (user["restaurant_id"],),
            )
            locked = cur.fetchall()

            if not locked:
                raise HTTPException(
                    status_code=400, detail="No locked quotes found. Lock prices first."
                )

            # Get net_to_order from latest plan lines
            cur.execute(
                """
                SELECT ingredient_name, SUM(net_to_order) AS total_needed, unit
                FROM restauro_quantity_plan_line
                WHERE plan_id = %s
                GROUP BY ingredient_name, unit
                """,
                (body.plan_id,),
            )
            plan_lines = {r[0].lower(): (float(r[1]), r[2]) for r in cur.fetchall()}

            uid = _resolve_uid(cur, user["user_id"])
            now = datetime.now(UTC)
            needed_date = date.fromisoformat(body.needed_by_date)

            # Group locked quotes by vendor
            from collections import defaultdict  # noqa: PLC0415

            by_vendor: dict = defaultdict(list)
            for q in locked:
                by_vendor[(q[2], q[7], q[8])].append(q)

            po_ids = []
            for (supplier_id, vendor_name, vendor_email), quotes in by_vendor.items():
                total = 0.0
                # Back-calculate order date from vendor lead time
                max_lead = max(q[6] for q in quotes)
                order_by = needed_date - timedelta(days=max_lead)

                cur.execute(
                    """
                    INSERT INTO restauro_procurement_po
                        (restaurant_id, vendor_id, po_number, status,
                         needed_by_date, total_amount,
                         create_uid, create_date, write_uid, write_date)
                    VALUES (%s, %s, %s, 'draft', %s, 0, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        user["restaurant_id"],
                        supplier_id,
                        _next_po_number(cur, user["restaurant_id"]),
                        order_by,
                        uid,
                        now,
                        uid,
                        now,
                    ),
                )
                po_id = cur.fetchone()[0]

                for q in quotes:
                    ing_key = q[1].lower()
                    needed, unit = plan_lines.get(ing_key, (float(q[5]), q[4]))
                    qty = max(float(needed), float(q[5]))  # respect MOV
                    line_total = qty * float(q[3])
                    total += line_total

                    cur.execute(
                        """
                        INSERT INTO restauro_procurement_po_line
                            (po_id, ingredient_name, quantity, unit,
                             unit_price, total_price,
                             create_uid, create_date, write_uid, write_date)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                        """,
                        (
                            po_id,
                            q[1],
                            qty,
                            unit,
                            float(q[3]),
                            line_total,
                            uid,
                            now,
                            uid,
                            now,
                        ),
                    )

                cur.execute(
                    "UPDATE restauro_procurement_po"
                    " SET total_amount = %s WHERE id = %s",
                    (total, po_id),
                )
                po_ids.append(po_id)

            conn.commit()
    finally:
        conn.close()

    return {"po_ids": po_ids, "count": len(po_ids), "status": "draft"}


# ── GET /api/procurement/pos ──────────────────────────────────────────────────


@router.get("/api/procurement/pos")
def list_pos(
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT po.id, po.po_number, po.status, po.needed_by_date,
                       po.total_amount, po.approved_at, po.email_sent_at,
                       COALESCE(p.name, '') AS vendor_name,
                       p.email AS vendor_email
                FROM restauro_procurement_po po
                LEFT JOIN res_partner p ON p.id = po.vendor_id
                WHERE po.restaurant_id = %s
                ORDER BY po.create_date DESC
                """,
                (user["restaurant_id"],),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    return [
        {
            "id": r[0],
            "po_number": r[1],
            "status": r[2],
            "needed_by_date": r[3].isoformat() if r[3] else None,
            "total_amount": float(r[4]),
            "approved_at": r[5].isoformat() if r[5] else None,
            "email_sent_at": r[6].isoformat() if r[6] else None,
            "vendor_name": r[7],
            "vendor_email": r[8],
        }
        for r in rows
    ]


# ── POST /api/procurement/pos/{id}/approve ────────────────────────────────────


@router.post("/api/procurement/pos/{po_id}/approve")
def approve_po(
    po_id: int,
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT po.id, po.po_number, po.status, po.total_amount,
                       po.needed_by_date, COALESCE(p.name,'') AS vendor_name,
                       p.email AS vendor_email
                FROM restauro_procurement_po po
                LEFT JOIN res_partner p ON p.id = po.vendor_id
                WHERE po.id = %s AND po.restaurant_id = %s
                """,
                (po_id, user["restaurant_id"]),
            )
            po = cur.fetchone()
            if not po:
                raise HTTPException(status_code=404, detail="PO not found")
            if po[2] != "draft":
                raise HTTPException(status_code=400, detail=f"PO is already {po[2]}")

            # Get PO lines for the email body
            cur.execute(
                """
                SELECT ingredient_name, quantity, unit, unit_price, total_price
                FROM restauro_procurement_po_line WHERE po_id = %s ORDER BY id
                """,
                (po_id,),
            )
            lines = cur.fetchall()

            uid = _resolve_uid(cur, user["user_id"])
            now = datetime.now(UTC)
            cur.execute(
                """
                UPDATE restauro_procurement_po
                SET status = 'approved', approved_by = %s,
                    approved_at = %s, write_date = %s
                WHERE id = %s
                """,
                (uid, now, now, po_id),
            )

            # Also create delivery commitment
            if po[4]:  # needed_by_date exists
                cur.execute(
                    """
                    INSERT INTO restauro_delivery_commitment
                        (restaurant_id, po_id, vendor_id, requested_date, status,
                         create_uid, create_date, write_uid, write_date)
                    SELECT po.restaurant_id, po.id, po.vendor_id,
                           po.needed_by_date, 'pending',
                           %s, %s, %s, %s
                    FROM restauro_procurement_po po WHERE po.id = %s
                    """,
                    (uid, now, uid, now, po_id),
                )

            conn.commit()
    finally:
        conn.close()

    # Send email (graceful fallback if SendGrid not configured)
    email_sent = _send_po_email(
        po_number=po[1],
        vendor_name=po[5],
        vendor_email=po[6],
        total_amount=float(po[3]),
        needed_by=po[4].isoformat() if po[4] else "TBD",
        lines=lines,
    )

    if email_sent:
        conn2 = _conn(settings)
        try:
            with conn2.cursor() as cur:
                cur.execute(
                    "UPDATE restauro_procurement_po"
                    " SET status = 'sent', email_sent_at = %s WHERE id = %s",
                    (datetime.now(UTC), po_id),
                )
                conn2.commit()
        finally:
            conn2.close()

    return {
        "po_id": po_id,
        "status": "sent" if email_sent else "approved",
        "email_sent": email_sent,
    }


# ── POST /api/receiving/manual ────────────────────────────────────────────────


class ReceivingLine(BaseModel):
    ingredient_name: str
    received_qty: float
    unit: str


class ManualReceivingRequest(BaseModel):
    po_id: int
    lines: list[ReceivingLine]


@router.post("/api/receiving/manual")
def manual_receiving(
    body: ManualReceivingRequest,
    user: dict = Depends(require_role("owner", "manager", "chef")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, status FROM restauro_procurement_po"
                " WHERE id = %s AND restaurant_id = %s",
                (body.po_id, user["restaurant_id"]),
            )
            po = cur.fetchone()
            if not po:
                raise HTTPException(status_code=404, detail="PO not found")
            if po[1] not in ("approved", "sent"):
                raise HTTPException(
                    status_code=400, detail="PO must be approved before receiving"
                )

            discrepancies = []
            for line in body.lines:
                cur.execute(
                    "SELECT quantity, unit FROM restauro_procurement_po_line"
                    " WHERE po_id = %s AND ingredient_name ILIKE %s",
                    (body.po_id, line.ingredient_name),
                )
                po_line = cur.fetchone()
                ordered_qty = float(po_line[0]) if po_line else None
                if (
                    ordered_qty
                    and abs(line.received_qty - ordered_qty) / max(ordered_qty, 0.001)
                    > 0.05
                ):
                    discrepancies.append(
                        {
                            "ingredient_name": line.ingredient_name,
                            "ordered_qty": ordered_qty,
                            "received_qty": line.received_qty,
                            "diff_pct": round(
                                (line.received_qty - ordered_qty) / ordered_qty * 100, 1
                            ),
                        }
                    )

            now = datetime.now(UTC)
            cur.execute(
                "UPDATE restauro_procurement_po"
                " SET status = 'received', write_date = %s WHERE id = %s",
                (now, body.po_id),
            )
            conn.commit()
    finally:
        conn.close()

    return {
        "po_id": body.po_id,
        "status": "received",
        "discrepancies": discrepancies,
        "has_discrepancies": len(discrepancies) > 0,
    }


# ── POST /webhooks/vendor-delivery-confirm ───────────────────────────────────


class VendorConfirmRequest(BaseModel):
    po_number: str
    confirmed_date: str  # YYYY-MM-DD


@router.post("/webhooks/vendor-delivery-confirm")
def vendor_delivery_confirm(
    body: VendorConfirmRequest,
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id FROM restauro_procurement_po WHERE po_number = %s",
                (body.po_number,),
            )
            po = cur.fetchone()
            if not po:
                raise HTTPException(status_code=404, detail="PO not found")

            cur.execute(
                """
                UPDATE restauro_delivery_commitment
                SET confirmed_date = %s, status = 'confirmed', write_date = %s
                WHERE po_id = %s AND status = 'pending'
                """,
                (body.confirmed_date, datetime.now(UTC), po[0]),
            )
            conn.commit()
    finally:
        conn.close()

    return {
        "po_number": body.po_number,
        "confirmed_date": body.confirmed_date,
        "status": "confirmed",
    }


# ── helpers ───────────────────────────────────────────────────────────────────


def _next_po_number(cur, restaurant_id: int) -> str:
    cur.execute(
        "SELECT COUNT(*) FROM restauro_procurement_po WHERE restaurant_id = %s",
        (restaurant_id,),
    )
    n = cur.fetchone()[0] + 1
    return f"PO-{restaurant_id:04d}-{n:05d}"


def _send_po_email(
    po_number: str,
    vendor_name: str,
    vendor_email: str | None,
    total_amount: float,
    needed_by: str,
    lines: list,
) -> bool:
    api_key = os.getenv("SENDGRID_API_KEY", "")
    from_email = os.getenv("SENDGRID_FROM_EMAIL", "")
    if not api_key or not vendor_email or not from_email:
        return False

    try:
        import sendgrid  # noqa: PLC0415
        from sendgrid.helpers.mail import Mail  # noqa: PLC0415

        body_lines = "\n".join(
            f"  {ln[0]}: {ln[1]:.2f} {ln[2]} @ ${ln[3]:.4f}/{ln[2]} = ${ln[4]:.2f}"
            for ln in lines
        )
        body = (
            f"Dear {vendor_name},\n\n"
            f"Please find Purchase Order {po_number} below.\n\n"
            f"Items:\n{body_lines}\n\n"
            f"Total: ${total_amount:.2f}\n"
            f"Required delivery by: {needed_by}\n\n"
            f"Please reply with your confirmed delivery date.\n\n"
            f"Thank you,\nRestauro Platform"
        )

        msg = Mail(
            from_email=from_email,
            to_emails=vendor_email,
            subject=f"Purchase Order {po_number} — Delivery by {needed_by}",
            plain_text_content=body,
        )
        sg = sendgrid.SendGridAPIClient(api_key=api_key)
        sg.send(msg)
        return True
    except Exception:  # noqa: BLE001
        return False
