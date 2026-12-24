'use client';

import { useState } from 'react';
import Link from 'next/link';
import Avatar from '@/components/Avatar/Avatar';
import LineChart from '@/components/LineChart/LineChart';
import Columns from '@/components/stats/Columns';
import Figures from '@/components/stats/Figures';
import Heatmap, { busiestTime } from '@/components/stats/Heatmap';
import { Margins } from '@/components/stats/LastMatches';
import RateBars from '@/components/stats/RateBars';
import { formatRecord } from '@/components/stats/records';
import { averageLine, chartColors, lineOptions, lineStyle } from '@/lib/chartTheme';
import {
  formatDay,
  formatDuration,
  formatNumber,
  formatShare,
  type PlayerStatistics,
  type RecordName,
  type Split,
} from '@/lib/stats';
import { useTimeZone } from '@/lib/timeZone';
import { t, type TextKey } from '@/lib/text';
import Prediction from './Prediction';
import styles from './styles.module.css';

const records: RecordName[] = [
  'longest_rally_won',
  'top_ball_speed',
  'fastest_win',
  'biggest_comeback',
  'best_run',
  'fastest_point',
  'longest_match',
  'most_hits',
  'most_distance',
];

const marginsShown = 22;

interface Props {
  data: PlayerStatistics;
  mine: boolean;
  /** Only your own ranked scores can be predicted. */
  predict: boolean;
}

