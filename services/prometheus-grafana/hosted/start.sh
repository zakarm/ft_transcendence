#!/bin/sh
# Start Prometheus and the exporters on private ports, then Grafana on the public one.
set -e

scheme=${BACKEND_URL%%://*}
host=${BACKEND_URL#*://}
mkdir -p /tmp/prometheus
sed "s|BACKEND_SCHEME|$scheme|; s|BACKEND_HOST|${host%/}|" /etc/prometheus/prometheus.yml > /tmp/prometheus/prometheus.yml
cp /etc/prometheus/alert_rules.yml /tmp/prometheus/
printf %s "$METRICS_TOKEN" > /tmp/metrics_token

DATA_SOURCE_URI="$POSTGRES_HOST/$POSTGRES_DB?sslmode=${POSTGRES_SSLMODE:-require}" \
DATA_SOURCE_USER="$POSTGRES_USER" DATA_SOURCE_PASS="$POSTGRES_PASSWORD" \
    postgres_exporter --web.listen-address=127.0.0.1:9187 --log.level=warn &

redis_exporter -web.listen-address 127.0.0.1:9121 &

GOMEMLIMIT=80MiB prometheus --config.file=/tmp/prometheus/prometheus.yml \
    --storage.tsdb.path=/tmp/prometheus/data --storage.tsdb.retention.time=1d \
    --web.listen-address=127.0.0.1:9090 --log.level=warn &

export GF_SERVER_HTTP_PORT="${PORT:-3000}" GF_SERVER_ROOT_URL="${RENDER_EXTERNAL_URL:-http://localhost:${PORT:-3000}}"
exec /run.sh
