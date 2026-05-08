variable "project_id" {
  description = "GCP project ID"
  type        = string
}

variable "region" {
  description = "Primary GCP region"
  type        = string
  default     = "us-central1"
}

variable "environment" {
  description = "Deployment environment: dev | staging | prod"
  type        = string
  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod"
  }
}

variable "db_tier" {
  description = "Cloud SQL machine tier"
  type        = string
  default     = "db-f1-micro"  # override to db-custom-2-7680 for prod
}

variable "db_password" {
  description = "Cloud SQL postgres user password (sourced from Secret Manager in CI)"
  type        = string
  sensitive   = true
}

variable "odoo_master_password" {
  description = "Odoo master password"
  type        = string
  sensitive   = true
}

variable "jwt_secret" {
  description = "JWT signing secret"
  type        = string
  sensitive   = true
}

variable "api_min_instances" {
  description = "Cloud Run API minimum instances (0 = scale-to-zero)"
  type        = number
  default     = 0
}

variable "api_max_instances" {
  description = "Cloud Run API maximum instances"
  type        = number
  default     = 10
}

variable "celery_min_instances" {
  description = "Cloud Run Celery worker minimum instances"
  type        = number
  default     = 1
}

variable "odoo_machine_type" {
  description = "Compute Engine machine type for Odoo"
  type        = string
  default     = "e2-standard-2"
}

variable "alert_email" {
  description = "Email for Cloud Monitoring alerts"
  type        = string
  default     = ""
}
