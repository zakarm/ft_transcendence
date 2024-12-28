// Plays the tracks of tracks.mjs into public/assets/music. Run "npm run make-music" after a change. It needs ffmpeg.
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import createBand, { RATE } from './band.mjs';
import tracks from './tracks.mjs';

/* An MP3 starts and ends with a little silence. Each file therefore goes on for this long beyond both ends of the
   track, and the player repeats the part between. The same as MARGIN in src/lib/music.ts. */
const MARGIN_SECONDS = 0.5;
const BITRATE = '72k';
/* How loud each track is on average, compared to the loudest a file can hold. */
const LOUDNESS = 0.13;

/** Rounds off the highest peaks, so that the rest can be louder. */
const soften = (value) => Math.tanh(value * 1.1) / 1.1;

for (const [name, { tempo, beats, write }] of Object.entries(tracks)) {
  const { band, mix } = createBand(tempo, beats);
  write(band);
  const ears = mix();
  const { length } = ears[0];
  const power = ears.reduce((sum, ear) => sum + ear.reduce((total, value) => total + value * value, 0), 0);
  const scale = LOUDNESS / Math.sqrt(power / (2 * length));

  const margin = MARGIN_SECONDS * RATE;
  const samples = new Float32Array(2 * (length + 2 * margin));
  for (let i = 0; i < samples.length; i++) {
    const place = (Math.floor(i / 2) - margin + length) % length;
    samples[i] = soften(ears[i % 2][place] * scale);
  }

  const file = fileURLToPath(new URL(`../../public/assets/music/${name}.mp3`, import.meta.url));
  const input = ['-f', 'f32le', '-ar', RATE, '-ac', 2, '-i', '-'];
  const output = ['-c:a', 'libmp3lame', '-b:a', BITRATE, '-ar', 32_000, '-map_metadata', -1, file];
  const { status, error } = spawnSync('ffmpeg', ['-v', 'error', '-y', ...input, ...output].map(String), {
    input: new Uint8Array(samples.buffer),
    stdio: ['pipe', 'inherit', 'inherit'],
  });
  if (error || status) throw error ?? new Error(`ffmpeg could not write ${file}`);
  console.log(`${name}.mp3 repeats after ${beats} beats at ${tempo} a minute. src/lib/music.ts has to know both.`);
}
