'use client';

import Link from 'next/link';
import Avatar from '@/components/Avatar/Avatar';
import Loader from '@/components/Loader/Loader';
import Figures from '@/components/stats/Figures';
import { formatRecord } from '@/components/stats/records';
import usePageData from '@/lib/pageData';
import { formatDay, formatNumber, type PlatformStatistics } from '@/lib/stats';
import { useTimeZone } from '@/lib/timeZone';
import { t } from '@/lib/text';
import styles from './styles.module.css';

const names = [
  'longest_rally_won',
  'top_ball_speed',
  'fastest_win',
  'most_hits',
  'biggest_comeback',
  'best_run',
  'most_distance',
] as const;

const totals = ['matches', 'practice_matches', 'players', 'points', 'hits'] as const;
const totalNames = {
  matches: 'stats.platform.matches',
  practice_matches: 'stats.platform.practice',
  players: 'stats.platform.players',
  points: 'stats.platform.points',
  hits: 'stats.platform.hits',
} as const;

/** What everybody has done together, and who did it best. */
export default function Records() {
  const timeZone = useTimeZone();
  const { data, failed } = usePageData<PlatformStatistics>('statistics/platform');
  if (failed) return <p className="empty">{t('stats.platform.failed')}</p>;
  if (!data) return <Loader label={t('stats.platform.loading')} />;

  return (
    <div className={styles.records}>
      <Figures figures={totals.map((name) => ({ label: t(totalNames[name]), value: formatNumber(data[name]) }))} />
      <section className="panel" aria-labelledby="records-title">
        <h2 id="records-title" className="panel-title">
          {t('stats.platform.title')}
        </h2>
        <ul className={styles.feats}>
          {names.map((name) => {
            const record = data.records[name];
            return (
              <li key={name}>
                {record && (
                  <Link href={`/profile/${encodeURIComponent(record.username)}`} aria-label={record.username}>
                    <Avatar src={record.image_url} width={50} height={50} />
                  </Link>
                )}
                <div>
                  <span className={styles.feat}>{t(`stats.record.${name}`)}</span>
                  {record ? (
                    <Link href={`/match/${record.match_id}`} title={t('stats.platform.view')}>
                      {formatRecord(name, record.value)}
                    </Link>
                  ) : (
                    <strong>–</strong>
                  )}
                  <span>
                    {record
                      ? t('stats.platform.by', { name: record.username, date: formatDay(record.date, timeZone) })
                      : t('stats.platform.open')}
                  </span>
                </div>
              </li>
            );
          })}
        </ul>
        <p className={styles.note}>{t('stats.realSize')}</p>
      </section>
    </div>
  );
}
