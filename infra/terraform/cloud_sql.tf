# ── Cloud SQL — PostgreSQL 15 ─────────────────────────────────────────────────

resource "google_sql_database_instance" "main" {
  name             = "restauro-pg-${var.environment}"
  database_version = "POSTGRES_15"
  region           = var.region

  settings {
    tier              = var.db_tier
    availability_type = var.environment == "prod" ? "REGIONAL" : "ZONAL"
    disk_size         = var.environment == "prod" ? 100 : 20
    disk_autoresize   = true

    backup_configuration {
      enabled                        = true
      start_time                     = "03:00"
      point_in_time_recovery_enabled = var.environment == "prod"
      backup_retention_settings {
        retained_backups = var.environment == "prod" ? 30 : 7
      }
    }

    ip_configuration {
      ipv4_enabled    = false  # private IP only
      private_network = google_compute_network.restauro.id
      ssl_mode        = "ENCRYPTED_ONLY"
    }

    maintenance_window {
      day          = 7  # Sunday
      hour         = 4
      update_track = "stable"
    }

    database_flags {
      name  = "max_connections"
      value = var.environment == "prod" ? "200" : "50"
    }
  }

  deletion_protection = var.environment == "prod"
  depends_on          = [google_project_service.apis, google_compute_network.restauro]
}

resource "google_sql_database" "restauro" {
  name     = "restauro_${var.environment}"
  instance = google_sql_database_instance.main.name
}

resource "google_sql_user" "app" {
  name     = "restauro_app"
  instance = google_sql_database_instance.main.name
  password = var.db_password
}

# Odoo needs its own DB user (it manages its own schema)
resource "google_sql_user" "odoo" {
  name     = "odoo"
  instance = google_sql_database_instance.main.name
  password = var.db_password
}
