'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import Crest from '@/components/Crest/Crest';
import ErrorScreen from '@/components/ErrorScreen/ErrorScreen';
import Loader from '@/components/Loader/Loader';
import When from '@/components/When/When';
import Figures from '@/components/stats/Figures';
import Zones from '@/components/stats/Zones';
import statStyles from '@/components/stats/stats.module.css';
import { errorFor } from '@/lib/errors';
import { arenaText, characterText, styleText } from '@/lib/game/arsenal';
import challenge from '@/lib/game/challenge';
import usePageData from '@/lib/pageData';
import {
  formatDistance,
  formatDuration,
  formatHits,
  formatNumber,
  formatSpeed,
  matchPath,
  none,
  type MatchSeat,
  type MatchStatistics,
} from '@/lib/stats';
import { readAccess } from '@/lib/session';
import { useSignedIn } from '@/lib/signedIn';
import { writtenName } from '@/lib/serverWords';
import { t, type TextKey } from '@/lib/text';
import { Header, Lead, Moments, Rallies, type Row, SideBySide } from './Duel';
import { colorOfPlace, Goals, Lives } from './Four';
import styles from './styles.module.css';

/** What is compared, and how it is written when that isn't just the number. */
const rows: [TextKey, (player: MatchSeat) => number | null | undefined, ((value: number) => string)?][] = [
  ['stats.match.hitsTotal', (player) => player.hits],
  ['stats.match.winners', ({ stats }) => stats?.winners],
  ['stats.match.topSpeed', (player) => player.top_ball_speed, formatSpeed],
  ['stats.match.longestRally', ({ stats }) => stats?.longest_rally_won],
  ['stats.match.openings', ({ stats }) => stats?.openings_missed],
  ['stats.match.late', ({ stats }) => stats?.late_touches],
  ['stats.match.run', ({ stats }) => stats?.best_run],
  ['stats.match.biggestLead', ({ stats }) => stats?.biggest_lead],
  ['stats.match.saved', ({ stats }) => stats?.match_points_saved],
  ['stats.match.attacks', (player) => player.attacks],
  ['stats.match.orbs', (player) => player.orbs],
  ['stats.match.distance', (player) => player.paddle_distance, formatDistance],
  ['stats.match.pauses', (player) => player.pauses],
  ['stats.match.disconnects', (player) => player.disconnects],
  ['stats.match.experience', (player) => player.experience_gained],
  ['stats.match.level', (player) => player.level_after, formatNumber],
];

const write = (value: number | null | undefined, format: (value: number) => string = String) =>
  value == null ? none : format(value);

/* Air hockey has other words for the same facts. */
const hockeyWords: Partial<Record<TextKey, TextKey>> = {
  'stats.match.speed': 'hockey.report.speed',
  'stats.moment.speed': 'hockey.report.fastest',
  'stats.match.topSpeed': 'hockey.report.topSpeed',
  'stats.match.openings': 'hockey.report.openings',
  'stats.match.saved': 'hockey.report.saved',
  'stats.match.conceded': 'hockey.report.conceded',
  'stats.match.hitZones': 'hockey.report.hitZones',
};
const wordFor = (label: TextKey, game: string) => (game === 'hockey' && hockeyWords[label]) || label;

/** Lines on which neither has anything say nothing about a match between two. */
const sides = (players: [MatchSeat, MatchSeat], game: string): Row[] =>
  rows
    .filter(([, read]) => players.some((player) => read(player)))
    .map(([label, read, format]) => {
      const [one, other] = players.map(read);
      return {
        label: t(wordFor(label, game)),
        values: [one ?? 0, other ?? 0],
        texts: [write(one, format), write(other, format)],
      };
    });

