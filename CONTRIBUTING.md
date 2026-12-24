# Contributing

[← Back to the README](README.md)

## Set up

Follow [Getting started](README.md#getting-started) to run the whole stack. `make data-generator` adds sample players and matches.

After a change to the Python code, run `docker compose restart accounts social games statistics`. After a change to the front end, run `docker compose up -d --build front-end`.

## Make a change

1. Create a branch from `master` with a name that says what it does, such as `feat/air-hockey`, `fix/chat-errors` or `docs/hosting-guide`.
2. Write commits that complete the sentence "This change will...", such as "Keep long names inside their banner".
3. Open a pull request into `master`. Merging it also updates the live demo.

## Checks

GitHub runs these for every pull request. To run them yourself first:

| Part | In the folder | Command |
| --- | --- | --- |
| Front end | `app/front-end` | `npm ci && npm run tsc && npm run check-text` |
| Back end | `app/back-end` | `python manage.py test --parallel auto` |
| Terminal game | `app/terminal` | `python -m unittest` |
| Firewall | the root, with the stack running | `python3 services/nginx/tests/check_firewall.py` |

The back-end tests need `tools/configs/requirements.txt` and `requirements-tests.txt`, and a PostgreSQL server. [`back-end-tests.yml`](.github/workflows/back-end-tests.yml) shows the settings.

## Conventions

- **Text** that players read is in `app/front-end/src/text`, in English, French and Arabic. `npm run check-text` finds what is missing.
- **Looks** come from the [theme](docs/theme.md). A new screen should need very little CSS of its own.
- **Tables** belong to one back-end service. The [architecture guide](docs/architecture.md#the-four-services) explains how services ask each other for data.
- **Secrets** never go into a file of the repository. The [security guide](docs/security.md#vault) explains where they are.
