'use client';
import { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import Cookies from 'js-cookie';
import { Rally } from '@/components/Loader/Loader';
import TouchControls from '@/components/TouchControls/TouchControls';
import useWebSocket from '@/components/webSoket/WebSocket';
import api from '@/lib/api';
import type { Style } from '@/lib/game/arsenal';
import { getMatchChoice } from '@/lib/game/matchChoice';
import type { MatchResult, Scores } from '@/lib/game/messages';
import { lastColors } from '@/lib/game/tableSettings';
import { tableViews } from '@/lib/game/tableView';
import { t } from '@/lib/text';
import styles from '@/app/(app)/game/game.module.css';
import HockeyGame from '@/components/Hockey/HockeyGame';
import PongGame from './PongGame';
import pauseStyles from './PracticeMatch.module.css';

export type ComputerLevel = 'easy' | 'medium' | 'hard';

interface Props {
  game?: 'pong' | 'hockey';
  /** What to ask the server for. The player's own choice decides the style when it is left out, and the arena. */
  match: { style?: Style } & (
    | { mode: 'computer'; level: ComputerLevel }
    | { mode: 'local'; ball_speed: number; names: [string, string] }
  );
  /** Seat 1, on the right, then seat 2. */
  players: [{ name: string; imageUrl: string }, { name: string; imageUrl: string }];
  /** The id of each seat's character. Without them the server picks two. */
  characters?: [string, string];
  /** Visitors without an account play over a socket of their own, and nothing is saved. */
  isGuest?: boolean;
  /** Called once the last point was shown again. */
  onEnd: (result: MatchResult, scores: Scores) => void;
}

/* After this long, a guest is told what they are waiting for. */
const SLOW_MS = 5000;

/* From the side, as the two players of a local match sit. A phone held upright is too narrow for that, so a player
   alone looks along the table there. */
const firstView = (mode: 'computer' | 'local') =>
  mode === 'computer' && window.matchMedia('(max-width: 575px) and (orientation: portrait)').matches
    ? tableViews.vertical
    : tableViews.horizontal;

/* A match against the computer, or between two people at this keyboard. The server runs it, like any other match. */
export default function PracticeMatch({ game = 'pong', match, players, characters, isGuest = false, onEnd }: Props) {
  const [url, setUrl] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [problem, setProblem] = useState<string | null>(null);
  const [view, setView] = useState<string>(() => Cookies.get('local_table_view') ?? firstView(match.mode));
  const { webSocket, gameState, connectionInfo, scores, result, isLost } = useWebSocket(url);

  useEffect(() => {
    let isCurrent = true;
    setUrl(null);
    setProblem(null);
    const { style, arena } = getMatchChoice();
    const host = process.env.NEXT_PUBLIC_BACKEND_WS_HOST;
    if (isGuest) {
      const wishes = new URLSearchParams({
        style,
        ...(match.mode === 'computer' && { level: match.level }),
        ...(arena && { arena }),
        ...(characters && { characters: characters.join() }),
      });
      // A sleeping server wakes up for a request, but not always for a socket
      api('health').then(({ ok }) => {
        if (!isCurrent) return;
        if (ok) setUrl(`${host}/ws/pingpong/guest/?${wishes}`);
        else setProblem(t('guest.unreachable'));
      });
      return () => {
        isCurrent = false;
      };
    }
    const choice = { style, ...(arena && { arena }), ...(characters && { characters }) };
    api<{ id: string; error?: string[] }>('matches', 'POST', { game, ...choice, ...match }).then(({ ok, data }) => {
      if (!isCurrent) return;
      if (!ok || !data) {
        setProblem(data?.error?.[0] ?? t('practice.notStarted'));
        return;
      }
      setUrl(`${host}/ws/pingpong/match/${data.id}/?token=${Cookies.get('access')}`);
    });
    return () => {
      isCurrent = false;
    };
  }, [attempt]);

  const [isReplayed, setIsReplayed] = useState(false);
  const hasEnded = useRef(false);
  useEffect(() => {
    if (!result || !isReplayed || hasEnded.current) return;
    hasEnded.current = true;
    onEnd(result, scores);
  }, [result, isReplayed]);

  const isOnTable = ['start_game', 'pause', 'winner', 'loser'].includes(gameState);
  const [isSlow, setIsSlow] = useState(false);
  useEffect(() => {
    if (!isGuest || isOnTable) return;
    const timer = setTimeout(() => setIsSlow(true), SLOW_MS);
    return () => {
      clearTimeout(timer);
      setIsSlow(false);
    };
  }, [isOnTable, attempt]);

  const reason = gameState === 'full' ? t('guest.full') : problem;
  if (reason || (isLost && !result))
    return (
      <div className={styles.overlay} role="alert">
        <p className={styles.overlayTitle}>{reason ? t('practice.noMatch') : t('practice.lost')}</p>
        <p className={styles.note}>{reason ?? t('practice.lostNote')}</p>
        <div className={styles.actions}>
          <button type="button" className="button" onClick={() => setAttempt((old) => old + 1)}>
            {t('practice.again')}
          </button>
          {isGuest && (
            <Link href="/sign-in" className="button quiet">
              {t('error.signIn')}
            </Link>
          )}
        </div>
      </div>
    );

  if (!webSocket || !isOnTable)
    return (
      <div className={`${styles.fill} ${styles.searching}`} role="status">
        <Rally />
        <p className={styles.overlayTitle}>{t('practice.ready')}</p>
        {isSlow && <p className={styles.note}>{t('guest.waking')}</p>}
      </div>
    );

  const table = {
    webSocket,
    connectionInfo: isGuest ? { ...connectionInfo, ...lastColors() } : connectionInfo,
    players,
    scores,
    isOver: result !== null,
    onReplayed: () => setIsReplayed(true),
  };

  return (
    <>
      {game === 'hockey' ? (
        <HockeyGame {...table} />
      ) : (
        <PongGame
          {...table}
          view={view}
          onView={(newView) => {
            Cookies.set('local_table_view', newView);
            setView(newView);
          }}
        />
      )}
      {gameState === 'pause' && (
        <div className={`${styles.overlay} ${pauseStyles.paused}`} role="status">
          <p className={styles.overlayTitle}>{t('practice.paused')}</p>
          <p className={`by-key ${styles.note}`}>{t('practice.pausedKey')}</p>
          <p className={`by-touch ${styles.note}`}>{t('practice.pausedTouch')}</p>
        </div>
      )}
      {!result && (
        <TouchControls
          keys={
            game === 'hockey'
              ? undefined
              : view === tableViews.horizontal
                ? 'ArrowUp ArrowDown'
                : 'ArrowLeft ArrowRight'
          }
          shared={match.mode === 'local'}
        />
      )}
    </>
  );
}
