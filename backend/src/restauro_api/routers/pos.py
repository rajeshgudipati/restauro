"""
POS — Builds 6, 7 & 8.

GET  /api/floor-plans/{restaurant_id}        — get floor plan + tables
PUT  /api/floor-plans/{restaurant_id}        — upsert floor plan + tables
POST /api/floor-plans/{restaurant_id}/layout — save drag-editor positions
GET  /api/orders                             — list orders (KDS / sync)
GET  /api/orders/sync                        — pull changes since timestamp
POST /api/orders/sync/push                   — push offline batch
POST /api/orders                             — create order
GET  /api/orders/{id}                        — fetch order
PATCH /api/orders/{id}                       — update status
PATCH /api/orders/{id}/items/{item_id}       — update item status (KDS)
POST /api/orders/{id}/items                  — add items
POST /api/orders/{id}/send-to-kitchen        — push to WebSocket
POST /api/orders/{id}/void-item              — void item with reason
POST /api/orders/{id}/tip                    — set tip amount
POST /api/orders/{id}/discount               — apply discount
POST /api/orders/{id}/comp-item              — comp item (PIN for high-value)
POST /api/orders/{id}/split-by-seat          — even split across N seats
POST /api/orders/{id}/split-by-item          — assign items to seats
POST /api/orders/{id}/payment                — record cash payment
"""

import json
from datetime import UTC, datetime

import psycopg2
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from restauro_api.auth import get_current_user, require_role
from restauro_api.config import Settings, get_settings

router = APIRouter(prefix="/api", tags=["pos"])

DEFAULT_TAX_RATE = 0.0


def _conn(settings: Settings):
    return psycopg2.connect(settings.database_url)


def _publish(settings: Settings, restaurant_id: int, channel: str, data: dict):
    try:
        import redis as sync_redis  # noqa: PLC0415

        r = sync_redis.from_url(settings.redis_url)
        r.publish(f"restauro:{restaurant_id}:{channel}", json.dumps(data))
        r.close()
    except Exception:  # noqa: BLE001
        pass


# ── schemas ───────────────────────────────────────────────────────────────────


class TableBody(BaseModel):
    label: str
    seats: int = 4
    section: str = "Main"


class FloorPlanBody(BaseModel):
    name: str = "Main Floor"
    tables: list[TableBody] = []


class CreateOrderBody(BaseModel):
    restaurant_id: int
    table_id: int | None = None
    guest_count: int = 1
    shift_id: int | None = None


class UpdateOrderBody(BaseModel):
    status: str


class OrderItemInput(BaseModel):
    menu_item_id: int
    quantity: int = 1
    modifiers: list[dict] = []


class AddItemsBody(BaseModel):
    items: list[OrderItemInput]


class VoidItemBody(BaseModel):
    order_item_id: int
    reason: str


class PaymentBody(BaseModel):
    amount_tendered: float


class TipBody(BaseModel):
    amount: float


class DiscountBody(BaseModel):
    discount_type: str = "fixed"  # 'fixed' | 'pct'
    discount_amount: float
    reason: str


class CompItemBody(BaseModel):
    order_item_id: int
    reason: str
    manager_pin: str = ""


class SplitBySeatBody(BaseModel):
    seat_count: int


class ItemSeatAssignment(BaseModel):
    order_item_id: int
    seat: int


class SplitByItemBody(BaseModel):
    assignments: list[ItemSeatAssignment]


class TablePosition(BaseModel):
    table_id: int
    x: float
    y: float
    shape: str = "square"


class LayoutBody(BaseModel):
    positions: list[TablePosition]


class UpdateOrderItemBody(BaseModel):
    status: str  # 'in_prep' | 'ready'


class SyncPushItem(BaseModel):
    menu_item_id: int
    quantity: int = 1


class SyncPushOrder(BaseModel):
    device_id: str
    local_order_id: str
    restaurant_id: int
    table_id: int | None = None
    guest_count: int = 1
    items: list[SyncPushItem]


class SyncPushBody(BaseModel):
    orders: list[SyncPushOrder]


# ── GET /api/floor-plans/{restaurant_id} ─────────────────────────────────────


