import Columns from '@/components/stats/Columns';
import Figures from '@/components/stats/Figures';
import Radar from '@/components/stats/Radar';
import TableMap from '@/components/stats/TableMap';
import { characterOf } from '@/lib/game/characters';
import {
  formatDistance,
  formatHits,
  formatNumber,
  formatSeconds,
  formatShare,
  formatSpeed,
  type PlayerStatistics,
} from '@/lib/stats';
import { t } from '@/lib/text';
import styles from './styles.module.css';

const measures = [
  { axis: 'hits', name: 'hitsPerMatch', field: 'hits_per_match', format: formatNumber },
  { axis: 'speed', name: 'topSpeed', field: 'average_top_speed', format: formatSpeed },
  { axis: 'movement', name: 'distance', field: 'distance_per_match', format: formatDistance },
  { axis: 'rally', name: 'rally', field: 'average_rally', format: formatHits },
  { axis: 'winners', name: 'winners', field: 'winners_rate', format: formatShare },
  { axis: 'returns', name: 'returned', field: 'openings_returned_rate', format: formatShare },
] as const;

/** Half of the way out for the average, and never quite in the middle, so that the shape keeps its corners. */
const reach = (value: number | null, average: number | null) =>
  value !== null && average ? Math.min(1, Math.max(0.08, value / average / 2)) : 0.08;

