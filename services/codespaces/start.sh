#!/bin/bash
# Runs every time a codespace starts: starts the containers and waits until they answer
set -euo pipefail
cd "$(dirname "$0")/../.."

# Docker starts at the same time as this script
until docker info >/dev/null 2>&1; do
    sleep 2
done

make up
# With "always", Docker itself starts every container at once when the codespace starts again. That is too
# much for its disk, and some don't come back. This way, the line above starts them in their order.
docker ps -q | xargs docker update --restart no >/dev/null

# Kibana is the slowest
for _ in $(seq 120); do
    if curl -fsS --fail-early -m 5 http://localhost:8000/api/health http://localhost:8001/api/health \
        http://localhost:8002/api/status >/dev/null 2>&1; then
        echo "Everything is ready: https://$CODESPACE_NAME-8000.$GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN"
        exit 0
    fi
    sleep 5
done
echo "The containers run, but the game, Grafana or Kibana does not answer yet. See: docker ps" >&2
exit 1