export default function Match({ id }: { id: string }) {
  const { data: match, status, failed } = usePageData<MatchStatistics>(matchPath(id));

  if (failed)
    return <ErrorScreen code={errorFor(status)} message={status === 404 ? t('stats.match.notFound') : undefined} />;
  if (!match) return <Loader size="page" label={t('stats.match.loading')} />;

  const { points, placing, head_to_head: duels } = match;
  const isFour = match.game === 'four' && placing !== null;
  const goals = match.goals ?? [];
  const placeOf = (player: MatchSeat) => (placing?.indexOf(player.seat) ?? 0) + 1;
  const named = match.players.map((player) => ({ ...player, name: writtenName(player.name) }));
  const players = isFour ? named.sort((one, other) => placeOf(one) - placeOf(other)) : named;
  const kind = [
    isFour && t('four.record.kind'),
    match.game === 'hockey' && t('career.game.hockey'),
    match.tournament
      ? `${match.tournament.name}, ${t(`stats.round.${match.tournament.round}` as TextKey)}`
      : t(`stats.mode.${match.mode}` as TextKey),
    match.level && t(`stats.level.${match.level}` as TextKey),
    match.arena && arenaText(match.arena).name,
    match.style && styleText(match.style).name,
  ].filter(Boolean);

  const hasPoints = points.length > 0 || goals.length > 0;
  const duel = [players[0], players[1]] as [MatchSeat, MatchSeat];

  const facts = (
    <>
      <span>{kind.join(', ')}</span>
      <span>
        <When date={match.date} />
        {match.ended_by === 'forfeit' && `, ${t('stats.match.forfeit')}`}
      </span>
    </>
  );

  return (
    <div className="page">
      {isFour ? (
        <section className={`panel gilded crowned ${styles.header}`}>
          <h1 className="visually-hidden">{t('stats.match.summary')}</h1>
          <div className={styles.board}>
            {players.map((player) => (
              <Player key={player.seat} player={player} place={placeOf(player)} />
            ))}
          </div>
          <p className={styles.kind}>{facts}</p>
        </section>
      ) : (
        <Header players={duel} facts={facts} />
      )}

      <div className={styles.grid}>
        <div className={styles.full}>
          <Figures
            figures={[
              { label: t('stats.match.duration'), value: formatDuration(match.seconds) },
              match.longest_rally !== null && {
                label: t('stats.match.rally'),
                value: formatHits(match.longest_rally),
              },
              match.top_ball_speed !== null && {
                label: t(wordFor('stats.match.speed', match.game)),
                value: formatSpeed(match.top_ball_speed),
              },
              match.lead_changes !== null && { label: t('stats.match.leads'), value: match.lead_changes },
              match.ball_speed !== null && { label: t('stats.match.ball'), value: formatSpeed(match.ball_speed) },
              duels && { label: t('stats.match.headToHead'), value: `${duels[1]}–${duels[2]}` },
            ]}
          />
        </div>

        {!hasPoints && (
          <section className={`panel ${styles.full}`}>
            <p className="empty">{t(match.ended_by === null ? 'stats.match.notRecorded' : 'stats.match.noPoints')}</p>
          </section>
        )}
        {hasPoints && isFour && (
          <>
            <Section title={t('four.record.lives')} className={styles.timeline}>
              <Lives players={players} goals={goals} gaveUp={match.gave_up ?? {}} seconds={match.seconds} />
            </Section>
            <Section title={t('stats.match.compare')}>
              <Comparison players={players} />
            </Section>
            <Section title={t('four.record.goals')} className={styles.full}>
              <Goals players={players} goals={goals} />
            </Section>
          </>
        )}
        {hasPoints && !isFour && (
          <>
            <div className={`${styles.full} ${styles.story}`}>
              <Section title={t('stats.match.lead')}>
                <Lead players={duel} points={points} />
              </Section>
              <Section title={t('stats.match.moments')}>
                <Moments players={duel} points={points} fastestText={wordFor('stats.moment.speed', match.game)} />
              </Section>
            </div>
            <Section title={t('stats.match.compare')}>
              <SideBySide players={duel} rows={sides(duel, match.game)} />
            </Section>
            <div className={styles.column}>
              <Section title={t('stats.match.rallies')}>
                <Rallies players={duel} points={points} />
              </Section>
              {players.some(({ hit_zones }) => hit_zones) && (
                <section className={`panel ${styles.zones}`}>
                  {players.map(
                    ({ seat, name, hit_zones, conceded_zones }) =>
                      hit_zones &&
                      conceded_zones && (
                        <div key={seat}>
                          <Zones title={t(wordFor('stats.match.hitZones', match.game), { name })} counts={hit_zones} />
                          <Zones
                            title={t(wordFor('stats.match.conceded', match.game), { name })}
                            counts={conceded_zones}
                            conceded
                          />
                        </div>
                      ),
                  )}
                </section>
              )}
            </div>
          </>
        )}
        {hasPoints && <p className={`${statStyles.note} ${styles.full}`}>{t('stats.realSize')}</p>}
      </div>
      <div className={styles.actions}>
        {isFour ? (
          <Link href="/game/four" className="button">
            {t('match.result.newMatch')}
          </Link>
        ) : (
          <Rematch players={players} game={match.game === 'hockey' ? 'hockey' : 'pong'} />
        )}
        <Link href="/game" className="button quiet">
          {t('stats.match.playAgain')}
        </Link>
      </div>
    </div>
  );
}

