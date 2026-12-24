import { useState } from 'react';
import useCountdown from '@/lib/useCountdown';
import { t } from '@/lib/text';
import styles from './Timer.module.css';

const HURRY = 5;

/** Seconds left, in red at the end. */
export default function Timer({ endsAt }: { endsAt: number }) {
  const [total] = useState(() => Math.max(1, (endsAt - performance.now()) / 1000));
  const seconds = useCountdown(endsAt);
  const left = Math.ceil(seconds);
  return (
    <span
      className={`${styles.timer} ${left <= HURRY ? styles.hurry : ''}`}
      style={{ '--left': `${(seconds / total) * 100}%` } as React.CSSProperties}
      role="timer"
      aria-label={t('match.found.seconds', { count: left })}
    >
      {left}
    </span>
  );
}
