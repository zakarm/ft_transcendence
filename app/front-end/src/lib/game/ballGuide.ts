import { getPreferences } from '@/lib/preferences';
import { playSound } from '@/lib/sound';

/** Where things are for the player who listens. Their own side is where x is positive. */
export interface Moment {
  ball: { x: number; z: number };
  /** Per step of the game. */
  speed: { x: number; z: number };
  paddle: { z: number; length: number };
  /** How far from the middle the paddle stands. */
  reach: number;
  /** How far the ball can go to each side. */
  width: number;
  /** Whether it bounces there. At the table for four, it goes to the player next to you. */
  hasWalls: boolean;
}

const NEAR_MS = 90;
const FAR_MS = 220;
/* In line a little before the edge of the paddle, so that a small mistake still hits. */
const SAFE_PART = 0.7;
/* An octave lower for every two units, which is two paddles away. */
const OCTAVE = 2;

/**
 * Where the ball will cross the player's line. A player who looks at the table sees this coming, and somebody who hears
 * only where the ball is now would always be behind it.
 */
function landing({ ball, speed, reach, width, hasWalls }: Moment) {
  const z = ball.z + (speed.z / speed.x) * (reach - ball.x);
  if (Math.abs(z) <= width) return z;
  if (!hasWalls) return null;
  // Every bounce folds the way back over the table
  const turns = (((z + width) % (4 * width)) + 4 * width) % (4 * width);
  return turns <= 2 * width ? turns - width : 3 * width - turns;
}

/**
 * What to hear at a moment, or null for silence. The side is that of the arrow key to press, and 0 once the paddle stands
 * where the ball will arrive. A lower pitch is further away, and the tones follow each other faster as the ball comes
 * closer.
 */
export function cueOf(moment: Moment) {
  const { ball, speed, paddle, reach } = moment;
  if (speed.x <= 0 || ball.x > reach) return null;
  const target = landing(moment);
  if (target === null) return null;
  // The left arrow moves the paddle to where z is larger
  const away = target - paddle.z;
  const isInLine = Math.abs(away) <= (paddle.length / 2) * SAFE_PART;
  const distance = Math.min(1, (reach - ball.x) / (2 * reach));
  return {
    side: isInLine ? 0 : -Math.sign(away),
    pitch: isInLine ? 1 : 2 ** (-Math.abs(away) / OCTAVE),
    isInLine,
    waitMs: NEAR_MS + (FAR_MS - NEAR_MS) * distance,
  };
}

/** Lets a player follow the ball by ear, when they turned that on in the settings. Call it before every picture. */
export default function createBallGuide() {
  let last = -Infinity;
  return (now: number, moment: Moment) => {
    if (!getPreferences().ballGuide) return;
    const cue = cueOf(moment);
    if (!cue || now - last < cue.waitMs) return;
    last = now;
    playSound(cue.isInLine ? 'guideHold' : 'guideMove', cue.pitch, cue.side);
  };
}
