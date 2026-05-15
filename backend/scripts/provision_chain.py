"""
Admin script: provision (or re-provision) a per-chain Odoo tenant.

Usage:
    uv run python scripts/provision_chain.py <chain_id>
    uv run python scripts/provision_chain.py <chain_id> --force   # drop + recreate

Examples:
    uv run python scripts/provision_chain.py 77            # tela
    uv run python scripts/provision_chain.py 77 --force    # drop and recreate
"""

import argparse
import logging
import os
import sys
import xmlrpc.client

import psycopg2

sys.path.insert(0, "src")

from restauro_api import odoo_tenant
from restauro_api.config import get_settings

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger(__name__)


def _lookup_chain(settings, chain_id: int) -> tuple[str, str] | None:
    """Return (chain_slug, owner_email) for the given chain, or None."""
    conn = psycopg2.connect(settings.database_url)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT c.chain_slug, u.email "
                "FROM restauro_chain c "
                "JOIN restauro_user u ON u.chain_id = c.id "
                "WHERE c.id = %s AND u.role = 'owner' "
                "LIMIT 1",
                (chain_id,),
            )
            row = cur.fetchone()
            return (row[0], row[1]) if row else None
    finally:
        conn.close()


def _drop_db(settings, odoo_db: str) -> bool:
    """Drop an Odoo database via XML-RPC using the master password."""
    try:
        db_svc = xmlrpc.client.ServerProxy(f"{settings.odoo_url}/xmlrpc/2/db")
        db_svc.drop(settings.odoo_master_password, odoo_db)
        log.info("dropped existing DB %s", odoo_db)
        return True
    except Exception as exc:
        log.warning("could not drop %s — %s", odoo_db, exc)
        return False


def _db_exists(settings, odoo_db: str) -> bool:
    """Check if the Odoo database already exists."""
    try:
        db_svc = xmlrpc.client.ServerProxy(f"{settings.odoo_url}/xmlrpc/2/db")
        dbs = db_svc.list()
        return odoo_db in dbs
    except Exception:
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Provision per-chain Odoo tenant")
    parser.add_argument("chain_id", type=int, help="restauro_chain.id to provision")
    parser.add_argument(
        "--force",
        action="store_true",
        help="drop existing DB and re-provision from scratch",
    )
    parser.add_argument(
        "--password",
        default=None,
        help="Odoo admin password for this tenant. Use the owner's signup password "
             "so they can log in with the same credentials.",
    )
    parser.add_argument(
        "--odoo-url",
        default="http://localhost:8069",
        help="Odoo XML-RPC base URL (default: http://localhost:8069 for local dev; "
             "use http://odoo:8069 when running inside Docker)",
    )
    args = parser.parse_args()

    # Override the Docker-internal URL with the host-accessible one
    os.environ["ODOO_URL"] = args.odoo_url
    get_settings.cache_clear()
    settings = get_settings()

    row = _lookup_chain(settings, args.chain_id)
    if not row:
        log.error("chain_id=%d not found or has no owner user", args.chain_id)
        sys.exit(1)

    chain_slug, owner_email = row
    odoo_db = odoo_tenant.db_name_for(chain_slug)

    log.info(
        "chain_id=%d  slug=%s  owner=%s  db=%s",
        args.chain_id, chain_slug, owner_email, odoo_db,
    )

    if _db_exists(settings, odoo_db):
        if args.force:
            log.info("--force: dropping %s", odoo_db)
            _drop_db(settings, odoo_db)
        else:
            log.warning(
                "DB %s already exists. Use --force to drop and re-provision, "
                "or just run _install and _persist steps manually.",
                odoo_db,
            )
            # Still try to persist creds if they're missing
            log.info("attempting to complete provisioning of existing DB …")

    result = odoo_tenant.provision(
        settings, args.chain_id, chain_slug, owner_email, args.password
    )
    if result:
        odoo_db_out, admin_login, _ = result
        log.info("SUCCESS — DB=%s  login=%s", odoo_db_out, admin_login)
        log.info("")
        log.info("Owner login instructions:")
        log.info("  URL:      http://localhost:8069")
        log.info("  Database: %s", odoo_db_out)
        log.info("  Login:    %s", admin_login)
        log.info("  Password: (stored in restauro_chain.odoo_admin_password)")
    else:
        log.error("FAILED — check logs above for details")
        sys.exit(1)


if __name__ == "__main__":
    main()
