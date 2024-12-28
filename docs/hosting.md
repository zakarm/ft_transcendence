# Hosting the whole stack

[← Back to the README](../README.md)

This guide puts every service of Docker Compose on one public server: the game, the firewall, Vault, the four back-end services, the blockchain, monitoring and the logs. The [live demo](configuration.md#hosted-front-end) on Render is separate, and has its own database.

## What it needs

| | |
| --- | --- |
| System | Ubuntu or Debian, on an Intel, AMD or ARM processor |
| Memory | 8 GB or more. The stack uses about 5 GB. |
| Disk | 50 GB |
| Open ports | 80 and 443 |

A free [Oracle Cloud](https://www.oracle.com/cloud/free/) server with 2 processors and 12 GB of memory fits.

## Address

The certificates need a name, not only an IP address. A free one from [DuckDNS](https://www.duckdns.org) works, for example `my-pong.duckdns.org`. Point it at the public IP address of the server.

Without a name, the installer uses one made from the IP address, such as `203-0-113-7.sslip.io`. Everybody who uses sslip.io shares one weekly limit of certificates, so getting one can take longer.

## Install

Run this as root on a new server, with your own address. You can also paste it into the field for a start-up script, called cloud-init or user data, when you create the server.

```bash
#!/bin/bash
export SITE_DOMAIN=my-pong.duckdns.org
curl -fsSL https://raw.githubusercontent.com/ael-mouz/ft_transcendence/master/services/server/install.sh | bash
```

[`install.sh`](../services/server/install.sh) installs Docker, downloads the project to `/opt/ft_transcendence`, writes the two `.env` files, builds the images and starts everything. As a start-up script, its messages are in `/var/log/cloud-init-output.log`.

| Service | Address | Sign in as |
| --- | --- | --- |
| Game | `https://<address>` | |
| Django admin | `https://<address>/admin/` | `admin`, `DJANGO_SUPERUSER_PASSWORD` |
| Grafana | `https://grafana.<address>` | `admin`, `GF_SECURITY_ADMIN_PASSWORD` |
| Kibana | `https://kibana.<address>` | `elastic`, `ELASTIC_PASSWORD` |

The passwords are random and in Vault. To read one, on the server:

```bash
cd /opt/ft_transcendence
sudo make secret-show name=GF_SECURITY_ADMIN_PASSWORD
```

Prometheus and Elasticsearch only answer on the server itself.

## How it differs from a local run

`SITE_DOMAIN` in `.env` makes the Makefile add [`docker-compose.server.yml`](../docker-compose.server.yml). It puts [Caddy](https://caddyserver.com) in front, which gets and renews the certificates. The game still passes through the firewall in Nginx. Grafana and Kibana don't, so only their own sign-in protects them. To keep them private, delete their blocks in [`Caddyfile`](../services/caddy/Caddyfile) and run `sudo make restart`.

## Update

Run the installer again. It downloads the newest version, builds it and restarts what changed. Players, scores and passwords stay. Everything also starts by itself after the server restarts.

## Sign-in with 42, Google and GitHub

Register `https://<address>/api/social/42/callback`, or the same with `google` or `github`, with the provider. Then write its `_CLIENT_ID` and `_CLIENT_SECRET` in `/opt/ft_transcendence/.env` and run `sudo make up`. The secret moves into Vault.

## Without a server: GitHub Codespaces

A codespace is a computer at GitHub that runs only while you use it. It fits a demo or a test, not a site that stays online. The free hours of a GitHub account pay for it.

1. On the page of the repository, choose **Code**, **Codespaces**, then **New with options**, and create one with 4 cores. The stack needs the 16 GB of memory that come with them.
2. The first start builds every image, which takes a while. Later starts don't.
3. Open the **Ports** tab, and the address next to the service:

| Port | Service | Sign in |
| --- | --- | --- |
| 8000 | Game | |
| 8001 | Grafana | `admin`, `GF_SECURITY_ADMIN_PASSWORD` |
| 8002 | Kibana | `elastic`, `ELASTIC_PASSWORD` |
| 8003 | Prometheus | `prometheus`, `PROMETHEUS_PASSWORD` |
| 8004 | Alertmanager | |
| 8005 | cAdvisor | |

Only you can open these addresses. To play with somebody else, right-click port 8000 and set **Port Visibility** to **Public**. Keep the other ports private: Alertmanager and cAdvisor have no password. Read a password with `make secret-show name=ELASTIC_PASSWORD`.

The other services have no page of their own. To see them work:

| Service | Look at |
| --- | --- |
| The four back-end services | **Status**, **Target health** in Prometheus. Their API is at `/api/schema/swagger/` in the game, and Django's admin at `/admin/`. |
| Firewall | Open the game with `/?q=<script>alert(1)</script>` at the end of the address. The dashboard in Kibana lists what was blocked. |
| Vault | `make secrets` |
| Blockchain | `docker exec games python manage.py tournament_scores`, after a tournament |
| PostgreSQL, Redis | Their dashboards in Grafana |
| Elasticsearch, Logstash, Filebeat | The logs in Kibana |

It stops by itself after 30 minutes without use. Stop it earlier on [github.com/codespaces](https://github.com/codespaces) to save free hours. Players and scores stay until you delete the codespace.

[`devcontainer.json`](../.devcontainer/devcontainer.json) describes the computer. [`docker-compose.codespaces.yml`](../docker-compose.codespaces.yml) puts Caddy in front of the services, and GitHub adds the certificates.
