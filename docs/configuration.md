# Configuration

[← Back to the README](../README.md)

The stack reads two files. Neither may be committed.

| File | Created from | Used by |
| --- | --- | --- |
| `.env` | `.env.example` | Docker Compose |
| `app/front-end/.env` | `app/front-end/.env.example` | Next.js, at build time |

The values below suit a local run on `https://localhost`. Replace every `<placeholder>` with your own value.

## `.env`

Variables marked with 🔒 are secrets. Write them in `.env` like the others: the next `make up` moves them into Vault and empties their lines. Passwords, `DJANGO_SECRET_KEY` and `BLOCKCHAIN_PRIVATE_KEY` can also stay empty, and then get a random value. The [security guide](security.md#vault) shows how to read and change them later.

### Database

| Variable | Local value |
| --- | --- |
| `POSTGRES_VERSION` | `17` (the major version of the database) |
| `POSTGRES_HOST` | `data-base` |
| `POSTGRES_PORT` | `5432` |
| `POSTGRES_DB` | `<database name>` |
| `POSTGRES_USER` | `<user>`, who prepares the database. The services of the back end have their own users. |
| 🔒 `POSTGRES_PASSWORD` | `<password>` |

### Django

| Variable | Local value |
| --- | --- |
| `DJANGO_SETTINGS_MODULE` | `ft_transcendence.settings` |
| 🔒 `DJANGO_SECRET_KEY` | `<long random string>` |
| `DJANGO_SUPERUSER_USERNAME` | `<admin username>` |
| `DJANGO_SUPERUSER_EMAIL` | `<admin email>` |
| 🔒 `DJANGO_SUPERUSER_PASSWORD` | `<admin password>` |
| `HOST_IP` | `localhost` |
| `SITE_DOMAIN` | Empty. On a [public server](hosting.md), its address without `https://`. |
| `FRONTEND_HOST` | `https://localhost` |
| `MATCH_LIMIT` | Optional. New practice matches are refused while this many matches run. Default `10`, which suits a tenth of a processor. |
| `GUEST_LIMIT` | Optional. How many visitors without an account can play at once. They also wait while half of `MATCH_LIMIT` is running. Default `3`, and `0` turns guest matches off. |

### OAuth

The `_CLIENT_SECRET` values are secrets 🔒. Email sign-in works without these. To enable a provider, register an application with it and use the matching redirect address.

| Provider | Variables | Redirect address |
| --- | --- | --- |
| [42](https://profile.intra.42.fr/oauth/applications) | `FORTYTWO_CLIENT_ID`, `FORTYTWO_CLIENT_SECRET`, `FORTYTWO_REDIRECT_URI` | `https://localhost/api/social/42/callback` |
| [Google](https://console.cloud.google.com/apis/credentials) | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` | `https://localhost/api/social/google/callback` |
| [GitHub](https://github.com/settings/developers) | `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, `GITHUB_REDIRECT_URI` | `https://localhost/api/social/github/callback` |

The sign-in page shows the three buttons. The button of a provider is disabled until its three variables are set and the back end has restarted.

The first OAuth sign-in creates an account for that email address. If one already exists, it signs in to it.

### Blockchain

| Variable | Local value |
| --- | --- |
| `BLOCKCHAIN_RPC_URL` | `http://blockchain:8545` (the test chain that Docker Compose starts) |
| 🔒 `BLOCKCHAIN_PRIVATE_KEY` | Empty for a new key, or your own: `0x` and 64 hexadecimal digits |

The key is that of the wallet that signs the scores. On the local chain, the server gives a new wallet test ether by itself. On a hosted copy without a key, scores stay in the database only and the results page shows no proof.

To use a public test network, set the address of one of its nodes, for example for Sepolia or Hoodi, and the key of a wallet that got test ether from a faucet. Use a wallet made for this purpose only, never one that holds real money. Test networks are shut down after some years. When you move to another one, all tournaments are recorded there again.

### Monitoring

| Variable | Local value |
| --- | --- |
| `GF_SECURITY_ADMIN_USER` | `<Grafana user>` |
| 🔒 `GF_SECURITY_ADMIN_PASSWORD` | `<Grafana password>` |
| `GF_SERVER_PROTOCOL` | `https` |
| `GF_SERVER_HTTP_PORT` | `3002` |
| `GF_SERVER_CERT_FILE` | `/etc/grafana/certs/server.crt` |
| `GF_SERVER_CERT_KEY` | `/etc/grafana/certs/server.key` |
| 🔒 `PROMETHEUS_PASSWORD` | `<password>` (the user is `prometheus`) |
| `REDIS_ADDR` | `redis://redis:6379` |

### Alert emails

`SMTP_TO`, `SMTP_FROM`, `SMTP_SMARTHOST` (`host:port`), `SMTP_AUTH_USERNAME`, `SMTP_AUTH_IDENTITY` and 🔒 `SMTP_AUTH_PASSWORD` are the settings of the mail account that sends alerts. Leave them empty to run without emails; alerts then only show in Prometheus. All but the password are read while the image is built.

### Pictures

🔒 `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY` and `CLOUDINARY_API_SECRET` are needed only for avatar uploads, which use the upload preset named `ml_default`.

### Logging

| Variable | Local value |
| --- | --- |
| 🔒 `ELASTIC_PASSWORD` | `<password>` (the user is `elastic`) |
| 🔒 `KIBANA_PASSWORD` | `<password>` (used internally by Kibana) |
| `MEM_LIMIT` | `2g` (applied to Elasticsearch and to Kibana) |

At every start, the `setup` container applies the files in [`services/elk/tools/logs`](../services/elk/tools/logs):

| Rule | Value | File |
| --- | --- | --- |
| Logs can be searched for | 7 days, then deleted | `retention.json` |
| Copies in the archive are kept for | 30 days | `archive.json` |
| Copies are made | every 4 hours | `archive.json` |

Logs are only deleted once a copy is in the archive, which is the `logsarchive` volume. The same container adds the **ft_transcendence logs** dashboard to Kibana at `https://localhost:5601`. It replaces that dashboard at every start, so clone it before you change it.

## `app/front-end/.env`

| Variable | Local value |
| --- | --- |
| `NEXT_PUBLIC_BACKEND_HOST` | `https://localhost` |
| `NEXT_PUBLIC_BACKEND_WS_HOST` | `wss://localhost` |

The Cloudinary variables of this file are for running Next.js without Docker. Under Docker Compose, put them in the root `.env`, because this file ends up inside the image.

Next.js reads this file while the image is built, so rebuild with `make build` after changing it.

### Hosted front end

When the front end is hosted apart from the back end, set `BACKEND_ORIGIN` to the public address of the Django server, for example `https://my-api.example.com`. It replaces `NEXT_PUBLIC_BACKEND_HOST` and `NEXT_PUBLIC_BACKEND_WS_HOST`: API calls go through `/backend` on the front end's own domain, and WebSockets connect to the back end directly. Set it before building, and leave it empty for a local run with Docker Compose.

The live demo runs on [Render](https://render.com). [`render.yaml`](../render.yaml) describes the back end, Redis and Grafana. The front end is a separate Node service created by hand with these settings:

| Setting | Value |
| --- | --- |
| Root directory | `app/front-end` |
| Build command | `npm ci --include=dev && npm run build` |
| Start command | `npm run start` |
| Environment | `BACKEND_ORIGIN` set to the address of the back-end service |

### Monitoring on Render

The `ft-transcendence-grafana` service runs Grafana, Prometheus and the Postgres and Redis exporters in one container, built from [`services/prometheus-grafana/hosted`](../services/prometheus-grafana/hosted). Only Grafana is public. Sign in as `admin` with the `GF_SECURITY_ADMIN_PASSWORD` value from the service's Environment page.

Prometheus reads the back end's `/metrics` page with the `METRICS_TOKEN` that Render generates. On the free plan, the service sleeps when nobody has it open and starts with an empty history. cAdvisor, Alertmanager and the ELK stack are not part of this setup.

## Stored data

PostgreSQL data lives in `~/Desktop/data` on the host. The local blockchain, Grafana, Prometheus, Alertmanager and the ELK stack use Docker volumes. `make clean` and `make re` delete all of it. They keep the secrets in Vault, which only `make remove-secrets` deletes.

A PostgreSQL server only reads data written by its own major version. If the `data-base` container reports `database files are incompatible with server`, set `POSTGRES_VERSION` in `.env` to the version named in that message and run `make build`.
