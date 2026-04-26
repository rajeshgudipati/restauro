FROM odoo:17.0

USER root

RUN apt-get update \
    && apt-get install -y --no-install-recommends gettext-base \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir phonenumbers

# Config is a template; the custom entrypoint renders it at container start.
COPY config/odoo.conf /etc/odoo/odoo.conf.template
COPY docker-entrypoint.sh /docker-entrypoint-custom.sh
RUN chmod +x /docker-entrypoint-custom.sh

USER odoo
ENTRYPOINT ["/docker-entrypoint-custom.sh"]
CMD ["odoo"]
