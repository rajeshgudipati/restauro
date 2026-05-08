"""Monthly Celery task: aggregate sales tax for a period and create a remittance record.
"""

from datetime import UTC, date, datetime

import psycopg2

from restauro_api.celery_app import app
from restauro_api.config import get_settings


@app.task(
    name="restauro_api.tasks.tax_remittance.generate_tax_remittance",
    queue="default",
)
def generate_tax_remittance(
    restaurant_id: int, period_start: str, period_end: str
) -> dict:
    settings = get_settings()
    conn = psycopg2.connect(settings.database_url)
    conn.autocommit = True

    p_start = date.fromisoformat(period_start)
    p_end = date.fromisoformat(period_end)

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT COALESCE(SUM(tax), 0)
            FROM restauro_order
            WHERE restaurant_id = %s
              AND create_date::date BETWEEN %s AND %s
              AND status NOT IN ('cancelled', 'voided')
            """,
            (restaurant_id, p_start, p_end),
        )
        total_tax = float(cur.fetchone()[0])

        # Default to CA; a state column on restauro_restaurant can refine this later
        jurisdiction = "CA"

        cur.execute(
            """
            INSERT INTO restauro_tax_remittance
              (restaurant_id, jurisdiction, period_start, period_end,
               collected_amount, rate_source, status,
               create_uid, create_date, write_uid, write_date)
            VALUES (%s,%s,%s,%s,%s,%s,'pending',1,NOW(),1,NOW())
            RETURNING id
            """,
            (
                restaurant_id, jurisdiction, p_start, p_end,
                total_tax, settings.tax_provider or "mock",
            ),
        )
        remittance_id = cur.fetchone()[0]

    conn.close()
    return {
        "restaurant_id": restaurant_id,
        "jurisdiction": jurisdiction,
        "period": f"{period_start}/{period_end}",
        "collected_amount": total_tax,
        "remittance_id": remittance_id,
        "ran_at": datetime.now(UTC).isoformat(),
    }
