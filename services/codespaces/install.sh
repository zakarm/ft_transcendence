#!/bin/bash
# Runs once, when a codespace is created: writes the settings and builds the images
set -euo pipefail
cd "$(dirname "$0")/../.."

sudo apt-get update -q
sudo apt-get install -qy make
services/server/settings.sh "$CODESPACE_NAME-8000.$GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN"
make build