@router.get("/floor-plans/{restaurant_id}")
def get_floor_plan(
    restaurant_id: int,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, name FROM restauro_floor_plan"
                " WHERE restaurant_id = %s LIMIT 1",
                (restaurant_id,),
            )
            fp = cur.fetchone()
            if not fp:
                return {"restaurant_id": restaurant_id, "tables": []}
            fp_id, fp_name = fp

            cur.execute(
                """
                SELECT t.id, t.label, t.seats, t.section, t.status,
                       t.current_order_id,
                       COALESCE(t.x, 0), COALESCE(t.y, 0),
                       COALESCE(t.shape, 'square')
                FROM restauro_table t
                WHERE t.floor_plan_id = %s
                ORDER BY t.label
                """,
                (fp_id,),
            )
            tables = [
                {
                    "id": r[0],
                    "label": r[1],
                    "seats": r[2],
                    "section": r[3],
                    "status": r[4],
                    "current_order_id": r[5],
                    "x": float(r[6]),
                    "y": float(r[7]),
                    "shape": r[8],
                }
                for r in cur.fetchall()
            ]
    finally:
        conn.close()

    return {
        "id": fp_id, "name": fp_name,
        "restaurant_id": restaurant_id, "tables": tables,
    }


# ── PUT /api/floor-plans/{restaurant_id} ─────────────────────────────────────


