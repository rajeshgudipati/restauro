output "api_url" {
  description = "FastAPI Cloud Run service URL"
  value       = google_cloud_run_v2_service.api.uri
}

output "web_url" {
  description = "React PWA Cloud Run service URL"
  value       = google_cloud_run_v2_service.web.uri
}

output "db_private_ip" {
  description = "Cloud SQL private IP (use via VPC connector or Cloud SQL proxy)"
  value       = google_sql_database_instance.main.private_ip_address
  sensitive   = true
}

output "redis_host" {
  description = "Memorystore Redis host"
  value       = google_redis_instance.main.host
  sensitive   = true
}

output "uploads_bucket" {
  description = "GCS bucket name for file uploads"
  value       = google_storage_bucket.uploads.name
}

output "registry_base" {
  description = "Artifact Registry base URL for Docker images"
  value       = local.registry_base
}

output "odoo_internal_ip" {
  description = "Odoo VM internal IP (reach via IAP tunnel: gcloud compute ssh)"
  value       = google_compute_instance.odoo.network_interface[0].network_ip
}