export default function Results({ data, mine, predict }: Props) {
  const { results, tournaments, activity, points, matches } = data;
  const margins = matches
    .slice(0, marginsShown)
    .reverse()
    .map(({ result, ...match }) => ({ ...match, won: result === 'WIN' }));

  return (
    <div className={styles.grid}>
      <section className={`panel gilded crowned ${styles.summary}`}>
        <div className={styles.rate}>
          <h2>{t('stats.page.winRate')}</h2>
          <p className="honor">{formatShare(results.win_rate)}</p>
          <span>{t('stats.page.wonOf', { won: results.wins, played: results.played })}</span>
        </div>
        <div className={styles.breakdown}>
          <div className={styles.split}>
            {results.wins > 0 && (
              <span className={styles.wonPart} style={{ flexGrow: results.wins }}>
                {t('stats.page.wonCount', { count: results.wins })}
              </span>
            )}
            {results.losses > 0 && (
              <span className={styles.lostPart} style={{ flexGrow: results.losses }}>
                {t('stats.page.lostCount', { count: results.losses })}
              </span>
            )}
          </div>
          <dl className={styles.totals}>
            {[
              {
                label: t('stats.page.averageScore'),
                value: `${formatNumber(results.average_score)}–${formatNumber(results.average_conceded)}`,
              },
              { label: t('stats.page.perMatch'), value: formatDuration(results.average_seconds) },
              {
                label: t('stats.page.longestStreak'),
                value: t('stats.page.wonCount', { count: results.streak.best }),
              },
              results.experience > 0
                ? { label: t('stats.page.experience'), value: formatNumber(results.experience) }
                : { label: t('stats.page.time'), value: formatDuration(results.seconds) },
            ].map(({ label, value }) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      <div className={styles.span8}>
        <Progress progress={data.progress} />
      </div>
      <div className={styles.span4}>
        <Rallies points={points} />
      </div>
      <div className={styles.span4}>
        <WhenWinning data={data} mine={mine} />
      </div>

      <section className={`panel ${styles.span8}`}>
        <div className="panel-head">
          <h2 className="panel-title">{t('stats.page.margins')}</h2>
          <span className={styles.aside}>{t('stats.page.lastCount', { count: margins.length })}</span>
        </div>
        <Margins matches={margins} compact />
        <p className={`legend ${styles.legend}`}>
          <span className="key won">{t('stats.page.wins')}</span>
          <span className="key lost">{t('stats.page.losses')}</span>
        </p>
      </section>

      <section className={`panel ${styles.span7}`}>
        <div className="panel-head">
          <h2 className="panel-title">{t(mine ? 'stats.page.activity' : 'stats.page.activityOf')}</h2>
          <span className={styles.aside}>{busiestTime(activity.week)}</span>
        </div>
        <Heatmap week={activity.week} />
      </section>
      <div className={styles.span5}>
        <WeekTimes time={activity.time} />
      </div>

      <section className={`panel ${styles.full}`}>
        <div className="panel-head">
          <h2 className="panel-title">{t('stats.page.records')}</h2>
        </div>
        <ul className={styles.records}>
          {records.map((name) => {
            const best = data.records[name];
            return (
              best && (
                <li key={name}>
                  <Avatar src={best.opponent_image} width={44} height={44} />
                  <Link href={`/match/${best.match_id}`}>
                    <span>{t(`stats.record.${name}`)}</span>
                    <b>{formatRecord(name, best.value)}</b>
                    {best.opponent && <small>{t('stats.against', { name: best.opponent })}</small>}
                  </Link>
                </li>
              )
            );
          })}
        </ul>
      </section>

      <div className={predict ? styles.span5 : styles.full}>
        <Splits splits={data.splits} />
      </div>
      {predict && (
        <div className={styles.span7}>
          <Prediction />
        </div>
      )}

      <section className={`panel ${styles.full}`}>
        <div className="panel-head">
          <h2 className="panel-title">{t('stats.style.more')}</h2>
        </div>
        <Figures
          figures={[
            { label: t('stats.page.points'), value: `${results.points_for}–${results.points_against}` },
            { label: t('stats.page.time'), value: formatDuration(results.seconds) },
            { label: t('stats.page.shutouts'), value: results.shutouts },
            results.forfeit_wins + results.forfeit_losses > 0 && {
              label: t('stats.page.forfeits'),
              value: `${results.forfeit_wins}–${results.forfeit_losses}`,
            },
            tournaments.played > 0 && { label: t('stats.page.tournaments'), value: tournaments.played },
            tournaments.played > 0 && { label: t('stats.page.semiFinals'), value: tournaments.semi_finals },
            tournaments.played > 0 && { label: t('stats.page.finals'), value: tournaments.finals },
            tournaments.played > 0 && {
              label: t('stats.page.tournamentsWon'),
              value: <span className="honor">{tournaments.won}</span>,
            },
          ]}
        />
      </section>
    </div>
  );
}

function Progress({ progress }: { progress: PlayerStatistics['progress'] }) {
  const levels = progress.matches.filter(({ level }) => level !== null);
  const lines = {
    rate: progress.matches.map((match) => [match.date, match.win_rate]),
    level: levels.map((match) => [match.date, match.level]),
    rank: progress.ranks.map(({ day, rank }) => [`${day}T12:00`, rank]),
  } as Record<'rate' | 'level' | 'rank', [string, number][]>;
  const names = { rate: 'progressRate', level: 'progressLevel', rank: 'progressRank' } as const;
  // Practice has no level or rank
  const options = (['rate', 'level', 'rank'] as const).filter((line) => line === 'rate' || lines[line].length > 1);
  const [chosen, setChosen] = useState<keyof typeof lines>('rate');
  const line = options.includes(chosen) ? chosen : 'rate';
  const points = lines[line];
  const timeZone = useTimeZone();
  const note = line === 'rate' ? t('stats.page.rateNote') : line === 'rank' && t('stats.page.rankNote');
  const axis =
    line === 'rate'
      ? { min: 0, max: 100, ticks: { stepSize: 25, callback: (value: number | string) => formatShare(Number(value)) } }
      : // The best rank is the smallest number, and belongs at the top
        { reverse: line === 'rank', ticks: { precision: line === 'rank' ? 0 : undefined } };

  return (
    <section className={`panel ${styles.fill}`}>
      <div className="panel-head">
        <h2 className="panel-title">{t('stats.page.progress')}</h2>
        {options.length > 1 && (
          <div className="segments" role="group" aria-label={t('stats.page.progress')}>
            {options.map((option) => (
              <button key={option} type="button" aria-pressed={option === line} onClick={() => setChosen(option)}>
                {t(`stats.page.${names[option]}`)}
              </button>
            ))}
          </div>
        )}
      </div>
      {points.length > 1 ? (
        <>
          <div className={styles.chart}>
            <LineChart
              options={lineOptions(false, { x: { ticks: { maxTicksLimit: 5, maxRotation: 0 } }, y: axis })}
              data={{
                labels: points.map(([date]) => formatDay(date, timeZone)),
                datasets: [
                  {
                    label: t(`stats.page.${names[line]}`),
                    data: points.map(([, value]) => value),
                    ...lineStyle(chartColors.win, line !== 'rank'),
                    tension: 0,
                    pointRadius: points.length > 30 ? 0 : 4,
                  },
                  ...(line === 'rate' ? [averageLine(50, points.length)] : []),
                ],
              }}
            />
          </div>
          {note && <p className="chart-note">{note}</p>}
        </>
      ) : (
        <p className="empty">{t('stats.page.progressEmpty')}</p>
      )}
    </section>
  );
}

function Rallies({ points: { matches, rallies } }: { points: PlayerStatistics['points'] }) {
  const title = t('stats.page.rally');
  return (
    <section className={`panel ${styles.fill}`}>
      <div className="panel-head">
        <h2 className="panel-title">{title}</h2>
      </div>
      {matches ? (
        <>
          <Columns
            label={title}
            columns={rallies.map(({ from, played, won }, index) => {
              const next = rallies[index + 1]?.from;
              const name = next ? `${from}–${next - 1}` : `${from}+`;
              const rate = played ? Math.round((100 * won) / played) : 0;
              const text = played ? formatShare(rate) : undefined;
              return {
                id: from,
                value: rate,
                label: name,
                text,
                description: `${name}: ${text ?? '–'}, ${t('stats.of', { count: played })}`,
              };
            })}
          />
          <p className="chart-note">{t('stats.page.rallyNote', { count: matches })}</p>
        </>
      ) : (
        <p className="empty">{t('stats.notRecorded')}</p>
      )}
    </section>
  );
}

const rateOf = (part: number, whole: number) => (whole ? (100 * part) / whole : null);

function WhenWinning({ data: { pressure, results }, mine }: { data: PlayerStatistics; mine: boolean }) {
  const rates = [
    ...(pressure
      ? [
          { name: t('stats.page.first'), rate: pressure.scored_first_win_rate, played: pressure.scored_first },
          { name: t('stats.page.second'), rate: pressure.conceded_first_win_rate, played: pressure.conceded_first },
          {
            name: t('stats.page.ahead'),
            rate: rateOf(pressure.leads_kept, pressure.ahead),
            played: pressure.ahead,
          },
          { name: t('stats.page.behind'), rate: rateOf(pressure.comebacks, pressure.behind), played: pressure.behind },
        ]
      : []),
    { name: t('stats.page.closeMatch'), rate: rateOf(results.close_wins, results.close), played: results.close },
  ];
  return (
    <section className={`panel ${styles.fill}`}>
      <div className="panel-head">
        <h2 className="panel-title">{t(mine ? 'stats.page.whenWin' : 'stats.page.whenWinOf')}</h2>
        <span className={styles.aside}>{t('stats.half')}</span>
      </div>
      <RateBars rates={rates} />
    </section>
  );
}

function WeekTimes({ time }: { time: PlayerStatistics['activity']['time'] }) {
  const minutes = time.map(({ seconds }) => Math.round(seconds / 60));
  const most = Math.max(...minutes);
  const day = (value: string) => formatDay(value, 'UTC', false);
  return (
    <section className={`panel ${styles.fill}`}>
      <div className="panel-head">
        <h2 className="panel-title">{t('stats.page.weekTime')}</h2>
      </div>
      <Columns
        label={t('stats.page.weekTime')}
        columns={time.map(({ from }, index) => {
          const isLast = index === time.length - 1;
          return {
            id: from,
            value: minutes[index],
            label: isLast ? t('stats.page.now') : index % 4 === 0 ? day(from) : undefined,
            // The numbers of all twelve would run into each other
            text: minutes[index] > 0 && (minutes[index] === most || isLast) ? String(minutes[index]) : undefined,
            description: `${t('stats.page.weekOf', { day: day(from) })}: ${t('unit.minutes', { count: minutes[index] })}`,
          };
        })}
      />
      <p className="chart-note">{t('stats.page.weekTimeNote')}</p>
    </section>
  );
}

// The speed at a serve for the three settings, in table units a second
const ballName = (speed: number): TextKey =>
  speed < 6 ? 'stats.ball.slow' : speed < 10 ? 'stats.ball.normal' : 'stats.ball.fast';

function Splits({ splits }: { splits: PlayerStatistics['splits'] }) {
  const rate = (name: string, { win_rate, played }: Split<unknown>) => ({ name, rate: win_rate, played });
  return (
    <section className={`panel ${styles.fill}`}>
      <div className="panel-head">
        <h2 className="panel-title">{t('stats.page.splits')}</h2>
        <span className={styles.aside}>{t('stats.half')}</span>
      </div>
      <RateBars
        rates={[
          ...splits.modes.map((split) => rate(t(`stats.mode.${split.name}` as TextKey), split)),
          // The computer's levels each have a speed of their own
          ...(splits.levels.length ? [] : splits.ball_speeds).map((split) => rate(t(ballName(split.name)), split)),
          ...splits.levels.map((split) => rate(t(`stats.level.${split.name}` as TextKey), split)),
        ]}
      />
    </section>
  );
}
