import { useSyncExternalStore } from 'react';
import { preferencesKey as key } from './motionScript';

/** Choices that belong to this device rather than to the account. */
export interface Preferences {
  /** Everything that can be heard, the music too. */
  sound: boolean;
  /** Of the sound effects, from 0 to 100. */
  volume: number;
  music: boolean;
  /** From 0 to 100. */
  musicVolume: number;
  motion: 'device' | 'reduced' | 'full';
  contrast: 'device' | 'high' | 'standard';
  /** In percent of the usual size. */
  textSize: TextSize;
  /** Tells by ear where the ball is. */
  ballGuide: boolean;
}

export const textSizes = [100, 115, 130, 150] as const;
export type TextSize = (typeof textSizes)[number];

const defaults: Preferences = {
  sound: true,
  volume: 60,
  music: true,
  musicVolume: 50,
  motion: 'device',
  contrast: 'device',
  textSize: 100,
  ballGuide: false,
};
/** Changes on the device that the page has to follow. */
const deviceChoices = ['(prefers-reduced-motion: reduce)', '(prefers-contrast: more)'];
const listeners = new Set<() => void>();
let current: Preferences | undefined;

function read(): Preferences {
  try {
    return { ...defaults, ...JSON.parse(localStorage.getItem(key) ?? '{}') };
  } catch {
    return defaults;
  }
}

export function getPreferences(): Preferences {
  if (typeof window === 'undefined') return defaults;
  return (current ??= read());
}

export function setPreferences(change: Partial<Preferences>) {
  current = { ...getPreferences(), ...change };
  try {
    localStorage.setItem(key, JSON.stringify(current));
  } catch {
    // Private windows can refuse to store. The choice then lasts until the page closes.
  }
  apply();
}

/** Back to how the game is on a new device. */
export function resetPreferences() {
  current = defaults;
  try {
    localStorage.removeItem(key);
  } catch {
    // Nothing was stored either
  }
  apply();
}

function apply() {
  const { dataset, style } = document.documentElement;
  const { textSize } = getPreferences();
  dataset.motion = motionIsReduced() ? 'reduced' : 'full';
  dataset.contrast = contrastIsHigh() ? 'high' : 'standard';
  style.fontSize = textSize > 100 ? `${textSize}%` : '';
  dataset.text = textSize > 100 ? 'large' : 'standard';
  listeners.forEach((listener) => listener());
}

/** For effects made in JavaScript. Style sheets use [data-motion='reduced'] instead. */
export function motionIsReduced() {
  const { motion } = getPreferences();
  if (motion !== 'device') return motion === 'reduced';
  return typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/** For colors chosen in JavaScript. Style sheets use the tokens, which [data-contrast='high'] changes. */
export function contrastIsHigh() {
  const { contrast } = getPreferences();
  if (contrast !== 'device') return contrast === 'high';
  return typeof window !== 'undefined' && window.matchMedia('(prefers-contrast: more)').matches;
}

function subscribe(listener: () => void) {
  if (listeners.size === 0) {
    window.addEventListener('storage', onStorage);
    deviceChoices.forEach((choice) => window.matchMedia(choice).addEventListener('change', apply));
  }
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
    if (listeners.size === 0) {
      window.removeEventListener('storage', onStorage);
      deviceChoices.forEach((choice) => window.matchMedia(choice).removeEventListener('change', apply));
    }
  };
}

// Another tab changed them
function onStorage(event: StorageEvent) {
  if (event.key !== key && event.key !== null) return;
  current = read();
  apply();
}

export const usePreferences = () => useSyncExternalStore(subscribe, getPreferences, () => defaults);
