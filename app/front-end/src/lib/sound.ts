import { createNoise, getAudio } from './audio';
import { getPreferences } from './preferences';

interface Note {
  /** Seconds after the sound starts. */
  at?: number;
  length: number;
  gain: number;
  /** Start and end frequency. For noise, those of the filter it goes through. */
  from: number;
  to?: number;
  wave: OscillatorType | 'noise';
}

/*
 * Every sound is made here, from two materials: "wood" is a short falling tone, like a ball on a paddle, and
 * noise is the air around it. Results are played on fifths of D.
 */
const wood = (from: number, gain: number, at = 0): Note => ({
  at,
  length: 0.07,
  gain,
  from,
  to: from * 0.55,
  wave: 'triangle',
});
const tick = (from: number, gain: number, at = 0): Note => ({ at, length: 0.03, gain, from, wave: 'noise' });
const swish = (from: number, to: number, length: number, gain: number, at = 0): Note => ({
  at,
  length,
  gain,
  from,
  to,
  wave: 'noise',
});
const tone = (from: number, at: number, length: number, gain: number, wave: OscillatorType = 'triangle'): Note => ({
  at,
  length,
  gain,
  from,
  wave,
});

const sounds = {
  /** Pointing at a control, and at something large. */
  point: [tick(6400, 0.035)],
  hover: [tick(5200, 0.06)],
  select: [wood(760, 0.22), tick(3800, 0.12)],
  /** The main action of a screen. */
  confirm: [wood(520, 0.3), wood(1040, 0.24, 0.07), swish(900, 5200, 0.16, 0.12, 0.04)],
  back: [wood(560, 0.2), wood(380, 0.18, 0.06)],
  toggle: [tick(2600, 0.16), wood(980, 0.14, 0.02)],
  message: [tone(880, 0, 0.12, 0.16), tone(1174.7, 0.09, 0.2, 0.16)],
  /** The ball guide: the paddle has to move, or is in line with the ball. */
  guideMove: [{ length: 0.07, gain: 0.34, from: 740, wave: 'triangle' }],
  guideHold: [{ length: 0.06, gain: 0.3, from: 1175, wave: 'triangle' }],
  success: [tone(587.3, 0, 0.12, 0.16), tone(880, 0.08, 0.26, 0.18)],
  error: [tone(196, 0, 0.14, 0.2, 'square'), tone(146.8, 0.11, 0.22, 0.18, 'square')],
  /** An opponent was found and the player has to answer. */
  found: [
    swish(300, 4200, 0.35, 0.16),
    tone(293.7, 0.3, 0.7, 0.26, 'sawtooth'),
    tone(440, 0.3, 0.7, 0.2),
    tone(880, 0.42, 0.8, 0.16),
  ],
  count: [wood(660, 0.3), tick(2400, 0.12)],
  serve: [swish(700, 2600, 0.16, 0.12)],
  hit: [wood(1150, 0.34), tick(4200, 0.2)],
  wall: [wood(620, 0.2)],
  /** The gate in the middle of the table. */
  gate: [wood(320, 0.32), tone(196, 0, 0.18, 0.12)],
  /** Enough energy for an attack. */
  ready: [tone(587.3, 0, 0.09, 0.12), tone(1174.7, 0.06, 0.16, 0.12)],
  attack: [swish(300, 3600, 0.22, 0.2), tone(440, 0.04, 0.24, 0.18, 'sawtooth')],
  strike: [swish(5000, 500, 0.25, 0.2), tone(293.7, 0, 0.18, 0.18, 'sawtooth')],
  orb: [tone(880, 0, 0.1, 0.16), tone(1318.5, 0.06, 0.12, 0.16), tone(1760, 0.12, 0.2, 0.14)],
  /** A barrier or a shield saved a goal. */
  block: [wood(260, 0.4), tone(220, 0, 0.3, 0.2, 'square')],
  score: [tone(587.3, 0, 0.1, 0.2), tone(880, 0.07, 0.24, 0.22), swish(1200, 6000, 0.2, 0.12)],
  conceded: [tone(293.7, 0, 0.12, 0.2), tone(220, 0.08, 0.26, 0.2)],
  victory: [
    swish(400, 7000, 0.5, 0.16),
    tone(293.7, 0.08, 1.4, 0.22, 'sawtooth'),
    tone(587.3, 0.08, 0.3, 0.2),
    tone(880, 0.26, 0.3, 0.2),
    tone(1174.7, 0.44, 1.1, 0.22),
  ],
  defeat: [
    swish(3000, 200, 0.7, 0.14),
    tone(220, 0, 0.5, 0.2, 'sawtooth'),
    tone(174.6, 0.3, 0.5, 0.18, 'sawtooth'),
    tone(146.8, 0.6, 1.1, 0.2, 'sawtooth'),
  ],
} satisfies Record<string, Note[]>;

