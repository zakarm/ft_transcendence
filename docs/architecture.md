# Architecture

[← Back to the README](../README.md)

[![Every service of the full stack and how they connect](diagrams/architecture.drawio.svg)](diagrams/architecture.drawio.svg)

The diagrams are draw.io files. To change one, open its `.drawio.svg` file at
[app.diagrams.net](https://app.diagrams.net) and save it: the picture and the source are the same file.

## Request flow

Nginx is the entry point for the application. It terminates TLS, checks every request with ModSecurity (see the [security guide](security.md)) and routes by path:

| Path | Destination |
| --- | --- |
| `/ws/*` | The back end, over WebSockets |
| `/api/upload` | Next.js route that uploads pictures of signed-in users to Cloudinary |
| `/api/player-data` | Next.js route that anonymizes or deletes an account, with its pictures in Cloudinary |
| `/api/*`, `/admin/*`, `/static/*`, `/media/*` | The back end |
| everything else | Next.js |

In the back end, HTTP requests go to Django REST Framework views, and WebSocket connections go through a JWT middleware that reads the access token from the `token` query parameter.

## The four services

Under Docker Compose, the back end is four containers. Each has one task, its own tables and its own addresses.

| Service | Task | Applications |
| --- | --- | --- |
| `accounts` | Who the players are: sign-in, settings, personal data | `authentication`, `privacy` |
| `social` | What happens between players: friends, presence, notifications, chat | `dashboards`, `chat` |
| `games` | Everything that is played, and the scores on the blockchain | `game`, `hockey`, `party`, `guests`, `blockchain` |
| `statistics` | What the matches say about the players | `stats`, `compu_ai`, `career` |

```mermaid
flowchart LR
    Nginx["Nginx"] -->|by address| Accounts["accounts"] & Social["social"] & Games["games"] & Statistics["statistics"]
    Accounts & Games -->|"HTTP, /internal/"| Social
    Accounts & Social -->|"HTTP, /internal/"| Games
    Accounts & Games -->|"HTTP, /internal/"| Statistics
    Accounts & Social & Games & Statistics --> Postgres[("PostgreSQL")]
    Accounts & Social & Games --> Redis[("Redis")]
```

They are one Django project and one image. `BACKEND_SERVICE` says which part of it a container runs, and [`services.py`](../app/back-end/ft_transcendence/services.py) says what belongs to each part. Without this variable, one process runs all four, which is how the live site and the tests work.

- **Addresses.** Nginx finds the service in [`services.conf`](../services/nginx/services.conf). Inside Docker, the front end uses `http://back-end:8000`, which is Nginx too. Each service also has the admin pages of its own tables.
- **Requests between services.** `call("games.save_table", ...)` runs that function of the `operations.py` in `games`, over HTTP when it is another container. `tell(...)` is for what can be left out, such as a notification: a service that is down is ignored. Requests carry a token that only the services know, and Nginx doesn't let visitors reach `/internal/`. See [`calls.py`](../app/back-end/ft_transcendence/calls.py).
- **Redis** carries messages to the pages that players have open, whichever service holds the connection.
- **Data.** There is one PostgreSQL database, with a user for each service. A service can only change its own tables, and PostgreSQL refuses the rest. The exceptions are a few columns of the player, listed in `services.py`. Services read each other's tables directly, except private ones such as messages, so a change to a table can concern more than one service. [`rights.py`](../app/back-end/ft_transcendence/rights.py) sets the rights at every start.
- **When one is down**, the others go on. A match is still saved without `social`, but its notifications are lost. An account can't be deleted until all four are back. If a service stops in the middle of that, the player asks again and the rest is deleted.

`back-end-setup` runs before the services at every start: it migrates the database, sets the rights and ends. After a change to the Python code, run `docker compose restart accounts social games statistics`.

To see that a new table, address or call works across the services, run the tests and [`check_services.py`](../services/nginx/tests/check_services.py), which plays a match between two new players on the running site and deletes them again.

## Sign-in

A password, or an OAuth provider, gives an access and a refresh token (JWT). When two-factor authentication is on, this first step only gives a proof that is valid for 5 minutes, and `/api/two-fa` exchanges it and a code for the tokens. The admin site asks for the code too.

A new password, a new email address and turning 2FA on or off need a confirmation: a 2FA code when 2FA is on, otherwise the current password. Five wrong codes or passwords in a row block these checks for 15 minutes. The rules are in [`confirmation.py`](../app/back-end/authentication/confirmation.py).

## Personal data

Players find these in the Privacy tab of their settings. Each one needs the confirmation above, and deleting also asks for the username.

| Action | What happens |
| --- | --- |
| Download | One JSON file with the profile, matches, friends, messages, notifications and the rest. Passwords and 2FA secrets are left out. |
| Anonymize | The names, picture, location and bio are replaced everywhere, also in old matches. The account, email address, friends, messages and results stay. |
| Delete | Everything goes, except matches against other people. Those keep pointing at an empty account named "Deleted player" and a number, so the history and statistics of the opponents don't change. When there are no such matches, the account's row is deleted too. |
| Clear this device | The settings saved in the browser are removed. |

A player in a running match or tournament has to finish it first. A new table that points at players must be added to [`erase.py`](../app/back-end/privacy/erase.py) and [`export.py`](../app/back-end/privacy/export.py), and a test fails until it is. Each service deletes from its own tables, in the `forget_player()` of its `operations.py`.

## Back-end applications

| Application | Responsibility |
| --- | --- |
| `authentication` | User model, sign-up, sign-in, OAuth (42, Google, GitHub), two-factor codes |
| `game` | Match engine and API, matchmaking, tournaments, achievements, game settings |
| `party` | The lobby: parties of up to four friends, invitations, and starting a match together |
| `guests` | Matches against the computer for visitors without an account |
| `career` | The rank in each game, the history of all matches, and badges with how rare they are |
| `chat` | Direct messages between friends |
| `dashboards` | Profiles, friendships, presence, notifications, match history |
| `stats`, `compu_ai` | Player statistics and the Prophet score forecast |
| `privacy` | Download of a player's data, anonymization and account deletion |
| `blockchain` | Smart contract for tournament scores, and the results page that checks them |

The full REST reference is generated from the code and served at `/api/schema/swagger/`.

## Real-time endpoints

| Endpoint | Purpose |
| --- | --- |
| `/ws/user_data` | Presence of friends and notifications |
| `/ws/chat/<room>` | Chat messages |
| `/ws/party/` | The player's party, or the one in `party=<id>` that they were invited to |
| `/ws/pingpong/` | Online matches, public or private |
| `/ws/pingpong/private/` | Creates a private room and notifies the invited player |
| `/ws/pingpong/match/<id>/` | One match by its id: computer and local matches |
| `/ws/pingpong/guest/` | Opens and plays a match against the computer, without an access token |
| `/ws/pingpong/tournament/<id>/` | Tournament matches, or spectating with `watch=true` |

Before a match the client sends `accept` or `decline`, then `choose` and `lock` for the character. During a match it only sends `paddle_move`, `paddle_stop`, `pause`, `resume` and `attack`, and after one `rematch`. Everything else is decided by the server.

## The match engine

Every match runs on the server through one engine, in [`game/engine`](../app/back-end/game/engine): online, private, tournament, computer and local ones.

| File | Role |
| --- | --- |
| `pong.py` | The rules: ball, paddles, points, and what is counted about them |
| `table.py` | The size of the table, and how the ball and paddles move |
| `arsenal.py` | The numbers of the arcade style: arenas, orbs, characters and their attacks |
| `computer.py` | The computer opponent |
| `four.py`, `four_computer.py`, `four_live.py` | The same three parts for four players on a square table |
| `live.py` | One running match: players, pauses, absences, messages and the game loop |
| `lobby.py` | Accepting an online match, and choosing characters |
| `registry.py` | All running matches, how players find one, and rematches |

A match is played in one of two styles. `arcade` has an arena with a rule of its own, orbs with effects, and one attack per character. `classic` is plain Pong. Both players of an online match asked for the same style.

In a match for four, everyone guards one side of a square table with five lives. The side of a player who is out becomes a wall, and the last one left wins. Players send the same `paddle_move` as in a match for two, always seen from their own side. `/game/four` looks for three others, `/game/four?with=computer` is practice, and `/game/four?room=<id>` is the match of a party, which `registry.add_party` opens.

The computer opponent looks at the table once a second. Between looks it plays from memory, by working out where the ball should go. It presses the same keys as a player and its paddle is no faster. The levels only change how well it aims and how eagerly it attacks.

[`records.py`](../app/back-end/game/records.py) saves finished matches. A second game is another class like `Pong`, added to `GAMES` in `registry.py`.

The game moves 60 steps a second. Players receive 30 updates a second, or 20 and then 15 when many matches run at once. [`motion.ts`](../app/front-end/src/lib/game/motion.ts) draws the movement in between, and moves the player's own paddle without waiting for the server. [`load_test.py`](../app/back-end/tools/scripts/load_test.py) measures how many matches a server can run.

[`table.ts`](../app/front-end/src/components/PongGame/table.ts) draws the 3D table. What a hit, a bounce or a point looks like belongs in [`effects.ts`](../app/front-end/src/components/PongGame/effects.ts), which receives those events.

## Playing without an account

"Play now" on the landing page opens `/play`, where a visitor plays the computer at once. Their match runs in the same engine, and [`guests/matches.py`](../app/back-end/guests/matches.py) changes three things:

- A guest is only known by their WebSocket. The match ends when it closes, and nobody else can enter it.
- Nothing is saved: no user, no match and no table settings. Ranks, statistics and the leaderboard can't change.
- Guests never take the places of players. At most `GUEST_LIMIT` of them play at once, and none can start while half of `MATCH_LIMIT` is running.

## Match API

Any program can play through the API, with the same access token as the website.

| Request | Purpose |
| --- | --- |
| `GET /api/matches` | Your running matches |
| `POST /api/matches` | Create a computer, local or private match, or look for an online opponent |
| `GET /api/matches/<id>` | Players, score, ball and paddles |
| `POST /api/matches/<id>/join` | Accept an invitation |
| `POST /api/matches/<id>/control` | Move, stop, pause or resume |
| `DELETE /api/matches/<id>` | Leave |
| `GET /api/matches/records/<record id>` | A finished match, point by point |

The [game for the terminal](terminal.md) uses this API and the WebSockets above.

A player without a WebSocket stays in the match by calling the API at least every 20 seconds.

## Life of an online match

```mermaid
sequenceDiagram
    participant A as Player A
    participant S as Game server
    participant B as Player B
    A->>S: connect
    S-->>A: created (waiting in a room)
    B->>S: connect
    S-->>B: joined
    S-->>A: found
    S-->>B: found
    A->>S: accept
    B->>S: accept
    S-->>A: select
    S-->>B: select
    A->>S: choose, lock
    B->>S: choose, lock
    S-->>A: opponents, load_game, start_game
    S-->>B: opponents, load_game, start_game
    loop up to 30 times per second
        A->>S: paddle_move / paddle_stop
        B->>S: paddle_move / paddle_stop
        S-->>A: ball and paddle positions
        S-->>B: ball and paddle positions
    end
    S->>S: first to 7: save match, XP, rank, achievements
    S-->>A: result, reward
    S-->>B: result, reward
    A->>S: rematch
    B->>S: rematch
    S->>S: a private match with the same two players
```

- **Accepting.** Both players have 10 seconds. If one doesn't accept, the match is dropped and the other goes back to looking for an opponent. Private and tournament matches skip this step.
- **Characters.** Both players have 20 seconds, and don't see each other's choice. Whoever chose nothing gets a random character. Classic matches skip this step.
- **Pause.** Each player can pause twice. A pause lasts 20 seconds. Computer and local matches pause until the player goes on.
- **Disconnect.** The match waits 20 seconds for the player to return. After that, the opponent wins. If both players leave, the match ends without a result.
- **Speed.** The ball speed is a setting with three levels. In an online match, the player who opened the room sets it.

Active rooms are held in the memory of the process that runs `games`, so matches do not survive a restart, and there is only ever one such process.

## Tournaments

A tournament starts when eight players have joined. The four quarter-finals run in parallel, each semi-final starts as soon as both of its players are known, and the final follows.

## Lobby

Everybody in the lobby has a party, even alone. The first member is the host, who chooses the mode, the style and the arena. Any member can invite friends. A member who loses the connection keeps their place for a minute, and during a match for 45 minutes, so that the party is still there afterwards. Parties live in memory, like running matches.

[`games.py`](../app/back-end/party/games.py) lists how many can start each mode together, and opens a match that only the party can join. All members then receive its address in a `launch` message. Alone, a player doesn't need the server for this: the page goes to the queue of the mode.

## Ranks

[`ranks.py`](../app/back-end/career/ranks.py) turns a Pong level or an air hockey rating into a tier with three divisions. Nothing is stored, so a change of the steps counts for everybody at once.

## Tournament scores on the blockchain

When a tournament ends, its scores are also written to a smart contract on an Ethereum test network. They can be read there by anybody and changed by nobody. The results page of a tournament reads them back and compares every score with the database.

```mermaid
flowchart LR
    Final["Final ends"] --> Database[("PostgreSQL")]
    Database --> Publisher["publisher.py"]
    Publisher -->|"record()"| Contract["TournamentScores contract"]
    Contract -->|"getTournament()"| Results["Results page"]
    Database --> Results
```

| File in [`blockchain`](../app/back-end/blockchain) | Role |
| --- | --- |
| `contracts/TournamentScores.sol` | The contract, in Solidity. Only the server's wallet can add a tournament, once. |
| `contracts/TournamentScores.json` | The compiled contract, which the back end reads |
| `publisher.py` | Records finished tournaments in the background |
| `results.py` | Compares the database with the chain for the results page |
| `chain.py` | All calls to the Ethereum node, with web3.py |

- **Nothing gets lost.** What is left to record follows from the database. When the chain can't be reached, the server tries again after 15 seconds, then less and less often, and after every start. A tournament never waits for the chain.
- **The contract creates itself.** The server puts it on the chain before the first tournament. A new wallet or a new chain gets a new contract, and all finished tournaments are recorded there again.
- **No names on the chain.** It is public and permanent, so a player is stored as `keccak256(secret, player id)`. The secret stays in the `PlayerSecrets` table, is part of the player's data download, and is deleted with the account. After that, nobody can tell who the hash belonged to.
- **Test networks only.** The server refuses to use the real Ethereum network, where every tournament would cost money.

To read the chain without the website, for example in an evaluation:

```bash
docker exec games python manage.py tournament_scores      # all tournaments
docker exec games python manage.py tournament_scores 3    # one of them
```

After a change to the contract, compile it with `npm ci && npm run build` in [`blockchain/compiler`](../app/back-end/blockchain/compiler). The tests run the compiled contract on a chain in memory, and need `tools/configs/requirements-tests.txt`.

## Achievements

| Achievement | How to earn it |
| --- | --- |
| Early Bird | Win a quarter-final in under three minutes |
| Frontrunner | Win a tournament final within five minutes |
| Unstoppable Force | Win a tournament at the highest ball speed |
| Speedy Victory | Win 7–0 in under three minutes |
| Twenty Wins | Win 20 games |
| Table King/Queen | Win ten games in a row |

## How pages are rendered

| Pages | Rendering |
| --- | --- |
| Landing, sign-in, sign-up, the match for guests | Static files made at build time. The 3D scene loads after the text. |
| Rankings, career and profiles, match pages, tournament results | Rendered by the Next.js server for each visit, with the player's data in the page. |
| Play, tournaments, friends, settings and the games | A static frame (menus and friends) made at build time. The browser then loads the data. |

- [`(app)/layout.tsx`](<../app/front-end/src/app/(app)/layout.tsx>) holds the frame, the session and the WebSocket for all the signed-in pages, so they stay in place when the page changes.
- [`ServerData.tsx`](../app/front-end/src/components/ServerData/ServerData.tsx) asks Django for a page's data on the server, with the player's own access token. The frame and a loading screen are sent at once, and the finished page follows in the same answer. When the token has ended or Django needs more than four seconds, the browser asks instead.
- [`pageData.ts`](../app/front-end/src/lib/pageData.ts) hands that data to the page, so the browser doesn't ask for it again. It also remembers what each page loaded. A page that is opened again from a link shows it at once, then updates.
- [`timeZone.ts`](../app/front-end/src/lib/timeZone.ts) keeps the browser's time zone in a cookie, so that the server writes dates the way the player reads them.
- [`middleware.ts`](../app/front-end/src/middleware.ts) sends visitors without a session to the sign-in page.

To render another page on the server, wrap it in `ServerData` with the paths it needs, and add its address to [`serverPages.ts`](../app/front-end/src/lib/serverPages.ts). To see the result, open a page's source in the browser: the names and scores are in it.

## Data model

```mermaid
erDiagram
    MATCH ||--|{ MATCH_PLAYER : "is played by"
    USER ||--o{ MATCH_PLAYER : "takes a seat as"
    USER ||--o{ FRIENDSHIP : has
    USER ||--o{ MESSAGE : sends
    USER ||--o{ NOTIFICATION : receives
    USER ||--o{ GAME_TABLE : customises
    USER ||--o{ USER_ACHIEVEMENT : earns
    ACHIEVEMENT ||--o{ USER_ACHIEVEMENT : "awarded as"
    MATCH_PLAYER ||--o| PLAYER_MATCH_STATS : "is summed up in"
    USER ||--o{ RANK_HISTORY : "climbs through"
    TOURNAMENT ||--o{ TOURNAMENT_MATCH : contains
    MATCH ||--o{ TOURNAMENT_MATCH : "is part of"
    TOURNAMENT ||--o{ SCORE_RECORD : "is proven by"
    SCORE_CONTRACT ||--o{ SCORE_RECORD : holds
```

`Matches` holds one row for each finished match of any game and mode, and `MatchPlayers` one for each of its players, however many there are. The two users and scores in `Matches` itself are only filled for ranked Pong matches between two people. Ranks, achievements and statistics read those, so practice can't change them. Local matches are not saved, because they hold the names of guests.

The [`stats`](../app/back-end/stats) app calculates everything on the career, profile and match pages from these rows:

- `PlayerMatchStats` holds what one player did in one match, such as comebacks, long rallies and match points saved. It is worked out from the points in `Matches.summary` the first time somebody looks, so saving a match never waits for it. The rows can be deleted at any time and come back.
- `RankHistory` keeps the rank a player ended a day with, only for days on which it changed.
- Matches from before points were recorded count in results, and are left out of play style.

- [Full database diagram](diagrams/database.drawio.svg), with every column
- [The same tables as DBML](diagrams/database.dbml), to open in [dbdiagram.io](https://dbdiagram.io)
- [Use case diagram](diagrams/use-cases.drawio.svg)

## Observability

**Metrics.** Prometheus scrapes the four services of the back end, PostgreSQL, Redis and the containers (through cAdvisor). Grafana starts with a dashboard for each. Alertmanager sends email when a service is down, or when CPU, memory, latency or error rates cross the limits in [`alert_rules.yml`](../services/prometheus-grafana/prometheus/alert_rules.yml).

**Logs.** Filebeat collects container logs and sends them through Logstash to Elasticsearch, with one index per container per day. Logstash reads the level of each line and the parts of each Nginx request, and hides sign-in tokens. What the firewall stopped has its own two tables in the dashboard. Logs are archived, then deleted after 7 days. Kibana starts with a dashboard of traffic and errors. The limits are in the [configuration guide](configuration.md#logging). Traffic between these services uses TLS certificates generated at first start.
