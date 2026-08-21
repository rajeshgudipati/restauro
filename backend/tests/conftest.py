import os

import psycopg2
import pytest

# Point at the local Docker stack by default; CI overrides via env vars.
os.environ.setdefault(
    "DATABASE_URL", "postgresql://odoo:odoo@localhost:35432/restauro_dev"
)
os.environ.setdefault("REDIS_URL", "redis://localhost:36379/0")


@pytest.fixture(scope="session", autouse=True)
def bootstrap_tables():
    """
    Ensure all tables required by tests exist.
    - Locally: Odoo has already created them — these are all no-ops.
    - CI: no Odoo process runs, so we create minimal stubs.
    """
    db_url = os.environ["DATABASE_URL"]
    conn = psycopg2.connect(db_url)
    conn.autocommit = True
    with conn.cursor() as cur:
        # res_users — stub only when absent (CI)
        cur.execute("SELECT to_regclass('public.res_users')")
        if cur.fetchone()[0] is None:
            cur.execute("""
                CREATE TABLE res_users (id SERIAL PRIMARY KEY, login VARCHAR);
                INSERT INTO res_users (id, login) VALUES (1, 'admin@test');
            """)

        # ── Build 1 tables ────────────────────────────────────────────────────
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

        # ── Build 2 tables ────────────────────────────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_restaurant (
                id                   SERIAL PRIMARY KEY,
                name                 VARCHAR NOT NULL DEFAULT 'Test Restaurant',
                restaurant_slug      VARCHAR,
                avg_covers_per_day   INTEGER DEFAULT 0,
                avg_covers_weekend   INTEGER DEFAULT 0,
                seating_capacity     INTEGER DEFAULT 0,
                create_uid           INTEGER,
                create_date          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid            INTEGER,
                write_date           TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_ai_suggestion (
                id                  SERIAL PRIMARY KEY,
                agent_name          VARCHAR NOT NULL,
                model               VARCHAR NOT NULL DEFAULT '',
                prompt_tokens       INTEGER DEFAULT 0,
                completion_tokens   INTEGER DEFAULT 0,
                cache_hit           BOOLEAN DEFAULT FALSE,
                latency_ms          INTEGER DEFAULT 0,
                create_uid          INTEGER,
                create_date         TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid           INTEGER,
                write_date          TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_audit_log (
                id              SERIAL PRIMARY KEY,
                user_id         INTEGER NOT NULL,
                action          VARCHAR NOT NULL,
                target_model    VARCHAR,
                target_id       INTEGER,
                before_json     TEXT,
                after_json      TEXT,
                reason          VARCHAR,
                timestamp       TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                create_uid      INTEGER,
                create_date     TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid       INTEGER,
                write_date      TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_menu_version (
                id              SERIAL PRIMARY KEY,
                name            VARCHAR NOT NULL,
                restaurant_id   INTEGER,
                status          VARCHAR NOT NULL DEFAULT 'draft',
                effective_from  TIMESTAMP WITH TIME ZONE,
                effective_to    TIMESTAMP WITH TIME ZONE,
                activated_by    INTEGER,
                activated_at    TIMESTAMP WITH TIME ZONE,
                create_uid      INTEGER,
                create_date     TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid       INTEGER,
                write_date      TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_menu_intake (
                id                      SERIAL PRIMARY KEY,
                restaurant_id           INTEGER,
                input_type              VARCHAR NOT NULL DEFAULT 'text',
                raw_content             TEXT,
                raw_content_url         VARCHAR,
                parsed_json             TEXT,
                validation_score        INTEGER DEFAULT 0,
                validation_flags_json   TEXT,
                status                  VARCHAR NOT NULL DEFAULT 'pending',
                failure_reason          TEXT,
                menu_version_id         INTEGER,
                celery_task_id          VARCHAR,
                create_uid              INTEGER,
                create_date             TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid               INTEGER,
                write_date              TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_menu_category (
                id                SERIAL PRIMARY KEY,
                menu_version_id   INTEGER,
                name              VARCHAR NOT NULL,
                display_order     INTEGER DEFAULT 10,
                create_uid        INTEGER,
                create_date       TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid         INTEGER,
                write_date        TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_menu_item (
                id                  SERIAL PRIMARY KEY,
                category_id         INTEGER,
                name                VARCHAR NOT NULL,
                description         TEXT,
                price               NUMERIC(12, 2),
                allergens_json      TEXT,
                dietary_flags_json  TEXT,
                image_url           VARCHAR,
                food_cost           NUMERIC(12, 4),
                food_cost_pct       NUMERIC(6, 2),
                create_uid          INTEGER,
                create_date         TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid           INTEGER,
                write_date          TIMESTAMP WITH TIME ZONE
            )
        """)

        # ── Build 3 tables ────────────────────────────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_menu_bom_line (
                id                        SERIAL PRIMARY KEY,
                menu_version_id           INTEGER,
                menu_item_id              INTEGER,
                product_id                INTEGER,
                ingredient_name           VARCHAR NOT NULL,
                quantity_per_portion      NUMERIC(12, 4) NOT NULL,
                unit                      VARCHAR NOT NULL,
                wastage_factor            NUMERIC(12, 3) DEFAULT 1.0,
                net_quantity_per_portion  NUMERIC(12, 4),
                ai_confidence             NUMERIC(4, 3),
                chef_confirmed            BOOLEAN DEFAULT FALSE,
                confirmed_by              INTEGER,
                confirmed_at              TIMESTAMP WITH TIME ZONE,
                create_uid                INTEGER,
                create_date               TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid                 INTEGER,
                write_date                TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_bom_extraction_run (
                id                SERIAL PRIMARY KEY,
                menu_version_id   INTEGER,
                triggered_by      INTEGER,
                started_at        TIMESTAMP WITH TIME ZONE,
                completed_at      TIMESTAMP WITH TIME ZONE,
                total_items       INTEGER DEFAULT 0,
                confirmed_count   INTEGER DEFAULT 0,
                status            VARCHAR NOT NULL DEFAULT 'running',
                failure_reason    TEXT,
                prompt_tokens     INTEGER DEFAULT 0,
                completion_tokens INTEGER DEFAULT 0,
                latency_ms        INTEGER DEFAULT 0,
                create_uid        INTEGER,
                create_date       TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid         INTEGER,
                write_date        TIMESTAMP WITH TIME ZONE
            )
        """)

        # product_template + product_product stubs — needed for food cost joins
        cur.execute("SELECT to_regclass('public.product_template')")
        if cur.fetchone()[0] is None:
            cur.execute("""
                CREATE TABLE product_template (
                    id             SERIAL PRIMARY KEY,
                    name           VARCHAR NOT NULL DEFAULT 'Product',
                    standard_price NUMERIC(12, 4) DEFAULT 0
                );
            """)
        else:
            cur.execute("""
                ALTER TABLE product_template
                ADD COLUMN IF NOT EXISTS standard_price NUMERIC(12, 4) DEFAULT 0
            """)

        cur.execute("""
            ALTER TABLE product_template
            ADD COLUMN IF NOT EXISTS is_supply BOOLEAN DEFAULT FALSE
        """)
        cur.execute("""
            ALTER TABLE product_template
            ADD COLUMN IF NOT EXISTS supply_subcategory VARCHAR DEFAULT ''
        """)
        cur.execute("""
            ALTER TABLE product_template
            ADD COLUMN IF NOT EXISTS storage_type VARCHAR DEFAULT 'ambient'
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_supply_ratio (
                id              SERIAL PRIMARY KEY,
                restaurant_id   INTEGER NOT NULL,
                product_id      INTEGER NOT NULL,
                ratio_per_cover NUMERIC(12, 4) DEFAULT 0.0,
                ratio_per_order NUMERIC(12, 4) DEFAULT 0.0,
                buffer_pct      DOUBLE PRECISION DEFAULT 10.0,
                notes           VARCHAR,
                create_uid      INTEGER,
                create_date     TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid       INTEGER,
                write_date      TIMESTAMP WITH TIME ZONE,
                UNIQUE (restaurant_id, product_id)
            )
        """)

        cur.execute("SELECT to_regclass('public.product_product')")
        if cur.fetchone()[0] is None:
            cur.execute("""
                CREATE TABLE product_product (
                    id               SERIAL PRIMARY KEY,
                    product_tmpl_id  INTEGER REFERENCES product_template(id)
                );
            """)

        # restauro_restaurant needs timezone column (added in Build 3)
        cur.execute("""
            ALTER TABLE restauro_restaurant
            ADD COLUMN IF NOT EXISTS timezone VARCHAR DEFAULT 'UTC'
        """)

        # ── Build 4 tables ────────────────────────────────────────────────────
        # res_partner stub — vendors and suppliers
        cur.execute("SELECT to_regclass('public.res_partner')")
        if cur.fetchone()[0] is None:
            cur.execute("""
                CREATE TABLE res_partner (
                    id            SERIAL PRIMARY KEY,
                    name          VARCHAR NOT NULL DEFAULT 'Vendor',
                    email         VARCHAR,
                    supplier_rank INTEGER DEFAULT 0,
                    customer_rank INTEGER DEFAULT 0,
                    create_uid    INTEGER,
                    create_date   TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                    write_uid     INTEGER,
                    write_date    TIMESTAMP WITH TIME ZONE
                );
            """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_menu_calendar (
                id                SERIAL PRIMARY KEY,
                restaurant_id     INTEGER,
                menu_version_id   INTEGER,
                starts_on         DATE NOT NULL,
                ends_on           DATE NOT NULL,
                calendar_type     VARCHAR NOT NULL DEFAULT 'regular',
                applies_to_days   VARCHAR,
                priority          INTEGER DEFAULT 10,
                create_uid        INTEGER,
                create_date       TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid         INTEGER,
                write_date        TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_menu_special_day (
                id                SERIAL PRIMARY KEY,
                calendar_id       INTEGER,
                event_name        VARCHAR NOT NULL,
                date              DATE NOT NULL,
                menu_version_id   INTEGER,
                create_uid        INTEGER,
                create_date       TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid         INTEGER,
                write_date        TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_quantity_plan (
                id                  SERIAL PRIMARY KEY,
                restaurant_id       INTEGER,
                plan_period_start   DATE,
                plan_period_end     DATE,
                status              VARCHAR NOT NULL DEFAULT 'draft',
                create_uid          INTEGER,
                create_date         TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid           INTEGER,
                write_date          TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_quantity_plan_line (
                id                SERIAL PRIMARY KEY,
                plan_id           INTEGER,
                product_id        INTEGER,
                ingredient_name   VARCHAR NOT NULL,
                week_start        DATE,
                quantity_needed   NUMERIC(12,4) NOT NULL,
                unit              VARCHAR NOT NULL,
                current_stock     NUMERIC(12,4) DEFAULT 0,
                net_to_order      NUMERIC(12,4) DEFAULT 0,
                create_uid        INTEGER,
                create_date       TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid         INTEGER,
                write_date        TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_vendor_price_quote (
                id                SERIAL PRIMARY KEY,
                restaurant_id     INTEGER,
                supplier_id       INTEGER,
                product_id        INTEGER,
                ingredient_name   VARCHAR NOT NULL,
                sku               VARCHAR,
                quoted_price      NUMERIC(12,4) NOT NULL,
                unit              VARCHAR NOT NULL,
                min_order_qty     NUMERIC(12,2) DEFAULT 1,
                lead_time_days    INTEGER DEFAULT 1,
                source            VARCHAR DEFAULT 'upload',
                quoted_at         TIMESTAMP WITH TIME ZONE,
                is_locked         BOOLEAN DEFAULT FALSE,
                create_uid        INTEGER,
                create_date       TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid         INTEGER,
                write_date        TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_procurement_po (
                id                SERIAL PRIMARY KEY,
                restaurant_id     INTEGER,
                vendor_id         INTEGER,
                po_number         VARCHAR NOT NULL,
                status            VARCHAR NOT NULL DEFAULT 'draft',
                needed_by_date    DATE,
                total_amount      NUMERIC(12,2) DEFAULT 0,
                approved_by       INTEGER,
                approved_at       TIMESTAMP WITH TIME ZONE,
                email_sent_at     TIMESTAMP WITH TIME ZONE,
                create_uid        INTEGER,
                create_date       TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid         INTEGER,
                write_date        TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_procurement_po_line (
                id                SERIAL PRIMARY KEY,
                po_id             INTEGER,
                ingredient_name   VARCHAR NOT NULL,
                product_id        INTEGER,
                quantity          NUMERIC(12,4) NOT NULL,
                unit              VARCHAR NOT NULL,
                unit_price        NUMERIC(12,4) DEFAULT 0,
                total_price       NUMERIC(12,2) DEFAULT 0,
                create_uid        INTEGER,
                create_date       TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid         INTEGER,
                write_date        TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_delivery_commitment (
                id                SERIAL PRIMARY KEY,
                restaurant_id     INTEGER,
                po_id             INTEGER,
                vendor_id         INTEGER,
                requested_date    DATE,
                confirmed_date    DATE,
                status            VARCHAR NOT NULL DEFAULT 'pending',
                create_uid        INTEGER,
                create_date       TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid         INTEGER,
                write_date        TIMESTAMP WITH TIME ZONE
            )
        """)

        # ── Build 5 tables ────────────────────────────────────────────────────
        # product_template needs barcode column for scan lookup
        cur.execute("""
            ALTER TABLE product_template
            ADD COLUMN IF NOT EXISTS barcode VARCHAR
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_stock_level (
                id                SERIAL PRIMARY KEY,
                restaurant_id     INTEGER NOT NULL,
                ingredient_name   VARCHAR NOT NULL,
                current_qty       NUMERIC(12,4) DEFAULT 0,
                unit              VARCHAR NOT NULL DEFAULT 'kg',
                par_level         NUMERIC(12,4) DEFAULT 0,
                reorder_point     NUMERIC(12,4) DEFAULT 0,
                lead_time_days    INTEGER DEFAULT 3,
                safety_days       INTEGER DEFAULT 2,
                shelf_life_days   INTEGER,
                last_updated      TIMESTAMP WITH TIME ZONE,
                create_uid        INTEGER,
                create_date       TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid         INTEGER,
                write_date        TIMESTAMP WITH TIME ZONE,
                UNIQUE (restaurant_id, ingredient_name)
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_receiving_session (
                id                SERIAL PRIMARY KEY,
                restaurant_id     INTEGER NOT NULL,
                po_id             INTEGER,
                received_by       INTEGER,
                started_at        TIMESTAMP WITH TIME ZONE,
                completed_at      TIMESTAMP WITH TIME ZONE,
                status            VARCHAR NOT NULL DEFAULT 'open',
                scan_method       VARCHAR DEFAULT 'manual',
                create_uid        INTEGER,
                create_date       TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid         INTEGER,
                write_date        TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_receiving_scan (
                id                    SERIAL PRIMARY KEY,
                session_id            INTEGER NOT NULL,
                product_id            INTEGER,
                ingredient_name       VARCHAR NOT NULL,
                scanned_qty           NUMERIC(12,4) NOT NULL,
                unit                  VARCHAR NOT NULL,
                lot_number            VARCHAR,
                expiry_date           DATE,
                matched_po_line_id    INTEGER,
                discrepancy_flag      BOOLEAN DEFAULT FALSE,
                create_uid            INTEGER,
                create_date           TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid             INTEGER,
                write_date            TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_waste_log (
                id                SERIAL PRIMARY KEY,
                restaurant_id     INTEGER NOT NULL,
                product_id        INTEGER,
                ingredient_name   VARCHAR NOT NULL,
                quantity          NUMERIC(12,4) NOT NULL,
                unit              VARCHAR NOT NULL,
                reason            VARCHAR NOT NULL,
                recorded_by       INTEGER,
                timestamp         TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                estimated_cost    NUMERIC(12,4) DEFAULT 0,
                create_uid        INTEGER,
                create_date       TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid         INTEGER,
                write_date        TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_reorder_forecast (
                id                    SERIAL PRIMARY KEY,
                restaurant_id         INTEGER NOT NULL,
                product_id            INTEGER,
                ingredient_name       VARCHAR NOT NULL,
                forecast_date         DATE NOT NULL,
                projected_stock       NUMERIC(12,4) DEFAULT 0,
                projected_need        NUMERIC(12,4) DEFAULT 0,
                days_to_stockout      NUMERIC(6,2) DEFAULT 0,
                suggested_order_qty   NUMERIC(12,4) DEFAULT 0,
                action_taken          VARCHAR DEFAULT 'pending',
                create_uid            INTEGER,
                create_date           TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid             INTEGER,
                write_date            TIMESTAMP WITH TIME ZONE,
                UNIQUE (restaurant_id, ingredient_name, forecast_date)
            )
        """)

        # ── Build 6 tables ────────────────────────────────────────────────────
        cur.execute("""
            ALTER TABLE restauro_restaurant
            ADD COLUMN IF NOT EXISTS tax_rate NUMERIC(6,4) DEFAULT 0.0
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_floor_plan (
                id              SERIAL PRIMARY KEY,
                restaurant_id   INTEGER NOT NULL,
                name            VARCHAR NOT NULL DEFAULT 'Main Floor',
                layout_json     TEXT,
                create_uid      INTEGER,
                create_date     TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid       INTEGER,
                write_date      TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_table (
                id                  SERIAL PRIMARY KEY,
                floor_plan_id       INTEGER NOT NULL,
                restaurant_id       INTEGER NOT NULL,
                label               VARCHAR NOT NULL,
                seats               INTEGER DEFAULT 4,
                section             VARCHAR DEFAULT 'Main',
                status              VARCHAR DEFAULT 'open',
                current_order_id    INTEGER,
                create_uid          INTEGER,
                create_date         TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid           INTEGER,
                write_date          TIMESTAMP WITH TIME ZONE,
                UNIQUE (floor_plan_id, label)
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_shift (
                id              SERIAL PRIMARY KEY,
                restaurant_id   INTEGER NOT NULL,
                server_id       INTEGER,
                opened_at       TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                closed_at       TIMESTAMP WITH TIME ZONE,
                opening_cash    NUMERIC(12,2) DEFAULT 0,
                closing_cash    NUMERIC(12,2),
                expected_cash   NUMERIC(12,2) DEFAULT 0,
                variance        NUMERIC(12,2) DEFAULT 0,
                status          VARCHAR DEFAULT 'open',
                create_uid      INTEGER,
                create_date     TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid       INTEGER,
                write_date      TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_order (
                id              SERIAL PRIMARY KEY,
                restaurant_id   INTEGER NOT NULL,
                order_number    VARCHAR NOT NULL,
                table_id        INTEGER,
                server_id       INTEGER,
                shift_id        INTEGER,
                guest_count     INTEGER DEFAULT 1,
                status          VARCHAR DEFAULT 'placed',
                subtotal        NUMERIC(12,2) DEFAULT 0,
                tax             NUMERIC(12,2) DEFAULT 0,
                total           NUMERIC(12,2) DEFAULT 0,
                payment_status  VARCHAR DEFAULT 'pending',
                amount_tendered NUMERIC(12,2),
                change_due      NUMERIC(12,2),
                create_uid      INTEGER,
                create_date     TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid       INTEGER,
                write_date      TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_order_item (
                id              SERIAL PRIMARY KEY,
                order_id        INTEGER NOT NULL,
                menu_item_id    INTEGER,
                item_name       VARCHAR NOT NULL,
                quantity        INTEGER DEFAULT 1,
                unit_price      NUMERIC(12,2) DEFAULT 0,
                modifiers_json  TEXT,
                status          VARCHAR DEFAULT 'pending',
                sent_at         TIMESTAMP WITH TIME ZONE,
                void_reason     VARCHAR,
                create_uid      INTEGER,
                create_date     TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid       INTEGER,
                write_date      TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_modifier_group (
                id              SERIAL PRIMARY KEY,
                menu_item_id    INTEGER,
                name            VARCHAR NOT NULL,
                min_select      INTEGER DEFAULT 0,
                max_select      INTEGER DEFAULT 1,
                create_uid      INTEGER,
                create_date     TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid       INTEGER,
                write_date      TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_modifier_option (
                id              SERIAL PRIMARY KEY,
                group_id        INTEGER NOT NULL,
                name            VARCHAR NOT NULL,
                price_delta     NUMERIC(12,2) DEFAULT 0,
                create_uid      INTEGER,
                create_date     TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid       INTEGER,
                write_date      TIMESTAMP WITH TIME ZONE
            )
        """)

        # ── Build 7 column additions ──────────────────────────────────────────
        for stmt in [
            # restauro_order — payments, tips, discounts, splits
            "ALTER TABLE restauro_order ADD COLUMN IF NOT EXISTS tip"
            "               NUMERIC(12,2) DEFAULT 0",
            "ALTER TABLE restauro_order ADD COLUMN IF NOT EXISTS discount_amount"
            "               NUMERIC(12,2) DEFAULT 0",
            "ALTER TABLE restauro_order ADD COLUMN IF NOT EXISTS discount_type"
            "               VARCHAR(20) DEFAULT 'fixed'",
            "ALTER TABLE restauro_order ADD COLUMN IF NOT EXISTS payment_splits_json"
            "               TEXT DEFAULT '{}'",
            "ALTER TABLE restauro_order"
            " ADD COLUMN IF NOT EXISTS stripe_payment_intent_id VARCHAR(255)",
            "ALTER TABLE restauro_order ADD COLUMN IF NOT EXISTS payment_method"
            "               VARCHAR(20) DEFAULT 'cash'",
            # restauro_order_item — comps
            "ALTER TABLE restauro_order_item ADD COLUMN IF NOT EXISTS comped"
            "               BOOLEAN DEFAULT FALSE",
            "ALTER TABLE restauro_order_item ADD COLUMN IF NOT EXISTS comp_reason"
            "               VARCHAR(255)",
            # restauro_shift — payment method breakdown
            "ALTER TABLE restauro_shift ADD COLUMN IF NOT EXISTS card_total"
            "               NUMERIC(12,2) DEFAULT 0",
            "ALTER TABLE restauro_shift ADD COLUMN IF NOT EXISTS digital_wallet_total"
            "               NUMERIC(12,2) DEFAULT 0",
            "ALTER TABLE restauro_shift ADD COLUMN IF NOT EXISTS tips_total"
            "               NUMERIC(12,2) DEFAULT 0",
            "ALTER TABLE restauro_shift ADD COLUMN IF NOT EXISTS comps_total"
            "               NUMERIC(12,2) DEFAULT 0",
            "ALTER TABLE restauro_shift ADD COLUMN IF NOT EXISTS voids_total"
            "               NUMERIC(12,2) DEFAULT 0",
            "ALTER TABLE restauro_shift ADD COLUMN IF NOT EXISTS report_pdf_url"
            "               VARCHAR(500)",
            # restauro_table — drag-editor positions
            "ALTER TABLE restauro_table ADD COLUMN IF NOT EXISTS x"
            "               NUMERIC(10,2) DEFAULT 0",
            "ALTER TABLE restauro_table ADD COLUMN IF NOT EXISTS y"
            "               NUMERIC(10,2) DEFAULT 0",
            "ALTER TABLE restauro_table ADD COLUMN IF NOT EXISTS shape"
            "               VARCHAR(20) DEFAULT 'square'",
        ]:
            cur.execute(stmt)

        # ── Build 9 tables ───────────────────────────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_journal_entry_batch (
                id                  SERIAL PRIMARY KEY,
                restaurant_id       INTEGER NOT NULL,
                batch_date          DATE NOT NULL,
                order_ids_json      TEXT DEFAULT '[]',
                odoo_move_ids_json  TEXT DEFAULT '[]',
                status              VARCHAR DEFAULT 'draft',
                cash_total          NUMERIC(12,2) DEFAULT 0,
                card_total          NUMERIC(12,2) DEFAULT 0,
                tax_total           NUMERIC(12,2) DEFAULT 0,
                gross_total         NUMERIC(12,2) DEFAULT 0,
                posted_at           TIMESTAMP WITH TIME ZONE,
                create_uid          INTEGER,
                create_date         TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid           INTEGER,
                write_date          TIMESTAMP WITH TIME ZONE,
                UNIQUE (restaurant_id, batch_date)
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_cogs_variance_snapshot (
                id                  SERIAL PRIMARY KEY,
                restaurant_id       INTEGER NOT NULL,
                week_start          DATE NOT NULL,
                product_id          INTEGER,
                ingredient_name     VARCHAR NOT NULL,
                theoretical_cost    NUMERIC(12,4) DEFAULT 0,
                actual_cost         NUMERIC(12,4) DEFAULT 0,
                variance_pct        NUMERIC(8,2) DEFAULT 0,
                flagged             BOOLEAN DEFAULT FALSE,
                create_uid          INTEGER,
                create_date         TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid           INTEGER,
                write_date          TIMESTAMP WITH TIME ZONE,
                UNIQUE (restaurant_id, week_start, ingredient_name)
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_financial_obligation (
                id                  SERIAL PRIMARY KEY,
                restaurant_id       INTEGER NOT NULL,
                obligation_type     VARCHAR NOT NULL DEFAULT 'rent',
                counterparty        VARCHAR NOT NULL,
                amount              NUMERIC(12,2) NOT NULL,
                frequency           VARCHAR NOT NULL DEFAULT 'monthly',
                due_day             INTEGER DEFAULT 1,
                start_date          DATE,
                end_date            DATE,
                escalation_pct      NUMERIC(6,2) DEFAULT 0,
                create_uid          INTEGER,
                create_date         TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid           INTEGER,
                write_date          TIMESTAMP WITH TIME ZONE
            )
        """)

        # ── Build 10 tables ───────────────────────────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_staff (
                id              SERIAL PRIMARY KEY,
                restaurant_id   INTEGER NOT NULL,
                name            VARCHAR NOT NULL,
                role            VARCHAR NOT NULL DEFAULT 'server',
                hourly_rate     NUMERIC(8,2) DEFAULT 15.00,
                pin             VARCHAR(10) NOT NULL,
                email           VARCHAR,
                is_active       BOOLEAN DEFAULT TRUE,
                create_uid      INTEGER,
                create_date     TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid       INTEGER,
                write_date      TIMESTAMP WITH TIME ZONE,
                UNIQUE (restaurant_id, pin)
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_timesheet_entry (
                id              SERIAL PRIMARY KEY,
                staff_id        INTEGER NOT NULL,
                restaurant_id   INTEGER NOT NULL,
                clock_in        TIMESTAMP WITH TIME ZONE NOT NULL,
                clock_out       TIMESTAMP WITH TIME ZONE,
                break_start_at  TIMESTAMP WITH TIME ZONE,
                break_minutes   INTEGER DEFAULT 0,
                total_hours     NUMERIC(6,2),
                week_start      DATE NOT NULL,
                approved_by     INTEGER,
                locked_at       TIMESTAMP WITH TIME ZONE,
                create_uid      INTEGER,
                create_date     TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid       INTEGER,
                write_date      TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_tip_distribution (
                id                  SERIAL PRIMARY KEY,
                staff_id            INTEGER NOT NULL,
                shift_id            INTEGER NOT NULL,
                restaurant_id       INTEGER NOT NULL,
                gross_tips          NUMERIC(10,2) DEFAULT 0,
                distributed_tips    NUMERIC(10,2) DEFAULT 0,
                pool_method         VARCHAR DEFAULT 'keep',
                calculated_at       TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                override_by         INTEGER,
                override_reason     VARCHAR,
                create_uid          INTEGER,
                create_date         TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid           INTEGER,
                write_date          TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_vendor_invoice (
                id                      SERIAL PRIMARY KEY,
                restaurant_id           INTEGER NOT NULL,
                source                  VARCHAR NOT NULL DEFAULT 'upload',
                raw_file_url            VARCHAR,
                invoice_number          VARCHAR,
                vendor_name             VARCHAR,
                invoice_date            DATE,
                due_date                DATE,
                grand_total             NUMERIC(12,2) DEFAULT 0,
                extraction_method       VARCHAR DEFAULT 'pending',
                extraction_json         TEXT,
                confidence              NUMERIC(4,3) DEFAULT 0,
                po_match_id             INTEGER,
                approval_status         VARCHAR DEFAULT 'pending_extraction',
                manager_approved_by     INTEGER,
                manager_approved_at     TIMESTAMP WITH TIME ZONE,
                owner_approved_by       INTEGER,
                owner_approved_at       TIMESTAMP WITH TIME ZONE,
                odoo_move_id            INTEGER,
                create_uid              INTEGER,
                create_date             TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid               INTEGER,
                write_date              TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_invoice_line_extraction (
                id                  SERIAL PRIMARY KEY,
                vendor_invoice_id   INTEGER NOT NULL,
                description         VARCHAR NOT NULL,
                qty                 NUMERIC(12,4) DEFAULT 1,
                unit_price          NUMERIC(12,4) DEFAULT 0,
                total               NUMERIC(12,2) DEFAULT 0,
                matched_po_line_id  INTEGER,
                discrepancy_flag    BOOLEAN DEFAULT FALSE,
                discrepancy_pct     NUMERIC(8,2) DEFAULT 0,
                create_uid          INTEGER,
                create_date         TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid           INTEGER,
                write_date          TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_payroll_run (
                id              SERIAL PRIMARY KEY,
                restaurant_id   INTEGER NOT NULL,
                period_start    DATE NOT NULL,
                period_end      DATE NOT NULL,
                gusto_run_id    VARCHAR,
                status          VARCHAR NOT NULL DEFAULT 'draft',
                total_gross     NUMERIC(12,2) DEFAULT 0,
                total_tips      NUMERIC(12,2) DEFAULT 0,
                submitted_at    TIMESTAMP WITH TIME ZONE,
                create_uid      INTEGER,
                create_date     TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid       INTEGER,
                write_date      TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_payment_schedule (
                id                          SERIAL PRIMARY KEY,
                restaurant_id               INTEGER NOT NULL,
                bill_id                     INTEGER,
                vendor_id                   INTEGER,
                amount                      NUMERIC(12,2) NOT NULL DEFAULT 0,
                method                      VARCHAR NOT NULL DEFAULT 'ach',
                scheduled_date              DATE,
                executed_at                 TIMESTAMP WITH TIME ZONE,
                status                      VARCHAR NOT NULL DEFAULT 'scheduled',
                plaid_transaction_id        VARCHAR,
                modern_treasury_payment_id  VARCHAR,
                remittance_sent             BOOLEAN DEFAULT FALSE,
                payment_provider            VARCHAR DEFAULT 'mock',
                create_uid                  INTEGER,
                create_date                 TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid                   INTEGER,
                write_date                  TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_bank_account (
                id                              SERIAL PRIMARY KEY,
                restaurant_id                   INTEGER NOT NULL,
                plaid_item_id                   VARCHAR,
                plaid_access_token_encrypted     VARCHAR,
                account_name                    VARCHAR,
                account_mask                    VARCHAR,
                last_balance                    NUMERIC(14,2) DEFAULT 0,
                balance_updated_at              TIMESTAMP WITH TIME ZONE,
                create_uid                      INTEGER,
                create_date                     TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid                       INTEGER,
                write_date                      TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_product_tax_code (
                id                      SERIAL PRIMARY KEY,
                restaurant_id           INTEGER NOT NULL,
                product_category_id     INTEGER,
                product_category_name   VARCHAR NOT NULL,
                avalara_tax_code        VARCHAR,
                taxjar_tax_code         VARCHAR,
                create_uid              INTEGER,
                create_date             TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid               INTEGER,
                write_date              TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_tax_remittance (
                id                  SERIAL PRIMARY KEY,
                restaurant_id       INTEGER NOT NULL,
                jurisdiction        VARCHAR NOT NULL,
                period_start        DATE,
                period_end          DATE,
                collected_amount    NUMERIC(14,2) DEFAULT 0,
                rate_source         VARCHAR DEFAULT 'mock',
                report_url          VARCHAR,
                filed_at            TIMESTAMP WITH TIME ZONE,
                status              VARCHAR NOT NULL DEFAULT 'pending',
                create_uid          INTEGER,
                create_date         TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid           INTEGER,
                write_date          TIMESTAMP WITH TIME ZONE
            )
        """)

        # ── Build 8 column additions ──────────────────────────────────────────
        for stmt in [
            "ALTER TABLE restauro_order ADD COLUMN IF NOT EXISTS device_id"
            "   VARCHAR(100)",
            "ALTER TABLE restauro_order ADD COLUMN IF NOT EXISTS sync_status"
            "   VARCHAR(20) DEFAULT 'synced'",
            "ALTER TABLE restauro_order ADD COLUMN IF NOT EXISTS local_order_id"
            "   VARCHAR(100)",
        ]:
            cur.execute(stmt)

        # ── Build 13 — signup + tenant model ─────────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_user (
                id             SERIAL PRIMARY KEY,
                chain_id       INTEGER,
                restaurant_id  INTEGER,
                email          VARCHAR NOT NULL,
                name           VARCHAR NOT NULL,
                password_hash  VARCHAR NOT NULL,
                role           VARCHAR NOT NULL DEFAULT 'owner',
                is_active      BOOLEAN DEFAULT TRUE,
                created_at     TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                UNIQUE (email)
            )
        """)

        # Chain column additions (plan rename, new fields)
        for stmt in [
            "ALTER TABLE restauro_chain ADD COLUMN IF NOT EXISTS subdomain VARCHAR",
            "ALTER TABLE restauro_chain ADD COLUMN IF NOT EXISTS industry_category VARCHAR",
            "ALTER TABLE restauro_chain ADD COLUMN IF NOT EXISTS logo_url VARCHAR",
            "ALTER TABLE restauro_chain ADD COLUMN IF NOT EXISTS trial_ends_at"
            "   TIMESTAMP WITH TIME ZONE",
            # rename growth → pro in existing data
            "UPDATE restauro_chain SET plan = 'pro' WHERE plan = 'growth'",
        ]:
            cur.execute(stmt)

        # ── Build 12 — onboarding engine ─────────────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_chain (
                id          SERIAL PRIMARY KEY,
                name        VARCHAR NOT NULL,
                chain_slug  VARCHAR NOT NULL UNIQUE,
                plan        VARCHAR DEFAULT 'starter',
                active      BOOLEAN DEFAULT TRUE,
                create_uid  INTEGER,
                create_date TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid   INTEGER,
                write_date  TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_meal_period (
                id                   SERIAL PRIMARY KEY,
                restaurant_id        INTEGER NOT NULL,
                name                 VARCHAR NOT NULL,
                start_time           NUMERIC(6,3) DEFAULT 0,
                end_time             NUMERIC(6,3) DEFAULT 0,
                avg_covers_weekday   INTEGER DEFAULT 0,
                avg_covers_weekend   INTEGER DEFAULT 0,
                service_style        VARCHAR DEFAULT 'plated',
                is_active            BOOLEAN DEFAULT TRUE,
                create_uid           INTEGER,
                create_date          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid            INTEGER,
                write_date           TIMESTAMP WITH TIME ZONE
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS restauro_serviceware_requirement (
                id                   SERIAL PRIMARY KEY,
                restaurant_id        INTEGER NOT NULL,
                item_name            VARCHAR NOT NULL,
                item_category        VARCHAR NOT NULL,
                is_reusable          BOOLEAN DEFAULT TRUE,
                quantity_recommended INTEGER DEFAULT 0,
                quantity_minimum     INTEGER DEFAULT 0,
                par_level            INTEGER DEFAULT 0,
                unit                 VARCHAR DEFAULT 'units',
                calculation_basis    TEXT,
                confirmed            BOOLEAN DEFAULT FALSE,
                confirmed_at         TIMESTAMP WITH TIME ZONE,
                confirmed_by         INTEGER,
                create_uid           INTEGER,
                create_date          TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                write_uid            INTEGER,
                write_date           TIMESTAMP WITH TIME ZONE
            )
        """)

        # Chain + onboarding columns on restauro_restaurant
        for stmt in [
            "ALTER TABLE restauro_restaurant ADD COLUMN IF NOT EXISTS chain_id INTEGER",
            "ALTER TABLE restauro_restaurant ADD COLUMN IF NOT EXISTS cuisine_type VARCHAR",
            "ALTER TABLE restauro_restaurant ADD COLUMN IF NOT EXISTS onboarding_status"
            "   VARCHAR DEFAULT 'draft'",
        ]:
            cur.execute(stmt)

    conn.close()
