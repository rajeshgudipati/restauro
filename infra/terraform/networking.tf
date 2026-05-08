# ── VPC ───────────────────────────────────────────────────────────────────────

resource "google_compute_network" "restauro" {
  name                    = "restauro-vpc-${var.environment}"
  auto_create_subnetworks = false
  depends_on              = [google_project_service.apis]
}

resource "google_compute_subnetwork" "main" {
  name                     = "restauro-subnet-${var.environment}"
  ip_cidr_range            = "10.10.0.0/24"
  region                   = var.region
  network                  = google_compute_network.restauro.id
  private_ip_google_access = true
}

# ── Serverless VPC connector (Cloud Run → Cloud SQL / Memorystore) ─────────────

resource "google_vpc_access_connector" "connector" {
  name          = "restauro-connector"
  region        = var.region
  network       = google_compute_network.restauro.name
  ip_cidr_range = "10.8.0.0/28"
  min_instances = 2
  max_instances = 3
  machine_type  = "e2-micro"
  depends_on    = [google_project_service.apis]
}

# ── Firewall: allow internal traffic ──────────────────────────────────────────

resource "google_compute_firewall" "internal" {
  name    = "restauro-allow-internal-${var.environment}"
  network = google_compute_network.restauro.name

  allow {
    protocol = "tcp"
    ports    = ["0-65535"]
  }
  allow {
    protocol = "udp"
    ports    = ["0-65535"]
  }
  allow {
    protocol = "icmp"
  }

  source_ranges = ["10.0.0.0/8"]
}

# ── Firewall: allow SSH to Odoo VM via IAP ────────────────────────────────────

resource "google_compute_firewall" "iap_ssh" {
  name    = "restauro-allow-iap-ssh-${var.environment}"
  network = google_compute_network.restauro.name

  allow {
    protocol = "tcp"
    ports    = ["22"]
  }

  # IAP tunnel source range
  source_ranges = ["35.235.240.0/20"]
  target_tags   = ["odoo-server"]
}

# ── Firewall: allow HTTP(S) to Odoo from load balancer ────────────────────────

resource "google_compute_firewall" "odoo_http" {
  name    = "restauro-odoo-http-${var.environment}"
  network = google_compute_network.restauro.name

  allow {
    protocol = "tcp"
    ports    = ["8069", "8072"]
  }

  source_ranges = ["130.211.0.0/22", "35.191.0.0/16"] # GCP load balancer
  target_tags   = ["odoo-server"]
}

# ── Cloud NAT (outbound internet for private VMs) ─────────────────────────────

resource "google_compute_router" "router" {
  name    = "restauro-router-${var.environment}"
  region  = var.region
  network = google_compute_network.restauro.id
}

resource "google_compute_router_nat" "nat" {
  name                               = "restauro-nat-${var.environment}"
  router                             = google_compute_router.router.name
  region                             = var.region
  nat_ip_allocate_option             = "AUTO_ONLY"
  source_subnetwork_ip_ranges_to_nat = "ALL_SUBNETWORKS_ALL_IP_RANGES"
}
