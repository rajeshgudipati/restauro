# ── Cloud Run — FastAPI (API service) ────────────────────────────────────────

locals {
  db_url = (
    "postgresql://restauro_app:$(RESTAURO_DB_PASSWORD)@"
    "${google_sql_database_instance.main.private_ip_address}"
    ":5432/restauro_${var.environment}"
  )
  redis_url = "redis://${google_redis_instance.main.host}:6379/0"
}

resource "google_cloud_run_v2_service" "api" {
  name     = "restauro-api-${var.environment}"
  location = var.region

  template {
    service_account = google_service_account.api.email

    scaling {
      min_instance_count = var.api_min_instances
      max_instance_count = var.api_max_instances
    }

    vpc_access {
      connector = google_vpc_access_connector.connector.id
      egress    = "PRIVATE_RANGES_ONLY"
    }

    containers {
      image = "${local.api_image}:latest"

      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
        cpu_idle = true  # only allocate CPU during request processing
      }

      # Non-sensitive config
      env {
        name  = "ENVIRONMENT"
        value = var.environment
      }
      env {
        name  = "ODOO_URL"
        value = "http://${google_compute_instance.odoo.network_interface[0].network_ip}:8069"
      }
      env {
        name  = "ODOO_DB"
        value = "restauro_${var.environment}"
      }
      env {
        name  = "GCS_BUCKET"
        value = google_storage_bucket.uploads.name
      }

      # Secrets from Secret Manager (injected as env vars)
      env {
        name = "DATABASE_URL"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.secrets["restauro-db-password-${var.environment}"].secret_id
            version = "latest"
          }
        }
      }
      env {
        name = "JWT_SECRET"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.secrets["restauro-jwt-secret-${var.environment}"].secret_id
            version = "latest"
          }
        }
      }
      env {
        name = "ANTHROPIC_API_KEY"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.secrets["restauro-anthropic-api-key-${var.environment}"].secret_id
            version = "latest"
          }
        }
      }
      env {
        name = "STRIPE_SECRET_KEY"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.secrets["restauro-stripe-secret-key-${var.environment}"].secret_id
            version = "latest"
          }
        }
      }
      env {
        name = "GUSTO_API_KEY"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.secrets["restauro-gusto-api-key-${var.environment}"].secret_id
            version = "latest"
          }
        }
      }
      env {
        name = "PLAID_CLIENT_ID"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.secrets["restauro-plaid-client-id-${var.environment}"].secret_id
            version = "latest"
          }
        }
      }

      # Redis URL constructed from Memorystore IP (not a secret)
      env {
        name  = "REDIS_URL"
        value = local.redis_url
      }

      ports {
        container_port = 8000
      }

      startup_probe {
        http_get {
          path = "/api/health"
        }
        initial_delay_seconds = 5
        period_seconds        = 5
        failure_threshold     = 10
      }

      liveness_probe {
        http_get {
          path = "/api/health"
        }
        period_seconds    = 30
        failure_threshold = 3
      }
    }
  }

  depends_on = [
    google_project_service.apis,
    google_vpc_access_connector.connector,
    google_sql_database_instance.main,
    google_redis_instance.main,
  ]
}

# Allow public (unauthenticated) access to the API
resource "google_cloud_run_v2_service_iam_member" "api_public" {
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.api.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}

# ── Cloud Run — Celery Worker ─────────────────────────────────────────────────

resource "google_cloud_run_v2_service" "celery" {
  name     = "restauro-celery-${var.environment}"
  location = var.region

  template {
    service_account = google_service_account.celery.email

    scaling {
      min_instance_count = var.celery_min_instances
      max_instance_count = 3
    }

    vpc_access {
      connector = google_vpc_access_connector.connector.id
      egress    = "PRIVATE_RANGES_ONLY"
    }

    containers {
      image   = "${local.celery_image}:latest"
      command = ["celery"]
      args    = ["-A", "restauro_api.celery_app", "worker",
                 "--loglevel=info", "-Q", "default,ai_agents",
                 "--concurrency=2"]

      resources {
        limits = {
          cpu    = "2"
          memory = "1Gi"
        }
        cpu_idle = false  # Celery always needs CPU
      }

      env {
        name  = "ENVIRONMENT"
        value = var.environment
      }
      env {
        name  = "REDIS_URL"
        value = local.redis_url
      }
      env {
        name  = "GCS_BUCKET"
        value = google_storage_bucket.uploads.name
      }
      env {
        name = "DATABASE_URL"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.secrets["restauro-db-password-${var.environment}"].secret_id
            version = "latest"
          }
        }
      }
      env {
        name = "ANTHROPIC_API_KEY"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.secrets["restauro-anthropic-api-key-${var.environment}"].secret_id
            version = "latest"
          }
        }
      }
    }
  }

  depends_on = [
    google_project_service.apis,
    google_vpc_access_connector.connector,
    google_sql_database_instance.main,
    google_redis_instance.main,
  ]
}

# ── Cloud Run — Web PWA (React + nginx) ───────────────────────────────────────

resource "google_cloud_run_v2_service" "web" {
  name     = "restauro-web-${var.environment}"
  location = var.region

  template {
    scaling {
      min_instance_count = var.api_min_instances
      max_instance_count = 5
    }

    containers {
      image = "${local.web_image}:latest"

      resources {
        limits = {
          cpu    = "0.5"
          memory = "128Mi"
        }
        cpu_idle = true
      }

      env {
        name  = "VITE_API_URL"
        value = "https://${google_cloud_run_v2_service.api.uri}"
      }

      ports {
        container_port = 80
      }
    }
  }

  depends_on = [google_project_service.apis]
}

resource "google_cloud_run_v2_service_iam_member" "web_public" {
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.web.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}
