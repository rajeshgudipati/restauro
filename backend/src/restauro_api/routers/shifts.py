"""
Shifts — Builds 6 & 7.

POST /api/shifts/open              — open a shift
POST /api/shifts/{id}/close        — close shift
GET  /api/shifts/{id}/summary      — shift summary
GET  /api/shifts/{id}/report       — full shift report (JSON)
POST /api/shifts/{id}/report/pdf   — generate PDF report
"""

from datetime import UTC, datetime

import psycopg2
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from restauro_api.auth import get_current_user
from restauro_api.config import Settings, get_settings

router = APIRouter(prefix="/api", tags=["shifts"])


def _conn(settings: Settings):
    return psycopg2.connect(settings.database_url)


class OpenShiftBody(BaseModel):
    restaurant_id: int
    opening_cash: float = 0.0


class CloseShiftBody(BaseModel):
    closing_cash: float


@router.post("/shifts/open")
def open_shift(
    body: OpenShiftBody,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            uid = _resolve_uid(cur, user["user_id"])
            now = datetime.now(UTC)
            cur.execute(
                """
                INSERT INTO restauro_shift
                    (restaurant_id, server_id, opened_at, status, opening_cash,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s,%s,%s,'open',%s,%s,%s,%s,%s)
                RETURNING id
                """,
                (body.restaurant_id, uid, now, body.opening_cash,
                 uid, now, uid, now),
            )
            shift_id = cur.fetchone()[0]
            conn.commit()
    finally:
        conn.close()
    return {"id": shift_id, "status": "open"}


@router.post("/shifts/{shift_id}/close")
def close_shift(
    shift_id: int,
    body: CloseShiftBody,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, status FROM restauro_shift WHERE id = %s",
                (shift_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Shift not found")
            if row[1] == "closed":
                raise HTTPException(status_code=400, detail="Shift already closed")

            # Sum all cash collected in this shift
            cur.execute(
                """
                SELECT COALESCE(SUM(amount_tendered), 0)
                FROM restauro_order
                WHERE shift_id = %s AND payment_status = 'paid'
                """,
                (shift_id,),
            )
            expected_cash = float(cur.fetchone()[0])
            variance = round(body.closing_cash - expected_cash, 2)
            now = datetime.now(UTC)

            cur.execute(
                """
                UPDATE restauro_shift
                SET status='closed', closed_at=%s, closing_cash=%s,
                    expected_cash=%s, variance=%s, write_date=%s
                WHERE id=%s
                """,
                (now, body.closing_cash, expected_cash, variance, now, shift_id),
            )
            conn.commit()
    finally:
        conn.close()

    return {
        "id": shift_id,
        "status": "closed",
        "expected_cash": expected_cash,
        "closing_cash": body.closing_cash,
        "variance": variance,
        "variance_flagged": abs(variance) > 5.0,
    }


@router.get("/shifts/{shift_id}/summary")
def get_shift_summary(
    shift_id: int,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, status, opened_at, closed_at, opening_cash,
                       closing_cash, expected_cash, variance
                FROM restauro_shift WHERE id = %s
                """,
                (shift_id,),
            )
            shift = cur.fetchone()
            if not shift:
                raise HTTPException(status_code=404, detail="Shift not found")

            cur.execute(
                """
                SELECT COUNT(*),
                       COALESCE(SUM(total), 0),
                       COALESCE(SUM(amount_tendered), 0)
                FROM restauro_order
                WHERE shift_id = %s AND status = 'closed'
                """,
                (shift_id,),
            )
            stats = cur.fetchone()
    finally:
        conn.close()

    return {
        "id": shift[0],
        "status": shift[1],
        "opened_at": shift[2].isoformat() if shift[2] else None,
        "closed_at": shift[3].isoformat() if shift[3] else None,
        "opening_cash": float(shift[4]) if shift[4] else 0.0,
        "closing_cash": float(shift[5]) if shift[5] else None,
        "expected_cash": float(shift[6]) if shift[6] else 0.0,
        "variance": float(shift[7]) if shift[7] else 0.0,
        "order_count": stats[0],
        "gross_sales": float(stats[1]),
        "cash_collected": float(stats[2]),
    }


# ── GET /api/shifts/{id}/report ───────────────────────────────────────────────


@router.get("/shifts/{shift_id}/report")
def get_shift_report(
    shift_id: int,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, status, opened_at, closed_at, opening_cash, closing_cash,
                       expected_cash, variance,
                       COALESCE(card_total,0), COALESCE(digital_wallet_total,0),
                       COALESCE(tips_total,0), COALESCE(comps_total,0),
                       COALESCE(voids_total,0)
                FROM restauro_shift WHERE id = %s
                """,
                (shift_id,),
            )
            shift = cur.fetchone()
            if not shift:
                raise HTTPException(status_code=404, detail="Shift not found")

            # All closed orders in this shift
            cur.execute(
                """
                SELECT id, total, COALESCE(tip,0),
                       COALESCE(discount_amount,0),
                       COALESCE(payment_method,'cash')
                FROM restauro_order
                WHERE shift_id = %s AND status = 'closed'
                """,
                (shift_id,),
            )
            orders = cur.fetchall()

            gross = sum(float(o[1]) for o in orders)
            tips = sum(float(o[2]) for o in orders)
            discounts = sum(float(o[3]) for o in orders)
            net = round(gross - discounts, 2)
            method_breakdown: dict[str, float] = {}
            for o in orders:
                m = o[4]
                method_breakdown[m] = round(
                    method_breakdown.get(m, 0.0) + float(o[1]), 2
                )

            # Voids total
            cur.execute(
                """
                SELECT COALESCE(SUM(oi.unit_price * oi.quantity), 0)
                FROM restauro_order_item oi
                JOIN restauro_order ro ON oi.order_id = ro.id
                WHERE ro.shift_id = %s AND oi.status = 'voided'
                """,
                (shift_id,),
            )
            voids_total = float(cur.fetchone()[0])

            # Comps total
            cur.execute(
                """
                SELECT COALESCE(SUM(oi.unit_price * oi.quantity), 0)
                FROM restauro_order_item oi
                JOIN restauro_order ro ON oi.order_id = ro.id
                WHERE ro.shift_id = %s AND COALESCE(oi.comped, FALSE) = TRUE
                """,
                (shift_id,),
            )
            comps_total = float(cur.fetchone()[0])

            # Top 5 items sold
            cur.execute(
                """
                SELECT oi.item_name, SUM(oi.quantity) AS qty
                FROM restauro_order_item oi
                JOIN restauro_order ro ON oi.order_id = ro.id
                WHERE ro.shift_id = %s AND oi.status != 'voided'
                GROUP BY oi.item_name
                ORDER BY qty DESC
                LIMIT 5
                """,
                (shift_id,),
            )
            top_items = [{"name": r[0], "qty": r[1]} for r in cur.fetchall()]
    finally:
        conn.close()

    return {
        "shift_id": shift[0],
        "status": shift[1],
        "opened_at": shift[2].isoformat() if shift[2] else None,
        "closed_at": shift[3].isoformat() if shift[3] else None,
        "opening_cash": float(shift[4]) if shift[4] else 0.0,
        "order_count": len(orders),
        "gross_sales": gross,
        "net_sales": net,
        "discounts_total": discounts,
        "tips_total": tips,
        "comps_total": comps_total,
        "voids_total": voids_total,
        "cash_total": method_breakdown.get("cash", 0.0),
        "card_total": method_breakdown.get("card", 0.0),
        "digital_wallet_total": method_breakdown.get("digital_wallet", 0.0),
        "payment_breakdown": method_breakdown,
        "top_items": top_items,
    }


# ── POST /api/shifts/{id}/report/pdf ─────────────────────────────────────────


@router.post("/shifts/{shift_id}/report/pdf")
def generate_shift_report_pdf(
    shift_id: int,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    from fpdf import FPDF, XPos, YPos  # noqa: PLC0415

    report = get_shift_report(shift_id, user=user, settings=settings)

    NL = {"new_x": XPos.LMARGIN, "new_y": YPos.NEXT}  # replaces deprecated ln=True

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, f"Shift Report - #{report['shift_id']}", **NL)
    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 7, f"Status: {report['status']}", **NL)
    pdf.cell(0, 7, f"Opened: {report['opened_at'] or 'N/A'}", **NL)
    pdf.cell(0, 7, f"Closed: {report['closed_at'] or 'open'}", **NL)
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Sales Summary", **NL)
    pdf.set_font("Helvetica", "", 11)
    rows = [
        ("Orders", str(report["order_count"])),
        ("Gross Sales", f"${report['gross_sales']:.2f}"),
        ("Discounts", f"-${report['discounts_total']:.2f}"),
        ("Net Sales", f"${report['net_sales']:.2f}"),
        ("Tips", f"${report['tips_total']:.2f}"),
        ("Comps", f"-${report['comps_total']:.2f}"),
        ("Voids", f"-${report['voids_total']:.2f}"),
    ]
    for label, val in rows:
        pdf.cell(80, 7, label)
        pdf.cell(0, 7, val, **NL)

    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Payment Breakdown", **NL)
    pdf.set_font("Helvetica", "", 11)
    for method, amt in report["payment_breakdown"].items():
        pdf.cell(80, 7, method.replace("_", " ").title())
        pdf.cell(0, 7, f"${amt:.2f}", **NL)

    if report["top_items"]:
        pdf.ln(4)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "Top 5 Items", **NL)
        pdf.set_font("Helvetica", "", 11)
        for item in report["top_items"]:
            pdf.cell(80, 7, item["name"])
            pdf.cell(0, 7, f"x{item['qty']}", **NL)

    pdf_bytes = pdf.output()
    return Response(
        content=bytes(pdf_bytes),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename=shift-{shift_id}-report.pdf"
        },
    )


def _resolve_uid(cur, user_id: int) -> int:
    cur.execute("SELECT id FROM res_users WHERE id = %s", (user_id,))
    row = cur.fetchone()
    if not row:
        cur.execute("SELECT id FROM res_users ORDER BY id LIMIT 1")
        row = cur.fetchone()
    return row[0]
