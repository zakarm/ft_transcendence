/* The square table for four, with the same numbers as game/engine/four.py. */

export const SEATS = [1, 2, 3, 4];
export const LIVES = 5;
export const HALF = 4;
export const CORNER = 0.6;
export const GOAL_WIDTH = 2 * (HALF - CORNER);
export const PADDLE_LENGTH = 1.3;
export const PADDLE_OUT = HALF - 0.2;
export const GATE_REACH = 0.8;

/** Which way the side of each seat is from the middle, as x and z. */
const out: Record<number, [number, number]> = { 1: [1, 0], 2: [-1, 0], 3: [0, 1], 4: [0, -1] };

/** A place or a direction as a player sees it. Their own side is where x is positive, like on the table for two. */
export function seenBy(seat: number, x: number, z: number): [x: number, z: number] {
  const [outX, outZ] = out[seat];
  return [x * outX + z * outZ, z * outX - x * outZ];
}

/** Which way a side is from the middle, as the viewer sees the table. */
export const sideOf = (seat: number, viewer: number) => seenBy(viewer, ...out[seat]);

/** The same as an angle from x towards z. */
export function angleOf(seat: number, viewer: number) {
  const [x, z] = sideOf(seat, viewer);
  return Math.atan2(z, x);
}

export type Spot = 'me' | 'left' | 'ahead' | 'right';

/** Where a player sits on the viewer's screen. */
export function spotOf(seat: number, viewer: number): Spot {
  const [x, z] = sideOf(seat, viewer);
  if (x) return x > 0 ? 'me' : 'ahead';
  return z > 0 ? 'left' : 'right';
}

/** Everyone sees themselves in red. The colors differ in brightness as well as in hue. */
const colors: Record<Spot, string> = { me: '#ff4755', left: '#4fe3cf', ahead: '#ffc857', right: '#a98bff' };
export const colorOf = (seat: number, viewer: number) => colors[spotOf(seat, viewer)];
