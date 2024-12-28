/* The server moves the ball and sends its place up to 30 times a second. This turns those updates into smooth movement
   on the screen. */

import type { AttackId, EffectId, OrbId } from './arsenal';

export interface ServerEvent {
  type: 'hit' | 'wall' | 'score' | 'serve' | 'gate' | 'orb' | 'attack' | 'strike' | 'block' | 'out' | 'held';
  x: number;
  z: number;
  seat?: number;
  rally?: number;
  kind?: AttackId | OrbId;
}

/** What the arcade style adds. Lists hold the left player, then the right one. In a match for four, they go from seat 1
    to seat 4. */
export interface Arcade {
  is_hidden: boolean;
  lengths: number[];
  energy: number[];
  effects: EffectId[][];
  /** What the ball will do after their next hit. */
  armed: (AttackId | OrbId)[][];
  /** On its way to one side. */
  orb: { kind: OrbId; x: number; z: number; side: number } | null;
  /** Where the gate of Tidegate is, across the table. In a match for four, the angle it has turned to. */
  gate: number | null;
  /** Which way it blows: 1, -1, or 0 for no wind. In a match for four, the angle, or null. */
  wind: number | null;
}

/** x and z. */
export type Place = [number, number];

export interface Update {
  /** Steps of the game so far. */
  tick: number;
  ball_position_x: number;
  ball_position_z: number;
  /** Per step. */
  ball_velocity_x: number;
  ball_velocity_z: number;
  /** The left paddle, then the right one. In a match for four, from seat 1 to 4 on their own sides. */
  paddles: number[];
  /** Only in air hockey: the left one, then the right one. */
  mallets?: Place[];
  arcade?: Arcade;
  events: ServerEvent[];
}

export interface Positions {
  x: number;
  z: number;
  paddles: number[];
  mallets?: Place[];
  arcade?: Arcade;
}

const STEPS_PER_MS = 60 / 1000;
/* Shows the past by one update and this much more, so that the next update is there in time. */
const SPARE_MS = 15;
/* How long the ball goes on by itself when an update is late. */
const MAX_GUESS_MS = 80;
/* Clocks further apart than this mean that the match stood still in between. */
const RESTART_MS = 250;

const mix = (from: number, to: number, part: number) => from + (to - from) * part;
const clamp = (value: number, limit: number) => Math.max(-limit, Math.min(limit, value));
const timeOf = ({ tick }: Update) => tick / STEPS_PER_MS;

/* The end of a match is shown again: this much of it, at this speed. */
const REPLAY_MS = 900;
const REPLAY_SPEED = 0.4;

/* What is taken from one update, without what lies between it and the next. */
const stillOf = ({ paddles, mallets, arcade }: Update) => ({ paddles, mallets, arcade });

/* Only the orb and the gate move. The rest changes at once. */
const mixArcade = (from: Arcade, to: Arcade, part: number): Arcade => ({
  ...from,
  orb:
    from.orb && to.orb && from.orb.side === to.orb.side
      ? { ...from.orb, x: mix(from.orb.x, to.orb.x, part), z: mix(from.orb.z, to.orb.z, part) }
      : from.orb,
  gate: from.gate !== null && to.gate !== null ? mix(from.gate, to.gate, part) : from.gate,
});

export class Motion {
  private updates: Update[] = [];
  /** Of the last point, for the replay. */
  private recent: { time: number; event: ServerEvent }[] = [];
  private replayedAt: number | null = null;
  private events: { time: number; event: ServerEvent }[] = [];
  /** This computer's clock minus the clock of the match. */
  private offset: number | null = null;
  private delay = 50;
  private receivedAt = -Infinity;
  /** Where the ball was last seen. A hidden ball has no place. */
  private seen = { x: 0, z: 0 };

  /** How far from the middle the ball can get. */
  constructor(private reach = { x: 5.1, z: 2.45 }) {}

  push(update: Update, now: number) {
    this.replayedAt = null;
    const time = timeOf(update);
    const offset = now - time;
    const previous = this.updates[this.updates.length - 1];
    if (this.offset === null || Math.abs(offset - this.offset) > RESTART_MS) {
      this.updates = [];
      this.offset = offset;
    } else {
      // The fastest update shows the real difference; slower ones only waited on the way.
      this.offset = offset < this.offset ? offset : mix(this.offset, offset, 0.01);
      if (previous && time > timeOf(previous)) this.delay = mix(this.delay, time - timeOf(previous) + SPARE_MS, 0.1);
    }
    this.updates.push(update);
    // Enough for the replay: a second at the highest rate of updates
    if (this.updates.length > 30) this.updates.shift();
    const events = update.events.map((event) => ({ time, event }));
    this.events.push(...events);
    this.recent.push(...events);
    if (this.recent.length > 20) this.recent.splice(0, this.recent.length - 20);
    this.receivedAt = now;
  }

  get isReplaying() {
    return this.replayedAt !== null;
  }

