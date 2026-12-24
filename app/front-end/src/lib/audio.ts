let context: AudioContext | undefined;

/** What the sounds and the music play on. Undefined until the player touches the page, when browsers allow sound. */
export function getAudio(): AudioContext | undefined {
  if (!context && navigator.userActivation && !navigator.userActivation.hasBeenActive) return undefined;
  return (context ??= new AudioContext());
}

export function createNoise(audio: BaseAudioContext, seconds: number) {
  const noise = audio.createBuffer(1, audio.sampleRate * seconds, audio.sampleRate);
  const samples = noise.getChannelData(0);
  for (let i = 0; i < samples.length; i++) samples[i] = Math.random() * 2 - 1;
  return noise;
}
