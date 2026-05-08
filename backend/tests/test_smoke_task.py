"""
Build 1 — Celery smoke test.
Verifies: task runs, writes an agent_run record, returns status=success.
"""

import psycopg2

from restauro_api.tasks.smoke_test import DATABASE_URL, smoke_test


def test_smoke_task_returns_success():
    """Task completes and reports success."""
    result = smoke_test.apply()
    outcome = result.get()

    assert outcome["status"] == "success"
    assert isinstance(outcome["id"], int) and outcome["id"] > 0
    assert outcome["duration_ms"] >= 0


def test_smoke_task_persists_agent_run():
    """Record created by the task is readable from the DB."""
    result = smoke_test.apply()
    outcome = result.get()
    record_id = outcome["id"]

    conn = psycopg2.connect(DATABASE_URL)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT agent_name, status FROM restauro_agent_run WHERE id = %s",
                (record_id,),
            )
            row = cur.fetchone()
    finally:
        conn.close()

    assert row is not None, f"No agent_run row found for id={record_id}"
    assert row[0] == "smoke_test"
    assert row[1] == "success"
