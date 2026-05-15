from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Database
    database_url: str = "postgresql://odoo:odoo@localhost:35432/restauro_dev"

    # Odoo XML-RPC (internal Docker URL)
    odoo_url: str = "http://odoo:8069"
    # Browser-facing Odoo URL (used for iframe src; override in prod)
    odoo_public_url: str = "http://localhost:8069"
    odoo_db: str = "restauro_dev"
    odoo_admin_login: str = "admin@restauro.local"
    odoo_admin_password: str = "admin"
    odoo_master_password: str = "odoo_master"

    # Redis / Celery
    redis_url: str = "redis://localhost:36379/0"

    # Anthropic
    anthropic_api_key: str = ""
    anthropic_model_default: str = "claude-sonnet-4-6"
    anthropic_model_batch: str = "claude-haiku-4-5-20251001"

    # JWT
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_days: int = 30

    # File storage — local in dev, GCS in production
    upload_dir: str = "/tmp/restauro_uploads"
    gcs_bucket: str = ""  # set to GCS bucket name in production; empty = local disk
    environment: str = "dev"  # dev | staging | prod

    # Stripe (Build 7)
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""

    # POS comp / discount controls
    comp_threshold: float = 20.0
    manager_comp_pin: str = "1234"

    # Build 10 — invoice + payroll
    invoice_owner_threshold: float = 500.0  # invoices above this need owner approval
    gusto_api_key: str = ""

    # Build 11 — vendor payments + tax
    plaid_client_id: str = ""
    plaid_secret: str = ""
    plaid_env: str = "sandbox"
    payment_provider: str = ""  # "modern_treasury" | "stripe_ach" — empty = mock
    modern_treasury_api_key: str = ""
    modern_treasury_org_id: str = ""
    avalara_account_id: str = ""
    avalara_license_key: str = ""
    taxjar_api_token: str = ""
    tax_provider: str = ""  # "avalara" | "taxjar" — empty = mock

    model_config = {"env_file": ".env", "extra": "ignore"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
