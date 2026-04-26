#!/bin/bash
set -e
# Render the config template so ODOO_MASTER_PASSWORD is injected at container start.
envsubst '${ODOO_MASTER_PASSWORD}' \
    < /etc/odoo/odoo.conf.template \
    > /etc/odoo/odoo.conf
exec /entrypoint.sh "$@"
