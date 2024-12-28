'use client';

import Link from 'next/link';
import Avatar from '@/components/Avatar/Avatar';
import Loader from '@/components/Loader/Loader';
import usePageData from '@/lib/pageData';
import { formatNumber, type Highlights, highlightsPath, type MatchLine } from '@/lib/stats';
import { t } from '@/lib/text';
import styles from './LastMatches.module.css';

interface Props {
  title: string;
  /** Left out for the player who is signed in. */
  player?: string;
  /** Where the other statistics are. */
  all: string;
}

const count = (matches: MatchLine[], key: 'score' | 'opponent_score') =>
  matches.reduce((sum, match) => sum + match[key], 0);

/** The last ten results: a bar up for every win and down for every loss, as long as the difference in points. */
export default function LastMatches({ title, player, all }: Props) {
  const { data, failed } = usePageData<Highlights>(highlightsPath(player));
  const matches = data?.form ?? [];
  const { current = 0 } = data?.streak ?? {};

  return (
    <section className={`panel ${styles.panel}`} aria-labelledby="last-matches">
      <div className="panel-head">
        <h2 id="last-matches" className="panel-title">
          {title}
        </h2>
        <Link href={all} className="panel-link">
          {t('stats.lastMatches.all')}
        </Link>
      </div>
      {failed ? (
        <p className="empty">{t('stats.loadFailed')}</p>
      ) : !data ? (
        <Loader />
      ) : matches.length === 0 ? (
        <p className="empty">{t('stats.lastMatches.empty')}</p>
      ) : (
        <>
          <Margins matches={matches} />
          <dl className="footnotes">
            <div>
              <dt>{t('stats.lastMatches.won')}</dt>
              <dd>
                {t('stats.lastMatches.wonValue', {
                  won: matches.filter(({ won }) => won).length,
                  played: matches.length,
                })}
              </dd>
            </div>
            <div>
              <dt>{t('stats.lastMatches.points')}</dt>
              <dd>
                {formatNumber(count(matches, 'score'))}–{formatNumber(count(matches, 'opponent_score'))}
              </dd>
            </div>
            <div>
              <dt>{t('stats.lastMatches.streak')}</dt>
              <dd className={current > 0 ? styles.up : ''}>
                {t(current < 0 ? 'stats.lastMatches.runLost' : 'stats.lastMatches.run', { count: Math.abs(current) })}
              </dd>
            </div>
          </dl>
        </>
      )}
    </section>
  );
}

interface MarginsProps {
  matches: MatchLine[];
  /** Only the bars, for when there are many. */
  compact?: boolean;
}

export function Margins({ matches, compact = false }: MarginsProps) {
  const highest = Math.max(1, ...matches.map(({ score, opponent_score }) => Math.abs(score - opponent_score)));

  return (
    <ol
      className={`${styles.chart} ${compact ? styles.compact : ''}`}
      aria-label={t('stats.highlights.form', { count: matches.length })}
    >
      {matches.map(({ match_id, won, score, opponent_score, opponent, opponent_image }) => {
        const result = `${t(won ? 'stats.result.win' : 'stats.result.loss')} ${score}–${opponent_score}`;
        const label = opponent ? `${result} ${t('stats.against', { name: opponent })}` : result;
        const part = Math.abs(score - opponent_score) / highest;
        const numbers = !compact && <b>{`${score}–${opponent_score}`}</b>;
        return (
          <li key={match_id} style={{ '--part': part } as React.CSSProperties}>
            <Link
              href={`/match/${match_id}`}
              className={won ? styles.won : styles.lost}
              title={label}
              aria-label={label}
            >
              <span className={styles.half}>
                {won && numbers}
                {won && <i />}
              </span>
              <span className={styles.half}>
                {!won && <i />}
                {!won && numbers}
              </span>
              {!compact && <Avatar src={opponent_image} width={30} height={30} />}
            </Link>
          </li>
        );
      })}
    </ol>
  );
}
