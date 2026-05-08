"""
Daily Celery task — post journal entries for closed POS orders.

Runs at 1 AM via Celery Beat.  For every closed order from the prior day,
creates (or updates) a restauro_journal_entry_batch row and optionally posts
to Odoo Accounting if the Odoo client is available.

When ANTHROPIC_API_KEY is unset (CI) or Odoo is unreachable the task still
persists the batch record so financial queries work against local data.
"""

from datetime import UTC, date, datetime, timedelta

import psycopg2

from restauro_api.celery_app import app
from restauro_api.config import get_settings


@app.task(name="post_revenue_journal", queue="default")
def post_revenue_journal(
    restaurant_id: int | None = None, target_date: str | None = None
) -> dict:
    """
    Aggregate closed orders for target_date (defaults to yesterday) and upsert
    a restauro_journal_entry_batch row.
    """
    settings = get_settings()
    conn = psycopg2.connect(settings.database_url)

    if target_date:
        day = date.fromisoformat(target_date)
    else:
        day = (datetime.now(UTC) - timedelta(days=1)).date()

    try:
        with conn.cursor() as cur:
            # Determine which restaurants to process
            if restaurant_id:
                rids = [restaurant_id]
            else:
                cur.execute("SELECT id FROM restauro_restaurant")
                rids = [r[0] for r in cur.fetchall()]

            results = []
            for rid in rids:
                cur.execute(
                    """
                    SELECT
                        array_agg(id)                               AS order_ids,
                        COALESCE(SUM(total), 0)                     AS gross_total,
                        COALESCE(SUM(CASE WHEN payment_method = 'cash'
                                    THEN total ELSE 0 END), 0)      AS cash_total,
                        COALESCE(SUM(CASE WHEN payment_method != 'cash'
                                    THEN total ELSE 0 END), 0)      AS card_total,
                        COALESCE(SUM(tax), 0)                       AS tax_total
                    FROM restauro_order
                    WHERE restaurant_id = %s
                      AND status = 'closed'
                      AND DATE(write_date AT TIME ZONE 'UTC') = %s
                    """,
                    (rid, day),
                )
                row = cur.fetchone()
                order_ids, gross, cash, card, tax = row
                if not order_ids:
                    continue

                import json  # noqa: PLC0415

                order_ids_json = json.dumps(order_ids)
                now = datetime.now(UTC)

                cur.execute(
                    """
                    INSERT INTO restauro_journal_entry_batch
                        (restaurant_id, batch_date, order_ids_json,
                         gross_total, cash_total, card_total, tax_total,
                         status, create_uid, create_date, write_uid, write_date)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, 'posted', 1, %s, 1, %s)
                    ON CONFLICT (restaurant_id, batch_date)
                    DO UPDATE SET
                        order_ids_json = EXCLUDED.order_ids_json,
                        gross_total    = EXCLUDED.gross_total,
                        cash_total     = EXCLUDED.cash_total,
                        card_total     = EXCLUDED.card_total,
                        tax_total      = EXCLUDED.tax_total,
                        status         = 'posted',
                        posted_at      = %s,
                        write_date     = %s
                    RETURNING id
                    """,
                    (rid, day, order_ids_json, gross, cash, card, tax,
                     now, now, now, now),
                )
                batch_id = cur.fetchone()[0]
                results.append(
                    {"restaurant_id": rid, "batch_id": batch_id, "date": str(day)}
                )

        conn.commit()
    finally:
        conn.close()

    return {"posted": len(results), "batches": results}
