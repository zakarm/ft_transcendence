# Security

[← Back to the README](../README.md)

This guide covers the firewall and the vault of the Docker Compose setup, also on [your own server](hosting.md). The live demo on Render has neither: Render stands in front of it and keeps its environment variables.

## Firewall

Every request to `https://localhost` passes through [ModSecurity](https://modsecurity.org) inside Nginx, with the [OWASP Core Rule Set](https://coreruleset.org). A refused request never reaches Django or Next.js.

| Setting | Value | Meaning |
| --- | --- | --- |
| Mode | Blocking | Attacks are refused, not only logged |
| Paranoia level | 2 of 4 | The basic rules, plus stricter ones for sites with accounts |
| Score to refuse a request | 5 | One serious match is enough |
| Methods | GET, HEAD, POST, PUT, PATCH, DELETE, OPTIONS | |
| Content types | JSON and forms | No XML |
| Body size | 1 MB, 15 MB for pictures | |
| Sign-in, sign-up and 2FA | 10 tries at once, then one every 3 seconds per address | Slows down guessing |

The settings are in the [`Dockerfile`](../services/nginx/Dockerfile) and [`nginx.conf`](../services/nginx/nginx.conf). The ports of Grafana, Prometheus, Kibana and Elasticsearch only answer on the computer that runs them, because they are not behind the firewall.

### Exceptions

Some normal requests look like attacks. [`before.conf`](../services/nginx/rules/before.conf) and [`after.conf`](../services/nginx/rules/after.conf) hold the exceptions:

| Exception | Why |
| --- | --- |
| Password fields | A good password can look like code. Django only hashes it. |
| The picture in `/api/upload` | It is Base64. The route checks its type and size. |
| `--` in a player's quote and intro | It is a dash, and SQL's start of a comment |
| The answers of 42, Google and GitHub | Random codes, and Google's addresses |
| The names of Next.js scripts | They hold brackets, such as `[username]` |
| Answers with a 5xx status | Players should see the page that says the game is starting |

All other rules still check these requests.

### WebSockets

The firewall checks the request that opens a WebSocket. ModSecurity can't read the messages that follow, so Django checks those: it accepts only known game actions, limits the length of chat messages, and takes the sender from the sign-in token. React shows messages as text, never as HTML.

### Test it

```bash
python3 services/nginx/tests/check_firewall.py
```

This signs up a player, uses the site normally, then sends attacks, and says which request got the wrong answer. Run it after changing a rule or updating the image. By hand:

```bash
curl -k "https://localhost/?q=<script>alert(1)</script>"   # Blocked
```

### Find out why a request was refused

Open the **ft_transcendence logs** dashboard in Kibana. **What the firewall blocked** counts the reasons and **Suspicious requests** lists each one. `waf.rule_id` in a line is the number of the rule. Without Kibana, `docker logs nginx` has the same lines.

To allow a normal request, add an exception for that one rule, address and field to `before.conf`, and the request to `check_firewall.py`.

## Vault

[HashiCorp Vault](https://www.vaultproject.io) stores the passwords and keys, encrypted. They are not in `.env`, in the images or in the settings that `docker inspect` shows.

```mermaid
flowchart LR
    Env[".env"] -->|"moved once"| Setup["vault-setup"]
    Setup -->|adds what is missing| Vault[("vault")]
    Vault -->|reads| Agent["vault-agent"]
    Agent -->|only its own secrets| Services["accounts, games, data-base, grafana, ..."]
```

| Container | Role |
| --- | --- |
| `vault` | Keeps the secrets. It has no network, only a socket that the other two can use. |
| `vault-setup` | Runs before each start. Creates Vault the first time, moves secrets out of `.env`, creates missing passwords, then ends. |
| `vault-agent` | Can only read. Writes each secret to a file in memory, in the folder of the services that need it. |

A service sees its own secrets in `/run/secrets` and nothing else. For example, the front end can't read a database password, and each service of the back end only has the one of its own database user. [`secrets.conf`](../services/vault/secrets.conf) lists every secret and who gets it. The administrator token is destroyed at the end of the first start, and Vault logs each access without showing values.

### Everyday use

| Command | What it does |
| --- | --- |
| `make secrets` | List the secrets and who gets them, without values |
| `make secret-show name=ELASTIC_PASSWORD` | Show one |
| `make secret-set name=GITHUB_CLIENT_SECRET` | Change one. Run `make restart` afterwards. |
| `make remove-secrets` | Delete Vault and everything in it |

PostgreSQL, Django's admin, Grafana and Elasticsearch store their password at the first start, so `secret-set` refuses these four.

### Coming from an older version

Run `make build`, then `make up`. This also replaces the single `back-end` container with [four services](architecture.md#the-four-services), and the database stays as it is. The values in your `.env` move into Vault, so your data still opens. Keep a copy of `.env` until you have checked that everything works.

If you had Cloudinary keys in `app/front-end/.env`, move them to the root `.env`.

### What it does not protect against

Vault opens itself after a restart with a key in the `vault-keys` volume. Someone who controls Docker on the computer can read that key, and could read the secrets from the containers anyway. To keep the key yourself, copy `unseal-key` out of that volume and delete it there. Vault then waits after each restart until you run `docker exec -it vault vault operator unseal`.
