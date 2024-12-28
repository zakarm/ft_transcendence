<p align="center">
  <a href="https://ft-transcendence-pong.onrender.com"><img src="docs/assets/banner.webp" alt="Val Pong, the ft_transcendence project: a Pong match on an ice arena on a laptop, and the play page on a phone" width="100%"></a>
</p>

<p align="center">
  <a href="https://github.com/ael-mouz/ft_transcendence/actions/workflows/front-end.yml"><img alt="Front-end checks" src="https://github.com/ael-mouz/ft_transcendence/actions/workflows/front-end.yml/badge.svg?branch=master"></a>
  <a href="https://github.com/ael-mouz/ft_transcendence/actions/workflows/back-end-tests.yml"><img alt="Back-end tests" src="https://github.com/ael-mouz/ft_transcendence/actions/workflows/back-end-tests.yml/badge.svg?branch=master"></a>
  <a href="https://github.com/ael-mouz/ft_transcendence/actions/workflows/firewall.yml"><img alt="Firewall and Vault" src="https://github.com/ael-mouz/ft_transcendence/actions/workflows/firewall.yml/badge.svg?branch=master"></a>
  <a href="https://github.com/ael-mouz/ft_transcendence/actions/workflows/terminal.yml"><img alt="Terminal game" src="https://github.com/ael-mouz/ft_transcendence/actions/workflows/terminal.yml/badge.svg?branch=master"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/License-MIT-ff4755?style=flat-square"></a>
</p>

<h3 align="center">
  <a href="https://ft-transcendence-pong.onrender.com">Play the live demo</a> ·
  <a href="#getting-started">Run it yourself</a> ·
  <a href="#architecture">See the architecture</a>
</h3>

**Val Pong** is a multiplayer game platform for the browser. Players meet in real-time 3D matches of Pong and air hockey, bring their friends into a party, climb the ranks and play knockout tournaments for eight.

