# ── Compute Engine — Odoo 17 server ──────────────────────────────────────────
# Odoo runs on a VM rather than Cloud Run because it needs persistent
# file storage (addons, sessions, filestore) and manages its own Postgres schema.

data "google_compute_image" "ubuntu" {
  family  = "ubuntu-2204-lts"
  project = "ubuntu-os-cloud"
}

resource "google_compute_instance" "odoo" {
  name         = "restauro-odoo-${var.environment}"
  machine_type = var.odoo_machine_type
  zone         = "${var.region}-a"
  tags         = ["odoo-server"]

  service_account {
    email  = google_service_account.odoo.email
    scopes = ["cloud-platform"]
  }

  boot_disk {
    initialize_params {
      image = data.google_compute_image.ubuntu.self_link
      size  = var.environment == "prod" ? 100 : 50
      type  = "pd-ssd"
    }
  }

  # Persistent disk for Odoo filestore
  attached_disk {
    source      = google_compute_disk.odoo_filestore.self_link
    device_name = "odoo-filestore"
    mode        = "READ_WRITE"
  }

  network_interface {
    network    = google_compute_network.restauro.id
    subnetwork = google_compute_subnetwork.main.id
    # No public IP — accessed via IAP tunnel or load balancer
  }

  metadata_startup_script = templatefile("${path.module}/scripts/odoo_startup.sh.tpl", {
    project_id  = var.project_id
    environment = var.environment
    db_host     = google_sql_database_instance.main.private_ip_address
    db_name     = "restauro_${var.environment}"
    db_user     = "odoo"
  })

  depends_on = [
    google_compute_network.restauro,
    google_compute_subnetwork.main,
    google_sql_database_instance.main,
  ]
}

resource "google_compute_disk" "odoo_filestore" {
  name = "restauro-odoo-filestore-${var.environment}"
  type = "pd-ssd"
  zone = "${var.region}-a"
  size = var.environment == "prod" ? 200 : 50
}
