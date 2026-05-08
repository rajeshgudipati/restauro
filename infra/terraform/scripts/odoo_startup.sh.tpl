#!/bin/bash
# Odoo 17 startup script — runs once on first boot via GCE metadata
set -euo pipefail

PROJECT_ID="${project_id}"
ENVIRONMENT="${environment}"
DB_HOST="${db_host}"
DB_NAME="${db_name}"
DB_USER="${db_user}"

# Fetch secrets from Secret Manager
DB_PASSWORD=$(gcloud secrets versions access latest \
  --secret="restauro-db-password-$ENVIRONMENT" --project="$PROJECT_ID")
ODOO_MASTER_PASSWORD=$(gcloud secrets versions access latest \
  --secret="restauro-odoo-master-password-$ENVIRONMENT" --project="$PROJECT_ID")

# Mount persistent disk for filestore
DISK_DEVICE="/dev/disk/by-id/google-odoo-filestore"
MOUNT_POINT="/var/lib/odoo"
if ! mountpoint -q "$MOUNT_POINT"; then
  if ! blkid "$DISK_DEVICE"; then
    mkfs.ext4 -m 0 -E lazy_itable_init=0,lazy_journal_init=0,discard "$DISK_DEVICE"
  fi
  mkdir -p "$MOUNT_POINT"
  mount -o discard,defaults "$DISK_DEVICE" "$MOUNT_POINT"
  echo "$DISK_DEVICE $MOUNT_POINT ext4 discard,defaults 0 2" >> /etc/fstab
fi

# Install Odoo 17 if not already installed
if ! command -v odoo &>/dev/null; then
  apt-get update -qq
  apt-get install -y -qq wget gnupg2 lsb-release
  wget -qO - https://nightly.odoo.com/odoo.key | apt-key add -
  echo "deb http://nightly.odoo.com/17.0/nightly/deb/ ./" > /etc/apt/sources.list.d/odoo.list
  apt-get update -qq
  apt-get install -y -qq odoo postgresql-client

  # Install Python deps for custom addons
  pip3 install -q anthropic psycopg2-binary
fi

# Write Odoo config
cat > /etc/odoo/odoo.conf << ODOO_CONF
[options]
addons_path = /usr/lib/python3/dist-packages/odoo/addons,/mnt/extra-addons
admin_passwd = $ODOO_MASTER_PASSWORD
db_host = $DB_HOST
db_port = 5432
db_user = $DB_USER
db_password = $DB_PASSWORD
db_name = $DB_NAME
data_dir = $MOUNT_POINT
longpolling_port = 8072
workers = 4
max_cron_threads = 2
proxy_mode = True
log_level = warn
ODOO_CONF

# Copy custom addons from Cloud Storage (deployed by CI)
gsutil -m rsync -r "gs://$PROJECT_ID-restauro-uploads-$ENVIRONMENT/odoo-addons/" \
  /mnt/extra-addons/ || true

# Start / restart Odoo
systemctl enable odoo
systemctl restart odoo

# Install / upgrade restauro_core module
sleep 15  # wait for Odoo to be ready
odoo --stop-after-init -d "$DB_NAME" -i restauro_core \
  --db_host="$DB_HOST" --db_user="$DB_USER" --db_password="$DB_PASSWORD" \
  2>/dev/null || \
odoo --stop-after-init -d "$DB_NAME" -u restauro_core \
  --db_host="$DB_HOST" --db_user="$DB_USER" --db_password="$DB_PASSWORD"

echo "Odoo startup complete"
