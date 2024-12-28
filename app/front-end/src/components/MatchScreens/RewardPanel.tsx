import { useEffect, useState } from 'react';
import Meter from '@/components/Meter/Meter';
import Change from '@/components/Career/Change';
import RankEmblem from '@/components/RankEmblem/RankEmblem';
import type { Reward } from '@/lib/game/messages';
import { rankName } from '@/lib/ranks';
import { playSound } from '@/lib/sound';
import { t } from '@/lib/text';
import styles from './RewardPanel.module.css';

const START_MS = 500;
const FILL_MS = 650;

/** How far a ranked match moved the player. The bar fills up from where it was, through a new rank if there is one. */
export default function RewardPanel({ reward }: { reward: Reward | null }) {
  const [crest, setCrest] = useState<Reward['crest_after']>(null);
  const [filled, setFilled] = useState(0);

  useEffect(() => {
    if (!reward) return;
    const { crest_before: before, crest_after: after } = reward;
    const timers: ReturnType<typeof setTimeout>[] = [];
    const later = (ms: number, step: () => void) => timers.push(setTimeout(step, ms));
    const isSame = rankName(before) === rankName(after);
    setCrest(before ?? after);
    setFilled(before?.progress ?? 0);
    if (isSame || !before)
      later(START_MS, () => {
        setCrest(after);
        setFilled(after?.progress ?? 100);
      });
    else {
      later(START_MS, () => setFilled(100));
      later(START_MS + FILL_MS, () => {
        // A new bar starts empty instead of running backwards
        setCrest(after);
        setFilled(0);
        playSound('success');
      });
      later(START_MS + FILL_MS + 60, () => setFilled(after?.progress ?? 100));
    }
    return () => timers.forEach(clearTimeout);
  }, [reward]);

  if (!reward)
    return (
      <div className={`panel gilded crowned ${styles.reward}`} role="status">
        <p className={styles.waiting}>{t('match.result.counting')}</p>
      </div>
    );

  const isNew = reward.crest_before && rankName(reward.crest_before) !== rankName(crest);
  // Rank 1 is the top
  const climbed = reward.rank_before - reward.rank_after;
  const movement = !reward.rank_before
    ? t('match.result.rankNew')
    : climbed > 0
      ? t('match.result.rankUp', { count: climbed })
      : climbed < 0
        ? t('match.result.rankDown', { count: -climbed })
        : t('match.result.rankSame');

  return (
    <div className={`panel gilded crowned ${styles.reward}`}>
      <RankEmblem rank={crest} className={styles.emblem} />
      <div>
        <p className={styles.line}>
          <strong className="honor">{rankName(crest)}</strong>
          {isNew && <span className={styles.up}>{t('match.result.newRank')}</span>}
          {reward.experience !== undefined && <b>{t('match.result.experience', { count: reward.experience })}</b>}
        </p>
        <Meter key={rankName(crest)} value={filled} max={100} label={rankName(crest)} />
        <p className={styles.note}>
          {crest?.next
            ? t('rank.next', { progress: crest.progress ?? 0, rank: rankName(crest.next) })
            : t(crest ? 'rank.top' : 'rank.none')}
        </p>
        {reward.rating_before !== undefined && reward.rating_after !== undefined && (
          <p className={styles.note}>
            {t('leaderboard.rating')}: <Change before={reward.rating_before} after={reward.rating_after} />
          </p>
        )}
        {reward.rank_after > 0 && (
          <p className={styles.note}>
            {t('match.result.place', { place: reward.rank_after })}{' '}
            <span className={climbed > 0 || !reward.rank_before ? styles.up : climbed < 0 ? styles.down : ''}>
              {movement}
            </span>
          </p>
        )}
      </div>
    </div>
  );
}
