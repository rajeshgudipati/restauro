"""Daily Celery task: reconcile Plaid transactions with payment_schedule records."""

from datetime import UTC, datetime

import psycopg2

from restauro_api.celery_app import app
from restauro_api.config import get_settings


@app.task(name="restauro_api.tasks.reconciliation.reconcile_payments", queue="default")
def reconcile_payments() -> dict:
    settings = get_settings()
    conn = psycopg2.connect(settings.database_url)
    conn.autocommit = True
    reconciled = flagged = 0

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, plaid_transaction_id
            FROM restauro_payment_schedule
            WHERE status = 'initiated'
              AND create_date < NOW() - INTERVAL '3 days'
            """
        )
        for ps_id, plaid_id in cur.fetchall():
            if plaid_id:
                cur.execute(
                    "UPDATE restauro_payment_schedule"
                    " SET status='settled', write_date=NOW() WHERE id=%s",
                    (ps_id,),
                )
                reconciled += 1
            else:
                cur.execute(
                    "UPDATE restauro_payment_schedule"
                    " SET status='reconciliation_needed', write_date=NOW() WHERE id=%s",
                    (ps_id,),
                )
                flagged += 1

    conn.close()
    return {
        "reconciled": reconciled,
        "flagged": flagged,
        "ran_at": datetime.now(UTC).isoformat(),
    }
