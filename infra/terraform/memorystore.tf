# ── Memorystore — Redis 7 (Celery broker + result backend) ───────────────────

resource "google_redis_instance" "main" {
  name           = "restauro-redis-${var.environment}"
  memory_size_gb = var.environment == "prod" ? 2 : 1
  tier           = var.environment == "prod" ? "STANDARD_HA" : "BASIC"
  redis_version  = "REDIS_7_0"
  region         = var.region

  authorized_network = google_compute_network.restauro.id
  connect_mode       = "PRIVATE_SERVICE_ACCESS"

  redis_configs = {
    maxmemory-policy = "allkeys-lru"
  }

  depends_on = [google_project_service.apis, google_compute_network.restauro]
}
