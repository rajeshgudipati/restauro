"""
Payments — Builds 7 & 8.

POST /api/orders/{id}/payment/intent        — create Stripe PaymentIntent
POST /api/orders/{id}/payment/confirm       — confirm + capture
POST /api/stripe/terminal/connection-token  — Stripe Terminal connection token
POST /api/stripe/terminal/payment-intent   — Terminal PaymentIntent
POST /webhooks/stripe                       — Stripe event handler

When STRIPE_SECRET_KEY is unset (CI / dev) all Stripe calls return mock
responses — all other logic is identical.
"""

from datetime import UTC, datetime

import psycopg2
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from restauro_api.auth import get_current_user
from restauro_api.config import Settings, get_settings
from restauro_api.routers.pos import _conn

router = APIRouter(prefix="/api", tags=["payments"])


# ── schemas ───────────────────────────────────────────────────────────────────


class PaymentIntentBody(BaseModel):
    payment_method: str = "card"  # 'card' | 'digital_wallet'


class ConfirmBody(BaseModel):
    payment_intent_id: str
    payment_method: str = "card"


class TerminalPaymentBody(BaseModel):
    order_id: int


# ── POST /api/orders/{id}/payment/intent ─────────────────────────────────────


@router.post("/orders/{order_id}/payment/intent")
def create_payment_intent(
    order_id: int,
    body: PaymentIntentBody,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT total, payment_status FROM restauro_order WHERE id = %s",
                (order_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Order not found")
            if row[1] == "paid":
                raise HTTPException(status_code=400, detail="Order already paid")
            total_cents = int(round(float(row[0]) * 100))
    finally:
        conn.close()

    if not settings.stripe_secret_key:
        mock_id = f"pi_mock_{order_id}"
        return {
            "payment_intent_id": mock_id,
            "client_secret": f"{mock_id}_secret_mock",
            "amount": total_cents,
            "mock": True,
        }

    import stripe  # noqa: PLC0415

    stripe.api_key = settings.stripe_secret_key
    intent = stripe.PaymentIntent.create(
        amount=total_cents,
        currency="usd",
        metadata={"order_id": order_id},
    )
    return {
        "payment_intent_id": intent.id,
        "client_secret": intent.client_secret,
        "amount": total_cents,
        "mock": False,
    }


# ── POST /api/orders/{id}/payment/confirm ────────────────────────────────────


@router.post("/orders/{order_id}/payment/confirm")
def confirm_payment(
    order_id: int,
    body: ConfirmBody,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT total, payment_status, table_id, restaurant_id, shift_id,"
                " COALESCE(tip,0)"
                " FROM restauro_order WHERE id = %s",
                (order_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Order not found")
            total, pay_status, table_id, _rid, shift_id, tip = (
                float(row[0]), row[1], row[2], row[3], row[4], float(row[5]),
            )
            if pay_status == "paid":
                raise HTTPException(status_code=400, detail="Order already paid")

            is_mock = body.payment_intent_id.startswith("pi_mock_")
            if not is_mock and settings.stripe_secret_key:
                import stripe  # noqa: PLC0415

                stripe.api_key = settings.stripe_secret_key
                intent = stripe.PaymentIntent.retrieve(body.payment_intent_id)
                if intent.status not in ("succeeded", "requires_capture"):
                    raise HTTPException(
                        status_code=400,
                        detail=f"PaymentIntent status: {intent.status}",
                    )

            now = datetime.now(UTC)
            cur.execute(
                """
                UPDATE restauro_order
                SET payment_status='paid', status='closed',
                    stripe_payment_intent_id=%s,
                    payment_method=%s, write_date=%s
                WHERE id=%s
                """,
                (body.payment_intent_id, body.payment_method, now, order_id),
            )

            if table_id:
                cur.execute(
                    "UPDATE restauro_table SET status='dirty',"
                    " current_order_id=NULL, write_date=%s WHERE id=%s",
                    (now, table_id),
                )

            # Update shift payment-method totals
            if shift_id:
                if body.payment_method == "card":
                    cur.execute(
                        "UPDATE restauro_shift SET card_total = COALESCE(card_total,0)"
                        " + %s, tips_total = COALESCE(tips_total,0) + %s,"
                        " write_date=%s WHERE id=%s",
                        (total, tip, now, shift_id),
                    )
                elif body.payment_method == "digital_wallet":
                    cur.execute(
                        "UPDATE restauro_shift"
                        " SET digital_wallet_total = COALESCE(digital_wallet_total,0)"
                        " + %s, tips_total = COALESCE(tips_total,0) + %s,"
                        " write_date=%s WHERE id=%s",
                        (total, tip, now, shift_id),
                    )

            conn.commit()
    finally:
        conn.close()

    return {
        "status": "paid",
        "payment_method": body.payment_method,
        "total": total,
        "payment_intent_id": body.payment_intent_id,
    }


# ── POST /api/stripe/terminal/connection-token ───────────────────────────────


@router.post("/stripe/terminal/connection-token")
def get_terminal_connection_token(
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    if not settings.stripe_secret_key:
        return {"secret": "mock_connection_token", "mock": True}
    import stripe  # noqa: PLC0415

    stripe.api_key = settings.stripe_secret_key
    token = stripe.terminal.ConnectionToken.create()
    return {"secret": token.secret, "mock": False}


# ── POST /api/stripe/terminal/payment-intent ─────────────────────────────────


@router.post("/stripe/terminal/payment-intent")
def create_terminal_payment_intent(
    body: TerminalPaymentBody,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT total, payment_status FROM restauro_order WHERE id = %s",
                (body.order_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Order not found")
            if row[1] == "paid":
                raise HTTPException(status_code=400, detail="Order already paid")
            total_cents = int(round(float(row[0]) * 100))
    finally:
        conn.close()

    if not settings.stripe_secret_key:
        mock_id = f"pi_terminal_mock_{body.order_id}"
        return {
            "payment_intent_id": mock_id,
            "client_secret": f"{mock_id}_secret",
            "amount": total_cents,
            "mock": True,
        }

    import stripe  # noqa: PLC0415

    stripe.api_key = settings.stripe_secret_key
    intent = stripe.PaymentIntent.create(
        amount=total_cents,
        currency="usd",
        payment_method_types=["card_present"],
        capture_method="manual",
        metadata={"order_id": body.order_id, "channel": "terminal"},
    )
    return {
        "payment_intent_id": intent.id,
        "client_secret": intent.client_secret,
        "amount": total_cents,
        "mock": False,
    }


# ── POST /webhooks/stripe ─────────────────────────────────────────────────────


@router.post("/webhooks/stripe", include_in_schema=False)
async def stripe_webhook(
    request: Request,
    settings: Settings = Depends(get_settings),
):
    if not settings.stripe_secret_key:
        return {"status": "ignored"}

    import stripe  # noqa: PLC0415

    stripe.api_key = settings.stripe_secret_key
    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")

    try:
        event = stripe.Webhook.construct_event(
            payload, sig, settings.stripe_webhook_secret
        )
    except Exception:  # noqa: BLE001
        raise HTTPException(status_code=400, detail="Invalid webhook signature")

    if event["type"] == "payment_intent.succeeded":
        pi = event["data"]["object"]
        order_id = pi.get("metadata", {}).get("order_id")
        if order_id:
            conn = psycopg2.connect(settings.database_url)
            try:
                with conn.cursor() as cur:
                    now = datetime.now(UTC)
                    cur.execute(
                        "UPDATE restauro_order SET payment_status='paid',"
                        " status='closed', write_date=%s WHERE id=%s"
                        " AND payment_status != 'paid'",
                        (now, int(order_id)),
                    )
                    conn.commit()
            finally:
                conn.close()

    return {"status": "ok", "type": event["type"]}
