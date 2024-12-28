'use client';
import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import HockeyGame from '@/components/Hockey/HockeyGame';
import PongGame from '@/components/PongGame/PongGame';
import TouchControls from '@/components/TouchControls/TouchControls';
import type useMatchMessages from '@/lib/game/messages';
import { t } from '@/lib/text';
import styles from '@/app/(app)/game/game.module.css';
import CharacterSelect from './CharacterSelect';
import MatchFound from './MatchFound';
import MatchResult from './MatchResult';
import VersusIntro, { Fighter } from './VersusIntro';

type Match = Omit<ReturnType<typeof useMatchMessages>, 'handleMessage' | 'setGameState'>;

interface Props {
  game?: 'pong' | 'hockey';
  match: Match;
  webSocket: WebSocket | null;
  /** A line under the result. */
  note?: string;
  /** The buttons under the result. */
  actions: React.ReactNode;
}

/** The two players of a match, the one on this screen first. */
export function fightersOf({ connectionInfo: info }: Match): [Fighter, Fighter] {
  const fighters: [Fighter, Fighter] = [
    {
      name: info.username1,
      imageUrl: info.user1_image,
      character: info.characters[0],
      level: info.level,
      rank: info.rank,
      crest: info.crest,
    },
    {
      name: info.username2,
      imageUrl: info.user2_image,
      character: info.characters[1],
      level: info.level2,
      rank: info.rank2,
      crest: info.crest2,
    },
  ];
  return info.index === 2 ? [fighters[1], fighters[0]] : fighters;
}

/** A match against another person, from the moment they were found until the next one. */
export default function MatchStage({ game = 'pong', match, webSocket, note, actions }: Props) {
  const { gameState, connectionInfo, countDown, scores, result, lobby, reward } = match;
  const router = useRouter();
  const seat = connectionInfo.index;
  const [isShown, setIsShown] = useState(false);
  // The last point plays again first
  useEffect(() => setIsShown(false), [result]);

  const send = (action: string, details = {}) => {
    if (webSocket?.readyState === WebSocket.OPEN) webSocket.send(JSON.stringify({ action, ...details }));
  };

  const answer = (choice: 'accept' | 'decline') => {
    send(choice);
    if (choice === 'decline') router.push('/game');
  };

  if (!webSocket) return null;
  if (gameState === 'found')
    return <MatchFound key={connectionInfo.roomName} lobby={lobby} seat={seat} onAnswer={answer} />;

  if (gameState === 'select') {
    const pick = lobby.picks[seat];
    const rival = lobby.picks[3 - seat];
    return (
      <ChoiceOfThisPlayer
        key={connectionInfo.roomName}
        endsAt={lobby.endsAt}
        chosen={pick?.character ?? null}
        locked={pick?.locked ?? false}
        rivalLocked={rival?.locked ?? false}
        send={send}
      />
    );
  }

  const fighters = fightersOf(match);
  if (gameState === 'opponentFound')
    return <VersusIntro fighters={fighters} arena={connectionInfo.arena} style={connectionInfo.style} game={game} />;

  const isOver = gameState === 'winner' || gameState === 'loser';
  if (!isOver && !['load_game', 'start_game', 'pause', 'reconnecting'].includes(gameState)) return null;

  const overlays: Record<string, string> = {
    load_game: t('match.getReady'),
    pause: t('match.paused'),
    reconnecting: t('match.reconnecting'),
  };
  const Table = game === 'hockey' ? HockeyGame : PongGame;
  return (
    <>
      {overlays[gameState] && (
        <div className={styles.overlay} role="status">
          <p className={styles.overlayTitle}>{overlays[gameState]}</p>
          {gameState !== 'load_game' && (
            <p className={styles.count} aria-live="off">
              {countDown}
            </p>
          )}
        </div>
      )}
      <Table
        key={connectionInfo.roomName}
        webSocket={webSocket}
        connectionInfo={connectionInfo}
        players={[
          { name: connectionInfo.username1, imageUrl: connectionInfo.user1_image },
          { name: connectionInfo.username2, imageUrl: connectionInfo.user2_image },
        ]}
        scores={scores}
        isOver={isOver}
        onReplayed={() => setIsShown(true)}
      />
      {gameState === 'start_game' && <TouchControls keys={game === 'hockey' ? undefined : 'ArrowLeft ArrowRight'} />}
      {isOver && isShown && result && (
        <MatchResult
          game={game}
          won={gameState === 'winner'}
          fighters={fighters}
          score={seat === 2 ? [scores.user2, scores.user1] : [scores.user1, scores.user2]}
          summary={result.summary}
          arena={connectionInfo.arena}
          seat={seat === 2 ? 2 : 1}
          reward={reward}
          note={note}
        >
          {actions}
        </MatchResult>
      )}
    </>
  );
}

interface ChoiceProps {
  endsAt: number;
  chosen: string | null;
  locked: boolean;
  rivalLocked: boolean;
  send: (action: string, details?: object) => void;
}

/* Shows a choice at once. The server only repeats it when somebody locks in. */
function ChoiceOfThisPlayer({ chosen, send, ...props }: ChoiceProps) {
  const [choice, setChoice] = useState(chosen);
  return (
    <CharacterSelect
      {...props}
      chosen={choice}
      onChoose={(character) => {
        setChoice(character);
        send('choose', { character });
      }}
      onLock={() => send('lock')}
    />
  );
}