export type SoundName = keyof typeof sounds;

export const soundNames = Object.keys(sounds) as SoundName[];

let output: GainNode | undefined;
let noise: AudioBuffer;

function open(audio: AudioContext) {
  output = audio.createGain();
  // Takes the edge off the square and saw waves, and keeps sounds that overlap from clipping
  const soften = audio.createBiquadFilter();
  soften.frequency.value = 7500;
  output.connect(soften).connect(audio.createDynamicsCompressor()).connect(audio.destination);
  noise = createNoise(audio, 1);
  return output;
}

function playNote(
  audio: AudioContext,
  output: AudioNode,
  start: number,
  { at = 0, length, gain, from, to = from, wave }: Note,
  pitchFactor: number,
  /** From -1, the left ear, to 1, the right one. */
  side = 0,
) {
  const begin = start + at;
  const end = begin + length;
  const level = audio.createGain();
  level.gain.setValueAtTime(0.0001, begin);
  level.gain.exponentialRampToValueAtTime(gain, begin + Math.min(0.006, length / 4));
  level.gain.exponentialRampToValueAtTime(0.0001, end);
  const panner = side ? audio.createStereoPanner() : undefined;
  if (panner) panner.pan.value = side;
  if (panner) level.connect(panner).connect(output);
  else level.connect(output);

  let source: AudioScheduledSourceNode;
  let pitch: AudioParam;
  if (wave === 'noise') {
    const player = audio.createBufferSource();
    player.buffer = noise;
    player.loop = true;
    const filter = audio.createBiquadFilter();
    filter.type = 'bandpass';
    pitch = filter.frequency;
    player.connect(filter).connect(level);
    source = player;
  } else {
    const player = audio.createOscillator();
    player.type = wave;
    pitch = player.frequency;
    player.connect(level);
    source = player;
  }
  pitch.setValueAtTime(from * pitchFactor, begin);
  pitch.exponentialRampToValueAtTime(to * pitchFactor, end);
  source.start(begin);
  source.stop(end);
  source.onended = () => {
    level.disconnect();
    panner?.disconnect();
  };
}

/**
 * Plays a sound, unless the player muted them or has not touched the page yet, when browsers refuse sound.
 * A pitch of 2 is an octave higher, and a side of -1 is the left ear.
 */
export async function playSound(name: SoundName, pitch = 1, side = 0) {
  const { sound, volume } = getPreferences();
  if (!sound || volume === 0 || document.hidden) return;
  try {
    const audio = getAudio();
    if (!audio) return;
    if (audio.state !== 'running') {
      const asked = performance.now();
      await audio.resume();
      // Too late to belong to what the player did
      if (performance.now() - asked > 300) return;
    }
    // Loudness is heard on a curve, so half way on the slider sounds like half
    const out = output ?? open(audio);
    out.gain.value = (volume / 100) ** 2;
    sounds[name].forEach((note) => playNote(audio, out, audio.currentTime, note, pitch, side));
  } catch {
    // No sound output on this device
  }
}
