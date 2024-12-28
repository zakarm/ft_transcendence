'use client';

import { useEffect, useState } from 'react';
import styles from './Loader.module.css';
import { t } from '@/lib/text';

interface Props {
  label?: string;
  /** Replaces the label when the wait is long, which is nearly always a server that was asleep. */
  slowLabel?: string;
  /** How much room it takes: a panel, a page inside the menus, or the whole window. */
  size?: 'panel' | 'page' | 'fullscreen';
}

/** A short rally between two paddles. */
export default function Loader({ label = t('common.loading'), slowLabel = t('common.waking'), size = 'panel' }: Props) {
  const [isSlow, setIsSlow] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setIsSlow(true), 6000);
    return () => clearTimeout(timer);
  }, []);

  return (
    <div className={`${styles.loader} ${styles[size] ?? ''}`} role="status">
      <Rally />
      <p>{isSlow ? slowLabel : label}</p>
    </div>
  );
}

export const Rally = () => (
  <span className={styles.table} aria-hidden>
    <span className={styles.left} />
    <span className={styles.track}>
      <span className={styles.ball} />
    </span>
    <span className={styles.right} />
  </span>
);
