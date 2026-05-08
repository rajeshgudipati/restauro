# ── Service accounts ──────────────────────────────────────────────────────────

resource "google_service_account" "api" {
  account_id   = "restauro-api-${var.environment}"
  display_name = "Restauro API — ${var.environment}"
}

resource "google_service_account" "celery" {
  account_id   = "restauro-celery-${var.environment}"
  display_name = "Restauro Celery Worker — ${var.environment}"
}

resource "google_service_account" "odoo" {
  account_id   = "restauro-odoo-${var.environment}"
  display_name = "Restauro Odoo VM — ${var.environment}"
}

resource "google_service_account" "cloudbuild" {
  account_id   = "restauro-cloudbuild"
  display_name = "Restauro Cloud Build"
}

# ── API service account permissions ──────────────────────────────────────────

locals {
  api_roles = [
    "roles/cloudsql.client",
    "roles/secretmanager.secretAccessor",
    "roles/storage.objectAdmin",
    "roles/run.invoker",
  ]
  celery_roles = [
    "roles/cloudsql.client",
    "roles/secretmanager.secretAccessor",
    "roles/storage.objectViewer",
  ]
  cloudbuild_roles = [
    "roles/run.admin",
    "roles/iam.serviceAccountUser",
    "roles/artifactregistry.writer",
    "roles/secretmanager.secretAccessor",
    "roles/cloudsql.client",
  ]
}

resource "google_project_iam_member" "api_roles" {
  for_each = toset(local.api_roles)
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.api.email}"
}

resource "google_project_iam_member" "celery_roles" {
  for_each = toset(local.celery_roles)
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.celery.email}"
}

resource "google_project_iam_member" "cloudbuild_roles" {
  for_each = toset(local.cloudbuild_roles)
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.cloudbuild.email}"
}

# Odoo VM reads secrets (DB password, master password)
resource "google_project_iam_member" "odoo_secrets" {
  project = var.project_id
  role    = "roles/secretmanager.secretAccessor"
  member  = "serviceAccount:${google_service_account.odoo.email}"
}
