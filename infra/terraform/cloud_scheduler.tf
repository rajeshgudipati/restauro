# ── Cloud Scheduler — trigger Celery periodic tasks via HTTP ──────────────────
# These call authenticated endpoints on the API service which enqueue Celery tasks.

resource "google_service_account" "scheduler" {
  account_id   = "restauro-scheduler-${var.environment}"
  display_name = "Restauro Cloud Scheduler — ${var.environment}"
}

resource "google_cloud_run_v2_service_iam_member" "scheduler_invoker" {
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.api.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.scheduler.email}"
}

locals {
  api_base = google_cloud_run_v2_service.api.uri
}

# Daily reconciliation (2 AM UTC)
resource "google_cloud_scheduler_job" "reconcile_payments" {
  name             = "restauro-reconcile-payments-${var.environment}"
  schedule         = "0 2 * * *"
  time_zone        = "UTC"
  attempt_deadline = "300s"
  region           = var.region

  http_target {
    http_method = "POST"
    uri         = "${local.api_base}/api/internal/tasks/reconcile-payments"
    oidc_token {
      service_account_email = google_service_account.scheduler.email
    }
  }
}

# Monthly tax remittance (1st of month, 6 AM UTC)
resource "google_cloud_scheduler_job" "tax_remittance" {
  name             = "restauro-tax-remittance-${var.environment}"
  schedule         = "0 6 1 * *"
  time_zone        = "UTC"
  attempt_deadline = "600s"
  region           = var.region

  http_target {
    http_method = "POST"
    uri         = "${local.api_base}/api/internal/tasks/tax-remittance"
    oidc_token {
      service_account_email = google_service_account.scheduler.email
    }
  }
}

# COGS variance snapshot (nightly, 1 AM UTC)
resource "google_cloud_scheduler_job" "cogs_variance" {
  name             = "restauro-cogs-variance-${var.environment}"
  schedule         = "0 1 * * *"
  time_zone        = "UTC"
  attempt_deadline = "300s"
  region           = var.region

  http_target {
    http_method = "POST"
    uri         = "${local.api_base}/api/internal/tasks/cogs-variance"
    oidc_token {
      service_account_email = google_service_account.scheduler.email
    }
  }
}
