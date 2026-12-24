# Nginx with ModSecurity and the OWASP Core Rule Set. The date is part of the tag, so the rules only
# change when this line does.
FROM owasp/modsecurity-crs:4.32.0-nginx-202612220412

# How strict the firewall is. docs/security.md explains the values.
ENV BLOCKING_PARANOIA=2 \
    DETECTION_PARANOIA=2 \
    ANOMALY_INBOUND=5 \
    ANOMALY_OUTBOUND=4 \
    ALLOWED_METHODS="GET HEAD POST PUT PATCH DELETE OPTIONS" \
    ALLOWED_REQUEST_CONTENT_TYPE="|application/json| |application/x-www-form-urlencoded| |multipart/form-data|" \
    MODSEC_REQ_BODY_LIMIT=15728640 \
    MODSEC_REQ_BODY_NOFILES_LIMIT=15728640 \
    MODSEC_REQ_BODY_JSON_DEPTH_LIMIT=16 \
    MODSEC_AUDIT_LOG_PARTS=AHZ \
    MODSEC_AUDIT_LOG_RELEVANT_STATUS="^$"

COPY nginx.conf /etc/nginx/templates/nginx.conf.template
COPY proxy.conf /etc/nginx/templates/includes/proxy.conf.template
COPY api.conf /etc/nginx/templates/includes/api.conf.template
COPY services.conf /etc/nginx/templates/includes/services.conf.template
COPY rules/before.conf /opt/owasp-crs/rules/REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf
COPY rules/after.conf /opt/owasp-crs/rules/RESPONSE-999-EXCLUSION-RULES-AFTER-CRS.conf
COPY blocked.html unavailable.html /usr/share/nginx/html/

HEALTHCHECK --interval=10s --timeout=5s CMD curl -fsSk https://localhost:8443/healthz || exit 1
