"""
Odoo per-chain tenant provisioning.

Each restaurant chain gets its own isolated Odoo database:
  restauro_{chain_slug}   e.g. restauro_wehop

Flow
----
1. Call Odoo's database manager HTTP endpoint to create a fresh database.
   The chain owner's email becomes the Odoo admin login; a random 32-char
   token becomes the internal service password (never seen by the user).
2. Install restauro_core via XML-RPC button_immediate_install.
3. Store (odoo_db, odoo_admin_login, odoo_admin_password) on restauro_chain
   so odoo_sync can route every subsequent XML-RPC call to the right tenant.

All steps are best-effort: failures are logged but never raised.
The app (FastAPI + PostgreSQL) works without Odoo.
"""

import logging
import re
import secrets
import time
import xmlrpc.client
from datetime import UTC, datetime

import psycopg2

from restauro_api.config import Settings

log = logging.getLogger(__name__)

_DB_PREFIX = "restauro_"
_INSTALL_TIMEOUT = 90  # seconds to wait for module install


def db_name_for(chain_slug: str) -> str:
    """Derive a safe PostgreSQL database name from a chain slug."""
    safe = re.sub(r"[^a-z0-9]", "_", chain_slug.lower())[:35]
    return f"{_DB_PREFIX}{safe}"


def provision(
    settings: Settings,
    chain_id: int,
    chain_slug: str,
    owner_email: str,
    owner_password: str | None = None,
) -> tuple[str, str, str] | None:
    """
    Create an isolated Odoo database for *chain_id* and install restauro_core.

    Returns (odoo_db, admin_login, admin_password) on success, None on failure.
    Updates restauro_chain with the credentials on success.

    admin_login    = owner_email     (so the owner can log into their Odoo backend)
    admin_password = owner_password  if provided, else a random token
    """
    odoo_db = db_name_for(chain_slug)
    admin_login = owner_email
    admin_password = owner_password or secrets.token_urlsafe(32)

    log.info("tenant: provisioning db=%s for chain_id=%d", odoo_db, chain_id)

    if not _create_db(settings, odoo_db, admin_login, admin_password):
        return None

    module_ok = _install_restauro_core(settings, odoo_db, admin_login, admin_password)
    if not module_ok:
        log.warning(
            "tenant: restauro_core not confirmed installed in %s — continuing anyway",
            odoo_db,
        )
    else:
        assign_owner_group(settings.odoo_url, odoo_db, admin_login, admin_password)
        sync_chain_record(settings, chain_id, odoo_db, admin_login, admin_password)

    _persist_creds(settings, chain_id, odoo_db, admin_login, admin_password)
    return odoo_db, admin_login, admin_password


# ── Internal helpers ──────────────────────────────────────────────────────────

def _create_db(
    settings: Settings,
    odoo_db: str,
    admin_login: str,
    admin_password: str,
) -> bool:
    """Create a new Odoo database via the XML-RPC db service."""
    try:
        db_svc = xmlrpc.client.ServerProxy(f"{settings.odoo_url}/xmlrpc/2/db")
        result = db_svc.create_database(
            settings.odoo_master_password,
            odoo_db,
            False,       # demo data
            "en_US",     # language
            admin_password,
            admin_login, # admin login for this tenant
            "",          # country code
        )
        if result is True:
            log.info("tenant: created Odoo DB %s", odoo_db)
            return True
        log.warning("tenant: DB create returned unexpected result for %s: %s", odoo_db, result)
        return False
    except Exception as exc:
        log.warning("tenant: DB create error for %s — %s", odoo_db, exc)
        return False


