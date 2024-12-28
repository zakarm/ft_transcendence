"""The table, and how the ball and the paddles move on it.

The match moves the real ball with this. The computer player uses it too, to work out in its head
where the ball it saw will go.

The table lies on the x and z axes, with its center at 0.
"""

import math

STEPS_PER_SECOND = 60

TABLE_LENGTH = 10
TABLE_WIDTH = 5
GOAL_X = TABLE_LENGTH / 2
WALL_Z = 2.4
BALL_RADIUS = 0.1
PADDLE_X = 4.8
PADDLE_WIDTH = 0.2
PADDLE_DEPTH = 1
# Where the middle of the ball is when it touches a paddle.
CONTACT_X = PADDLE_X - PADDLE_WIDTH / 2 - BALL_RADIUS
MAX_PADDLE_SPEED = 0.1
BALL_ACCELERATION = 1.0005
# Along one axis. The ball stops speeding up by itself at the first, and boosts end at the second. A
# faster ball could jump over a paddle.
MAX_ROLLING_SPEED = 0.25
MAX_BOOSTED_SPEED = 0.3

GATE_REACH = 0.6
GATE_SWING = 1.5
GATE_STEPS = 5 * STEPS_PER_SECOND
GATE_EDGE = 0.1 + BALL_RADIUS


def gate_z(step):
    """The middle of the gate, which glides from side to side."""
    return GATE_SWING * math.sin(2 * math.pi * step / GATE_STEPS)


def speed_up(ball, factor):
    """Returns the factor that was possible."""
    fastest = max(abs(ball.velocity_x), abs(ball.velocity_z))
    if fastest:
        factor = max(1, min(factor, MAX_BOOSTED_SPEED / fastest))
    ball.velocity_x *= factor
    ball.velocity_z *= factor
    return factor


def move_ball(ball, arena, step):
    """One step of a ball: anything with x, z, velocity_x, velocity_z, wind and curve.

    Returns "wall" or "gate" if it bounced there.
    """
    ball.x += ball.velocity_x
    ball.z += ball.velocity_z
    if abs(ball.velocity_x) < MAX_ROLLING_SPEED:
        ball.velocity_x *= BALL_ACCELERATION
        ball.velocity_z *= BALL_ACCELERATION
    push = ball.wind + ball.curve
    if push and abs(ball.velocity_z + push) < MAX_BOOSTED_SPEED:
        ball.velocity_z += push
    # Always send the ball back inside, so it cannot get stuck in a wall.
    if abs(ball.z) >= WALL_Z and ball.z * ball.velocity_z > 0:
        ball.velocity_z = -ball.velocity_z
        if arena.wall_heat > 1:
            speed_up(ball, arena.wall_heat)
        return "wall"
    if (
        arena.has_gate
        and abs(ball.x) < GATE_EDGE
        and ball.x * ball.velocity_x < 0
        and abs(ball.z - gate_z(step)) < GATE_REACH + BALL_RADIUS
    ):
        ball.x = math.copysign(GATE_EDGE, ball.x)
        ball.velocity_x = -ball.velocity_x
        return "gate"
    return None


def move_paddle(z, speed, wanted, arena, length, width=TABLE_WIDTH):
    """One step of a paddle whose player wants this speed. Returns its new place and speed.

    "width" is how much room it has from one end to the other.
    """
    if arena.grip:
        speed += max(-arena.grip, min(arena.grip, wanted - speed))
    else:
        speed = wanted
    limit = (width - length) / 2
    moved = max(-limit, min(limit, z + speed))
    # A sliding paddle stops at the wall.
    return moved, (speed if abs(moved) < limit else 0)
