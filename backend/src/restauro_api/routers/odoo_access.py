"""
Odoo ERP access — per-chain tenant routing.

GET /api/me/odoo-session
  Returns the credentials and deep-link URL for the chain's isolated Odoo tenant.
  The browser opens Odoo's login page pre-pointed at the right database; the
  owner logs in with the same email/password they used on the Restauro signup page.

  Session-cookie injection was removed: Odoo 17 binds sessions to the source IP,
  and the server-side httpx call originates from a different IP than the browser,
  causing the cookie to be rejected silently.
"""

import logging

import psycopg2
from fastapi import APIRouter, Depends

from restauro_api.auth import get_current_user
from restauro_api.config import Settings, get_settings

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/me", tags=["odoo-access"])


def _get_chain_odoo_creds(settings: Settings, chain_id: int) -> dict:
    """Return odoo_db, odoo_admin_login, odoo_admin_password for the chain.

    Falls back to settings defaults when the tenant hasn't been provisioned yet
    (Celery task pending) so the ERP page is usable in dev and during the
    ~2-minute provisioning window after sign-up.
    """
    conn = psycopg2.connect(settings.database_url)
    try:
        with conn.cursor() as cur:
            for stmt in [
                "ALTER TABLE restauro_chain"
                " ADD COLUMN IF NOT EXISTS odoo_db VARCHAR",
                "ALTER TABLE restauro_chain"
                " ADD COLUMN IF NOT EXISTS odoo_admin_login VARCHAR",
                "ALTER TABLE restauro_chain"
                " ADD COLUMN IF NOT EXISTS odoo_admin_password VARCHAR",
                "ALTER TABLE restauro_chain"
                " ADD COLUMN IF NOT EXISTS odoo_tenant_chain_id INTEGER",
            ]:
                cur.execute(stmt)
            conn.commit()
            cur.execute(
                "SELECT odoo_db, odoo_admin_login, odoo_admin_password,"
                " odoo_tenant_chain_id "
                "FROM restauro_chain WHERE id = %s",
                (chain_id,),
            )
            row = cur.fetchone()
    finally:
        conn.close()

    if row and row[0]:
        return {
            "db": row[0],
            "login": row[1],
            "password": row[2],
            "odoo_chain_id": row[3],  # Odoo record ID inside the per-tenant DB
        }
    # Tenant not provisioned yet — fall back to shared dev instance
    return {
        "db": settings.odoo_db,
        "login": settings.odoo_admin_login,
        "password": settings.odoo_admin_password,
        "odoo_chain_id": chain_id,  # On shared DB the IDs match
    }


@router.get("/odoo-session")
def get_odoo_session(
    user: dict = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    """
    Return the Odoo tenant URL + database name for this chain owner.
    The browser navigates to Odoo's login page with ?db= pre-filled; the
    owner logs in with the same email/password used at Restauro signup.
    """
    chain_id = user.get("chain_id")

    if chain_id:
        creds = _get_chain_odoo_creds(settings, chain_id)
    else:
        creds = {
            "db": settings.odoo_db,
            "login": settings.odoo_admin_login,
            "password": settings.odoo_admin_password,
            "odoo_chain_id": None,
        }

    return {
        "odoo_url": settings.odoo_public_url,
        "db": creds["db"],
        # odoo_chain_id is the record ID *inside* the tenant's Odoo DB —
        # different from the FastAPI chain_id when using isolated tenants.
        "chain_id": creds.get("odoo_chain_id"),
    }
