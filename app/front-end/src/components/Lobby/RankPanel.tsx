import Link from 'next/link';
import Loader from '@/components/Loader/Loader';
import Meter from '@/components/Meter/Meter';
import RankEmblem from '@/components/RankEmblem/RankEmblem';
import { type Career, careerPath, type Ladder } from '@/lib/career';
import usePageData from '@/lib/pageData';
import { rankName } from '@/lib/ranks';
import { formatShare, type Highlights, highlightsPath } from '@/lib/stats';
import { t } from '@/lib/text';
import styles from './RankPanel.module.css';

/** The player's rank in one game, and what is left until the next one. */
export default function RankPanel({ game }: { game: Ladder['game'] }) {
  const { data, failed } = usePageData<Career>(careerPath(null));
  const ladder = data?.ranks.find((rank) => rank.game === game);

  return (
    <section className={`panel gilded crowned ${styles.panel}`} aria-labelledby="your-rank">
      <div className="panel-head">
        <h2 id="your-rank" className="panel-title">
          {t('lobby.rank.title')}
        </h2>
        <Link href={game === 'pong' ? '/rankings' : `/rankings?board=${game}`} className="panel-link">
          {t('nav.rankings')}
        </Link>
      </div>
      {failed ? <p className="empty">{t('lobby.rank.failed')}</p> : ladder ? <Rank ladder={ladder} /> : <Loader />}
    </section>
  );
}

function Rank({ ladder: { game, crest, position, level, rating } }: { ladder: Ladder }) {
  const standing =
    position === null
      ? null
      : game === 'pong'
        ? t('lobby.rank.level', { place: position, level: Math.floor(level ?? 1) })
        : t('lobby.rank.rating', { place: position, rating: rating ?? '–' });

  return (
    <>
      <div className={styles.rank}>
        <RankEmblem rank={crest} className={styles.emblem} />
        <div>
          <strong className={`${styles.name} ${crest ? 'honor' : ''}`}>{rankName(crest)}</strong>
          <p className={styles.standing}>{crest ? standing : t(`career.unranked.${game}`)}</p>
          {crest?.next && (
            <>
              <Meter value={crest.progress ?? 0} max={100} label={rankName(crest.next)} />
              <p className={styles.next}>
                {t('rank.next', { progress: crest.progress ?? 0, rank: rankName(crest.next) })}
              </p>
            </>
          )}
          {crest && !crest.next && <p className={styles.next}>{t('rank.top')}</p>}
        </div>
      </div>
      {game === 'pong' && crest && <Results />}
    </>
  );
}

function Results() {
  const { data } = usePageData<Highlights>(highlightsPath());
  if (!data?.results.played) return null;
  const { played, wins } = data.results;

  return (
    <dl className="footnotes">
      <div>
        <dt>{t('lobby.rank.record')}</dt>
        <dd>
          {wins}–{played - wins}
        </dd>
      </div>
      <div>
        <dt>{t('lobby.rank.rate')}</dt>
        <dd>{formatShare(Math.round((wins / played) * 100))}</dd>
      </div>
      <div>
        <dt>{t('lobby.rank.run')}</dt>
        <dd>{t('stats.lastMatches.run', { count: data.streak.best })}</dd>
      </div>
    </dl>
  );
}