function Section({
  title,
  className = '',
  children,
}: {
  title: string;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <section className={`panel ${className}`}>
      <div className="panel-head">
        <h2 className="panel-title">{title}</h2>
      </div>
      {children}
    </section>
  );
}

/** For the two people who played. Both of them are asked again, so it also works long after the match. */
function Rematch({ players, game }: { players: MatchSeat[]; game: 'pong' | 'hockey' }) {
  const router = useRouter();
  // The server doesn't write this button, because only the browser can press it
  const access = useSignedIn() ? readAccess() : null;
  const me = players.find(({ user_id: id }) => id !== null && id === Number(access?.user_id));
  const rival = players.find((player) => player !== me);
  if (!me || !rival) return null;
  if (rival.is_computer)
    return (
      <Link href={game === 'hockey' ? '/game/hockey?with=computer' : '/game/Computer'} className="button">
        {t('match.result.rematch')}
      </Link>
    );
  if (!rival.user_id) return null;
  return (
    <>
      <button type="button" className="button" onClick={() => challenge(rival.user_id!, router.push, game)}>
        {t('match.result.rematch')}
      </button>
      {rival.username && (
        <Link href={`/friends?username=${encodeURIComponent(rival.username)}`} className="button quiet">
          {t('friends.message')}
        </Link>
      )}
    </>
  );
}

function Player({ player, place }: { player: MatchSeat; place: number }) {
  return (
    <div className={`${styles.player} ${player.is_winner ? styles.winner : ''}`}>
      <Crest src={player.image_url} gold={player.is_winner} className={styles.crest} />
      <div className={styles.who}>
        <strong className="truncate">
          {player.username ? <Link href={`/profile/${player.username}`}>{player.name}</Link> : player.name}
        </strong>
        <span className={`result ${player.is_winner ? 'win' : 'loss'}`}>{t(`four.place.${place}` as TextKey)}</span>
      </div>
    </div>
  );
}

function Comparison({ players }: { players: MatchSeat[] }) {
  return (
    <table className={`${statStyles.table} ${styles.compare}`}>
      <thead>
        <tr>
          <td />
          {players.map((player, index) => (
            <th key={player.seat} scope="col">
              <span className={statStyles.wonBy} style={{ '--fill': colorOfPlace(index + 1) } as React.CSSProperties}>
                {player.name}
              </span>
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {players.some(({ character }) => character) && (
          <tr>
            <th scope="row">{t('stats.match.character')}</th>
            {players.map(({ seat, character }) => (
              <td key={seat}>{character ? characterText(character).name : none}</td>
            ))}
          </tr>
        )}
        {rows
          // The computer has no level, and practice gives no experience
          .filter(([, read]) => players.some((player) => read(player) != null))
          .map(([label, read, format]) => (
            <tr key={label}>
              <th scope="row">{t(label)}</th>
              {players.map((player) => (
                <td key={player.seat}>{write(read(player), format)}</td>
              ))}
            </tr>
          ))}
      </tbody>
    </table>
  );
}