@router.put("/floor-plans/{restaurant_id}")
def upsert_floor_plan(
    restaurant_id: int,
    body: FloorPlanBody,
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            uid = _resolve_uid(cur, user["user_id"])
            now = datetime.now(UTC)

            cur.execute(
                "SELECT id FROM restauro_floor_plan WHERE restaurant_id = %s LIMIT 1",
                (restaurant_id,),
            )
            row = cur.fetchone()
            if row:
                fp_id = row[0]
                cur.execute(
                    "UPDATE restauro_floor_plan SET name=%s, write_date=%s WHERE id=%s",
                    (body.name, now, fp_id),
                )
            else:
                cur.execute(
                    """
                    INSERT INTO restauro_floor_plan
                        (restaurant_id, name,
                         create_uid, create_date, write_uid, write_date)
                    VALUES (%s,%s,%s,%s,%s,%s) RETURNING id
                    """,
                    (restaurant_id, body.name, uid, now, uid, now),
                )
                fp_id = cur.fetchone()[0]

            for tbl in body.tables:
                cur.execute(
                    """
                    INSERT INTO restauro_table
                        (floor_plan_id, restaurant_id, label, seats, section, status,
                         create_uid, create_date, write_uid, write_date)
                    VALUES (%s,%s,%s,%s,%s,'open',%s,%s,%s,%s)
                    ON CONFLICT (floor_plan_id, label)
                    DO UPDATE SET seats = EXCLUDED.seats,
                                  section = EXCLUDED.section,
                                  write_date = EXCLUDED.write_date
                    """,
                    (fp_id, restaurant_id, tbl.label, tbl.seats, tbl.section,
                     uid, now, uid, now),
                )
            conn.commit()
    finally:
        conn.close()

    return {"id": fp_id, "status": "saved"}


# ── POST /api/orders ──────────────────────────────────────────────────────────


@router.post("/orders", status_code=status.HTTP_201_CREATED)
def create_order(
    body: CreateOrderBody,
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
                INSERT INTO restauro_order
                    (restaurant_id, order_number, table_id, server_id, shift_id,
                     guest_count, status, subtotal, tax, total, payment_status,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s,'TMP',%s,%s,%s,%s,'placed',0,0,0,'pending',%s,%s,%s,%s)
                RETURNING id
                """,
                (
                    body.restaurant_id, body.table_id, uid, body.shift_id,
                    body.guest_count, uid, now, uid, now,
                ),
            )
            order_id = cur.fetchone()[0]
            order_number = f"ORD-{order_id:04d}"
            cur.execute(
                "UPDATE restauro_order SET order_number = %s WHERE id = %s",
                (order_number, order_id),
            )

            if body.table_id:
                cur.execute(
                    "UPDATE restauro_table SET status='seated', current_order_id=%s,"
                    " write_date=%s WHERE id=%s",
                    (order_id, now, body.table_id),
                )

            conn.commit()
    finally:
        conn.close()

    return {"id": order_id, "order_number": order_number, "status": "placed"}


# ── GET /api/orders ───────────────────────────────────────────────────────────


@router.get("/orders")
def list_orders(
    restaurant_id: int,
    status: str | None = None,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            if status:
                cur.execute(
                    """
                    SELECT o.id, o.order_number, o.status, o.table_id,
                           t.label, o.guest_count,
                           COALESCE(o.subtotal, 0), COALESCE(o.total, 0),
                           o.payment_status
                    FROM restauro_order o
                    LEFT JOIN restauro_table t ON t.id = o.table_id
                    WHERE o.restaurant_id = %s AND o.status = %s
                    ORDER BY o.id
                    """,
                    (restaurant_id, status),
                )
            else:
                cur.execute(
                    """
                    SELECT o.id, o.order_number, o.status, o.table_id,
                           t.label, o.guest_count,
                           COALESCE(o.subtotal, 0), COALESCE(o.total, 0),
                           o.payment_status
                    FROM restauro_order o
                    LEFT JOIN restauro_table t ON t.id = o.table_id
                    WHERE o.restaurant_id = %s
                    ORDER BY o.id DESC LIMIT 100
                    """,
                    (restaurant_id,),
                )
            order_rows = cur.fetchall()

            orders = []
            for r in order_rows:
                oid = r[0]
                cur.execute(
                    """
                    SELECT id, item_name, quantity, status
                    FROM restauro_order_item
                    WHERE order_id = %s AND status != 'voided'
                    ORDER BY id
                    """,
                    (oid,),
                )
                items = [
                    {
                        "id": ir[0], "item_name": ir[1],
                        "quantity": ir[2], "status": ir[3],
                    }
                    for ir in cur.fetchall()
                ]
                cur.execute(
                    "SELECT MIN(sent_at) FROM restauro_order_item WHERE order_id=%s",
                    (oid,),
                )
                sent_row = cur.fetchone()
                sent_at = sent_row[0] if sent_row else None
                orders.append({
                    "id": r[0], "order_number": r[1], "status": r[2],
                    "table_id": r[3], "table_label": r[4], "guest_count": r[5],
                    "subtotal": float(r[6]), "total": float(r[7]),
                    "payment_status": r[8],
                    "sent_at": sent_at.isoformat() if sent_at else None,
                    "items": items,
                })
    finally:
        conn.close()
    return {"orders": orders}


# ── GET /api/orders/sync ─────────────────────────────────────────────────────


@router.get("/orders/sync")
def sync_pull(
    restaurant_id: int,
    since: str,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    """Return orders with write_date > `since` (ISO 8601)."""
    try:
        since_dt = datetime.fromisoformat(since.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid `since` timestamp")

    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, order_number, status, payment_status,
                       COALESCE(total, 0), write_date,
                       COALESCE(device_id, ''),
                       COALESCE(sync_status, 'synced'),
                       COALESCE(local_order_id, '')
                FROM restauro_order
                WHERE restaurant_id = %s AND write_date > %s
                ORDER BY write_date
                LIMIT 500
                """,
                (restaurant_id, since_dt),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    orders = [
        {
            "id": r[0], "order_number": r[1], "status": r[2],
            "payment_status": r[3], "total": float(r[4]),
            "updated_at": r[5].isoformat() if r[5] else None,
            "device_id": r[6], "sync_status": r[7], "local_order_id": r[8],
        }
        for r in rows
    ]
    return {"orders": orders, "since": since}


# ── POST /api/orders/sync/push ────────────────────────────────────────────────


@router.post("/orders/sync/push")
def sync_push(
    body: SyncPushBody,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    """Accept a batch of offline-created orders; idempotent via local_order_id."""
    synced = []
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            uid = _resolve_uid(cur, user["user_id"])
            now = datetime.now(UTC)

            for order in body.orders:
                # Dedup: if this device_id + local_order_id already exists, skip
                cur.execute(
                    """
                    SELECT id FROM restauro_order
                    WHERE device_id = %s AND local_order_id = %s
                    LIMIT 1
                    """,
                    (order.device_id, order.local_order_id),
                )
                existing = cur.fetchone()
                if existing:
                    synced.append({
                        "local_id": order.local_order_id,
                        "server_id": existing[0], "created": False,
                    })
                    continue

                cur.execute(
                    """
                    INSERT INTO restauro_order
                        (restaurant_id, order_number, table_id, server_id,
                         guest_count, status, subtotal, tax, total,
                         payment_status, device_id, sync_status, local_order_id,
                         create_uid, create_date, write_uid, write_date)
                    VALUES (%s,'TMP',%s,%s,%s,'placed',0,0,0,'pending',
                            %s,'synced',%s,%s,%s,%s,%s)
                    RETURNING id
                    """,
                    (
                        order.restaurant_id, order.table_id, uid,
                        order.guest_count, order.device_id, order.local_order_id,
                        uid, now, uid, now,
                    ),
                )
                server_id = cur.fetchone()[0]
                order_number = f"ORD-{server_id:04d}"
                cur.execute(
                    "UPDATE restauro_order SET order_number=%s WHERE id=%s",
                    (order_number, server_id),
                )

                tax_rate = _get_tax_rate(cur, order.restaurant_id)
                for item in order.items:
                    cur.execute(
                        "SELECT name, price FROM restauro_menu_item WHERE id=%s",
                        (item.menu_item_id,),
                    )
                    mi = cur.fetchone()
                    if not mi:
                        continue
                    cur.execute(
                        """
                        INSERT INTO restauro_order_item
                            (order_id, menu_item_id, item_name, quantity,
                             unit_price, status,
                             create_uid, create_date, write_uid, write_date)
                        VALUES (%s,%s,%s,%s,%s,'pending',%s,%s,%s,%s)
                        """,
                        (server_id, item.menu_item_id, mi[0], item.quantity,
                         float(mi[1] or 0), uid, now, uid, now),
                    )
                _recalc_totals(cur, server_id, tax_rate)
                conn.commit()
                synced.append({
                    "local_id": order.local_order_id,
                    "server_id": server_id, "created": True,
                })
    finally:
        conn.close()
    return {"synced": synced, "count": len(synced)}


# ── GET /api/orders/{id} ──────────────────────────────────────────────────────


@router.get("/orders/{order_id}")
def get_order(
    order_id: int,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, order_number, table_id, status, subtotal, tax, total,
                       payment_status, guest_count, amount_tendered, change_due,
                       COALESCE(tip, 0), COALESCE(discount_amount, 0),
                       COALESCE(discount_type, 'fixed'),
                       COALESCE(payment_splits_json, '{}'),
                       COALESCE(payment_method, 'cash')
                FROM restauro_order WHERE id = %s
                """,
                (order_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Order not found")

            cur.execute(
                """
                SELECT id, item_name, quantity, unit_price, modifiers_json,
                       status, sent_at, void_reason,
                       COALESCE(comped, FALSE), comp_reason
                FROM restauro_order_item WHERE order_id = %s
                """,
                (order_id,),
            )
            items = [
                {
                    "id": r[0],
                    "item_name": r[1],
                    "quantity": r[2],
                    "unit_price": float(r[3]) if r[3] else 0.0,
                    "modifiers": json.loads(r[4]) if r[4] else [],
                    "status": r[5],
                    "sent_at": r[6].isoformat() if r[6] else None,
                    "void_reason": r[7],
                    "comped": r[8],
                    "comp_reason": r[9],
                }
                for r in cur.fetchall()
            ]
    finally:
        conn.close()

    return {
        "id": row[0],
        "order_number": row[1],
        "table_id": row[2],
        "status": row[3],
        "subtotal": float(row[4]) if row[4] else 0.0,
        "tax": float(row[5]) if row[5] else 0.0,
        "total": float(row[6]) if row[6] else 0.0,
        "payment_status": row[7],
        "guest_count": row[8],
        "amount_tendered": float(row[9]) if row[9] else None,
        "change_due": float(row[10]) if row[10] else None,
        "tip": float(row[11]),
        "discount_amount": float(row[12]),
        "discount_type": row[13],
        "payment_splits": json.loads(row[14]) if row[14] else {},
        "payment_method": row[15],
        "items": items,
    }


# ── PATCH /api/orders/{id} ────────────────────────────────────────────────────


@router.patch("/orders/{order_id}")
def update_order_status(
    order_id: int,
    body: UpdateOrderBody,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, table_id, restaurant_id FROM restauro_order WHERE id = %s",
                (order_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Order not found")
            table_id, restaurant_id = row[1], row[2]

            now = datetime.now(UTC)
            cur.execute(
                "UPDATE restauro_order SET status=%s, write_date=%s WHERE id=%s",
                (body.status, now, order_id),
            )

            # Decrement inventory when order is served
            if body.status == "served":
                _decrement_inventory(cur, order_id, restaurant_id, now)

            # Sync table status
            table_status = _order_to_table_status(body.status)
            if table_id and table_status:
                cur.execute(
                    "UPDATE restauro_table SET status=%s, write_date=%s WHERE id=%s",
                    (table_status, now, table_id),
                )

            conn.commit()
    finally:
        conn.close()

    _publish(settings, restaurant_id, "orders", {"type": "order_updated",
                                                   "order_id": order_id,
                                                   "status": body.status})
    return {"id": order_id, "status": body.status}


# ── PATCH /api/orders/{id}/items/{item_id} ───────────────────────────────────


@router.patch("/orders/{order_id}/items/{item_id}")
def update_order_item(
    order_id: int,
    item_id: int,
    body: UpdateOrderItemBody,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    allowed = {"in_prep", "ready"}
    if body.status not in allowed:
        raise HTTPException(status_code=400, detail="status must be in_prep or ready")

    conn = _conn(settings)
    restaurant_id = None
    auto_ready = False
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id FROM restauro_order_item WHERE id=%s AND order_id=%s",
                (item_id, order_id),
            )
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Item not found")

            now = datetime.now(UTC)
            cur.execute(
                "UPDATE restauro_order_item SET status=%s, write_date=%s WHERE id=%s",
                (body.status, now, item_id),
            )

            if body.status == "ready":
                cur.execute(
                    "SELECT id FROM restauro_order_item WHERE order_id=%s"
                    " AND status NOT IN ('ready','voided')"
                    " AND COALESCE(comped, FALSE) = FALSE",
                    (order_id,),
                )
                if not cur.fetchall():
                    cur.execute(
                        "SELECT restaurant_id FROM restauro_order WHERE id=%s",
                        (order_id,),
                    )
                    row = cur.fetchone()
                    if row:
                        restaurant_id = row[0]
                    cur.execute(
                        "UPDATE restauro_order SET status='ready', write_date=%s"
                        " WHERE id=%s",
                        (now, order_id),
                    )
                    auto_ready = True

            conn.commit()
    finally:
        conn.close()

    if auto_ready and restaurant_id:
        _publish(settings, restaurant_id, "orders",
                 {"type": "order_updated", "order_id": order_id, "status": "ready"})
    return {"item_id": item_id, "status": body.status, "order_ready": auto_ready}


# ── POST /api/orders/{id}/items ───────────────────────────────────────────────


@router.post("/orders/{order_id}/items", status_code=status.HTTP_201_CREATED)
def add_items(
    order_id: int,
    body: AddItemsBody,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, restaurant_id FROM restauro_order WHERE id = %s",
                (order_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Order not found")
            restaurant_id = row[1]

            uid = _resolve_uid(cur, user["user_id"])
            now = datetime.now(UTC)
            inserted = []

            for item in body.items:
                cur.execute(
                    "SELECT name, price FROM restauro_menu_item WHERE id = %s",
                    (item.menu_item_id,),
                )
                mi = cur.fetchone()
                if not mi:
                    raise HTTPException(
                        status_code=404,
                        detail=f"Menu item {item.menu_item_id} not found",
                    )
                item_name = mi[0]
                unit_price = float(mi[1] or 0)
                modifier_delta = sum(
                    float(m.get("price_delta", 0)) for m in item.modifiers
                )
                effective_price = unit_price + modifier_delta

                cur.execute(
                    """
                    INSERT INTO restauro_order_item
                        (order_id, menu_item_id, item_name, quantity, unit_price,
                         modifiers_json, status,
                         create_uid, create_date, write_uid, write_date)
                    VALUES (%s,%s,%s,%s,%s,%s,'pending',%s,%s,%s,%s)
                    RETURNING id
                    """,
                    (
                        order_id, item.menu_item_id, item_name, item.quantity,
                        effective_price, json.dumps(item.modifiers),
                        uid, now, uid, now,
                    ),
                )
                inserted.append(cur.fetchone()[0])

            tax_rate = _get_tax_rate(cur, restaurant_id)
            _recalc_totals(cur, order_id, tax_rate)
            conn.commit()
    finally:
        conn.close()

    return {"added": len(inserted), "item_ids": inserted}


# ── POST /api/orders/{id}/send-to-kitchen ────────────────────────────────────


@router.post("/orders/{order_id}/send-to-kitchen")
def send_to_kitchen(
    order_id: int,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, restaurant_id, order_number, table_id"
                " FROM restauro_order WHERE id = %s",
                (order_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Order not found")
            restaurant_id, order_number, table_id = row[1], row[2], row[3]

            now = datetime.now(UTC)
            cur.execute(
                """
                UPDATE restauro_order_item SET sent_at=%s, status='in_prep',
                 write_date=%s
                WHERE order_id=%s AND status='pending' AND sent_at IS NULL
                """,
                (now, now, order_id),
            )

            if table_id:
                cur.execute(
                    "UPDATE restauro_table"
                    " SET status='ordered', write_date=%s WHERE id=%s",
                    (now, table_id),
                )

            cur.execute(
                """
                SELECT id, item_name, quantity, modifiers_json
                FROM restauro_order_item
                WHERE order_id=%s AND status='in_prep'
                """,
                (order_id,),
            )
            ticket_items = [
                {
                    "id": r[0],
                    "item_name": r[1],
                    "quantity": r[2],
                    "modifiers": json.loads(r[3]) if r[3] else [],
                }
                for r in cur.fetchall()
            ]
            conn.commit()
    finally:
        conn.close()

    ticket = {
        "type": "kitchen_ticket",
        "order_id": order_id,
        "order_number": order_number,
        "items": ticket_items,
        "sent_at": datetime.now(UTC).isoformat(),
    }
    _publish(settings, restaurant_id, "orders", ticket)
    return {"status": "sent", "items": len(ticket_items)}


# ── POST /api/orders/{id}/void-item ──────────────────────────────────────────


@router.post("/orders/{order_id}/void-item")
def void_item(
    order_id: int,
    body: VoidItemBody,
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, restaurant_id FROM restauro_order WHERE id = %s",
                (order_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Order not found")
            restaurant_id = row[1]

            cur.execute(
                "SELECT id, status FROM restauro_order_item"
                " WHERE id=%s AND order_id=%s",
                (body.order_item_id, order_id),
            )
            item_row = cur.fetchone()
            if not item_row:
                raise HTTPException(status_code=404, detail="Order item not found")
            if item_row[1] == "voided":
                raise HTTPException(status_code=400, detail="Item already voided")

            now = datetime.now(UTC)
            uid = _resolve_uid(cur, user["user_id"])

            cur.execute(
                "UPDATE restauro_order_item SET status='voided', void_reason=%s,"
                " write_date=%s WHERE id=%s",
                (body.reason, now, body.order_item_id),
            )

            cur.execute(
                """
                INSERT INTO restauro_audit_log
                    (user_id, action, target_model, target_id, reason,
                     restaurant_id, timestamp,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s,'void_item','restauro.order_item',%s,%s,%s,%s,%s,%s,%s,%s)
                """,
                (uid, body.order_item_id, body.reason,
                 restaurant_id, now, uid, now, uid, now),
            )

            tax_rate = _get_tax_rate(cur, restaurant_id)
            _recalc_totals(cur, order_id, tax_rate)
            conn.commit()
    finally:
        conn.close()

    return {"status": "voided", "order_item_id": body.order_item_id}


# ── POST /api/orders/{id}/payment ────────────────────────────────────────────


@router.post("/orders/{order_id}/payment")
def record_payment(
    order_id: int,
    body: PaymentBody,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, total, table_id, restaurant_id, payment_status"
                " FROM restauro_order WHERE id = %s",
                (order_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Order not found")
            total = float(row[1])
            table_id, restaurant_id, pay_status = row[2], row[3], row[4]

            if pay_status == "paid":
                raise HTTPException(status_code=400, detail="Order already paid")

            if body.amount_tendered < total:
                raise HTTPException(
                    status_code=400, detail="Insufficient amount tendered"
                )

            change_due = round(body.amount_tendered - total, 2)
            now = datetime.now(UTC)

            cur.execute(
                """
                UPDATE restauro_order
                SET payment_status='paid', status='closed',
                    amount_tendered=%s, change_due=%s, write_date=%s
                WHERE id=%s
                """,
                (body.amount_tendered, change_due, now, order_id),
            )

            if table_id:
                cur.execute(
                    "UPDATE restauro_table SET status='dirty',"
                    " current_order_id=NULL, write_date=%s WHERE id=%s",
                    (now, table_id),
                )

            conn.commit()
    finally:
        conn.close()

    _publish(settings, restaurant_id, "tables",
             {"type": "table_updated", "table_id": table_id, "status": "dirty"})
    return {
        "status": "paid",
        "total": total,
        "amount_tendered": body.amount_tendered,
        "change_due": change_due,
    }


# ── POST /api/floor-plans/{restaurant_id}/layout ─────────────────────────────


@router.post("/floor-plans/{restaurant_id}/layout")
def save_layout(
    restaurant_id: int,
    body: LayoutBody,
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            now = datetime.now(UTC)
            for pos in body.positions:
                cur.execute(
                    """
                    UPDATE restauro_table
                    SET x=%s, y=%s, shape=%s, write_date=%s
                    WHERE id=%s AND restaurant_id=%s
                    """,
                    (pos.x, pos.y, pos.shape, now, pos.table_id, restaurant_id),
                )
            conn.commit()
    finally:
        conn.close()
    return {"status": "saved", "updated": len(body.positions)}


# ── POST /api/orders/{id}/tip ─────────────────────────────────────────────────


@router.post("/orders/{order_id}/tip")
def set_tip(
    order_id: int,
    body: TipBody,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    if body.amount < 0:
        raise HTTPException(status_code=400, detail="Tip cannot be negative")
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, restaurant_id FROM restauro_order WHERE id = %s",
                (order_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Order not found")
            restaurant_id = row[1]

            now = datetime.now(UTC)
            cur.execute(
                "UPDATE restauro_order SET tip=%s, write_date=%s WHERE id=%s",
                (body.amount, now, order_id),
            )
            tax_rate = _get_tax_rate(cur, restaurant_id)
            _, _, total = _recalc_totals(cur, order_id, tax_rate)
            conn.commit()
    finally:
        conn.close()
    return {"tip": body.amount, "total": total}


# ── POST /api/orders/{id}/discount ───────────────────────────────────────────


@router.post("/orders/{order_id}/discount")
def apply_discount(
    order_id: int,
    body: DiscountBody,
    user: dict = Depends(require_role("owner", "manager")),
    settings: Settings = Depends(get_settings),
):
    if body.discount_amount < 0:
        raise HTTPException(status_code=400, detail="Discount cannot be negative")
    if body.discount_type not in ("fixed", "pct"):
        raise HTTPException(
            status_code=400, detail="discount_type must be fixed or pct"
        )
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, restaurant_id FROM restauro_order WHERE id = %s",
                (order_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Order not found")
            restaurant_id = row[1]
            uid = _resolve_uid(cur, user["user_id"])
            now = datetime.now(UTC)

            cur.execute(
                """
                UPDATE restauro_order
                SET discount_amount=%s, discount_type=%s, write_date=%s
                WHERE id=%s
                """,
                (body.discount_amount, body.discount_type, now, order_id),
            )
            cur.execute(
                """
                INSERT INTO restauro_audit_log
                    (user_id, action, target_model, target_id, reason,
                     restaurant_id, timestamp,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s,'apply_discount','restauro.order',%s,%s,%s,%s,%s,%s,%s,%s)
                """,
                (uid, order_id, body.reason, restaurant_id, now, uid, now, uid, now),
            )
            tax_rate = _get_tax_rate(cur, restaurant_id)
            _, _, total = _recalc_totals(cur, order_id, tax_rate)
            conn.commit()
    finally:
        conn.close()
    return {
        "discount_type": body.discount_type,
        "discount_amount": body.discount_amount,
        "total": total,
    }


# ── POST /api/orders/{id}/comp-item ──────────────────────────────────────────


@router.post("/orders/{order_id}/comp-item")
def comp_item(
    order_id: int,
    body: CompItemBody,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, restaurant_id FROM restauro_order WHERE id = %s",
                (order_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Order not found")
            restaurant_id = row[1]

            cur.execute(
                "SELECT id, unit_price, quantity, status"
                " FROM restauro_order_item WHERE id=%s AND order_id=%s",
                (body.order_item_id, order_id),
            )
            item = cur.fetchone()
            if not item:
                raise HTTPException(status_code=404, detail="Order item not found")
            if item[3] == "voided":
                raise HTTPException(status_code=400, detail="Cannot comp a voided item")

            item_value = float(item[1]) * item[2]
            if item_value > settings.comp_threshold:
                if body.manager_pin != settings.manager_comp_pin:
                    raise HTTPException(
                        status_code=403, detail="Manager PIN required for this comp"
                    )

            uid = _resolve_uid(cur, user["user_id"])
            now = datetime.now(UTC)
            cur.execute(
                """
                UPDATE restauro_order_item
                SET comped=TRUE, comp_reason=%s, write_date=%s WHERE id=%s
                """,
                (body.reason, now, body.order_item_id),
            )
            cur.execute(
                """
                INSERT INTO restauro_audit_log
                    (user_id, action, target_model, target_id, reason,
                     restaurant_id, timestamp,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s,'comp_item','restauro.order_item',%s,%s,%s,%s,%s,%s,%s,%s)
                """,
                (uid, body.order_item_id, body.reason,
                 restaurant_id, now, uid, now, uid, now),
            )
            tax_rate = _get_tax_rate(cur, restaurant_id)
            _, _, total = _recalc_totals(cur, order_id, tax_rate)
            conn.commit()
    finally:
        conn.close()
    return {"status": "comped", "order_item_id": body.order_item_id, "total": total}


# ── POST /api/orders/{id}/split-by-seat ──────────────────────────────────────


@router.post("/orders/{order_id}/split-by-seat")
def split_by_seat(
    order_id: int,
    body: SplitBySeatBody,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    if body.seat_count < 2:
        raise HTTPException(status_code=400, detail="seat_count must be >= 2")
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT total FROM restauro_order WHERE id = %s", (order_id,)
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Order not found")
            total = float(row[0])
            per_seat = round(total / body.seat_count, 2)
            # Last seat absorbs rounding
            splits = [per_seat] * (body.seat_count - 1)
            last = round(total - sum(splits), 2)
            splits.append(last)
            splits_json = json.dumps(
                {str(i + 1): s for i, s in enumerate(splits)}
            )
            now = datetime.now(UTC)
            cur.execute(
                "UPDATE restauro_order SET payment_splits_json=%s,"
                " write_date=%s WHERE id=%s",
                (splits_json, now, order_id),
            )
            conn.commit()
    finally:
        conn.close()
    return {"split_type": "by_seat", "splits": splits}


# ── POST /api/orders/{id}/split-by-item ──────────────────────────────────────


@router.post("/orders/{order_id}/split-by-item")
def split_by_item(
    order_id: int,
    body: SplitByItemBody,
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    conn = _conn(settings)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, restaurant_id FROM restauro_order WHERE id = %s",
                (order_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Order not found")
            restaurant_id = row[1]

            seat_totals: dict[int, float] = {}
            for assignment in body.assignments:
                cur.execute(
                    "SELECT unit_price, quantity FROM restauro_order_item"
                    " WHERE id=%s AND order_id=%s AND status != 'voided'"
                    " AND COALESCE(comped, FALSE) = FALSE",
                    (assignment.order_item_id, order_id),
                )
                item = cur.fetchone()
                if not item:
                    continue
                price = float(item[0]) * item[1]
                seat_totals[assignment.seat] = (
                    seat_totals.get(assignment.seat, 0.0) + price
                )

            tax_rate = _get_tax_rate(cur, restaurant_id)
            splits = {
                str(seat): round(amt * (1 + tax_rate), 2)
                for seat, amt in seat_totals.items()
            }
            now = datetime.now(UTC)
            cur.execute(
                "UPDATE restauro_order SET payment_splits_json=%s,"
                " write_date=%s WHERE id=%s",
                (json.dumps(splits), now, order_id),
            )
            conn.commit()
    finally:
        conn.close()
    return {"split_type": "by_item", "splits": splits}


# ── helpers ───────────────────────────────────────────────────────────────────


def _resolve_uid(cur, user_id: int) -> int:
    cur.execute("SELECT id FROM res_users WHERE id = %s", (user_id,))
    row = cur.fetchone()
    if not row:
        cur.execute("SELECT id FROM res_users ORDER BY id LIMIT 1")
        row = cur.fetchone()
    return row[0]


def _get_tax_rate(cur, restaurant_id: int) -> float:
    cur.execute(
        "SELECT tax_rate FROM restauro_restaurant WHERE id = %s", (restaurant_id,)
    )
    row = cur.fetchone()
    return float(row[0]) if row and row[0] else DEFAULT_TAX_RATE


def _recalc_totals(cur, order_id: int, tax_rate: float):
    # Subtotal excludes voided and comped items
    cur.execute(
        """
        SELECT COALESCE(SUM(unit_price * quantity), 0)
        FROM restauro_order_item
        WHERE order_id = %s AND status != 'voided'
          AND COALESCE(comped, FALSE) = FALSE
        """,
        (order_id,),
    )
    subtotal = float(cur.fetchone()[0])

    # Read discount and tip from the order itself
    cur.execute(
        """
        SELECT COALESCE(discount_amount, 0),
               COALESCE(discount_type, 'fixed'),
               COALESCE(tip, 0)
        FROM restauro_order WHERE id = %s
        """,
        (order_id,),
    )
    row = cur.fetchone()
    discount_amount = float(row[0])
    discount_type = row[1]
    tip = float(row[2])

    if discount_type == "pct":
        net = max(0.0, subtotal * (1 - discount_amount / 100))
    else:
        net = max(0.0, subtotal - discount_amount)

    tax = round(net * tax_rate, 2)
    total = round(net + tax + tip, 2)
    cur.execute(
        "UPDATE restauro_order SET subtotal=%s, tax=%s, total=%s WHERE id=%s",
        (subtotal, tax, total, order_id),
    )
    return subtotal, tax, total


def _decrement_inventory(cur, order_id: int, restaurant_id: int, now):
    cur.execute(
        """
        SELECT oi.menu_item_id, oi.quantity
        FROM restauro_order_item oi
        WHERE oi.order_id = %s AND oi.status != 'voided'
        """,
        (order_id,),
    )
    for menu_item_id, qty in cur.fetchall():
        if not menu_item_id:
            continue
        cur.execute(
            """
            SELECT ingredient_name, net_quantity_per_portion, unit
            FROM restauro_menu_bom_line
            WHERE menu_item_id = %s AND chef_confirmed = TRUE
            """,
            (menu_item_id,),
        )
        for ingredient_name, net_qty, _unit in cur.fetchall():
            deduct = float(net_qty) * qty
            cur.execute(
                """
                UPDATE restauro_stock_level
                SET current_qty = GREATEST(0, current_qty - %s),
                    last_updated = %s, write_date = %s
                WHERE restaurant_id = %s AND ingredient_name = %s
                """,
                (deduct, now, now, restaurant_id, ingredient_name),
            )


def _order_to_table_status(order_status: str) -> str | None:
    return {
        "in_prep": "ordered",
        "ready": "served",
        "served": "served",
        "closed": "dirty",
    }.get(order_status)
