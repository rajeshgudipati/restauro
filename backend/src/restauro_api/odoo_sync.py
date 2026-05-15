"""
Odoo sync helpers — mirror records into Odoo via XML-RPC.

All functions are best-effort: they log warnings on failure but never raise.
The app functions without Odoo (CI, local dev without Odoo running).

Per-tenant model
----------------
Each restaurant chain has its own isolated Odoo database.  Pass the chain's
(odoo_db, admin_login, admin_password) to route the call to the right tenant.
If those are omitted the call falls back to the shared admin DB in settings
(used during initial setup before the tenant is provisioned).
"""

import logging

from restauro_api.config import Settings
from restauro_api.odoo_client import OdooClient

log = logging.getLogger(__name__)


def _admin_session(
    settings: Settings,
    odoo_db: str | None = None,
    admin_login: str | None = None,
    admin_password: str | None = None,
) -> tuple[OdooClient, int, str] | None:
    """Authenticate as Odoo admin. Returns (client, uid, password) or None."""
    db = odoo_db or settings.odoo_db
    login = admin_login or settings.odoo_admin_login
    pwd = admin_password or settings.odoo_admin_password
    try:
        client = OdooClient(settings, db=db)
        uid = client.authenticate(login, pwd)
        if uid:
            return client, uid, pwd
        log.warning("odoo_sync: admin auth uid=None for db=%s login=%s — check credentials", db, login)
    except Exception as exc:
        log.warning("odoo_sync: Odoo unreachable for db=%s (%s) — using SQL fallback", db, exc)
    return None


def create_chain(
    settings: Settings,
    vals: dict,
    odoo_db: str | None = None,
    admin_login: str | None = None,
    admin_password: str | None = None,
) -> int | None:
    """
    Create restauro.chain in Odoo via XML-RPC.
    Returns the new Odoo record id, or None if Odoo is unavailable.
    """
    session = _admin_session(settings, odoo_db, admin_login, admin_password)
    if not session:
        return None
    client, uid, pwd = session
    try:
        oid = client.create(uid, pwd, "restauro.chain", vals)
        log.info("odoo_sync: created restauro.chain id=%d name=%s db=%s",
                 oid, vals.get("name"), odoo_db or settings.odoo_db)
        return oid
    except Exception as exc:
        log.warning("odoo_sync: failed to create restauro.chain — %s", exc)
        return None


def create_restaurant(
    settings: Settings,
    vals: dict,
    odoo_db: str | None = None,
    admin_login: str | None = None,
    admin_password: str | None = None,
) -> int | None:
    """
    Create restauro.restaurant in Odoo via XML-RPC.
    Returns the new Odoo record id, or None if Odoo is unavailable.
    """
    session = _admin_session(settings, odoo_db, admin_login, admin_password)
    if not session:
        return None
    client, uid, pwd = session
    try:
        oid = client.create(uid, pwd, "restauro.restaurant", vals)
        log.info("odoo_sync: created restauro.restaurant id=%d name=%s db=%s",
                 oid, vals.get("name"), odoo_db or settings.odoo_db)
        return oid
    except Exception as exc:
        log.warning("odoo_sync: failed to create restauro.restaurant — %s", exc)
        return None


def create_owner_user(
    settings: Settings,
    *,
    name: str,
    email: str,
    plain_password: str,
    odoo_db: str | None = None,
    admin_login: str | None = None,
    admin_password: str | None = None,
) -> int | None:
    """
    Create res.users in Odoo for the chain owner so they can access the
    Odoo backend. Assigns to the Restauro / Owner security group.
    Returns the Odoo uid or None.
    """
    session = _admin_session(settings, odoo_db, admin_login, admin_password)
    if not session:
        return None
    client, uid, pwd = session

    try:
        groups = client.search_read(
            uid, pwd,
            "res.groups",
            [("full_name", "=", "Restauro / Owner")],
            ["id"],
            limit=1,
        )
        group_id: int | None = groups[0]["id"] if groups else None

        user_vals: dict = {
            "name": name,
            "login": email,
            "email": email,
            "password": plain_password,
        }
        if group_id:
            user_vals["groups_id"] = [(4, group_id)]

        odoo_uid = client.create(uid, pwd, "res.users", user_vals)
        log.info("odoo_sync: created res.users id=%d login=%s db=%s",
                 odoo_uid, email, odoo_db or settings.odoo_db)
        return odoo_uid
    except Exception as exc:
        log.warning("odoo_sync: failed to create res.users for %s — %s", email, exc)
        return None


def delete_chain(
    settings: Settings,
    chain_id: int,
    odoo_db: str | None = None,
    admin_login: str | None = None,
    admin_password: str | None = None,
) -> None:
    """Unlink a chain from Odoo (rollback helper). Non-fatal."""
    session = _admin_session(settings, odoo_db, admin_login, admin_password)
    if not session:
        return
    client, uid, pwd = session
    try:
        client.write(uid, pwd, "restauro.chain", [chain_id], {"active": False})
    except Exception as exc:
        log.warning("odoo_sync: could not soft-delete chain %d — %s", chain_id, exc)
