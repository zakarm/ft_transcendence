# Pong in a terminal

[← Back to the README](../README.md)

A program in [`app/terminal`](../app/terminal) signs in to the site and plays its users, in the same matches as the website. It needs Python 3.9 or newer, on Linux, macOS or Windows, and nothing to install.

```bash
make play                             # the site on this computer
python3 app/terminal/pong.py --live   # the public site
python3 app/terminal/pong.py --site https://pong.example.com
```

It accepts the self-signed certificate of `localhost`. For your own copy on another address, add `--insecure`.

## What it can do

- **Sign in** with email, password and a 2FA code. Accounts made with 42, Google or GitHub first need a password, which players set on the website in **Settings**.
- **Find an opponent** in the same queue as the website, accept the match and choose a character.
- **Challenge a friend**, who gets a notification on the website, and answer invitations to matches and parties.
- **Practice** against the computer at three levels.
- **Rematches**, pauses, and 20 seconds to come back after a lost connection.

Results count like any other: XP, rank, history and badges. Four-player matches, air hockey and tournaments are only on the website.

## Keys

| Key | What it does |
| --- | --- |
| ↑ ↓, or W S | Move the paddle, or choose in a menu |
| Enter | Attack |
| Space | Pause and go on |
| M | Move the paddle with the mouse, and attack with a click |
| Esc | Leave |

Most terminals can't tell a program when a key is released. There, a press moves the paddle a step and a held key keeps it going. Terminals with the [kitty keyboard protocol](https://sw.kovidgoyal.net/kitty/keyboard-protocol/), such as kitty, Ghostty, WezTerm and foot, stop the paddle at the release, like a browser.

The window needs at least 60 columns and 18 rows. The table grows with it. Set `NO_COLOR=1` for a picture without colors.

## How it works

```mermaid
flowchart LR
    Terminal["pong.py"] -->|"HTTPS: sign-in, friends, new matches"| API["Match API"]
    Terminal <-->|"WSS: keys and table"| Match["Match engine"]
    Browser["Opponent's browser"] <-->|WSS| Match
```

| File in `pong_terminal` | Role |
| --- | --- |
| `site.py` | Sign-in, tokens and calls to the API |
| `websocket.py` | A small WebSocket client |
| `match.py` | What the server said about the match |
| `steering.py` | Turns keys and the mouse into paddle messages |
| `terminal.py`, `screen.py` | Reading keys, and drawing with colored characters |
| `views.py`, `app.py` | The screens, and the way from one to the next |
| `arsenal.py` | Names of arenas, characters, attacks and orbs |

The server runs the match and limits the speed of every paddle, so this program has no advantage over a browser.

**Security.** Passwords are only sent over HTTPS, except to `localhost`, and never stored. The sign-in tokens are in `~/.config/pong-terminal/session.json`, which only the player can read. **Sign out** deletes them and ends the session on the server. Names of other players are cleaned before they are shown, because they could hold codes that control a terminal.

## Tests

```bash
cd app/terminal && python3 -m unittest
```

They read messages of the real match engine, drive its paddle over a slow connection, and compare the names with the website's.
