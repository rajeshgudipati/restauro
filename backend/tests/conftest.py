import os

import psycopg2
import pytest

# Point at the local Docker stack by default; CI overrides via env vars.
os.environ.setdefault("DATABASE_URL", "postgresql://odoo:odoo@localhost:35432/restauro_dev")
os.environ.setdefault("REDIS_URL", "redis://localhost:36379/0")


@pytest.fixture(scope="session", autouse=True)
def bootstrap_tables():
    """
    Ensure the tables required by tests exist.
    - Locally: Odoo has already created them — this is a no-op.
    - CI: no Odoo process runs, so we create minimal stubs.
    """
    db_url = os.environ["DATABASE_URL"]
    conn = psycopg2.connect(db_url)
    conn.autocommit = True
    with conn.cursor() as cur:
        # Only create res_users stub if the table doesn't exist yet (CI only).
        cur.execute("SELECT to_regclass('public.res_users')")
        if cur.fetchone()[0] is None:
            cur.execute("""
                CREATE TABLE res_users (id SERIAL PRIMARY KEY);
                INSERT INTO res_users VALUES (1);
            """)

        # Create agent_run table if absent (CI only; no-op locally).
        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_agent_run (
                id              SERIAL PRIMARY KEY,
                agent_name      VARCHAR  NOT NULL,
                status          VARCHAR  NOT NULL,
                input_json      TEXT,
                output_json     TEXT,
                error_message   TEXT,
                started_at      TIMESTAMP WITH TIME ZONE,
                completed_at    TIMESTAMP WITH TIME ZONE,
                duration_ms     INTEGER  DEFAULT 0,
                input_tokens    INTEGER  DEFAULT 0,
                output_tokens   INTEGER  DEFAULT 0,
                cost_usd        FLOAT    DEFAULT 0,
                restaurant_id   INTEGER,
                create_uid      INTEGER,
                create_date     TIMESTAMP WITH TIME ZONE,
                write_uid       INTEGER,
                write_date      TIMESTAMP WITH TIME ZONE
            )
        """)
    conn.close()
