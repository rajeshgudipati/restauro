# ── Secret Manager — all sensitive configuration ──────────────────────────────
# Secrets are created here as containers; values are set outside Terraform
# (via CI pipeline or one-time manual entry) to avoid storing them in state.

locals {
  secrets = {
    "restauro-db-password"           = "Cloud SQL password for restauro_app user"
    "restauro-jwt-secret"            = "JWT signing secret (HS256)"
    "restauro-odoo-master-password"  = "Odoo master (admin) password"
    "restauro-odoo-admin-password"   = "Odoo admin user password for XML-RPC"
    "restauro-stripe-secret-key"     = "Stripe secret key"
    "restauro-stripe-webhook-secret" = "Stripe webhook signing secret"
    "restauro-anthropic-api-key"     = "Anthropic API key for Claude"
    "restauro-gusto-api-key"         = "Gusto payroll API key"
    "restauro-plaid-client-id"       = "Plaid client ID"
    "restauro-plaid-secret"          = "Plaid secret"
    "restauro-modern-treasury-key"   = "Modern Treasury API key"
    "restauro-avalara-account-id"    = "Avalara account ID"
    "restauro-avalara-license-key"   = "Avalara license key"
    "restauro-taxjar-api-token"      = "TaxJar API token"
    "restauro-sendgrid-api-key"      = "SendGrid API key"
  }
}

resource "google_secret_manager_secret" "secrets" {
  for_each  = local.secrets
  secret_id = "${each.key}-${var.environment}"

  replication {
    auto {}
  }

  depends_on = [google_project_service.apis]
}
