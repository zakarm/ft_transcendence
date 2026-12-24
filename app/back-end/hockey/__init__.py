"""Air hockey: two mallets, a puck and two goals.

- `rink` is the shape of the rink, and how the puck and the mallets move on it.
- `rules` holds the rules. They are those of Pong, with other movement: arenas, characters, attacks
  and orbs work the same.
- `computer` plays a seat.
- `live` and `records` hold what differs from a live match of Pong: ranks go by a rating.

`game.engine.registry` brings players together and holds the live matches, as it does for Pong.
"""
