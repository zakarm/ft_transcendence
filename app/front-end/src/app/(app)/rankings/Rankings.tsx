'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import Avatar from '@/components/Avatar/Avatar';
import Crest from '@/components/Crest/Crest';
import ErrorScreen from '@/components/ErrorScreen/ErrorScreen';
import Loader from '@/components/Loader/Loader';
import NavBar from '@/components/NavBar/NavBar';
import RankEmblem from '@/components/RankEmblem/RankEmblem';
import { errorFor } from '@/lib/errors';
import usePageData from '@/lib/pageData';
import { type Rank, rankName } from '@/lib/ranks';
import { formatNumber, formatShare } from '@/lib/stats';
import { t } from '@/lib/text';
import Records from './Records';
import styles from './styles.module.css';

/** A place on either board. */
interface Entry {
  place: number;
  username: string;
  image: string | null;
  isOnline: boolean;
  crest: Rank;
  /** The level in Pong, the rating in air hockey. */
  value: number;
  played: number;
  wins: number;
}

interface PongPlayer {
  rank: number;
  username: string;
  image_url: string | null;
  is_online: boolean;
  level: number;
  crest: Rank;
  played: number;
  wins: number;
}

interface PongBoard {
  players: PongPlayer[];
  me: PongPlayer | null;
}

interface HockeyPlayer {
  position: number;
  username: string;
  image_url: string | null;
  rating: number;
  crest: Rank;
  played: number;
  wins: number;
}

interface HockeyBoard {
  players: HockeyPlayer[];
  me: HockeyPlayer | null;
}

const boards = ['pong', 'hockey', 'records'] as const;
type Tab = (typeof boards)[number];
type Game = Exclude<Tab, 'records'>;
type Scope = 'everyone' | 'friends';

const tabName = (tab: Tab) => (tab === 'records' ? t('stats.platform.tab') : t(`rank.${tab}`));

const pongEntry = ({ rank, image_url, is_online, level, ...player }: PongPlayer): Entry => ({
  ...player,
  place: rank,
  image: image_url,
  isOnline: is_online,
  value: level,
});

const hockeyEntry = ({ position, image_url, rating, ...player }: HockeyPlayer): Entry => ({
  ...player,
  place: position,
  image: image_url,
  isOnline: false,
  value: rating,
});

const profileOf = (username: string) => `/profile/${encodeURIComponent(username)}`;
const rateOf = ({ wins, played }: Entry) => (played ? Math.round((wins / played) * 100) : 0);
const nameOf = ({ username }: Entry, isMine: boolean) => (isMine ? t('common.isYou', { name: username }) : username);
/** One digit after the point, because the best players are often on the same level. */
const valueOf = (value: number) => formatNumber(Math.floor(value * 10) / 10);

export default function Rankings() {
  const address = useSearchParams();
  const [tab, setTab] = useState<Tab>(() => boards.find((board) => board === address.get('board')) ?? 'pong');
  const [scope, setScope] = useState<Scope>('everyone');

  useEffect(() => {
    const wanted = boards.find((board) => board === address.get('board'));
    if (wanted) setTab(wanted);
  }, [address]);

  return (
    <div className="page">
      <div className={`page-head ${styles.head}`}>
        <h1 className="page-title in-bar">{t('nav.rankings')}</h1>
        {tab === 'pong' && (
          <fieldset className="segments">
            <legend className="visually-hidden">{t('leaderboard.scope')}</legend>
            {(['everyone', 'friends'] as const).map((id) => (
              <label key={id}>
                <input type="radio" name="scope" checked={scope === id} onChange={() => setScope(id)} />
                {t(`leaderboard.${id}`)}
              </label>
            ))}
          </fieldset>
        )}
      </div>
      <div className={styles.tabs}>
        <NavBar tabs={boards} label={tabName} open={tab} onChange={setTab} />
      </div>
      {tab === 'records' && <Records />}
      {tab === 'pong' && <PongRanking key={scope} scope={scope} />}
      {tab === 'hockey' && <HockeyRanking />}
    </div>
  );
}

function PongRanking({ scope }: { scope: Scope }) {
  const { data, status, failed } = usePageData<PongBoard>(`leaderboard${scope === 'friends' ? '?scope=friends' : ''}`);
  if (failed) return <ErrorScreen code={errorFor(status)} />;
  if (!data) return <Loader label={t('leaderboard.loading')} />;
  // The podium holds the real first three, so it is only for the full ranking
  return (
    <Board
      game="pong"
      players={data.players.map(pongEntry)}
      me={data.me && pongEntry(data.me)}
      hasPodium={scope === 'everyone'}
    />
  );
}

