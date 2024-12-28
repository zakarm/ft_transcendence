'use client';
import { useEffect, useState } from 'react';
import Link from 'next/link';
import CharacterSelect from '@/components/MatchScreens/CharacterSelect';
import MatchFound from '@/components/MatchScreens/MatchFound';
import { Rally } from '@/components/Loader/Loader';
import TouchControls from '@/components/TouchControls/TouchControls';
import { useMatchChoice } from '@/lib/game/matchChoice';
import { formatDuration } from '@/lib/stats';
import { t, type TextKey } from '@/lib/text';
import { SEATS } from '@/lib/four/table';
import useFour, { Four, FourWish } from '@/lib/four/useFour';
import game from '@/app/(app)/game/game.module.css';
import FourTable from './FourTable';
import Intro from './Intro';
import Result from './Result';
import Seats from './Seats';
import styles from './Play.module.css';

const HOME = '/game';

/** A match for four, from the queue to the result. */
export default function Play(wish: FourWish) {
  const [{ style }] = useMatchChoice();
  const [character, setCharacter] = useState<string | null>(null);
  const [isLocked, setIsLocked] = useState(false);
  // A practice match starts at once, so the character comes first
  if (wish.isPractice && style === 'arcade' && !isLocked)
    return (
      <CharacterSelect chosen={character} onChoose={setCharacter} onLock={() => setIsLocked(true)}>
        <Link href={HOME} className="button quiet" data-sound="back">
          {t('match.found.back')}
        </Link>
      </CharacterSelect>
    );
  return <Match {...wish} />;
}

function Match(wish: FourWish) {
  const match = useFour(wish);
  const { phase, seat, lobby, players, send, restart } = match;

  // After a rematch the party has a new match, and a reload has to find it
  useEffect(() => {
    if (wish.room && match.matchId) window.history.replaceState(null, '', `/game/four?room=${match.matchId}`);
  }, [match.matchId]);

  switch (phase) {
    case 'connecting':
      return (
        <div className={`${game.fill} ${game.searching}`}>
          <Rally />
          <p className={game.overlayTitle} role="status">
            {t('four.connecting')}
          </p>
        </div>
      );
    case 'waiting':
      return <Queue match={match} />;
    case 'missed':
    case 'lost':
      return <Stopped match={match} isRoom={wish.room !== null} />;
    case 'found':
      return (
        <MatchFound
          key={match.matchId}
          lobby={lobby}
          seat={seat}
          waiting={t('four.found', { count: lobby.accepted.length })}
          onAnswer={(answer) => send(answer)}
        />
      );
    case 'select':
      return <Select key={match.matchId} match={match} />;
    case 'intro':
      return <Intro players={players} viewer={seat} arena={match.arena} style={match.style} />;
    default:
      return <OnTable key={match.matchId} match={match} onSearch={wish.room ? undefined : restart} />;
  }
}

function Stopped({ match: { phase, problem, matchId, restart }, isRoom }: { match: Four; isRoom: boolean }) {
  const isMissed = phase === 'missed';
  const canRetry = isMissed || !isRoom || (!problem && matchId);
  return (
    <div className={`${game.fill} ${game.searching} ${game.still}`} role="alert">
      <p className={game.overlayTitle}>{t(isMissed ? 'match.found.missedTitle' : 'four.lost.title')}</p>
      <p className={game.note}>{isMissed ? t('match.found.missed') : problem ?? t('four.lost.text')}</p>
      <div className={game.actions}>
        {canRetry && (
          <button type="button" className="button" onClick={restart}>
            {t(isMissed ? 'match.found.again' : 'four.lost.retry')}
          </button>
        )}
        <Link href={HOME} className="button quiet">
          {t('match.found.back')}
        </Link>
      </div>
    </div>
  );
}

function Queue({ match: { waiting, wasRequeued, userId, send } }: { match: Four }) {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => setSeconds((old) => old + 1), 1000);
    return () => clearInterval(timer);
  }, []);

  const players = waiting?.players ?? [];
  const votes = waiting?.votes ?? [];
  const isParty = waiting?.is_party ?? false;
  const hasVoted = userId !== null && votes.includes(userId);
  const note =
    votes.length > 0 && players.length > 1
      ? t('four.queue.votes', { count: votes.length, total: players.length })
      : wasRequeued && t('four.queue.requeued');

  return (
    <div className={`${game.fill} ${game.searching} ${styles.queue}`}>
      <p className={game.overlayTitle}>{t(isParty ? 'four.queue.party' : 'four.queue.title')}</p>
      <Seats players={players} votes={votes} userId={userId} />
      <p className={game.note} role="status">
        {t('four.queue.count', { count: players.length, total: SEATS.length })}
      </p>
      {!isParty && <p className={game.note}>{t('match.waited', { time: formatDuration(seconds) })}</p>}
      {note && <p className={game.note}>{note}</p>}
      <div className={game.actions}>
        {!isParty && (
          <button
            type="button"
            className="button"
            data-sound="confirm"
            disabled={hasVoted || !players.length}
            onClick={() => send('fill')}
          >
            {t(hasVoted ? 'four.queue.voted' : 'four.queue.fill')}
          </button>
        )}
        <Link href={HOME} className="button quiet">
          {t('match.leaveQueue')}
        </Link>
      </div>
    </div>
  );
}

