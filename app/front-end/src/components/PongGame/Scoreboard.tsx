import { useEffect, useRef } from 'react';
import BoardItem from '@/components/BoardItem/BoardItem';
import { announce } from '@/lib/announce';
import { attackKeys } from '@/lib/game/controls';
import type { ConnectionInfo, Scores } from '@/lib/game/messages';
import type { Arcade } from '@/lib/game/motion';
import { writtenName } from '@/lib/serverWords';
import { t } from '@/lib/text';
import Energy from './Energy';
import styles from './PongGame.module.css';

export interface Player {
  name: string;
  imageUrl: string;
}

export type Powers = Pick<Arcade, 'energy' | 'effects' | 'armed'>;

interface Props {
  connectionInfo: ConnectionInfo;
  /** Seat 1, then seat 2. */
  players: Player[];
  scores: Scores;
  /** Null in the classic style. */
  powers: Powers | null;
  /** The seat that is shown on the left. */
  first: 1 | 2;
  /** How to play, for players who can't see it. */
  keys: string | null;
  /** Where the attack goes on a touch screen. */
  thumb?: 'center' | 'right';
}

/** Both players over the table, with their points and their attacks. It also reads them out. */
export default function Scoreboard({ connectionInfo, players, scores, powers, first, keys, thumb = 'center' }: Props) {
  const { characters, index: mySeat, mode } = connectionInfo;
  const isLocal = mode === 'local';
  const nameOf = (seat: number) => writtenName(players[seat - 1].name) || t('common.playerNumber', { number: seat });

  useEffect(() => {
    announce(t('access.match.start', { one: nameOf(1), two: nameOf(2) }));
    if (keys) announce(keys);
  }, []);
  const lastScores = useRef(scores);
  useEffect(() => {
    const { user1, user2 } = lastScores.current;
    lastScores.current = scores;
    if (scores.user1 + scores.user2 <= user1 + user2) return;
    announce(
      t('access.match.point', {
        name: nameOf(scores.user1 > user1 ? 1 : 2),
        one: nameOf(1),
        first: scores.user1,
        two: nameOf(2),
        second: scores.user2,
      }),
    );
  }, [scores]);

  const seats = first === 1 ? [1, 2] : [2, 1];
  return (
    <div className={styles.scoreboard}>
      {seats.map((seat) => (
        <BoardItem
          key={seat}
          championName={nameOf(seat)}
          score={seat === 1 ? scores.user1 : scores.user2}
          imageSrc={players[seat - 1].imageUrl}
        />
      ))}
      {powers &&
        seats.map((seat) => {
          const isMine = isLocal || mySeat === seat;
          // The server lists the left player first, who is seat 2
          const list = 2 - seat;
          return (
            <Energy
              key={`energy-${seat}`}
              character={characters[seat - 1]}
              energy={powers.energy[list]}
              effects={[...powers.effects[list], ...powers.armed[list]]}
              floats={!isMine ? undefined : !isLocal ? thumb : seat === 2 ? 'left' : 'right'}
              attackKey={isMine ? attackKeys[isLocal && seat === 2 ? 'left' : 'right'] : undefined}
            />
          );
        })}
    </div>
  );
}
