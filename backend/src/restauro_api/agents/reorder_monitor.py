"""ReorderMonitorAgent — creates draft POs when stock hits reorder point. (Build 5)"""

from datetime import UTC, datetime, timedelta

import psycopg2

from restauro_api.celery_app import app

SAFETY_DAYS = 2
SURGE_MULTIPLIER = 1.3


@app.task(name="agents.reorder_monitor", queue="ai_agents", bind=True)
def run(self, restaurant_id: int) -> dict:
    from restauro_api.config import get_settings  # noqa: PLC0415

    settings = get_settings()
    conn = psycopg2.connect(settings.database_url)
    pos_created: list[int] = []

    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT ingredient_name, current_qty, unit, reorder_point, lead_time_days
                FROM restauro_stock_level
                WHERE restaurant_id = %s
                """,
                (restaurant_id,),
            )
            stock_rows = cur.fetchall()

            if not stock_rows:
                return {"pos_created": 0, "po_ids": []}

            # Daily consumption from most recent quantity plan
            cur.execute(
                """
                SELECT pl.ingredient_name, pl.quantity_needed
                FROM restauro_quantity_plan_line pl
                JOIN restauro_quantity_plan p ON p.id = pl.plan_id
                WHERE p.restaurant_id = %s
                ORDER BY p.id DESC
                LIMIT 100
                """,
                (restaurant_id,),
            )
            daily: dict[str, float] = {}
            for name, qty_week in cur.fetchall():
                key = name.lower()
                daily_qty = float(qty_week) / 7.0
                if key not in daily or daily[key] < daily_qty:
                    daily[key] = daily_qty

            today = datetime.now(UTC).date()
            surge = _check_surge(cur, restaurant_id, today)
            uid = _get_uid(cur)
            now = datetime.now(UTC)

            for row in stock_rows:
                ingredient_name, current_qty, unit, reorder_point, lead_time = row
                current = float(current_qty) if current_qty else 0.0
                reorder_pt = float(reorder_point) if reorder_point else 0.0
                lead_days = int(lead_time) if lead_time else 3
                daily_rate = daily.get(ingredient_name.lower(), 0.1)

                days_of_stock = current / daily_rate if daily_rate > 0 else 999.0
                needs_reorder = (
                    days_of_stock <= (lead_days + SAFETY_DAYS) or current <= reorder_pt
                )

                if not needs_reorder:
                    _upsert_forecast(
                        cur, restaurant_id, ingredient_name, today, current,
                        daily_rate * (lead_days + SAFETY_DAYS), days_of_stock,
                        0, "no_action", uid, now,
                    )
                    continue

                cur.execute(
                    """
                    SELECT quoted_price, unit, supplier_id, min_order_qty
                    FROM restauro_vendor_price_quote
                    WHERE restaurant_id = %s
                      AND LOWER(ingredient_name) = LOWER(%s)
                      AND is_locked = TRUE
                    ORDER BY quoted_price
                    LIMIT 1
                    """,
                    (restaurant_id, ingredient_name),
                )
                quote = cur.fetchone()

                order_qty = max(
                    daily_rate * (lead_days + SAFETY_DAYS) * surge,
                    float(quote[3]) if quote else 1.0,
                )
                action = "no_action"

                if quote:
                    po_id = _create_draft_po(
                        cur, restaurant_id, quote[2], ingredient_name,
                        order_qty, unit, float(quote[0]), today, lead_days, uid, now,
                    )
                    pos_created.append(po_id)
                    action = "draft_po_created"

                _upsert_forecast(
                    cur, restaurant_id, ingredient_name, today, current,
                    daily_rate * (lead_days + SAFETY_DAYS), days_of_stock,
                    order_qty, action, uid, now,
                )
    finally:
        conn.close()

    return {"pos_created": len(pos_created), "po_ids": pos_created}


def _check_surge(cur, restaurant_id: int, today) -> float:
    """Return 1.3 if a holiday/special_event falls within the next 14 days."""
    look_ahead = today + timedelta(days=14)
    cur.execute(
        """
        SELECT COUNT(*) FROM restauro_menu_calendar
        WHERE restaurant_id = %s
          AND calendar_type IN ('holiday', 'special_event')
          AND starts_on BETWEEN %s AND %s
        """,
        (restaurant_id, today.isoformat(), look_ahead.isoformat()),
    )
    return SURGE_MULTIPLIER if cur.fetchone()[0] > 0 else 1.0


def _create_draft_po(
    cur, restaurant_id, vendor_id, ingredient_name,
    order_qty, unit, unit_price, today, lead_days, uid, now,
):
    cur.execute(
        "SELECT COALESCE(MAX(CAST(SUBSTRING(po_number FROM 4) AS INT)), 0) + 1"
        " FROM restauro_procurement_po WHERE po_number ~ '^PO-[0-9]+$'"
    )
    next_num = cur.fetchone()[0]
    po_number = f"PO-{next_num:04d}"
    total = round(order_qty * unit_price, 2)

    cur.execute(
        """
        INSERT INTO restauro_procurement_po
            (restaurant_id, vendor_id, po_number, status, needed_by_date,
             total_amount, create_uid, create_date, write_uid, write_date)
        VALUES (%s,%s,%s,'draft',%s,%s,%s,%s,%s,%s)
        RETURNING id
        """,
        (
            restaurant_id, vendor_id, po_number,
            (today + timedelta(days=lead_days)).isoformat(),
            total, uid, now, uid, now,
        ),
    )
    po_id = cur.fetchone()[0]

    cur.execute(
        """
        INSERT INTO restauro_procurement_po_line
            (po_id, ingredient_name, quantity, unit, unit_price, total_price,
             create_uid, create_date, write_uid, write_date)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """,
        (po_id, ingredient_name, round(order_qty, 4), unit, unit_price, total,
         uid, now, uid, now),
    )
    return po_id


def _upsert_forecast(
    cur, restaurant_id, ingredient_name, today, projected_stock,
    projected_need, days_to_stockout, suggested_order_qty, action, uid, now,
):
    cur.execute(
        """
        INSERT INTO restauro_reorder_forecast
            (restaurant_id, ingredient_name, forecast_date,
             projected_stock, projected_need, days_to_stockout,
             suggested_order_qty, action_taken,
             create_uid, create_date, write_uid, write_date)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        ON CONFLICT (restaurant_id, ingredient_name, forecast_date)
        DO UPDATE SET
            projected_stock = EXCLUDED.projected_stock,
            days_to_stockout = EXCLUDED.days_to_stockout,
            action_taken = EXCLUDED.action_taken,
            write_date = EXCLUDED.write_date
        """,
        (
            restaurant_id, ingredient_name, today,
            round(projected_stock, 4), round(projected_need, 4),
            round(days_to_stockout, 2), round(suggested_order_qty, 4),
            action, uid, now, uid, now,
        ),
    )


def _get_uid(cur) -> int:
    cur.execute("SELECT id FROM res_users ORDER BY id LIMIT 1")
    row = cur.fetchone()
    return row[0] if row else 1
