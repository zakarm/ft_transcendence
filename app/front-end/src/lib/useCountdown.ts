import { useEffect, useState } from 'react';

/** Seconds until a moment on the clock of performance.now(), ten times a second. */
export default function useCountdown(endsAt: number) {
  const left = () => Math.max(0, (endsAt - performance.now()) / 1000);
  const [seconds, setSeconds] = useState(left);
  useEffect(() => {
    setSeconds(left());
    const timer = setInterval(() => setSeconds(left()), 100);
    return () => clearInterval(timer);
  }, [endsAt]);
  return seconds;
}
