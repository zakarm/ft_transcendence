"""The match engine. Every match, in every mode, runs through it.

- `pong` holds the rules of Pong and knows nothing about players' connections.
- `computer` plays a seat.
- `live` runs one match: its players, pauses, absences and messages.
- `four` holds the rules of Pong for four, with `four_computer` and `four_live` for what differs there.
- `registry` holds the live matches and brings players together.

Air hockey, in the `hockey` app, plays through it too. Another game is a class with the same members as `pong.Pong`, added to `registry.GAMES`.
"""