def _install_restauro_core(
    settings: Settings,
    odoo_db: str,
    admin_login: str,
    admin_password: str,
) -> bool:
    """Authenticate into the new DB and install restauro_core."""
    # Give Odoo time to finish initialising the fresh database
    time.sleep(8)

    for attempt in range(3):
        try:
            common = xmlrpc.client.ServerProxy(f"{settings.odoo_url}/xmlrpc/2/common")
            uid = common.authenticate(odoo_db, admin_login, admin_password, {})
            if not uid:
                log.warning("tenant: auth failed in %s attempt=%d — retrying", odoo_db, attempt + 1)
                time.sleep(5)
                continue

            models = xmlrpc.client.ServerProxy(f"{settings.odoo_url}/xmlrpc/2/object")

            mods = models.execute_kw(
                odoo_db, uid, admin_password,
                "ir.module.module", "search_read",
                [[["name", "=", "restauro_core"]]],
                {"fields": ["id", "state"], "limit": 1},
            )
            if not mods:
                log.warning("tenant: restauro_core not found in %s — addons path not mounted?", odoo_db)
                return False

            if mods[0]["state"] == "installed":
                log.info("tenant: restauro_core already installed in %s", odoo_db)
                return True

            # Trigger install — server may restart, so swallow the connection error
            try:
                models.execute_kw(
                    odoo_db, uid, admin_password,
                    "ir.module.module", "button_immediate_install",
                    [[mods[0]["id"]]],
                )
            except Exception:
                pass  # server restart during install is expected

            # Wait then verify
            time.sleep(_INSTALL_TIMEOUT // 3)
            uid2 = common.authenticate(odoo_db, admin_login, admin_password, {})
            if uid2:
                mods2 = models.execute_kw(
                    odoo_db, uid2, admin_password,
                    "ir.module.module", "search_read",
                    [[["name", "=", "restauro_core"]]],
                    {"fields": ["state"], "limit": 1},
                )
                if mods2 and mods2[0]["state"] == "installed":
                    log.info("tenant: restauro_core installed in %s", odoo_db)
                    return True

        except Exception as exc:
            log.warning("tenant: install attempt %d failed in %s — %s", attempt + 1, odoo_db, exc)
            time.sleep(10)

    return False


def assign_owner_group(
    odoo_url: str,
    odoo_db: str,
    admin_login: str,
    admin_password: str,
) -> bool:
    """
    Add the admin user to restauro_core.group_restauro_owner.
    Must be called after restauro_core is installed.
    Returns True on success.
    """
    try:
        common = xmlrpc.client.ServerProxy(f"{odoo_url}/xmlrpc/2/common")
        uid = common.authenticate(odoo_db, admin_login, admin_password, {})
        if not uid:
            log.warning("assign_owner_group: auth failed for db=%s", odoo_db)
            return False

        models = xmlrpc.client.ServerProxy(f"{odoo_url}/xmlrpc/2/object")

        # Resolve group by external ID
        imd = models.execute_kw(
            odoo_db, uid, admin_password,
            "ir.model.data", "search_read",
            [[["module", "=", "restauro_core"],
              ["name", "=", "group_restauro_owner"]]],
            {"fields": ["res_id"], "limit": 1},
        )
        if not imd:
            log.warning("assign_owner_group: group_restauro_owner not found in %s", odoo_db)
            return False

        group_id = imd[0]["res_id"]
        models.execute_kw(
            odoo_db, uid, admin_password,
            "res.users", "write",
            [[uid], {"groups_id": [(4, group_id)]}],
        )
        log.info(
            "assign_owner_group: uid=%d added to group_restauro_owner in %s",
            uid, odoo_db,
        )
        return True
    except Exception as exc:
        log.warning("assign_owner_group: failed for %s — %s", odoo_db, exc)
        return False


def sync_chain_record(
    settings: Settings,
    chain_id: int,
    odoo_db: str,
    admin_login: str,
    admin_password: str,
) -> int | None:
    """
    Create (or locate) the restauro.chain record inside the isolated Odoo DB
    and persist its Odoo record ID back to restauro_chain.odoo_tenant_chain_id.

    Returns the Odoo record ID on success, None on failure.
    """
    # Read chain data from the shared FastAPI DB
    try:
        conn = psycopg2.connect(settings.database_url)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT name, chain_slug, plan, industry_category, subdomain"
                    " FROM restauro_chain WHERE id = %s",
                    (chain_id,),
                )
                row = cur.fetchone()
        finally:
            conn.close()
    except Exception as exc:
        log.warning("sync_chain_record: DB read failed — %s", exc)
        return None

    if not row:
        return None

    name, slug, plan, industry, subdomain = row

    # Create the record in the isolated Odoo DB
    try:
        common = xmlrpc.client.ServerProxy(f"{settings.odoo_url}/xmlrpc/2/common")
        uid = common.authenticate(odoo_db, admin_login, admin_password, {})
        if not uid:
            log.warning("sync_chain_record: auth failed for db=%s", odoo_db)
            return None

        models = xmlrpc.client.ServerProxy(f"{settings.odoo_url}/xmlrpc/2/object")

        # Check if one already exists (idempotent)
        existing = models.execute_kw(
            odoo_db, uid, admin_password,
            "restauro.chain", "search_read",
            [[["chain_slug", "=", slug]]],
            {"fields": ["id"], "limit": 1},
        )
        if existing:
            odoo_chain_id = existing[0]["id"]
            log.info(
                "sync_chain_record: found existing id=%d in %s",
                odoo_chain_id, odoo_db,
            )
        else:
            odoo_chain_id = models.execute_kw(
                odoo_db, uid, admin_password,
                "restauro.chain", "create",
                [{
                    "name": name,
                    "chain_slug": slug,
                    "subdomain": subdomain or slug,
                    "plan": plan or "starter",
                    "active": True,
                    "industry_category": industry or "fast_casual",
                }],
            )
            log.info(
                "sync_chain_record: created restauro.chain id=%d in %s",
                odoo_chain_id, odoo_db,
            )
    except Exception as exc:
        log.warning("sync_chain_record: Odoo create failed — %s", exc)
        return None

    # Persist the Odoo record ID back to the FastAPI DB
    try:
        conn2 = psycopg2.connect(settings.database_url)
        try:
            with conn2.cursor() as cur:
                cur.execute(
                    "ALTER TABLE restauro_chain"
                    " ADD COLUMN IF NOT EXISTS odoo_tenant_chain_id INTEGER"
                )
                cur.execute(
                    "UPDATE restauro_chain"
                    " SET odoo_tenant_chain_id = %s, write_date = %s"
                    " WHERE id = %s",
                    (odoo_chain_id, datetime.now(UTC), chain_id),
                )
            conn2.commit()
        finally:
            conn2.close()
    except Exception as exc:
        log.warning("sync_chain_record: DB write failed — %s", exc)

    return odoo_chain_id