It is our **ft_transcendence**, the final project of the [42](https://42.fr) common core, built by a team of four. The demo runs on free servers that sleep when idle, so the first visit can take a minute or two to load. You can play without an account.

<p align="center">
  <img src="docs/assets/gameplay.webp" alt="A rally on the lava arena, with the ball leaving a trail, power-ups on the table and a shield behind the player" width="100%">
</p>

[Tour](#tour) · [Features](#features) · [Architecture](#architecture) · [Getting started](#getting-started) · [Project structure](#project-structure) · [Documentation](#documentation) · [Team](#team)

## Tour

<table>
  <tr>
    <td width="50%"><img src="docs/assets/screenshots/landing.webp" alt="Landing page with a turning 3D arcade table and the headline First to seven wins" width="100%"><br><sub><b>Landing page</b>, with a match to try at once</sub></td>
    <td width="50%"><img src="docs/assets/screenshots/play.webp" alt="The play page with three games, a free seat and online friends" width="100%"><br><sub><b>Play</b>: pick a game and invite friends</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/assets/screenshots/characters.webp" alt="Choosing one of eight characters, each with an attack" width="100%"><br><sub><b>Eight characters</b>, each with an attack</sub></td>
    <td width="50%"><img src="docs/assets/screenshots/arena-tidegate.webp" alt="A Pong match with a moving gate in the middle of the table" width="100%"><br><sub><b>Five tables</b>, four with a rule of their own</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/assets/screenshots/hockey.webp" alt="An air hockey match above a neon city" width="100%"><br><sub><b>Air hockey</b>, with a rank of its own</sub></td>
    <td width="50%"><img src="docs/assets/screenshots/four.webp" alt="Four players around a square table on lava" width="100%"><br><sub><b>Four players</b>, one side each</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/assets/screenshots/tournaments.webp" alt="Two open tournaments with their seats" width="100%"><br><sub><b>Tournaments</b> for eight</sub></td>
    <td width="50%"><img src="docs/assets/screenshots/rankings.webp" alt="The three best players on a podium and everyone else in a table" width="100%"><br><sub><b>Rankings</b></sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/assets/screenshots/career.webp" alt="A career page with ranks, form, badges and matches" width="100%"><br><sub><b>Career</b>, from Bronze to Master</sub></td>
    <td width="50%"><img src="docs/assets/screenshots/statistics.webp" alt="Win rate over time and by length of the rally" width="100%"><br><sub><b>Statistics</b></sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/assets/screenshots/match.webp" alt="A match report with the lead point by point and key moments" width="100%"><br><sub><b>Match report</b>, point by point</sub></td>
    <td width="50%"><img src="docs/assets/screenshots/friends.webp" alt="The friends page with a chat" width="100%"><br><sub><b>Friends and chat</b></sub></td>
  </tr>
</table>

**On a phone.** Every page and every game works with touch.

<img src="docs/assets/screenshots/phones.webp" alt="Five phones with the landing page, play, a match report, rankings and a chat" width="100%">

**In Arabic, and in a terminal.** The layout turns from right to left, and `make play` opens the same online matches in a terminal window.

<img src="docs/assets/screenshots/arabic.webp" alt="The play page in Arabic, laid out from right to left" width="100%">

<img src="docs/assets/screenshots/terminal.webp" alt="The same match in a terminal, on the left, and in the browser of the opponent" width="100%">

<sub>Pictures show sample data.</sub>

## Features

- **Three games.** Pong for two, Pong for four on a square table, and air hockey. Each is played online or against the computer, and Pong for two also on one keyboard.
- **Arcade or classic.** Arenas that change the rules, power-ups and one attack for each character, or plain Pong.
- **Matches run on the server.** The server moves the ball and keeps the score, never a player's browser. A player who drops has 20 seconds to come back.
- **Parties, friends and chat**, with live presence, invitations and notifications.
- **Tournaments for eight**, with final scores copied to a smart contract that nobody can change.
- **Ranks, badges and statistics**, with a report of each match and a forecast of future scores.
- **For everyone.** Phones and tablets, three languages, high contrast, larger text, screen readers, and tones to follow the ball by ear.
- **Safe accounts.** Sign-in with 42, Google or GitHub, two-factor codes, and tools to download, anonymize or delete personal data.

<details>
<summary><b>Every feature in detail</b></summary>

#### Play

- **A lobby for every match.** Pick a mode, invite up to three friends into your party, and the host takes everybody into the match.
- **Online matches.** The server runs the ball, paddles and score, and streams the state to both players over WebSockets. First to 7 wins.
- **Arcade or classic.** Arcade matches have four arenas that change the rules, five kinds of power-ups, and eight characters with one attack each. Classic is plain Pong.
- **Four at one table.** On a square table everyone guards one side with five lives, and the last player left wins. Four people meet through the queue, and computers can take the empty places.
- **Air hockey, a second game.** Strike the puck with a round mallet you move freely in your half, with a mouse, the keyboard or a finger. It has online matches, computer opponents, arcade arenas and attacks, and its own rank.
- **Tournaments.** Eight players, single elimination, with quarter-finals, semi-finals and a final. Matches in progress can be followed live.
- **Scores nobody can change.** The results of each online tournament are copied to a smart contract on an Ethereum test network, and the results page checks them against it.
- **Local play.** Two players on one keyboard or one touch screen, as a single match or a full local tournament.
- **Play now.** A visitor can try a match against the computer from the landing page, without an account.
- **Versus computer.** Practice alone at three levels. The computer sees the table once a second and moves no faster than you.
- **Phones and tablets.** Every screen fits a phone or a tablet, upright or on its side, and every game mode has touch controls.
- **Your browser.** Chrome, Edge, Firefox and Safari. If a browser can't draw 3D, the game says so and explains what to change.
- **Play from a terminal.** `make play` opens the game in a terminal window, against people who play in their browser. See the [terminal guide](docs/terminal.md).
- **Disconnect handling.** A player who drops has 20 seconds to come back before the match is forfeited.
- **Your table.** Choose the table, ball and paddle colours, the camera angle and the ball speed.
- **English, French and Arabic.** Change the language from any page. Arabic turns the whole layout from right to left.
- **For players with low vision or none.** High contrast, text up to 150%, screen reader support, every page usable from the keyboard, and tones that let you follow the ball by ear.

#### Connect

- **Live chat** between friends, with blocking and invitations to a private match.
- **Friends and presence**, with real-time online status and notifications.
- **Careers** with a rank emblem for each game, from Bronze III to Master, every match with filters, badges, and your record against that player.

#### Progress

- **Twelve badges** with visible progress and how many players have them, such as winning 7–0 in under three minutes or ten matches in a row.
- **XP, levels and a leaderboard**, updated after each online match.
- **Statistics** with win rate, scores and a forecast of future scores built with [Prophet](https://facebook.github.io/prophet/).
- **Match reports** with the lead point by point, the key moments and both players side by side.
- **CSV export** of game history from the career page.

#### Accounts

- Email and password, or OAuth with **42**, **Google** and **GitHub**.
- JWT-authenticated API and WebSockets, with optional two-factor authentication through an authenticator app.
- **A firewall and a vault.** ModSecurity refuses attacks before they reach the game, and HashiCorp Vault keeps the passwords and keys.
- **Privacy controls** to download your data, anonymize your profile or delete your account.

</details>

## Architecture

The full stack is 21 containers, started by one command. Visitors only reach the edge, where a firewall checks each request before the game sees it.

<a href="docs/diagrams/architecture.drawio.svg"><img src="docs/diagrams/architecture.drawio.svg" alt="Architecture diagram: clients, the edge with Caddy and Nginx, the Next.js front end, four Django services, PostgreSQL, Redis and a test blockchain, secrets in Vault, metrics, logs, and delivery with GitHub Actions" width="100%"></a>

<sub>Select the diagram to open it in full size. <a href="docs/architecture.md">More about the architecture</a></sub>

| Layer | Technology | What it does |
| --- | --- | --- |
| Front end | ![Next.js 15](https://img.shields.io/badge/Next.js%2015-000000?style=for-the-badge&logo=nextdotjs&logoColor=white) ![React 19](https://img.shields.io/badge/React%2019-20232A?style=for-the-badge&logo=react&logoColor=61DAFB) ![TypeScript 5](https://img.shields.io/badge/TypeScript%205-007ACC?style=for-the-badge&logo=typescript&logoColor=white) ![Three.js](https://img.shields.io/badge/Three.js-000000?style=for-the-badge&logo=threedotjs&logoColor=white) | Renders pages on the server and draws the 3D tables |
| Back end | ![Django 5](https://img.shields.io/badge/Django%205-092E20?style=for-the-badge&logo=django&logoColor=white) ![Django REST Framework](https://img.shields.io/badge/Django%20REST%20Framework-FF1709?style=for-the-badge&logo=django&logoColor=white) ![Channels](https://img.shields.io/badge/Channels-43618C?style=for-the-badge) ![Daphne](https://img.shields.io/badge/Daphne-504586?style=for-the-badge) | Four services: accounts, social, games and statistics |
| Data | ![PostgreSQL 17](https://img.shields.io/badge/PostgreSQL%2017-316192?style=for-the-badge&logo=postgresql&logoColor=white) ![Redis](https://img.shields.io/badge/Redis-B42318?style=for-the-badge&logo=redis&logoColor=white) | One database user for each service, and live messages between them |
| Blockchain | ![Solidity](https://img.shields.io/badge/Solidity-363636?style=for-the-badge&logo=solidity&logoColor=white) ![web3.py](https://img.shields.io/badge/web3.py-306998?style=for-the-badge&logo=python&logoColor=white) ![Anvil](https://img.shields.io/badge/Anvil-9A4514?style=for-the-badge) | Keeps tournament scores where nobody can change them |
| Edge and security | ![Nginx](https://img.shields.io/badge/Nginx-009639?style=for-the-badge&logo=nginx&logoColor=white) ![ModSecurity](https://img.shields.io/badge/ModSecurity-354967?style=for-the-badge) ![OWASP Core Rule Set](https://img.shields.io/badge/OWASP%20Core%20Rule%20Set-202938?style=for-the-badge&logo=owasp&logoColor=white) ![Caddy](https://img.shields.io/badge/Caddy-146F96?style=for-the-badge&logo=caddy&logoColor=white) | TLS, routing, sign-in limits and the firewall |
| Secrets | ![HashiCorp Vault](https://img.shields.io/badge/HashiCorp%20Vault-FFEC6E?style=for-the-badge&logo=vault&logoColor=000000) | Gives each container only the passwords it needs |
| Metrics | ![Prometheus](https://img.shields.io/badge/Prometheus-E6522C?style=for-the-badge&logo=prometheus&logoColor=white) ![Alertmanager](https://img.shields.io/badge/Alertmanager-A33D24?style=for-the-badge) ![Grafana](https://img.shields.io/badge/Grafana-F46800?style=for-the-badge&logo=grafana&logoColor=white) ![cAdvisor](https://img.shields.io/badge/cAdvisor-316192?style=for-the-badge) | Dashboards, and email when something is wrong |
| Logs | ![Filebeat](https://img.shields.io/badge/Filebeat-006A80?style=for-the-badge&logo=elastic&logoColor=white) ![Logstash](https://img.shields.io/badge/Logstash-006A80?style=for-the-badge&logo=logstash&logoColor=white) ![Elasticsearch](https://img.shields.io/badge/Elasticsearch-005571?style=for-the-badge&logo=elasticsearch&logoColor=white) ![Kibana](https://img.shields.io/badge/Kibana-005571?style=for-the-badge&logo=kibana&logoColor=white) | Collects, searches and archives the logs of every container |
| Delivery | ![GitHub Actions](https://img.shields.io/badge/GitHub%20Actions-2088FF?style=for-the-badge&logo=githubactions&logoColor=white) ![Docker Compose](https://img.shields.io/badge/Docker%20Compose-1687C9?style=for-the-badge&logo=docker&logoColor=white) ![Render](https://img.shields.io/badge/Render-000000?style=for-the-badge&logo=render&logoColor=white) | Checks each pull request and deploys each merge |

**Where it runs.** The live demo is a smaller copy: the front end, the four back-end services in one process, PostgreSQL, Redis and Grafana. The firewall, Vault, the test chain and the logs only run with Docker Compose, on your computer or on [your own server](docs/hosting.md).

The [architecture guide](docs/architecture.md) covers the services, the life of a match, the WebSocket messages and the data model.

## Getting started

### Requirements

- Docker with Compose, and GNU Make
- Free ports 80, 443, 3002, 5601, 9090 and 9200
- Enough memory for the full stack, which includes Elasticsearch

### Run it

```bash
# 1. From the root of your clone, create the two environment files
cp .env.example .env
cp app/front-end/.env.example app/front-end/.env

# 2. Fill in both files (see docs/configuration.md). Passwords can stay empty.

# 3. Build the images and start the stack
make start
```

Open **https://localhost** and accept the self-signed certificate.

The first start creates the passwords. `make secret-show name=DJANGO_SUPERUSER_PASSWORD` shows the one of the Django admin.

To try the app with sample users and matches, run `make data-generator`.

### Everyday commands

| Command | What it does |
| --- | --- |
| `make` | List every available target |
| `make up` / `make down` | Start or stop the containers |
| `make play` | Play from this terminal |
| `make logs` | Follow the logs |
| `make restart` | Restart the containers |
| `make secrets` | List the passwords and keys in Vault, without their values |
| `make re` | **Erase the database**, then rebuild and start again |

### Services

| Service | Address |
| --- | --- |
| Application | https://localhost |
| API reference (Swagger) | https://localhost/api/schema/swagger/ |
| Django admin | https://localhost/admin/ |
| Grafana | https://localhost:3002 |
| Prometheus | https://localhost:9090 |
| Kibana | https://localhost:5601 |

## Project structure

```text
.
├── app/
│   ├── back-end/          Django project, run as four services
│   │   ├── ft_transcendence/ settings, the services and their calls
│   │   ├── authentication/   accounts, OAuth, 2FA
│   │   ├── game/             matches, tournaments, achievements
│   │   ├── party/            the lobby: parties of friends
│   │   ├── guests/           matches without an account
│   │   ├── career/           ranks, match history, badges
│   │   ├── hockey/           air hockey: rules, computer opponent, rank
│   │   ├── chat/             direct messages
│   │   ├── dashboards/       profiles, friends, notifications
│   │   ├── stats/            the numbers of each match and rank
│   │   ├── compu_ai/         statistics and score forecast
│   │   ├── blockchain/       smart contract for tournament scores
│   │   └── privacy/          data export, anonymization, account deletion
│   ├── front-end/         Next.js application
│   ├── terminal/          the game for a terminal, in Python
│   └── data-base/         PostgreSQL image
├── services/
│   ├── nginx/             reverse proxy, TLS and firewall
│   ├── caddy/             certificates, on a public server
│   ├── server/            installer for a public server
│   ├── codespaces/        scripts that start the stack in GitHub Codespaces
│   ├── vault/             passwords and keys
│   ├── redis/             Channels layer
│   ├── blockchain/        local Ethereum test chain
│   ├── prometheus-grafana/   metrics, alerts, dashboards
│   └── elk/               log pipeline
├── docs/                  guides and diagrams
├── docker-compose.yml
├── docker-compose.server.yml   added on a public server
├── docker-compose.codespaces.yml   added in GitHub Codespaces
└── Makefile
```

## Documentation

- [Architecture](docs/architecture.md): request flow, the four services, match lifecycle, WebSocket messages, data model
- [Terminal](docs/terminal.md): playing from a terminal, its keys and how it works
- [Security](docs/security.md): the firewall, its rules and exceptions, and the vault
- [Hosting](docs/hosting.md): the whole stack on one public server, with a script that installs it, or in GitHub Codespaces
- [Configuration](docs/configuration.md): every environment variable, with values for local use
- [Theme](docs/theme.md): colors, components, sounds and motion
- [Contributing](CONTRIBUTING.md): branches, checks and conventions

## Team

| | GitHub |
| --- | --- |
| Zakariae Mrabet | [@zakarm](https://github.com/zakarm) |
| Aimen El Mouzammil | [@ael-mouz](https://github.com/ael-mouz) |
| Othmane Nouakchi | [@Nouakchi](https://github.com/Nouakchi) |
| Marouane | [@Mushigarou](https://github.com/Mushigarou) |

## License

Released under the [MIT License](LICENSE).
