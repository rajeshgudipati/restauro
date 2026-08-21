import logging
from contextlib import asynccontextmanager

import psycopg2
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from restauro_api.routers import (
    auth,
    bank,
    bom,
    calendar,
    finance,
    health,
    inventory,
    invoices,
    menu,
    odoo_access,
    onboarding,
    payments,
    payroll,
    pos,
    procurement,
    public_menu,
    receiving,
    restaurants,
    shifts,
    signup,
    supply_ratios,
    tax,
    timeclock,
    vendor_payments,
    websocket,
)

log = logging.getLogger(__name__)

_MIGRATIONS = [
    # W2: tenant-scope audit log
    "ALTER TABLE restauro_audit_log"
    " ADD COLUMN IF NOT EXISTS restaurant_id INTEGER",
    # Physical isolation: Odoo record ID inside the per-tenant DB
    "ALTER TABLE restauro_chain"
    " ADD COLUMN IF NOT EXISTS odoo_tenant_chain_id INTEGER",
]


def _run_db_migrations() -> None:
    try:
        from restauro_api.config import get_settings

        settings = get_settings()
        conn = psycopg2.connect(settings.database_url)
        try:
            with conn.cursor() as cur:
                for stmt in _MIGRATIONS:
                    cur.execute(stmt)
            conn.commit()
        finally:
            conn.close()
    except Exception as exc:
        log.warning("startup migrations skipped: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    _run_db_migrations()
    yield


app = FastAPI(
    title="Restauro API",
    version="0.1.0",
    description="Backend API for the Restauro restaurant management platform.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Tightened per-environment in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(menu.router)
app.include_router(bom.router)
app.include_router(calendar.router)
app.include_router(procurement.router)
app.include_router(receiving.router)
app.include_router(inventory.router)
app.include_router(pos.router)
app.include_router(payments.router)
app.include_router(finance.router)
app.include_router(timeclock.router)
app.include_router(invoices.router)
app.include_router(payroll.router)
app.include_router(shifts.router)
app.include_router(restaurants.router)
app.include_router(websocket.router)
app.include_router(public_menu.router)
app.include_router(bank.router)
app.include_router(vendor_payments.router)
app.include_router(tax.router)
app.include_router(onboarding.router)
app.include_router(signup.router)
app.include_router(supply_ratios.router)
app.include_router(odoo_access.router)
