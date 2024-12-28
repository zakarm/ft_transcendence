"""A player's seat at the table, drawn with characters.

- `site` signs in and calls the API, and `websocket` receives the match.
- `terminal` reads keys and the mouse, and `screen` is what gets drawn on.
- `match` keeps what the server said about one match, and `steering` moves the paddle.
- `views` draws the screens, and `app` leads from one to the next.

The server decides everything. This program only shows it and sends the same few messages as the
website.
"""
