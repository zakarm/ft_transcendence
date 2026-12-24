import { useEffect, useState } from 'react';

const INTRO_MS = 3200;

/** Where a practice match is, before and during play. "versus" leads to "match" by itself. */
export default function useStep<Step extends string>(first: Step | 'versus' | 'match') {
  const [step, setStep] = useState(first);
  // Grows with every step, so that a match with this key starts over
  const [round, setRound] = useState(0);

  const go = (next: typeof first) => {
    setStep(next);
    setRound((old) => old + 1);
  };

  useEffect(() => {
    if (step !== 'versus') return;
    const timer = setTimeout(() => setStep('match'), INTRO_MS);
    return () => clearTimeout(timer);
  }, [step]);

  return { step, round, go };
}
