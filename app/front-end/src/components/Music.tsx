'use client';

import { useEffect } from 'react';
import { listenForMusic, setMusicVolume } from '@/lib/music';
import { usePreferences } from '@/lib/preferences';

/* The ball guide has to be heard over the music. */
const UNDER_GUIDE = 0.3;

/** Plays the game's music on every page, as loud as the player wants it. */
export default function Music() {
  const { sound, music, musicVolume, ballGuide } = usePreferences();
  useEffect(listenForMusic, []);
  useEffect(() => {
    // Loudness is heard on a curve, like the volume of the sounds
    setMusicVolume(sound && music ? (musicVolume / 100) ** 2 * (ballGuide ? UNDER_GUIDE : 1) : 0);
  }, [sound, music, musicVolume, ballGuide]);
  return null;
}
