import os

from celery import Celery

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

app = Celery(
    "restauro",
    broker=REDIS_URL,
    backend=REDIS_URL,
    # Agent tasks registered here as each build implements them.
    # Build 1: stubs only (slots reserved, logic added in later builds).
    include=[
        "restauro_api.tasks.smoke_test",  # Build 1 — integration smoke test
        "restauro_api.tasks.tenant_provision",  # per-chain Odoo DB provisioning
        "restauro_api.tasks.menu_intake",  # Build 2 — menu parsing pipeline
        "restauro_api.agents.menu_validator",  # Build 2
        "restauro_api.agents.bom_extractor",  # Build 3
        "restauro_api.agents.quantity_planner",  # Build 4
        "restauro_api.agents.reorder_monitor",  # Build 5
        "restauro_api.agents.invoice_ocr",  # Build 10
        "restauro_api.tasks.cogs_variance",  # Build 9
        "restauro_api.tasks.revenue_journal",  # Build 9
        "restauro_api.tasks.reconciliation",  # Build 11
        "restauro_api.tasks.tax_remittance",  # Build 11
    ],
)

app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_default_queue="default",
    task_routes={
        "restauro_api.agents.*": {"queue": "ai_agents"},
    },
)
