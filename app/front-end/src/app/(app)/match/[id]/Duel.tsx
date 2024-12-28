import Link from 'next/link';
import Columns from '@/components/stats/Columns';
import Slab from '@/components/Slab/Slab';
import Avatar from '@/components/Avatar/Avatar';
import { characterOf } from '@/lib/game/characters';
import { formatDuration, formatHits, formatSpeed, type MatchSeat, type Point } from '@/lib/stats';
import { t, type TextKey } from '@/lib/text';
import styles from './Duel.module.css';

/* The parts of a match report that only a match between two has */

type Players = [MatchSeat, MatchSeat];

/** Both players on their slabs, with the score between them. */
export function Header({ players, facts }: { players: Players; facts: React.ReactNode }) {
  const winner = players.find((player) => player.is_winner);

  return (
    // A match has two sides, and those don't turn around with the way of reading
    <header className={`panel gilded crowned ${styles.header}`} dir="ltr">
      <div className={styles.picture}>
        {players.map(({ seat, character, image_url }) => (
          <div key={seat}>
            <Slab character={character} picture={image_url} className={styles.slab} />
          </div>
        ))}
      </div>
      {players.map(({ seat, username, name }) => (
        <strong key={seat} className={styles.name}>
          {username ? <Link href={`/profile/${username}`}>{name}</Link> : name}
        </strong>
      ))}
      <div className={styles.middle}>
        <h1 className="visually-hidden">{t('stats.match.summary')}</h1>
        {winner && <span className="result win">{t('match.result.won', { name: winner.name })}</span>}
        <p className={styles.score}>
          {players[0].score}–{players[1].score}
        </p>
      </div>
      <div className={styles.facts} dir="auto">
        {facts}
      </div>
    </header>
  );
}

interface Props {
  players: Players;
  points: Point[];
}

/** After every point, who is in front and by how much. The winner is above the line. */
export function Lead({ players, points }: Props) {
  const winner = players.find((player) => player.is_winner) ?? players[0];
  const scores = { 1: 0, 2: 0 };
  const steps = points.map(({ seat }) => {
    scores[seat] += 1;
    const lead = winner.seat === 1 ? scores[1] - scores[2] : scores[2] - scores[1];
    return { lead, score: `${scores[1]}–${scores[2]}`, isWinner: seat === winner.seat };
  });
  const most = Math.max(...steps.map(({ lead }) => lead), 1);
  const least = Math.min(...steps.map(({ lead }) => lead), -1);

  return (
    <>
      <ol
        className={styles.lead}
        style={{ '--most': most, '--least': -least } as React.CSSProperties}
        aria-label={t('stats.match.timeline')}
      >
        {steps.map(({ lead, score, isWinner }, index) => (
          <li
            key={index}
            className={lead < 0 ? styles.behind : undefined}
            style={{ '--lead': lead } as React.CSSProperties}
          >
            <span className={styles.step}>
              <span>{score}</span>
            </span>
            <i className={isWinner ? undefined : styles.lost} aria-hidden />
          </li>
        ))}
      </ol>
      <Key players={players} />
    </>
  );
}

function Key({ players }: { players: Players }) {
  return (
    <div className={`legend ${styles.key}`}>
      {[...players]
        .sort((one, other) => Number(other.is_winner) - Number(one.is_winner))
        .map(({ seat, name, is_winner }) => (
          <span key={seat} className={`key ${is_winner ? '' : 'lost'}`}>
            {t('stats.match.pointFor', { name })}
          </span>
        ))}
    </div>
  );
}

/** The points that a player would tell others about, in the order they were played. */
export function Moments({ players, points, fastestText }: Props & { fastestText: TextKey }) {
  const scores = { 1: 0, 2: 0 };
  const steps = points.map((point) => {
    scores[point.seat] += 1;
    return { ...point, score: `${scores[1]}–${scores[2]}`, by: players.find(({ seat }) => seat === point.seat)! };
  });
  const top = (read: (point: Point) => number) =>
    steps.reduce((best, step) => (read(step) > read(best) ? step : best), steps[0]);
  const rally = top(({ hits }) => hits);
  const fastest = top(({ top_speed }) => top_speed);
  // From this point on, the winner was always in front
  let ahead = 0;
  let turn: (typeof steps)[number] | undefined;
  for (const step of steps) {
    ahead += step.by.is_winner ? 1 : -1;
    if (ahead <= 0) turn = undefined;
    else turn ??= step;
  }
  const last = steps[steps.length - 1];
  const moments = [
    turn && { ...turn, text: t('stats.moment.lead', { name: turn.by.name }) },
    { ...rally, text: t('stats.moment.rally', { name: rally.by.name, hits: formatHits(rally.hits) }) },
    { ...fastest, text: t(fastestText, { speed: formatSpeed(fastest.top_speed) }) },
    { ...last, text: t('stats.moment.last', { name: last.by.name, time: formatDuration(last.seconds) }) },
  ]
    .filter((moment) => moment !== undefined)
    .sort((one, other) => one.seconds - other.seconds);

  return (
    <ol className={styles.moments}>
      {moments.map(({ score, text, by }) => (
        <li key={text}>
          <b dir="ltr">{score}</b>
          <Avatar src={characterOf(by.character)?.image ?? by.image_url} width={34} height={34} />
          <span>{text}</span>
        </li>
      ))}
    </ol>
  );
}

export interface Row {
  label: string;
  /** What is compared, for the bars. */
  values: [number, number];
  texts: [React.ReactNode, React.ReactNode];
}

/** Two numbers on each line, with bars that grow from the middle. */
export function SideBySide({ players, rows }: { players: Players; rows: Row[] }) {
  return (
    <table className={styles.sides}>
      <thead>
        <tr>
          <th scope="col">{players[0].name}</th>
          <td />
          <th scope="col">{players[1].name}</th>
        </tr>
      </thead>
      <tbody>
        {rows.map(({ label, values, texts }) => {
          const most = Math.max(...values.map(Math.abs)) || 1;
          return (
            <tr key={label}>
              <td>{texts[0]}</td>
              <th scope="row">{label}</th>
              <td>{texts[1]}</td>
              {players.map(({ seat, is_winner }, index) => (
                <td
                  key={seat}
                  className={is_winner ? undefined : styles.lost}
                  style={{ '--part': Math.abs(values[index]) / most } as React.CSSProperties}
                  aria-hidden
                />
              ))}
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

/** The hits of every rally, in the color of who won the point. */
export function Rallies({ players, points }: Props) {
  return (
    <>
      <Columns
        label={t('stats.match.rallies')}
        columns={points.map(({ hits, seat }, index) => {
          const by = players.find((player) => player.seat === seat)!;
          return {
            id: index,
            value: hits,
            label: String(index + 1),
            text: String(hits),
            isLost: !by.is_winner,
            description: `${index + 1}: ${formatHits(hits)}, ${by.name}`,
          };
        })}
      />
      <p className="chart-note">{t('stats.match.ralliesNote')}</p>
    </>
  );
}