def _persist_creds(
    settings: Settings,
    chain_id: int,
    odoo_db: str,
    admin_login: str,
    admin_password: str,
) -> None:
    """Store the tenant credentials on the chain record."""
    try:
        conn = psycopg2.connect(settings.database_url)
        with conn.cursor() as cur:
            for stmt in [
                "ALTER TABLE restauro_chain ADD COLUMN IF NOT EXISTS odoo_db VARCHAR",
                "ALTER TABLE restauro_chain ADD COLUMN IF NOT EXISTS odoo_admin_login VARCHAR",
                "ALTER TABLE restauro_chain ADD COLUMN IF NOT EXISTS odoo_admin_password VARCHAR",
            ]:
                cur.execute(stmt)
            cur.execute(
                """UPDATE restauro_chain
                   SET odoo_db = %s, odoo_admin_login = %s, odoo_admin_password = %s,
                       write_date = %s
                   WHERE id = %s""",
                (odoo_db, admin_login, admin_password, datetime.now(UTC), chain_id),
            )
        conn.commit()
        conn.close()
        log.info("tenant: stored odoo_db=%s for chain_id=%d", odoo_db, chain_id)
    except Exception as exc:
        log.warning("tenant: failed to persist creds for chain_id=%d — %s", chain_id, exc)
