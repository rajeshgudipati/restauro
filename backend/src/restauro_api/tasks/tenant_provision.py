"""Celery task: provision a per-chain Odoo tenant in the background."""

import logging

from restauro_api import odoo_tenant
from restauro_api.celery_app import app
from restauro_api.config import get_settings

log = logging.getLogger(__name__)


@app.task(name="tasks.provision_odoo_tenant", queue="default", max_retries=1)
def provision_odoo_tenant(
    chain_id: int,
    chain_slug: str,
    owner_email: str,
    owner_password: str | None = None,
) -> dict:
    """
    Create an isolated Odoo DB for *chain_id* and install restauro_core.
    Fired after signup completes so the user gets their JWT immediately.
    owner_password, when supplied, becomes the Odoo admin password so the
    owner can log into their Odoo backend with their signup credentials.
    """
    log.info("provision_odoo_tenant: starting for chain_id=%d slug=%s", chain_id, chain_slug)
    settings = get_settings()
    result = odoo_tenant.provision(
        settings, chain_id, chain_slug, owner_email, owner_password
    )
    if result:
        odoo_db, _, _ = result
        log.info("provision_odoo_tenant: done for chain_id=%d odoo_db=%s", chain_id, odoo_db)
        return {"ok": True, "odoo_db": odoo_db}
    log.warning("provision_odoo_tenant: failed for chain_id=%d", chain_id)
    return {"ok": False}
