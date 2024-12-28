import Link from 'next/link';
import Avatar from '@/components/Avatar/Avatar';
import type { CareerMatch } from '@/lib/career';
import { arenaText } from '@/lib/game/arsenal';
import { characterOf } from '@/lib/game/characters';
import { writtenName } from '@/lib/serverWords';
import { formatDay, formatDuration, formatMoment, formatNumber } from '@/lib/stats';
import { t } from '@/lib/text';
import { useTimeZone } from '@/lib/timeZone';
import Change from './Change';
import styles from './MatchTable.module.css';

/** Matches of any game, the newest first. A row opens its match. */
export default function MatchTable({ matches }: { matches: CareerMatch[] }) {
  return (
    <table className={styles.table}>
      <thead>
        <tr>
          <th scope="col">{t('career.column.result')}</th>
          <th scope="col">{t('career.column.opponent')}</th>
          <th scope="col">{t('career.column.score')}</th>
          <th scope="col" className={styles.wide}>
            {t('career.column.character')}
          </th>
          <th scope="col" className={styles.wide}>
            {t('career.column.match')}
          </th>
          <th scope="col" className={styles.widest}>
            {t('career.column.arena')}
          </th>
          <th scope="col" className={styles.widest}>
            {t('career.column.gain')}
          </th>
          <th scope="col" className={styles.date}>
            {t('career.column.date')}
          </th>
        </tr>
      </thead>
      <tbody>
        {matches.map((match) => (
          <Row key={match.match_id} match={match} />
        ))}
      </tbody>
    </table>
  );
}

function Row({ match }: { match: CareerMatch }) {
  const { match_id, game, mode, won, others, place, rating, experience, tournament } = match;
  const timeZone = useTimeZone();
  const character = characterOf(match.character);
  const kind = tournament?.name ?? t(`career.mode.${mode}`);
  const facts = [
    `${t(`career.game.${game}`)}, ${kind}`,
    tournament && t(`stats.round.${tournament.round}` as 'stats.round.final'),
    match.level && t(`stats.level.${match.level}`),
    match.seconds != null && formatDuration(match.seconds),
    match.ended_by === 'forfeit' && t('career.forfeit'),
  ].filter(Boolean);

  return (
    <tr>
      <td>
        <Link
          href={`/match/${match_id}`}
          className={`result ${won ? 'win' : 'loss'} ${styles.open}`}
          aria-label={`${t(won ? 'stats.result.win' : 'stats.result.loss')}. ${t('career.open', {
            date: formatMoment(match.date, timeZone, 'medium'),
          })}`}
        >
          {t(won ? 'stats.result.win' : 'stats.result.loss')}
        </Link>
      </td>
      <td className={styles.opponents}>
        <Opponents others={others} />
      </td>
      <td className={styles.score}>
        {place ? t('career.placeOf', { place, count: others.length + 1 }) : `${match.score}–${others[0]?.score ?? 0}`}
      </td>
      <td className={styles.wide}>
        {character ? (
          <span className={styles.character}>
            <img src={character.image} alt="" width={28} height={28} />
            {character.name}
          </span>
        ) : (
          '–'
        )}
      </td>
      <td className={`${styles.wide} ${styles.kind}`} title={facts.join(', ')}>
        {kind}
        {game !== 'pong' && <small>{t(`career.game.${game}`)}</small>}
      </td>
      <td className={`${styles.widest} ${styles.quiet}`}>{match.arena ? arenaText(match.arena).name : '–'}</td>
      <td className={`${styles.widest} ${won ? styles.gain : styles.quiet}`}>
        {rating ? <Change before={rating[0]} after={rating[1]} /> : experience ? `+${formatNumber(experience)}` : '–'}
      </td>
      <td className={`${styles.date} ${styles.quiet}`}>
        <time dateTime={match.date} title={formatMoment(match.date, timeZone)} suppressHydrationWarning>
          {dayName(match.date, timeZone)}
        </time>
      </td>
    </tr>
  );
}

/** Today, yesterday, or the date. Without the year when it is this one. */
function dayName(value: string, timeZone: string) {
  const dayOf = (time: number) => new Date(time).toLocaleDateString('en-CA', { timeZone });
  const day = dayOf(Date.parse(value));
  const now = Date.now();
  if (day === dayOf(now)) return t('common.today');
  if (day === dayOf(now - 86_400_000)) return t('common.yesterday');
  return formatDay(value, timeZone, day.slice(0, 4) !== dayOf(now).slice(0, 4));
}

function Opponents({ others }: { others: CareerMatch['others'] }) {
  const [first] = others;
  const nameOf = (other: (typeof others)[number]) => writtenName(other.name) || t('career.deleted');
  if (!first) return '–';
  if (others.length === 1) {
    const content = (
      <>
        <Avatar src={first.image_url} width={34} height={34} />
        <span className="truncate">{nameOf(first)}</span>
      </>
    );
    return first.username ? (
      <Link href={`/profile/${encodeURIComponent(first.username)}`} className={styles.player}>
        {content}
      </Link>
    ) : (
      <span className={styles.player}>{content}</span>
    );
  }
  return (
    <span className={styles.group} title={others.map(nameOf).join(', ')}>
      {others.map((other, index) => (
        <Avatar key={index} src={other.image_url} width={34} height={34} />
      ))}
      <span className="visually-hidden">{others.map(nameOf).join(', ')}</span>
    </span>
  );
}
