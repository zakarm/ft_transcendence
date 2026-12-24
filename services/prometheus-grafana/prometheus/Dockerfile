FROM alpine:latest AS builder

RUN apk add --no-cache openssl

RUN mkdir -p /etc/prometheus/certs

RUN openssl req -new -newkey rsa:2048 -days 365 -nodes -x509 \
    -subj "/C=MA/ST=1337/L=1337/O=1337/CN=localhost" \
    -keyout /etc/prometheus/certs/server.key -out /etc/prometheus/certs/server.crt

RUN chmod 666 /etc/prometheus/certs/*

FROM prom/prometheus:v3.17.0

COPY --from=builder /etc/prometheus/certs /etc/prometheus/certs

COPY prometheus.yml /etc/prometheus/prometheus.yml
COPY alert_rules.yml /etc/prometheus/alert_rules.yml

# Vault writes web.yml, because it holds the hash of the password
CMD ["--config.file=/etc/prometheus/prometheus.yml", \
     "--storage.tsdb.retention.time=15d", \
     "--web.listen-address=:9090", \
     "--web.external-url=https://localhost", \
     "--web.config.file=/run/secrets/web.yml"]