/* Shows a choice at once. The server only repeats it when somebody locks in. */
function Select({ match: { lobby, seat, send } }: { match: Four }) {
  const pick = lobby.picks[seat];
  const [choice, setChoice] = useState(pick?.character ?? null);
  const ready = Object.values(lobby.picks).filter(({ locked }) => locked).length;
  return (
    <CharacterSelect
      endsAt={lobby.endsAt}
      chosen={choice}
      locked={pick?.locked ?? false}
      onChoose={(character) => {
        setChoice(character);
        send('choose', { character });
      }}
      onLock={() => send('lock')}
    >
      <p className={game.note} role="status">
        {t('four.select', { count: ready })}
      </p>
    </CharacterSelect>
  );
}

function OnTable({ match, onSearch }: { match: Four; onSearch?: () => void }) {
  const { phase, mode, seat, lives, placing, players, countdown, send } = match;
  const [isShown, setIsShown] = useState(false);
  const [isWatching, setIsWatching] = useState(false);
  const isPractice = mode === 'computer';
  const isOut = lives[seat] === 0;
  const isPlaying = phase === 'playing';

  return (
    <div className={styles.match}>
      <FourTable match={match} onReplayed={() => setIsShown(true)} />
      {phase === 'ready' && (
        <div className={game.overlay} role="status">
          <p className={game.overlayTitle}>{t('four.play.ready')}</p>
          <p className={game.note}>{t('four.play.readyNote')}</p>
        </div>
      )}
      {(phase === 'paused' || phase === 'reconnecting') && (
        <div className={game.overlay} role="status">
          <p className={game.overlayTitle}>{t(phase === 'paused' ? 'match.paused' : 'match.reconnecting')}</p>
          {phase === 'paused' && isPractice ? (
            <div className={game.actions}>
              <button type="button" className="button" onClick={() => send('resume')}>
                {t('four.play.resume')}
              </button>
              <Link href={HOME} className="button quiet">
                {t('four.play.leave')}
              </Link>
            </div>
          ) : (
            <p className={game.count} aria-live="off">
              {countdown}
            </p>
          )}
        </div>
      )}
      {isPlaying && !isOut && <TouchControls keys="ArrowLeft ArrowRight" />}
      {isPlaying && !isOut && <Leave isPractice={isPractice} onLeave={() => send('leave')} />}
      {isPlaying && isOut && !isWatching && (
        <div className={styles.out} role="status">
          <p className={styles.outTitle}>
            {t(`four.place.${players.length - placing.length + placing.indexOf(seat) + 1}` as TextKey)}
          </p>
          <p className={game.note}>{t('four.play.outNote')}</p>
          <div className={game.actions}>
            <button type="button" className="button" onClick={() => setIsWatching(true)}>
              {t('four.play.watch')}
            </button>
            <Link href={HOME} className="button quiet">
              {t('four.play.leave')}
            </Link>
          </div>
        </div>
      )}
      {phase === 'over' && isShown && <Result match={match} onSearch={onSearch} />}
    </div>
  );
}

/* Practice stops at once. Other people are playing in a real match, so it asks first. */
function Leave({ isPractice, onLeave }: { isPractice: boolean; onLeave: () => void }) {
  const [isAsking, setIsAsking] = useState(false);
  if (isPractice)
    return (
      <div className={styles.leave}>
        <Link href={HOME} className="button quiet small">
          {t('four.play.leave')}
        </Link>
      </div>
    );
  return (
    <div className={styles.leave}>
      {isAsking && <span>{t('four.play.giveUpSure')}</span>}
      {isAsking && (
        <button type="button" className="button small" onClick={onLeave}>
          {t('four.play.giveUp')}
        </button>
      )}
      <button type="button" className="button quiet small" onClick={() => setIsAsking(!isAsking)}>
        {t(isAsking ? 'four.play.stay' : 'four.play.giveUp')}
      </button>
    </div>
  );
}
