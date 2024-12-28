import { useEffect } from 'react';
import { getAudio } from './audio';

/* How long each track is before it repeats, in seconds: its beats and its tempo, as in scripts/music/tracks.mjs. */
const tracks = { menu: (96 * 60) / 88, match: (128 * 60) / 124 };
type TrackName = keyof typeof tracks;

/* The files go on beyond both ends of the track, because players add silence there. See scripts/music/make.mjs. */
const MARGIN = 0.5;
/* How quickly the music comes, goes and follows the volume, in seconds. */
const FADE = 0.5;

interface Playing {
  name: TrackName;
  source: AudioBufferSourceNode;
  level: GainNode;
  /** The time of the audio at which the track would have been at its beginning. */
  origin: number;
}

let volume = 0;
/** The tables on the screen. */
let matches = 0;
let playing: Playing | undefined;
/** Only the last track is kept, because it takes some 25 MB. The browser keeps the files. */
let loaded: { name: TrackName; buffer: Promise<AudioBuffer> } | undefined;
/** Where each track goes on, in seconds. */
const places: Partial<Record<TrackName, number>> = {};

const wanted = (): TrackName | undefined => {
  if (!volume || document.hidden) return undefined;
  return matches ? 'match' : 'menu';
};

async function fetchTrack(audio: AudioContext, name: TrackName) {
  const response = await fetch(`/assets/music/${name}.mp3`);
  if (!response.ok) throw new Error(`No music: ${response.status}`);
  return audio.decodeAudioData(await response.arrayBuffer());
}

function stop(audio: AudioContext) {
  if (!playing) return;
  const { name, source, level, origin } = playing;
  playing = undefined;
  places[name] = (audio.currentTime - origin) % tracks[name];
  level.gain.setTargetAtTime(0, audio.currentTime, FADE / 3);
  source.stop(audio.currentTime + 2 * FADE);
  source.onended = () => level.disconnect();
}

/** Brings what is heard in line with the page: the right track, at the right volume, or none. */
async function update() {
  const name = wanted();
  const audio = name || playing ? getAudio() : undefined;
  if (!audio) return;
  if (playing && playing.name !== name) stop(audio);
  if (!name) return;
  if (playing) {
    playing.level.gain.setTargetAtTime(volume, audio.currentTime, FADE / 5);
    return;
  }

  let buffer: AudioBuffer;
  try {
    // Browsers that still refuse sound leave this waiting, and the next touch asks again
    if (audio.state !== 'running') await audio.resume();
    if (loaded?.name !== name) loaded = { name, buffer: fetchTrack(audio, name) };
    buffer = await loaded.buffer;
  } catch {
    // The next touch tries again. Until then the game goes on without music.
    if (loaded?.name === name) loaded = undefined;
    return;
  }
  // The player went elsewhere in the meantime, or it started already
  if (playing || wanted() !== name) return;
  const source = audio.createBufferSource();
  source.buffer = buffer;
  source.loop = true;
  source.loopStart = MARGIN;
  source.loopEnd = MARGIN + tracks[name];
  const level = audio.createGain();
  level.gain.value = 0;
  level.gain.setTargetAtTime(volume, audio.currentTime, FADE);
  source.connect(level).connect(audio.destination);
  const place = places[name] ?? 0;
  source.start(0, MARGIN + place);
  playing = { name, source, level, origin: audio.currentTime - place };
}

/** From 0, which stops the music, to 1. */
export function setMusicVolume(newVolume: number) {
  volume = newVolume;
  update();
}

/** Starts the music as soon as the browser allows sound, and keeps it out of tabs that nobody looks at. */
export function listenForMusic() {
  const events = ['pointerup', 'keydown'] as const;
  const onTouch = () => {
    if (!playing) update();
  };
  events.forEach((event) => document.addEventListener(event, onTouch, true));
  document.addEventListener('visibilitychange', update);
  return () => {
    events.forEach((event) => document.removeEventListener(event, onTouch, true));
    document.removeEventListener('visibilitychange', update);
  };
}

/** Plays the music of a match for as long as the table is on the screen. */
export function useMatchMusic() {
  useEffect(() => {
    matches++;
    update();
    return () => {
      matches--;
      update();
    };
  }, []);
}
