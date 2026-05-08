"""
Weekly Celery task — compute COGS variance snapshots.

Runs Monday 6 AM via Celery Beat.

Theoretical COGS = BOM quantity_per_portion × units_sold × latest ingredient price.
Actual COGS      = sum of waste_log estimated_cost + receiving scans (placeholder;
                   full Odoo stock integration is Build 10).

Variance > 5% is flagged orange; > 10% flagged red.
"""

from datetime import UTC, date, datetime, timedelta

import psycopg2

from restauro_api.celery_app import app
from restauro_api.config import get_settings


@app.task(name="compute_cogs_variance", queue="default")
def compute_cogs_variance(
    restaurant_id: int | None = None, week_start_str: str | None = None
) -> dict:
    """
    For each ingredient with BOM lines, compute theoretical vs. actual COGS
    for the given week and upsert into restauro_cogs_variance_snapshot.
    """
    settings = get_settings()
    conn = psycopg2.connect(settings.database_url)

    today = datetime.now(UTC).date()
    if week_start_str:
        week_start = date.fromisoformat(week_start_str)
    else:
        # last Monday
        week_start = today - timedelta(days=today.weekday() + 7)

    week_end = week_start + timedelta(days=6)

    try:
        with conn.cursor() as cur:
            if restaurant_id:
                rids = [restaurant_id]
            else:
                cur.execute("SELECT id FROM restauro_restaurant")
                rids = [r[0] for r in cur.fetchall()]

            results = []
            for rid in rids:
                # Theoretical: BOM qty × items sold × latest price quote
                cur.execute(
                    """
                    SELECT
                        b.ingredient_name,
                        SUM(b.net_quantity_per_portion * oi.quantity)
                            AS theoretical_qty,
                        COALESCE(
                            (SELECT vq.quoted_price
                             FROM restauro_vendor_price_quote vq
                             WHERE vq.restaurant_id = %s
                               AND vq.ingredient_name = b.ingredient_name
                             ORDER BY vq.quoted_at DESC NULLS LAST
                             LIMIT 1),
                            0
                        )                                              AS unit_price
                    FROM restauro_menu_bom_line b
                    JOIN restauro_menu_item mi   ON mi.id = b.menu_item_id
                    JOIN restauro_menu_category mc ON mc.id = mi.category_id
                    JOIN restauro_menu_version mv   ON mv.id = mc.menu_version_id
                                                    AND mv.restaurant_id = %s
                    JOIN restauro_order_item oi  ON oi.menu_item_id = mi.id
                    JOIN restauro_order o         ON o.id = oi.order_id
                                                  AND o.restaurant_id = %s
                                                  AND o.status = 'closed'
                                                  AND DATE(
                                                      o.write_date AT TIME ZONE 'UTC'
                                                  ) BETWEEN %s AND %s
                    WHERE b.net_quantity_per_portion IS NOT NULL
                    GROUP BY b.ingredient_name
                    """,
                    (rid, rid, rid, week_start, week_end),
                )
                theoretical_rows = cur.fetchall()

                # Actual: waste log costs recorded this week
                cur.execute(
                    """
                    SELECT ingredient_name, COALESCE(SUM(estimated_cost), 0)
                    FROM restauro_waste_log
                    WHERE restaurant_id = %s
                      AND DATE(timestamp AT TIME ZONE 'UTC') BETWEEN %s AND %s
                    GROUP BY ingredient_name
                    """,
                    (rid, week_start, week_end),
                )
                actual_map = {r[0]: float(r[1]) for r in cur.fetchall()}

                now = datetime.now(UTC)
                for ingredient_name, theoretical_qty, unit_price in theoretical_rows:
                    theoretical_cost = (
                        float(theoretical_qty or 0) * float(unit_price or 0)
                    )
                    actual_cost = actual_map.get(ingredient_name, 0.0)
                    if theoretical_cost > 0:
                        variance_pct = round(
                            (actual_cost - theoretical_cost) / theoretical_cost * 100, 2
                        )
                    else:
                        variance_pct = 0.0
                    flagged = abs(variance_pct) > 5

                    cur.execute(
                        """
                        INSERT INTO restauro_cogs_variance_snapshot
                            (restaurant_id, week_start, ingredient_name,
                             theoretical_cost, actual_cost, variance_pct, flagged,
                             create_uid, create_date, write_uid, write_date)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,1,%s,1,%s)
                        ON CONFLICT (restaurant_id, week_start, ingredient_name)
                        DO UPDATE SET
                            theoretical_cost = EXCLUDED.theoretical_cost,
                            actual_cost      = EXCLUDED.actual_cost,
                            variance_pct     = EXCLUDED.variance_pct,
                            flagged          = EXCLUDED.flagged,
                            write_date       = %s
                        """,
                        (
                            rid, week_start, ingredient_name,
                            theoretical_cost, actual_cost, variance_pct, flagged,
                            now, now, now,
                        ),
                    )
                    results.append(
                        {
                            "restaurant_id": rid,
                            "ingredient": ingredient_name,
                            "variance_pct": variance_pct,
                        }
                    )

        conn.commit()
    finally:
        conn.close()

    return {"snapshots_written": len(results), "week_start": str(week_start)}
