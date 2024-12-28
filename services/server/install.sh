#!/bin/bash
# Put the whole stack on a new Ubuntu or Debian server, as root. docs/hosting.md explains how.
#
#   curl -fsSL https://raw.githubusercontent.com/ael-mouz/ft_transcendence/master/services/server/install.sh | bash
#
# SITE_DOMAIN is the address of the site. Without it, the server gets one made from its IP address.
# Run it again to update to the newest version. Players, scores and passwords stay.
set -euo pipefail

repository=${REPOSITORY:-https://github.com/ael-mouz/ft_transcendence.git}
folder=/opt/ft_transcendence
# Not set while a server starts for the first time. The database is in this folder.
export HOME=/root

[ "$(id -u)" = 0 ] || { echo "Run this as root" >&2; exit 1; }
memory=$(awk '/^MemTotal/ { print int($2 / 1024) }' /proc/meminfo)
[ "$memory" -ge 7000 ] || { echo "The stack needs 8 GB of memory, and this server has $memory MB" >&2; exit 1; }

echo "== Programs"
export DEBIAN_FRONTEND=noninteractive
apt-get -o DPkg::Lock::Timeout=300 update -q
apt-get -o DPkg::Lock::Timeout=300 install -qy ca-certificates curl git make
command -v docker >/dev/null || curl -fsSL https://get.docker.com | sh

# Building the images needs more memory than running them
if [ -z "$(swapon --show)" ]; then
    fallocate -l 4G /swapfile
    chmod 600 /swapfile
    mkswap /swapfile >/dev/null
    swapon /swapfile
    echo '/swapfile none swap sw 0 0' >>/etc/fstab
fi

echo "== Project"
if [ -d "$folder/.git" ]; then
    git -C "$folder" pull --ff-only
else
    git clone "$repository" "$folder"
fi
cd "$folder"

if [ -f .env ]; then
    SITE_DOMAIN=$(sed -n 's/^SITE_DOMAIN=//p' .env)
elif [ -z "${SITE_DOMAIN:-}" ]; then
    address=$(curl -4fsS https://checkip.amazonaws.com)
    SITE_DOMAIN=${address//./-}.sslip.io
fi
export SITE_DOMAIN
services/server/settings.sh "$SITE_DOMAIN"

echo "== Images, then containers"
make build
make up

echo "== Waiting for the site"
for _ in $(seq 60); do
    if curl -fsS -o /dev/null "https://$SITE_DOMAIN/api/health" 2>/dev/null; then
        echo "The site is ready: https://$SITE_DOMAIN"
        exit 0
    fi
    sleep 5
done
echo "The containers run, but https://$SITE_DOMAIN does not answer yet." >&2
echo "Check that ports 80 and 443 are open at your hosting provider, then: docker logs caddy" >&2
exit 1
