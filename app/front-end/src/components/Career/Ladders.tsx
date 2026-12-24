import Meter from '@/components/Meter/Meter';
import RankEmblem from '@/components/RankEmblem/RankEmblem';
import type { Ladder } from '@/lib/career';
import { rankName } from '@/lib/ranks';
import { t } from '@/lib/text';
import styles from './Ladders.module.css';

/** The rank in each game, and how far the next one is. */
export default function Ladders({ ranks }: { ranks: Ladder[] }) {
  return (
    <ul className={styles.ladders}>
      {ranks.map(({ game, crest, position, rating, best_rating: best }) => (
        <li key={game}>
          <RankEmblem rank={crest} className={styles.emblem} />
          <strong className={crest ? 'honor' : styles.none}>{rankName(crest)}</strong>
          <span>
            {position
              ? t('career.place', { game: t(`rank.${game}`), place: position })
              : t('career.unplaced', { game: t(`rank.${game}`) })}
          </span>
          {!crest && <span className={styles.note}>{t(`career.unranked.${game}`)}</span>}
          {crest?.next && (
            <span className={styles.next}>
              <Meter value={crest.progress ?? 0} max={100} label={rankName(crest.next)} />
              <span className={styles.note}>
                {t('rank.next', { progress: crest.progress ?? 0, rank: rankName(crest.next) })}
              </span>
            </span>
          )}
          {crest && !crest.next && <span className={styles.note}>{t('rank.top')}</span>}
          {rating != null && (
            <span className={styles.note}>{t('career.rating', { rating, best: best ?? rating })}</span>
          )}
        </li>
      ))}
    </ul>
  );
}
