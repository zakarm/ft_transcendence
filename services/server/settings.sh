#!/bin/bash
# Write the two .env files for a public address: settings.sh my-pong.duckdns.org
# An .env that exists stays as it is.
set -euo pipefail
cd "$(dirname "$0")/../.."
domain=$1

setting() { # name, value, file
    sed -i "s|^$1=.*|$1=$2|" "$3"
}

if [ ! -f .env ]; then
    cp .env.example .env.new
    chmod 600 .env.new
    while read -r name value; do
        setting "$name" "$value" .env.new
    done <<END
SITE_DOMAIN ${SITE_DOMAIN:-}
HOST_IP $domain
FRONTEND_HOST https://$domain
POSTGRES_HOST data-base
POSTGRES_PORT 5432
POSTGRES_DB transcendence
POSTGRES_USER transcendence
DJANGO_SETTINGS_MODULE ft_transcendence.settings
DJANGO_SUPERUSER_USERNAME admin
DJANGO_SUPERUSER_EMAIL admin@example.com
FORTYTWO_REDIRECT_URI https://$domain/api/social/42/callback
GOOGLE_REDIRECT_URI https://$domain/api/social/google/callback
GITHUB_REDIRECT_URI https://$domain/api/social/github/callback
GF_SECURITY_ADMIN_USER admin
GF_SERVER_HTTP_PORT 3002
GF_SERVER_PROTOCOL https
GF_SERVER_CERT_FILE /etc/grafana/certs/server.crt
GF_SERVER_CERT_KEY /etc/grafana/certs/server.key
MEM_LIMIT 2g
REDIS_ADDR redis://redis:6379
END
    mv .env.new .env
fi

[ -f app/front-end/.env ] || cp app/front-end/.env.example app/front-end/.env
setting NEXT_PUBLIC_BACKEND_HOST "https://$domain" app/front-end/.env
setting NEXT_PUBLIC_BACKEND_WS_HOST "wss://$domain" app/front-end/.env