  /** Shows the last point again, slowly. Returns how long that takes, or 0 when the match did not end with one. */
  replay(now: number) {
    const last = this.latest();
    if (!last?.events.some(({ type }) => type === 'score')) return 0;
    const length = Math.min(REPLAY_MS, timeOf(last) - timeOf(this.updates[0]));
    this.replayedAt = now;
    const from = timeOf(last) - length;
    this.events = this.recent.filter(({ time }) => time > from);
    return length / REPLAY_SPEED;
  }

  /** Which moment of the match the picture shows. */
  private timeAt(now: number) {
    const last = this.latest();
    if (this.replayedAt === null || !last) return now - this.offset! - this.delay;
    const length = Math.min(REPLAY_MS, timeOf(last) - timeOf(this.updates[0]));
    return Math.min(timeOf(last), timeOf(last) - length + (now - this.replayedAt) * REPLAY_SPEED);
  }

  /** Whether the game is running, and not paused or waiting for somebody. */
  isRunning(now: number) {
    return now - this.receivedAt < RESTART_MS;
  }

  /** What the server last said, without smoothing. */
  latest(): Update | undefined {
    return this.updates[this.updates.length - 1];
  }

  positions(now: number): Positions | null {
    const positions = this.locate(now);
    if (positions?.arcade?.is_hidden) return { ...positions, ...this.seen };
    if (positions) this.seen = { x: positions.x, z: positions.z };
    return positions;
  }

  private locate(now: number): Positions | null {
    const last = this.latest();
    if (!last || this.offset === null) return null;
    const time = this.timeAt(now);
    // The replay ends where the ball went out
    if (this.replayedAt !== null && time >= timeOf(last))
      return { ...stillOf(last), x: last.ball_position_x, z: last.ball_position_z };
    const next = this.updates.findIndex((update) => timeOf(update) > time);
    if (next === -1) {
      const guess = Math.min(time - timeOf(last), MAX_GUESS_MS) * STEPS_PER_MS;
      return {
        x: clamp(last.ball_position_x + last.ball_velocity_x * guess, this.reach.x),
        z: clamp(last.ball_position_z + last.ball_velocity_z * guess, this.reach.z),
        ...stillOf(last),
      };
    }
    const to = this.updates[next];
    const from = this.updates[Math.max(next - 1, 0)];
    // A new ball appears in the middle. It does not fly there.
    const isServe = to.events.some(({ type }) => type === 'serve') || from.arcade?.is_hidden || to.arcade?.is_hidden;
    const part = next === 0 || isServe ? 0 : (time - timeOf(from)) / (timeOf(to) - timeOf(from));
    return {
      x: mix(from.ball_position_x, to.ball_position_x, part),
      z: mix(from.ball_position_z, to.ball_position_z, part),
      paddles: from.paddles.map((paddle, index) => mix(paddle, to.paddles[index], part)),
      mallets: from.mallets?.map(([x, z], index) => {
        const [nextX, nextZ] = to.mallets?.[index] ?? [x, z];
        return [mix(x, nextX, part), mix(z, nextZ, part)];
      }),
      arcade: from.arcade && to.arcade && mixArcade(from.arcade, to.arcade, part),
    };
  }

  /** The events that the picture has reached since the last call. */
  takeEvents(now: number): ServerEvent[] {
    if (this.offset === null) return [];
    const time = this.timeAt(now);
    const count = this.events.findIndex((event) => event.time > time);
    return this.events.splice(0, count === -1 ? this.events.length : count).map(({ event }) => event);
  }
}

const TABLE_WIDTH = 5;
const SETTLE_MS = 300;

/* The player's own paddle moves at once, without waiting for the server's answer. When it rests, it settles where the
   server has it. */
export class OwnPaddle {
  private wanted = 0;
  private speed = 0;
  private movedAt = -Infinity;
  private length = 1;
  private pace = 1;
  z = 0;

  /** With a grip, the paddle slides: it needs time to reach its speed and to stop. "width" is the room it has. */
  constructor(
    private grip = 0,
    private width = TABLE_WIDTH,
  ) {}

  move(speed: number) {
    this.wanted = speed;
  }

  reset() {
    this.z = 0;
    this.speed = 0;
  }

  /** What attacks and orbs do to the paddle. A pace below 0 swaps the keys. */
  change(length: number, pace: number) {
    this.length = length;
    this.pace = pace;
  }

  update(seconds: number, now: number, serverZ: number) {
    const steps = seconds * 1000 * STEPS_PER_MS;
    const wanted = this.wanted * this.pace;
    this.speed = this.grip ? this.speed + clamp(wanted - this.speed, this.grip * steps) : wanted;
    if (this.speed) {
      this.movedAt = now;
      this.z = clamp(this.z + this.speed * steps, (this.width - this.length) / 2);
      // Much further away than a slow connection explains
      if (Math.abs(serverZ - this.z) > 2) this.z = serverZ;
    } else if (now - this.movedAt > SETTLE_MS) {
      this.z = mix(this.z, serverZ, 1 - Math.exp(-12 * seconds));
    }
    return this.z;
  }
}
