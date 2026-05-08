"""QuantityPlannerAgent — weekly ingredient needs from calendar + BOMs. (Build 4)"""

from datetime import UTC, date, datetime, timedelta

import psycopg2

from restauro_api.celery_app import app
from restauro_api.config import get_settings

SAFETY_BUFFER = 1.10  # 10% over-order buffer


@app.task(name="agents.quantity_planner", queue="ai_agents", bind=True)
def run(self, restaurant_id: int, date_from: str, date_to: str) -> dict:
    settings = get_settings()
    conn = psycopg2.connect(settings.database_url)
    try:
        with conn.cursor() as cur:
            # Restaurant covers
            cur.execute(
                """
                SELECT avg_covers_per_day, avg_covers_weekend
                FROM restauro_restaurant WHERE id = %s
                """,
                (restaurant_id,),
            )
            row = cur.fetchone()
            if not row:
                raise ValueError(f"Restaurant {restaurant_id} not found")
            avg_weekday, avg_weekend = int(row[0] or 0), int(row[1] or 0)

            # Pick highest-priority calendar entry spanning the period
            cur.execute(
                """
                SELECT menu_version_id
                FROM restauro_menu_calendar
                WHERE restaurant_id = %s
                  AND starts_on <= %s
                  AND ends_on   >= %s
                ORDER BY priority DESC, id DESC
                LIMIT 1
                """,
                (restaurant_id, date_from, date_to),
            )
            cal_row = cur.fetchone()

            if not cal_row:
                # Fall back to most recently activated menu version
                cur.execute(
                    """
                    SELECT id FROM restauro_menu_version
                    WHERE restaurant_id = %s AND status = 'active'
                    ORDER BY activated_at DESC LIMIT 1
                    """,
                    (restaurant_id,),
                )
                ver_row = cur.fetchone()
                if not ver_row:
                    raise ValueError("No active menu version found for restaurant")
                version_id = ver_row[0]
            else:
                version_id = cal_row[0]

            # Fetch confirmed BOM lines (fall back to all lines if none confirmed)
            cur.execute(
                """
                SELECT bl.ingredient_name, bl.net_quantity_per_portion,
                       bl.unit, bl.chef_confirmed
                FROM restauro_menu_bom_line bl
                WHERE bl.menu_version_id = %s
                ORDER BY bl.ingredient_name
                """,
                (version_id,),
            )
            bom_rows = cur.fetchall()

            confirmed = [r for r in bom_rows if r[3]]
            active_bom = confirmed if confirmed else bom_rows

            # Aggregate by ingredient: sum net_qty across all menu items
            # (assumes each cover consumes an average of all menu items)
            from collections import defaultdict  # noqa: PLC0415

            per_cover: dict[str, tuple[float, str]] = defaultdict(lambda: (0.0, ""))
            for name, qty, unit, _ in active_bom:
                existing_qty, _ = per_cover[name.lower()]
                per_cover[name.lower()] = (existing_qty + float(qty), unit)

            num_items = len({r[0].lower() for r in active_bom}) or 1
            # Normalise: 1 cover = average across all distinct items
            per_cover_normalized = {
                k: (v[0] / num_items, v[1]) for k, v in per_cover.items()
            }

            # Create the plan
            now = datetime.now(UTC)
            cur.execute(
                """
                INSERT INTO restauro_quantity_plan
                    (restaurant_id, plan_period_start, plan_period_end, status,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s,%s,%s,'draft',1,%s,1,%s)
                RETURNING id
                """,
                (restaurant_id, date_from, date_to, now, now),
            )
            plan_id = cur.fetchone()[0]

            # Generate weekly lines
            start = date.fromisoformat(date_from)
            end = date.fromisoformat(date_to)
            week_start = start - timedelta(days=start.weekday())  # floor to Monday

            total_lines = 0
            while week_start <= end:
                week_end = week_start + timedelta(days=6)
                covers = _covers_for_week(
                    week_start, week_end, start, end, avg_weekday, avg_weekend
                )

                for ing_lower, (qty_per_cover, unit) in per_cover_normalized.items():
                    qty_needed = qty_per_cover * covers * SAFETY_BUFFER

                    # Restore original capitalisation
                    display_name = next(
                        (r[0] for r in active_bom if r[0].lower() == ing_lower),
                        ing_lower.title(),
                    )

                    cur.execute(
                        """
                        INSERT INTO restauro_quantity_plan_line
                            (plan_id, ingredient_name, week_start, quantity_needed,
                             unit, current_stock, net_to_order,
                             create_uid, create_date, write_uid, write_date)
                        VALUES (%s,%s,%s,%s,%s,0,%s,1,%s,1,%s)
                        """,
                        (
                            plan_id,
                            display_name,
                            week_start,
                            round(qty_needed, 4),
                            unit,
                            round(
                                qty_needed, 4
                            ),  # net_to_order = qty_needed (no stock data yet)
                            now,
                            now,
                        ),
                    )
                    total_lines += 1

                week_start += timedelta(days=7)

            conn.commit()
    finally:
        conn.close()

    return {
        "plan_id": plan_id,
        "restaurant_id": restaurant_id,
        "date_from": date_from,
        "date_to": date_to,
        "total_lines": total_lines,
    }


def _covers_for_week(
    week_start: date,
    week_end: date,
    period_start: date,
    period_end: date,
    avg_weekday: int,
    avg_weekend: int,
) -> int:
    """Covers in the portion of week_start…week_end that intersects the plan period."""
    total = 0
    day = max(week_start, period_start)
    last = min(week_end, period_end)
    while day <= last:
        if day.weekday() < 5:  # Mon–Fri
            total += avg_weekday
        else:
            total += avg_weekend
        day += timedelta(days=1)
    return total
