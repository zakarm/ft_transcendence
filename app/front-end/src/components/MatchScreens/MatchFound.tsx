import { useEffect, useRef, useState } from 'react';
import type { LobbyState } from '@/lib/game/messages';
import { t } from '@/lib/text';
import useCountdown from '@/lib/useCountdown';
import styles from './MatchFound.module.css';

interface Props {
  lobby: LobbyState;
  /** The seat of this player. */
  seat: number;
  /** Said to those who have accepted. */
  waiting?: string;
  onAnswer: (answer: 'accept' | 'decline') => void;
}

/** An opponent was found, and both players have a few seconds to accept. */
export default function MatchFound({ lobby, seat, waiting = t('match.found.wait'), onAnswer }: Props) {
  const [total] = useState(() => Math.max(1, (lobby.endsAt - performance.now()) / 1000));
  const left = useCountdown(lobby.endsAt);
  const accepted = lobby.accepted.includes(seat);
  const acceptButton = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    acceptButton.current?.focus();
    // For players who wait in another tab
    const { title } = document;
    document.title = t('match.found.title');
    return () => {
      document.title = title;
    };
  }, []);

  return (
    <div className={styles.screen} role="dialog" aria-modal="true" aria-labelledby="match-found">
      <div className={`${styles.medal} ${accepted ? styles.accepted : ''}`}>
        <svg className={styles.ring} viewBox="0 0 200 224" aria-hidden>
          <path d={hexagon} />
          <path d={hexagon} pathLength={1} style={{ strokeDashoffset: 1 - left / total }} />
        </svg>
        <h2 id="match-found" className={styles.title}>
          {t(accepted ? 'match.found.accepted' : 'match.found.title')}
        </h2>
        <p className={styles.seconds} aria-label={t('match.found.seconds', { count: Math.ceil(left) })}>
          {Math.ceil(left)}
        </p>
        {accepted ? (
          <p className={styles.wait} role="status">
            {waiting}
          </p>
        ) : (
          <button
            ref={acceptButton}
            type="button"
            className="button hero"
            data-sound="confirm"
            onClick={() => onAnswer('accept')}
          >
            {t('match.found.accept')}
          </button>
        )}
      </div>
      <button
        type="button"
        className={`button quiet small ${styles.decline}`}
        data-sound="back"
        disabled={accepted}
        onClick={() => onAnswer('decline')}
      >
        {t('match.found.decline')}
      </button>
    </div>
  );
}

const hexagon = 'M100 4 196 58v108l-96 54-96-54V58Z';