export default function PlayStyle({ data, mine }: { data: PlayerStatistics; mine: boolean }) {
  const { play, pressure, averages, results, points, username } = data;
  if (!play || !pressure)
    return (
      <section className="panel">
        <p className="empty">{t('stats.notRecorded')}</p>
      </section>
    );

  const player = mine ? t('stats.style.you') : username;
  const tiles = [
    { name: 'matchPointsWon', part: pressure.match_points_won, whole: pressure.match_points },
    { name: 'leadsKept', part: pressure.leads_kept, whole: pressure.ahead },
    { name: 'comebacksShort', part: pressure.comebacks, whole: pressure.behind },
    { name: 'close', part: results.close_wins, whole: results.close },
    {
      name: 'firstWon',
      part: Math.round(((pressure.scored_first_win_rate ?? 0) * pressure.scored_first) / 100),
      whole: pressure.scored_first,
    },
    {
      name: 'longWon',
      part: Math.round(((play.long_rallies_won_rate ?? 0) * play.long_rallies) / 100),
      whole: play.long_rallies,
    },
  ] as const;

  return (
    <div className={styles.grid}>
      <section className={`panel ${styles.full}`}>
        <div className="panel-head">
          <h2 className="panel-title">{t(mine ? 'stats.style.shape' : 'stats.style.shapeOf')}</h2>
          <span className="legend" aria-hidden>
            <span className="key won">{player}</span>
            <span className="key average">{t('stats.style.everyone')}</span>
          </span>
        </div>
        <div className={styles.shape}>
          <Radar
            axes={measures.map(({ axis, field }) => ({
              name: t(`stats.style.axis.${axis}`),
              value: reach(play[field], averages[field]),
            }))}
          />
          <table className={styles.table}>
            <thead>
              <tr>
                <th scope="col">{t('stats.style.measure')}</th>
                <th scope="col">{player}</th>
                <th scope="col">{t('stats.style.everyone')}</th>
              </tr>
            </thead>
            <tbody>
              {measures.map(({ name, field, format }) => (
                <tr key={name}>
                  <th scope="row">
                    {t(name === 'winners' && !mine ? 'stats.style.winnersOf' : `stats.style.${name}`)}
                  </th>
                  <td className={styles.strong}>{format(play[field])}</td>
                  <td>{format(averages[field])}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="chart-note">{t('stats.realSize')}</p>
      </section>

      {(play.hit_zones || play.conceded_zones) && (
        <section className={`panel ${styles.span6}`}>
          <div className="panel-head">
            <h2 className="panel-title">{t('stats.style.table')}</h2>
          </div>
          <TableMap hits={play.hit_zones} conceded={play.conceded_zones} />
        </section>
      )}
      <div className={styles.span6}>
        <Characters characters={data.splits.characters} />
      </div>

      <section className={`panel ${styles.span6}`}>
        <div className="panel-head">
          <h2 className="panel-title">{t('stats.style.pressure')}</h2>
        </div>
        <dl className={styles.tiles}>
          {tiles.map(({ name, part, whole }) => (
            <div key={name}>
              <dt>{t(name === 'close' ? 'stats.page.close' : `stats.style.${name}`)}</dt>
              <dd>
                {t('stats.style.outOf', { part, whole })}
                <span
                  className={styles.gauge}
                  style={{ '--part': `${whole ? (100 * part) / whole : 0}%` } as React.CSSProperties}
                  aria-hidden
                />
              </dd>
            </div>
          ))}
        </dl>
      </section>
      <div className={styles.span6}>
        <Speeds points={points} />
      </div>

      <section className={`panel ${styles.full}`}>
        <div className="panel-head">
          <h2 className="panel-title">{t('stats.style.more')}</h2>
        </div>
        <Figures
          figures={[
            { label: t('stats.style.rallyTime'), value: formatSeconds(play.average_rally_seconds) },
            { label: t('stats.style.late'), value: play.late_touches, note: t('stats.style.lateNote') },
            { label: t('stats.style.matchPointsSaved'), value: pressure.match_points_saved },
            { label: t('stats.record.best_run'), value: pressure.best_run },
            { label: t('stats.style.discipline'), value: `${play.pauses} / ${play.disconnects}` },
          ]}
        />
      </section>
    </div>
  );
}

function Characters({ characters }: { characters: PlayerStatistics['splits']['characters'] }) {
  const played = [...characters].sort((one, other) => other.played - one.played).slice(0, 4);
  return (
    <section className={`panel ${styles.fill}`}>
      <div className="panel-head">
        <h2 className="panel-title">{t('stats.style.arcade')}</h2>
      </div>
      {played.length ? (
        <>
          <ul className={styles.characters}>
            {played.map(({ name, attacks, orbs, win_rate }) => {
              const character = characterOf(name);
              return (
                character && (
                  <li key={name} style={{ '--tone': character.color } as React.CSSProperties}>
                    <img src={character.image} alt="" width={76} height={76} />
                    <span>
                      <b>{character.name}</b>
                      <small>{character.attack.name}</small>
                    </span>
                    {[
                      { label: t('stats.style.attacks'), value: formatNumber(attacks) },
                      { label: t('stats.style.orbs'), value: formatNumber(orbs) },
                      { label: t('stats.style.won'), value: formatShare(Math.round(win_rate)) },
                    ].map(({ label, value }) => (
                      <span key={label} className={styles.amount}>
                        <b>{value}</b>
                        <small>{label}</small>
                      </span>
                    ))}
                  </li>
                )
              );
            })}
          </ul>
          <p className="chart-note">{t('stats.style.arcadeNote')}</p>
        </>
      ) : (
        <p className="empty">{t('stats.style.arcadeEmpty')}</p>
      )}
    </section>
  );
}

const columnsShown = 8;

/** One group for each km/h, and the rarest speeds at the ends together. */
function groupSpeeds(speeds: PlayerStatistics['points']['speeds']) {
  if (!speeds.length) return [];
  const first = speeds[0].kmh;
  const counts: number[] = Array(speeds[speeds.length - 1].kmh - first + 1).fill(0);
  for (const { kmh, points } of speeds) counts[kmh - first] = points;

  let [start, end] = [0, counts.length - 1];
  while (end - start >= columnsShown) {
    if (counts[start] <= counts[end]) counts[start + 1] += counts[start++];
    else counts[end - 1] += counts[end--];
  }
  return counts.slice(start, end + 1).map((points, index) => {
    const from = first + start + index;
    const isLowest = index === 0 && start > 0;
    const isHighest = start + index === end && end < counts.length - 1;
    return { from, points, label: isLowest ? `< ${from + 1}` : isHighest ? `${from}+` : `${from}–${from + 1}` };
  });
}

function Speeds({ points: { matches, speeds } }: { points: PlayerStatistics['points'] }) {
  const groups = groupSpeeds(speeds);
  const total = groups.reduce((sum, { points }) => sum + points, 0);
  return (
    <section className={`panel ${styles.fill}`}>
      <div className="panel-head">
        <h2 className="panel-title">{t('stats.style.speeds')}</h2>
      </div>
      {total ? (
        <>
          <Columns
            label={t('stats.style.speeds')}
            columns={groups.map(({ from, points, label }) => {
              const share = formatShare(Math.round((100 * points) / total));
              return {
                id: from,
                value: points,
                label,
                text: share,
                description: `${label}: ${t('stats.style.share', { value: share })}`,
              };
            })}
          />
          <p className="chart-note">{t('stats.style.speedsNote', { count: matches })}</p>
        </>
      ) : (
        <p className="empty">{t('stats.notRecorded')}</p>
      )}
    </section>
  );
}
