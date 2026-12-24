export const RATE = 44_100;

/* The same noise every time, so that a track only changes when its notes do. */
let seed = 1;
const noise = () => {
  seed = (Math.imul(seed, 1_664_525) + 1_013_904_223) | 0;
  return seed / 2 ** 31;
};

const pitchOf = (note) => 440 * 2 ** ((note - 69) / 12);

const sine = (phase) => Math.sin(2 * Math.PI * phase);
const triangle = (phase) => 1 - 4 * Math.abs(phase - 0.5);
/** A saw whose jump is rounded, because a sharp one rings with tones that aren't in the music. */
const saw = (phase, step) => {
  let value = 2 * phase - 1;
  if (phase < step) value += (1 - phase / step) ** 2;
  else if (phase > 1 - step) value -= (1 - (1 - phase) / step) ** 2;
  return value;
};

/** Rises quickly, then dies away like something that was struck. */
const struck = (seconds, rise, fall) => Math.min(1, seconds / rise) * Math.exp((-5 * seconds) / fall);

/** Low, band and high pass of the same signal. */
function createFilter(damping = 1.2) {
  let [low, band] = [0, 0];
  return (input, frequency) => {
    const pace = Math.tan((Math.PI * Math.min(frequency, RATE * 0.45)) / RATE);
    const scale = 1 / (1 + pace * (pace + damping));
    const high = (input - low - (pace + damping) * band) * scale;
    const middle = pace * high + band;
    band = pace * high + middle;
    const bottom = pace * middle + low;
    low = pace * middle + bottom;
    return { low: bottom, band: middle, high };
  };
}

/**
 * The instruments. Times and lengths are in beats, notes are MIDI numbers, and a side is -1 for the left ear and 1 for
 * the right one. The track is a circle: what rings after its end is heard at its beginning, so it repeats without a
 * seam.
 */