function HockeyRanking() {
  const { data, status, failed } = usePageData<HockeyBoard>('hockey/leaderboard');
  if (failed) return <ErrorScreen code={errorFor(status)} />;
  if (!data) return <Loader label={t('leaderboard.loading')} />;
  return <Board game="hockey" players={data.players.map(hockeyEntry)} me={data.me && hockeyEntry(data.me)} hasPodium />;
}

interface BoardProps {
  game: Game;
  players: Entry[];
  me: Entry | null;
  hasPodium: boolean;
}

function Board({ game, players, me, hasPodium }: BoardProps) {
  if (!players.length)
    return <p className="empty">{t(game === 'pong' ? 'leaderboard.empty' : 'leaderboard.unrated')}</p>;

  const first = hasPodium && players.length >= 3 ? players.slice(0, 3) : [];
  const rest = players.slice(first.length);
  const isBelow = me && !players.some(({ username }) => username === me.username);
  const unit = t(game === 'pong' ? 'leaderboard.level' : 'leaderboard.rating');

  return (
    <>
      {first.length > 0 && <Podium game={game} players={first} mine={me?.username} />}
      {rest.length > 0 && (
        <section className="panel" aria-labelledby="ranking-title">
          <h2 id="ranking-title" className="panel-title">
            {t(first.length ? 'leaderboard.rest' : 'leaderboard.all')}
          </h2>
          <table className={styles.table}>
            <thead>
              <tr>
                <th scope="col">{t('leaderboard.rank')}</th>
                <th scope="col">{t('leaderboard.player')}</th>
                <th scope="col" className={styles.wide}>
                  {t('leaderboard.tier')}
                </th>
                <th scope="col">{unit}</th>
                <th scope="col" className={styles.widest}>
                  {t('lobby.rank.record')}
                </th>
                <th scope="col">{t('leaderboard.rate')}</th>
              </tr>
            </thead>
            <tbody>
              {rest.map((player) => (
                <Row key={player.username} player={player} isMine={player.username === me?.username} />
              ))}
              {isBelow && <Row player={me} isMine />}
            </tbody>
          </table>
        </section>
      )}
      {!me && (
        <p className="empty">
          {t(`career.unranked.${game}`)}{' '}
          <Link href={`/game?mode=${game === 'pong' ? 'duel' : game}`}>{t('leaderboard.playNow')}</Link>
        </p>
      )}
    </>
  );
}

function Podium({ game, players, mine }: { game: Game; players: Entry[]; mine?: string }) {
  return (
    <ol className={styles.podium}>
      {players.map((player) => {
        const { place, username, image, crest, value, wins, played } = player;
        const rank = rankName(crest);
        const standing = { rank, value: valueOf(value) };
        return (
          <li key={username} className={`panel ${place === 1 ? 'gilded crowned' : ''} ${styles[`place${place}`]}`}>
            <Link href={profileOf(username)}>
              <span className={`honor ${styles.place}`}>{place}</span>
              <RankEmblem rank={crest} className={styles.emblem} />
              <Crest src={image} gold={place === 1} className={styles.crest} />
              <strong className="truncate">{nameOf(player, username === mine)}</strong>
              <span className={`honor ${styles.standing}`}>
                {t(game === 'pong' ? 'leaderboard.standing' : 'leaderboard.standingRating', standing)}
              </span>
              <span className={styles.record}>
                {t('leaderboard.record', { wins: formatNumber(wins), losses: formatNumber(played - wins) })}
              </span>
            </Link>
          </li>
        );
      })}
    </ol>
  );
}

function Row({ player, isMine }: { player: Entry; isMine: boolean }) {
  const { place, username, image, isOnline, crest, value, wins, played } = player;
  const rate = rateOf(player);
  return (
    <tr className={isMine ? styles.mine : undefined}>
      <td className={styles.rank}>{place}</td>
      <td>
        <Link href={profileOf(username)} className={styles.player}>
          <span className={isOnline ? styles.online : undefined}>
            <Avatar src={image} width={36} height={36} />
          </span>
          <span className="truncate">{nameOf(player, isMine)}</span>
          {isOnline && <span className="visually-hidden">, {t('common.online')}</span>}
        </Link>
      </td>
      <td className={styles.wide}>
        <span className={styles.tier}>
          <RankEmblem rank={crest} className={styles.small} />
          {rankName(crest)}
        </span>
      </td>
      <td className={styles.value}>{valueOf(value)}</td>
      <td className={styles.widest}>
        {wins}–{played - wins}
      </td>
      <td>
        <span className={styles.rate} style={{ '--part': `${rate}%` } as React.CSSProperties}>
          {formatShare(rate)}
        </span>
      </td>
    </tr>
  );
}
