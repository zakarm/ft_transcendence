import { useEffect, useRef } from 'react';

/* A moment to see the ball out before the replay, and to see it again after. */
const BEFORE_MS = 350;
const AFTER_MS = 250;

/** Shows the last point again once the match is over. The table sets what starts the replay and says how long it takes. */
export default function useReplay(isOver: boolean, onReplayed?: () => void) {
  const start = useRef<() => number>(() => 0);
  useEffect(() => {
    if (!isOver) return;
    let timer = setTimeout(() => {
      timer = setTimeout(() => onReplayed?.(), start.current() + AFTER_MS);
    }, BEFORE_MS);
    return () => clearTimeout(timer);
  }, [isOver]);
  return start;
}
