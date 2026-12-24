import type { Place } from '@/lib/game/motion';

/* The rink of air hockey, as the server measures it in hockey/rink.py. It is 10 long and 5 wide, with its middle at 0.
   Here, the player's own half is always the one where x is positive. */

export const HALF_LENGTH = 5;
export const HALF_WIDTH = 2.5;
export const CORNER = 0.8;
/** From the middle of a goal to a post. */
export const GOAL_REACH = 0.95;
export const PUCK_RADIUS = 0.2;
export const MALLET_RADIUS = 0.35;

/** Steps of the match before the puck can be touched, and before a player who keeps it loses it. */
export const SERVE_STEPS = 60;
export const HOLD_STEPS = 420;

const STEPS_PER_SECOND = 60;
const MAX_SPEED = 0.14;
const SETTLE_MS = 300;
/* Further apart than a slow connection explains. */
const LOST = 2.5;

const clamp = (value: number, low: number, high: number) => Math.max(low, Math.min(high, value));

/** The nearest place in the player's own half where a mallet fits. */
export function stayHome([x, z]: Place, radius = MALLET_RADIUS): Place {
  const place: Place = [clamp(x, radius, HALF_LENGTH - radius), clamp(z, radius - HALF_WIDTH, HALF_WIDTH - radius)];
  const [cornerX, cornerZ] = [HALF_LENGTH - CORNER, (HALF_WIDTH - CORNER) * Math.sign(place[1])];
  const [outX, outZ] = [place[0] - cornerX, place[1] - cornerZ];
  const distance = Math.hypot(outX, outZ);
  const room = CORNER - radius;
  if (outX <= 0 || Math.abs(place[1]) <= HALF_WIDTH - CORNER || distance <= room) return place;
  return [cornerX + (outX / distance) * room, cornerZ + (outZ / distance) * room];
}

/* The player's own mallet moves at once, without waiting for the server's answer. It follows the same rules there, and
   when it rests, it settles where the server has it. */
export class OwnMallet {
  private target: Place | null = null;
  private wanted: Place = [0, 0];
  private speed: Place = [0, 0];
  private radius = MALLET_RADIUS;
  private pace = 1;
  private movedAt = -Infinity;
  place: Place = [4, 0];

  /** With a grip, the mallet slides: it needs time to reach its speed and to stop. */
  constructor(private grip = 0) {}

  /** Go to a place, as with a mouse or a finger. */
  moveTo(target: Place) {
    this.target = target;
  }

  /** Go on in a direction, as with keys, until the next one. */
  move([x, z]: Place) {
    // Two keys at once are not faster than one
    const length = Math.max(1, Math.hypot(x, z));
    this.target = null;
    this.wanted = [x / length, z / length];
  }

  /** What attacks and orbs do to the mallet. A pace below 0 swaps the directions. */
  change(length: number, pace: number) {
    this.radius = MALLET_RADIUS * length;
    this.pace = pace;
  }

  update(seconds: number, now: number, server: Place) {
    const steps = seconds * STEPS_PER_SECOND;
    if (!steps) return this.place;
    const fastest = MAX_SPEED * Math.abs(this.pace);
    const mirror = Math.sign(this.pace);
    // Per step, like the server
    let [x, z] = this.target
      ? [(this.target[0] - this.place[0]) / steps, (this.target[1] * mirror - this.place[1]) / steps]
      : [this.wanted[0] * fastest * mirror, this.wanted[1] * fastest * mirror];
    const speed = Math.hypot(x, z);
    if (speed > fastest) [x, z] = [(x / speed) * fastest, (z / speed) * fastest];
    if (this.grip) {
      const [changeX, changeZ] = [x - this.speed[0], z - this.speed[1]];
      const part = Math.min(1, (this.grip * steps) / (Math.hypot(changeX, changeZ) || 1));
      [x, z] = [this.speed[0] + changeX * part, this.speed[1] + changeZ * part];
    }
    const before = this.place;
    this.place = stayHome([before[0] + x * steps, before[1] + z * steps], this.radius);
    this.speed = [(this.place[0] - before[0]) / steps, (this.place[1] - before[1]) / steps];

    const [awayX, awayZ] = [server[0] - this.place[0], server[1] - this.place[1]];
    if (Math.hypot(...this.speed) > 0.002) this.movedAt = now;
    if (Math.hypot(awayX, awayZ) > LOST) this.place = server;
    else if (now - this.movedAt > SETTLE_MS) {
      const part = 1 - Math.exp(-12 * seconds);
      this.place = [this.place[0] + awayX * part, this.place[1] + awayZ * part];
    }
    return this.place;
  }

  /** While the match stands still, or its last goal is shown again. */
  rest(server: Place) {
    this.place = server;
    this.speed = [0, 0];
    return server;
  }
}

/* The server answers a little later than the mallet moves, so the puck would sink into it. This keeps the puck outside,
   and lets it glide back to where the server has it. */
export class PuckKeeper {
  private offset: Place = [0, 0];

  update(seconds: number, puck: Place, mallet: Place, length: number): Place {
    const fade = Math.exp(-9 * seconds);
    const place: Place = [puck[0] + this.offset[0] * fade, puck[1] + this.offset[1] * fade];
    const [awayX, awayZ] = [place[0] - mallet[0], place[1] - mallet[1]];
    const distance = Math.hypot(awayX, awayZ);
    const reach = MALLET_RADIUS * length + PUCK_RADIUS;
    if (distance && distance < reach) {
      place[0] = clamp(mallet[0] + (awayX / distance) * reach, -HALF_LENGTH, HALF_LENGTH);
      place[1] = clamp(mallet[1] + (awayZ / distance) * reach, PUCK_RADIUS - HALF_WIDTH, HALF_WIDTH - PUCK_RADIUS);
    }
    this.offset = [place[0] - puck[0], place[1] - puck[1]];
    return place;
  }

  reset() {
    this.offset = [0, 0];
  }
}