export default function createBand(tempo, beats) {
  const secondsPerBeat = 60 / tempo;
  const length = Math.round(beats * secondsPerBeat * RATE);
  const createBus = () => [new Float32Array(length), new Float32Array(length)];
  const [dry, pads, basses, echo, hall] = Array.from({ length: 5 }, createBus);
  /** How far the pad and the bass step back for a kick, at each moment. */
  const room = new Float32Array(length).fill(1);

  /** Adds a sound to a bus, sample by sample. */
  const add = (bus, beat, seconds, side, soundAt) => {
    const start = Math.round(beat * secondsPerBeat * RATE);
    const [left, right] = [Math.cos(((side + 1) * Math.PI) / 4), Math.sin(((side + 1) * Math.PI) / 4)];
    for (let i = 0; i < seconds * RATE; i++) {
      const value = soundAt(i / RATE);
      const place = (start + i) % length;
      bus[0][place] += value * left;
      bus[1][place] += value * right;
    }
  };
  const createWave = (shape, frequency, phase = 0) => {
    const step = frequency / RATE;
    return () => {
      phase = (phase + step) % 1;
      return shape(phase, step);
    };
  };
  const detuned = (frequency, cents) => frequency * 2 ** (cents / 1200);

  const band = {
    /** Held chords, in the background. */
    pad(beat, beatsLong, notes, gain = 0.05) {
      const held = beatsLong * secondsPerBeat;
      notes.forEach((note) =>
        [-9, 0, 9].forEach((cents) => {
          const wave = createWave(saw, detuned(pitchOf(note), cents), Math.abs(noise()));
          const filter = createFilter();
          add(pads, beat, held + 1.2, cents / 12, (seconds) => {
            const level = Math.min(1, seconds / 0.8) * Math.min(1, (held + 1.2 - seconds) / 1.2);
            // Opens and closes slowly, as if it breathed
            const brightness = 750 + 450 * Math.sin((Math.PI * seconds) / (held + 1.2));
            return filter(wave(), brightness).low * level * gain;
          });
        }),
      );
    },
    bass(beat, beatsLong, note, gain = 0.22) {
      const held = beatsLong * secondsPerBeat;
      const [body, edge] = [createWave(triangle, pitchOf(note), 0.25), createWave(saw, pitchOf(note), 0.5)];
      const filter = createFilter(0.9);
      add(basses, beat, held + 0.06, 0, (seconds) => {
        const level = Math.min(1, seconds / 0.006) * Math.min(1, (held + 0.06 - seconds) / 0.06);
        const pull = Math.exp(-seconds * 9);
        return (body() * 0.8 + filter(edge(), 180 + 900 * pull).low * 0.7) * level * (0.6 + 0.4 * pull) * gain;
      });
    },
    /** A short string. */
    pluck(beat, note, gain = 0.09, side = 0) {
      const wave = createWave(saw, pitchOf(note), 0.5);
      const under = createWave(triangle, pitchOf(note), 0.25);
      const filter = createFilter(0.8);
      const sound = (seconds) =>
        (filter(wave(), 500 + 3200 * Math.exp(-seconds * 16)).low + under()) * struck(seconds, 0.003, 0.5) * gain;
      add(dry, beat, 0.6, side, sound);
      add(echo, beat, 0.6, -side, sound);
    },
    /** The melody of calm music. */
    bell(beat, beatsLong, note, gain = 0.18) {
      const ring = beatsLong * secondsPerBeat + 1.2;
      const frequency = pitchOf(note);
      [dry, echo].forEach((bus) =>
        add(bus, beat, ring, 0, (seconds) => {
          // A second wave bends the first one while the note is struck, like metal
          const strike = sine((frequency * 2 * seconds) % 1) * 1.1 * Math.exp(-seconds * 5);
          return Math.sin(2 * Math.PI * frequency * seconds + strike) * struck(seconds, 0.006, ring) * gain;
        }),
      );
    },
    /** The melody of fast music. */
    lead(beat, beatsLong, note, gain = 0.09) {
      const held = beatsLong * secondsPerBeat;
      [-8, 8].forEach((cents) => {
        [dry, echo].forEach((bus) => {
          const wave = createWave(saw, detuned(pitchOf(note), cents), 0.5);
          const filter = createFilter(0.9);
          add(bus, beat, held + 0.08, cents / 16, (seconds) => {
            const level = Math.min(1, seconds / 0.012) * Math.min(1, (held + 0.08 - seconds) / 0.08);
            return filter(wave(), 1500 + 1800 * Math.exp(-seconds * 5)).low * level * gain;
          });
        });
      });
    },
    /** The drums. The pad and the bass make room for each kick. */
    kick(beat, gain = 0.5) {
      let phase = 0;
      add(dry, beat, 0.4, 0, (seconds) => {
        phase += (47 + 130 * Math.exp(-seconds * 32)) / RATE;
        return sine(phase % 1) * struck(seconds, 0.002, 0.5) * gain * 1.4;
      });
      const start = Math.round(beat * secondsPerBeat * RATE);
      const recovery = Math.min(0.26, secondsPerBeat * 0.5);
      for (let i = 0; i < recovery * RATE; i++) {
        const place = (start + i) % length;
        // It steps back within a few thousandths of a second, not at once, which would click
        const away = Math.min(1, i / (0.004 * RATE)) * (1 - i / (recovery * RATE));
        room[place] = Math.min(room[place], 1 - 1.3 * gain * away);
      }
    },
    snare(beat, gain = 0.6) {
      const filter = createFilter();
      const skin = createWave(triangle, 190, 0.25);
      const sound = (seconds) =>
        (filter(noise(), 2100).band * struck(seconds, 0.001, 0.32) + skin() * 0.35 * struck(seconds, 0.001, 0.14)) *
        gain;
      add(dry, beat, 0.35, 0, sound);
      add(hall, beat, 0.35, 0, (seconds) => sound(seconds) * 0.3);
    },
    hat(beat, gain = 0.2) {
      const filter = createFilter();
      add(dry, beat, 0.09, 0.2, (seconds) => filter(noise(), 7500).high * struck(seconds, 0.001, 0.09) * gain);
    },
  };

  /** Runs over a bus twice, because the end of the first round is what is heard at the beginning. */
  const goRound = (work) => {
    for (let i = 0; i < 2 * length; i++) work(i % length, i >= length);
  };

  /** Repeats a note after three quarters of a beat, from ear to ear and more quietly each time. */
  const addEcho = () => {
    const delay = Math.round(secondsPerBeat * 0.75 * RATE);
    const lines = [new Float32Array(delay), new Float32Array(delay)];
    let at = 0;
    goRound((i, isHeard) => {
      const [left, right] = [lines[0][at], lines[1][at]];
      lines[0][at] = echo[0][i] + right * 0.42;
      lines[1][at] = echo[1][i] + left * 0.42;
      at = (at + 1) % delay;
      if (!isHeard) return;
      dry[0][i] += left * 0.32;
      dry[1][i] += right * 0.32;
      hall[0][i] += left * 0.35 + echo[0][i] * 0.3;
      hall[1][i] += right * 0.35 + echo[1][i] * 0.3;
    });
  };

  /** A large room, after Freeverb: echoes too close together to tell apart. */
  const addHall = () => {
    [0, 1].forEach((ear) => {
      const lines = [1557, 1617, 1491, 1422, 1277, 1356, 1188, 1116].map((size) => new Float32Array(size + ear * 23));
      const dulled = lines.map(() => 0);
      const smears = [556, 441, 341, 225].map((size) => new Float32Array(size + ear * 23));
      let time = 0;
      goRound((i, isHeard) => {
        const input = hall[ear][i];
        let sum = 0;
        lines.forEach((line, index) => {
          const at = time % line.length;
          const out = line[at];
          dulled[index] += (out - dulled[index]) * 0.6;
          line[at] = input + dulled[index] * 0.86;
          sum += out;
        });
        smears.forEach((line) => {
          const at = time % line.length;
          const out = line[at];
          line[at] = sum + out * 0.5;
          sum = out - sum;
        });
        time++;
        if (isHeard) dry[ear][i] += sum * 0.07;
      });
    });
  };

  /** Everything together, for each ear. */
  const mix = () => {
    [0, 1].forEach((ear) => {
      for (let i = 0; i < length; i++) {
        const pad = pads[ear][i] * room[i];
        dry[ear][i] += pad + basses[ear][i] * room[i];
        hall[ear][i] += pad * 0.35;
      }
    });
    addEcho();
    addHall();
    return dry;
  };

  return { band, mix };
}
