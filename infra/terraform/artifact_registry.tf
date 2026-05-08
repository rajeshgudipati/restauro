# ── Artifact Registry — Docker image storage ──────────────────────────────────

resource "google_artifact_registry_repository" "restauro" {
  repository_id = "restauro"
  format        = "DOCKER"
  location      = var.region
  description   = "Restauro application Docker images"

  depends_on = [google_project_service.apis]
}

locals {
  registry_base = "${var.region}-docker.pkg.dev/${var.project_id}/restauro"
  api_image     = "${local.registry_base}/api"
  web_image     = "${local.registry_base}/web"
  celery_image  = "${local.registry_base}/api"  # same image, different CMD
}
