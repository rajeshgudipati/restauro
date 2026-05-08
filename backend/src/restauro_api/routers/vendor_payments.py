"""
Vendor ACH payment scheduling — Build 11.

POST   /api/payments/schedule          Schedule payment for an approved bill
GET    /api/payments/upcoming          List upcoming scheduled payments
DELETE /api/payments/{payment_id}      Cancel a scheduled payment
POST   /api/webhooks/plaid             Plaid transaction events
POST   /api/webhooks/modern-treasury   Modern Treasury payment status

payment_provider env var selects the ACH provider: "modern_treasury" |
"stripe_ach". When unset (CI) all endpoints return mock responses.
"""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from restauro_api.auth import require_role
from restauro_api.config import Settings, get_settings
from restauro_api.routers.pos import _conn

router = APIRouter(prefix="/api", tags=["vendor-payments"])


class SchedulePaymentBody(BaseModel):
    restaurant_id: int
    bill_id: int
    vendor_id: int
    amount: float
    scheduled_date: date
    method: str = "ach"


@router.post("/payments/schedule", status_code=201)
def schedule_payment(
    body: SchedulePaymentBody,
    current_user=Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    is_mock = not settings.payment_provider
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO restauro_payment_schedule
                  (restaurant_id, bill_id, vendor_id, amount, method,
                   scheduled_date, status, payment_provider, remittance_sent,
                   create_uid, create_date, write_uid, write_date)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,FALSE,1,NOW(),1,NOW())
                RETURNING id
                """,
                (
                    body.restaurant_id, body.bill_id, body.vendor_id,
                    body.amount, body.method, body.scheduled_date,
                    "mock_scheduled" if is_mock else "scheduled",
                    settings.payment_provider or "mock",
                ),
            )
            ps_id = cur.fetchone()[0]
        conn.commit()
    finally:
        conn.close()

    return {
        "mock": is_mock,
        "id": ps_id,
        "status": "mock_scheduled" if is_mock else "scheduled",
        "amount": body.amount,
        "scheduled_date": str(body.scheduled_date),
        "method": body.method,
    }


@router.get("/payments/upcoming")
def list_upcoming(
    restaurant_id: int,
    current_user=Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, bill_id, vendor_id, amount, method,
                       scheduled_date, status, payment_provider, remittance_sent
                FROM restauro_payment_schedule
                WHERE restaurant_id = %s
                  AND status NOT IN ('cancelled', 'settled')
                ORDER BY scheduled_date
                """,
                (restaurant_id,),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    return {
        "payments": [
            {
                "id": r[0], "bill_id": r[1], "vendor_id": r[2],
                "amount": float(r[3]), "method": r[4],
                "scheduled_date": str(r[5]), "status": r[6],
                "payment_provider": r[7], "remittance_sent": r[8],
            }
            for r in rows
        ]
    }


@router.delete("/payments/{payment_id}")
def cancel_payment(
    payment_id: int,
    restaurant_id: int,
    current_user=Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT status, restaurant_id"
                " FROM restauro_payment_schedule WHERE id = %s",
                (payment_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(404, "Payment not found")
            status, ps_rid = row
            if ps_rid != restaurant_id:
                raise HTTPException(403, "Forbidden")
            if status in ("initiated", "settled"):
                raise HTTPException(409, "Cannot cancel a payment already initiated")
            cur.execute(
                "UPDATE restauro_payment_schedule"
                " SET status='cancelled', write_date=NOW() WHERE id=%s",
                (payment_id,),
            )
        conn.commit()
    finally:
        conn.close()

    return {"id": payment_id, "status": "cancelled"}


@router.post("/webhooks/plaid", include_in_schema=False, status_code=200)
async def plaid_webhook(request: Request):
    payload = await request.json()
    return {
        "received": True,
        "webhook_type": payload.get("webhook_type", ""),
        "webhook_code": payload.get("webhook_code", ""),
    }


@router.post("/webhooks/modern-treasury", include_in_schema=False, status_code=200)
async def modern_treasury_webhook(
    request: Request,
    settings: Settings = Depends(get_settings),
):
    payload = await request.json()
    event_type = payload.get("event_type", "")
    data = payload.get("data", {})
    mt_payment_id = data.get("id")
    new_status = data.get("status")

    if mt_payment_id and new_status:
        conn = _conn(settings)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE restauro_payment_schedule"
                    " SET status=%s, write_date=NOW()"
                    " WHERE modern_treasury_payment_id=%s",
                    (new_status, mt_payment_id),
                )
            conn.commit()
        finally:
            conn.close()

    return {"received": True, "event_type": event_type}
