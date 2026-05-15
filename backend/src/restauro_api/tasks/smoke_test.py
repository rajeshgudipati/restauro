"""
Smoke test task — Build 1 only.
Verifies the full Celery → PostgreSQL path by creating an agent_run record.
"""

import json
import os
from datetime import UTC, datetime

import psycopg2

from restauro_api.celery_app import app

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://odoo:odoo@localhost:5432/restauro_dev",
)


@app.task(name="tasks.smoke_test", queue="default")
def smoke_test() -> dict:
    started_at = datetime.now(UTC)

    conn = psycopg2.connect(DATABASE_URL)
    try:
        with conn.cursor() as cur:
            # Resolve a valid user id for Odoo's required create_uid / write_uid columns
            cur.execute("SELECT id FROM res_users ORDER BY id LIMIT 1")
            uid = cur.fetchone()[0]

            completed_at = datetime.now(UTC)
            duration_ms = int((completed_at - started_at).total_seconds() * 1000)

            # restaurant_id intentionally NULL — smoke_test is a system-level
            # task with no restaurant context. Restaurant-scoped agent tasks
            # (e.g. menu_intake) must always pass restaurant_id.
            cur.execute(
                """
                INSERT INTO restauro_agent_run
                    (agent_name, status, input_json, output_json,
                     started_at, completed_at, duration_ms,
                     create_uid, create_date, write_uid, write_date)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    "smoke_test",
                    "success",
                    json.dumps({"source": "build1 smoke test"}),
                    json.dumps({"result": "ok"}),
                    started_at,
                    completed_at,
                    duration_ms,
                    uid,
                    completed_at,
                    uid,
                    completed_at,
                ),
            )
            record_id = cur.fetchone()[0]
            conn.commit()
    finally:
        conn.close()

    return {"id": record_id, "status": "success", "duration_ms": duration_ms}
