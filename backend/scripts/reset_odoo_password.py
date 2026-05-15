"""
Reset the Odoo admin password for a chain's isolated tenant DB.

Use this when you want to set a known password without full re-provisioning.
The script authenticates with the current stored password, sets the new one,
and updates restauro_chain.odoo_admin_password.

Usage:
    uv run python scripts/reset_odoo_password.py <chain_id> <new_password>

Examples:
    uv run python scripts/reset_odoo_password.py 47 mypassword123
    uv run python scripts/reset_odoo_password.py 33 mypassword123
    uv run python scripts/reset_odoo_password.py 77 mypassword123
"""

import logging
import sys
import xmlrpc.client
from datetime import UTC, datetime

import psycopg2

sys.path.insert(0, "src")

from restauro_api.config import get_settings
from restauro_api.odoo_tenant import assign_owner_group

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger(__name__)


def main() -> None:
    if len(sys.argv) != 3:  # noqa: PLR2004
        print(__doc__)
        sys.exit(1)

    chain_id = int(sys.argv[1])
    new_password = sys.argv[2]

    settings = get_settings()

    # Load current credentials from DB
    conn = psycopg2.connect(settings.database_url)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT odoo_db, odoo_admin_login, odoo_admin_password"
                " FROM restauro_chain WHERE id = %s",
                (chain_id,),
            )
            row = cur.fetchone()
    finally:
        conn.close()

    if not row or not row[0]:
        log.error("chain_id=%d not found or not yet provisioned", chain_id)
        sys.exit(1)

    odoo_db, admin_login, current_password = row
    odoo_url = "http://localhost:8069"

    log.info("resetting password for db=%s login=%s", odoo_db, admin_login)

    # Authenticate with current password
    common = xmlrpc.client.ServerProxy(f"{odoo_url}/xmlrpc/2/common")
    uid = common.authenticate(odoo_db, admin_login, current_password, {})
    if not uid:
        log.error("authentication failed — stored password may be wrong")
        sys.exit(1)

    # Set the new password
    models = xmlrpc.client.ServerProxy(f"{odoo_url}/xmlrpc/2/object")
    models.execute_kw(
        odoo_db, uid, current_password,
        "res.users", "write",
        [[uid], {"password": new_password}],
    )
    log.info("Odoo password updated for uid=%d", uid)

    # Persist new password on the chain record
    conn2 = psycopg2.connect(settings.database_url)
    try:
        with conn2.cursor() as cur:
            cur.execute(
                "UPDATE restauro_chain"
                " SET odoo_admin_password = %s, write_date = %s"
                " WHERE id = %s",
                (new_password, datetime.now(UTC), chain_id),
            )
        conn2.commit()
    finally:
        conn2.close()

    # Ensure the user is in the Restauro/Owner group
    assign_owner_group(odoo_url, odoo_db, admin_login, new_password)

    log.info("done — chain_id=%d can now log into Odoo with:", chain_id)
    log.info("  URL:      http://localhost:8069")
    log.info("  Database: %s", odoo_db)
    log.info("  Login:    %s", admin_login)
    log.info("  Password: %s", new_password)


if __name__ == "__main__":
    main()
