/* The game's own music, in D minor like the sounds of a result. Notes are MIDI numbers: 60 is the middle C. */

/* A phrase is a list of notes: when each starts and how long it lasts, in beats, and the note. */

/* Each chord and each phrase lasts two bars. */
const PHRASE = 8;
const beatsOf = (count) => Array.from({ length: count }, (_, beat) => beat);

const calm = {
  dm: { root: 38, notes: [53, 57, 60, 64] },
  bb: { root: 34, notes: [53, 57, 60, 62] },
  f: { root: 41, notes: [52, 55, 57, 60] },
  c: { root: 36, notes: [50, 55, 57, 64] },
  gm: { root: 43, notes: [53, 57, 58, 62] },
  a: { root: 33, notes: [52, 55, 57, 62] },
};

const calmChords = [
  ...[calm.dm, calm.bb, calm.f, calm.c],
  ...[calm.gm, calm.dm, calm.bb, calm.a],
  ...[calm.dm, calm.bb, calm.f, calm.c],
];
/* The first time around there is no melody yet. */
const calmMelody = [
  ...[[], [], [], []],
  [
    [2, 1, 74],
    [3, 1, 77],
    [4, 3, 81],
  ],
  [
    [2, 1, 77],
    [3, 1, 76],
    [4, 3, 74],
  ],
  [
    [2, 1, 77],
    [3, 1, 81],
    [4, 3, 84],
  ],
  [
    [2, 1, 81],
    [3, 1, 79],
    [4, 3, 76],
  ],
  [
    [0, 1.5, 81],
    [1.5, 0.5, 79],
    [2, 1, 77],
    [3, 1, 76],
    [4, 3, 77],
  ],
  [
    [0, 1.5, 74],
    [1.5, 0.5, 77],
    [2, 2, 81],
    [4.5, 0.5, 79],
    [5, 2, 77],
  ],
  [
    [0, 1.5, 76],
    [1.5, 0.5, 79],
    [2, 2, 84],
    [4, 1, 81],
    [5, 2, 79],
  ],
  [
    [0, 1, 76],
    [1, 1, 79],
    [2, 3, 74],
    [6, 1, 76],
    [7, 1, 77],
  ],
];
const calmPlucks = [0, 2, 1, 3, 2, 1, 3, 2];

function writeCalm({ pad, bass, pluck, bell, kick, snare, hat }) {
  calmChords.forEach(({ root, notes }, index) => {
    const start = index * PHRASE;
    pad(start, PHRASE, notes);
    [0, 4].forEach((beat) => {
      bass(start + beat, 1.6, root);
      bass(start + beat + 2.5, 1.2, root + (beat ? 7 : 0), 0.16);
    });
    beatsOf(2 * PHRASE).forEach((step) => {
      // A rest now and then lets it breathe
      if (step % 16 === 7 || step % 16 === 14) return;
      pluck(start + step / 2, notes[calmPlucks[step % 8]] + 12, step % 4 ? 0.06 : 0.09, step % 2 ? 0.45 : -0.45);
    });
    calmMelody[index].forEach(([at, length, note]) => bell(start + at, length, note));
    if (index < 2) return;
    [0, 2.5, 4, 6.5].forEach((beat) => kick(start + beat, 0.32));
    [1, 3, 5, 7].forEach((beat) => snare(start + beat, 0.24));
    beatsOf(2 * PHRASE).forEach((step) => hat(start + step / 2, step % 2 ? 0.15 : 0.08));
  });
}

const fast = {
  dm: { root: 38, notes: [62, 65, 69] },
  bb: { root: 34, notes: [62, 65, 70] },
  f: { root: 41, notes: [60, 65, 69] },
  c: { root: 36, notes: [60, 64, 67] },
  gm: { root: 43, notes: [62, 67, 70] },
  a: { root: 33, notes: [61, 64, 69] },
};

const fastChords = [
  ...[fast.dm, fast.bb, fast.f, fast.c],
  ...[fast.dm, fast.bb, fast.gm, fast.a],
  ...[fast.bb, fast.c, fast.dm, fast.a],
  ...[fast.dm, fast.bb, fast.f, fast.c],
];
const theme = [
  [
    [0, 0.75, 74],
    [0.75, 0.75, 77],
    [1.5, 1.5, 81],
    [3, 0.5, 79],
    [3.5, 0.5, 77],
    [4, 2.5, 76],
    [6.5, 1.5, 77],
  ],
  [
    [0, 0.75, 74],
    [0.75, 0.75, 77],
    [1.5, 1.5, 82],
    [3, 0.5, 81],
    [3.5, 0.5, 79],
    [4, 3, 77],
  ],
];
const fastMelody = [
  ...[[], [], [], []],
  ...theme,
  [
    [0, 0.75, 79],
    [0.75, 0.75, 77],
    [1.5, 1.5, 74],
    [3, 1, 77],
    [4, 1.5, 79],
    [5.5, 2, 82],
  ],
  [
    [0, 1.5, 81],
    [1.5, 1.5, 76],
    [3, 1, 79],
    [4, 3, 73],
  ],
  ...[[], [], [], []],
  ...theme,
  [
    [0, 0.75, 77],
    [0.75, 0.75, 81],
    [1.5, 1.5, 84],
    [3, 0.5, 81],
    [3.5, 0.5, 79],
    [4, 3, 81],
  ],
  [
    [0, 1.5, 79],
    [1.5, 1.5, 76],
    [3, 1, 72],
    [4, 2.5, 74],
    [6.5, 1.5, 76],
  ],
];
const fastPlucks = [0, 1, 2, 1, 0, 2, 1, 2];

function writeFast({ pad, bass, pluck, lead, kick, snare, hat }) {
  fastChords.forEach(({ root, notes }, index) => {
    const start = index * PHRASE;
    const part = Math.floor(index / 4);
    /* The third part holds back, so that the last one arrives. */
    const isBreak = part === 2;
    pad(start, PHRASE, notes, isBreak ? 0.06 : 0.035);
    beatsOf(2 * PHRASE).forEach((step) => {
      if (isBreak && step % 4) return;
      bass(start + step / 2, isBreak ? 1.8 : 0.42, root + (step % 4 === 3 ? 12 : 0), step % 2 ? 0.2 : 0.15);
    });
    beatsOf(4 * PHRASE).forEach((step) => {
      const gain = (step % 4 ? 0.045 : 0.075) * (isBreak ? 1.2 : 1);
      pluck(start + step / 4, notes[fastPlucks[step % 8]] + 12, gain, step % 2 ? 0.5 : -0.5);
    });
    fastMelody[index].forEach(([at, length, note]) => lead(start + at, length, note));
    beatsOf(PHRASE).forEach((beat) => {
      if (!isBreak) kick(start + beat, 0.5);
      if (!isBreak && beat % 2) snare(start + beat, 0.5);
      if (part > 0) hat(start + beat + 0.5, 0.2);
    });
    // A roll leads out of the break
    if (index === 11) beatsOf(16).forEach((step) => snare(start + 4 + step / 4, 0.1 + step * 0.024));
  });
}

/** Tempos are in beats per minute. */
export default {
  menu: { tempo: 88, beats: calmChords.length * PHRASE, write: writeCalm },
  match: { tempo: 124, beats: fastChords.length * PHRASE, write: writeFast },
};
