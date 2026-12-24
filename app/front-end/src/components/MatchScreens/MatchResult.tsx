import { useEffect, useRef, useState } from 'react';
import Slab from '@/components/Slab/Slab';
import slab from '@/components/Slab/Slab.module.css';
import Figures from '@/components/stats/Figures';
import Phrase from '@/components/Phrase/Phrase';
import { type ArenaId, arenaText } from '@/lib/game/arsenal';
import { characterOf } from '@/lib/game/characters';
import type { MatchResult as Result, Reward } from '@/lib/game/messages';
import { playSound } from '@/lib/sound';
import { formatDuration, formatHits, formatSpeed } from '@/lib/stats';
import { t } from '@/lib/text';
import type { Fighter } from './VersusIntro';
import RewardPanel from './RewardPanel';
import styles from './MatchResult.module.css';

interface Props {
  game?: 'pong' | 'hockey';
  won: boolean;
  /** Instead of "Victory" or "Defeat", when two people played at one keyboard. */
  title?: string;
  /** This player, or the winner of a match at one keyboard, then the other one. */
  fighters: [Fighter, Fighter];
  score: [number, number];
  summary: Result['summary'];
  arena?: ArenaId | null;
  /** The seat of the first fighter. */
  seat: 1 | 2;
  /** Undefined for practice, and null until the server has counted a ranked match. */
  reward?: Reward | null;
  note?: string;
  /** The buttons. */
  children?: React.ReactNode;
}

const BANNER_MS = 1700;

/** The most points in a row. */
function longestRun({ points }: Result['summary'], seat: number) {
  let run = 0;
  return points.reduce((best, point) => {
    run = point.seat === seat ? run + 1 : 0;
    return Math.max(best, run);
  }, 0);
}

/** The end of a match: one word across the screen, then what the match was worth and where to go next. */
export default function MatchResult({
  game = 'pong',
  won,
  title,
  fighters,
  score,
  summary,
  arena,
  seat,
  reward,
  note,
  children,
}: Props) {
  const [isBanner, setIsBanner] = useState(true);
  const [me, rival] = fighters;
  const character = characterOf(me.character);
  const word = title ?? t(won ? 'match.result.victory' : 'match.result.defeat');

  useEffect(() => {
    playSound(won ? 'victory' : 'defeat');
    const timer = setTimeout(() => setIsBanner(false), BANNER_MS);
    return () => clearTimeout(timer);
  }, []);
  // The table is gone, and with it the place of the keyboard
  const details = useRef<HTMLElement>(null);
  useEffect(() => {
    if (!isBanner) details.current?.focus({ preventScroll: true });
  }, [isBanner]);

  const look = won ? styles.won : styles.lost;

  if (isBanner)
    return (
      <div
        className={`${styles.banner} ${look}`}
        style={character && ({ '--color': character.color } as React.CSSProperties)}
        role="status"
        onClick={() => setIsBanner(false)}
      >
        <div className={styles.band}>
          <p className={title ? styles.long : undefined}>{word}</p>
        </div>
      </div>
    );

  return (
    <section
      ref={details}
      tabIndex={-1}
      className={`${slab.screen} ${look}`}
      aria-label={`${word}, ${score[0]}–${score[1]}`}
    >
      <Slab character={me.character} picture={me.imageUrl} isDrained={!won} />
      <div className={slab.words}>
        <h2 className={`${styles.word} ${title ? styles.long : ''}`}>{word}</h2>
        <p className={styles.score}>
          <b>
            {score[0]}–{score[1]}
          </b>
          <span>
            <Phrase text="match.result.against" values={{ name: <strong>{rival.name}</strong> }} />
            <small>
              {arena
                ? t('match.result.where', { arena: arenaText(arena).name, time: formatDuration(summary.seconds) })
                : formatDuration(summary.seconds)}
            </small>
          </span>
        </p>
        {reward !== undefined && <RewardPanel reward={reward} />}
        <Figures
          figures={[
            { label: t('match.result.rally'), value: formatHits(summary.longest_rally) },
            {
              label: t(game === 'hockey' ? 'hockey.speed' : 'match.result.speed'),
              value: formatSpeed(summary.top_ball_speed),
            },
            { label: t(game === 'hockey' ? 'hockey.run' : 'match.result.run'), value: longestRun(summary, seat) },
          ]}
        />
        {note && <p className={styles.note}>{note}</p>}
        <div className={styles.actions}>{children}</div>
      </div>
    </section>
  );
}
