import React, { useState, useEffect, useRef } from 'react';
import { TableColors } from '@/lib/game/tableView';
import listenToKeys, { Side } from '@/lib/game/controls';
import { ICE_GRIP } from '@/lib/game/arsenal';
import { Motion, OwnPaddle } from '@/lib/game/motion';
import { paceOf } from '@/lib/game/paces';
import useReplay from '@/lib/game/useReplay';
import createBallGuide from '@/lib/game/ballGuide';
import { useMatchMusic } from '@/lib/music';
import { motionIsReduced } from '@/lib/preferences';
import { t } from '@/lib/text';
import type { ConnectionInfo, Scores } from '@/lib/game/messages';
import styles from './PongGame.module.css';
import createArcade from './arcade';
import ArenaRule from './ArenaRule';
import Scoreboard, { Player, Powers } from './Scoreboard';
import TableControls from './TableControls';
import createEffects from './effects';
import createTable, { Table } from './table';

interface Props {
  webSocket: WebSocket;
  connectionInfo: ConnectionInfo;
  /** Seat 1, then seat 2. */
  players: Player[];
  scores: Scores;
  /** The camera of a practice match, which is kept in this browser. Other matches use the one of the account. */
  view?: string;
  onView?: (view: string) => void;
  /** The match has a winner. The last point is then shown again, in slow motion. */
  isOver?: boolean;
  onReplayed?: () => void;
}

const PADDLE_SPEED = 0.1;
/* How far from the middle the paddles stand. */
const PADDLE_OUT = 4.8;
const WALL = 2.45;

const PongGame: React.FC<Props> = ({
  webSocket,
  connectionInfo,
  players,
  scores,
  view,
  onView,
  isOver = false,
  onReplayed,
}: Props) => {
  useMatchMusic();
  const containerRef = useRef<HTMLDivElement>(null);
  const tableRef = useRef<Table | null>(null);
  const replay = useReplay(isOver, onReplayed);
  const isPaused = useRef(false);
  const [colors, setColors] = useState<TableColors>({
    table_color: connectionInfo.table_color,
    ball_color: connectionInfo.ball_color,
    paddle_color: connectionInfo.paddle_color,
  });
  const { arena, style } = connectionInfo;
  // Drawn by React, so it only holds what rarely changes. The table reads the rest at every picture.
  const [powers, setPowers] = useState<Powers | null>(null);
  const isPractice = connectionInfo.mode === 'computer' || connectionInfo.mode === 'local';

  useEffect(() => {
    const { current: container } = containerRef;
    if (!container) return;

    // Players always see their own paddle on the right. For seat 2 that means turning the table around.
    const isTurned = connectionInfo.index === 2;
    const factor = isTurned ? -1 : 1;
    const shared = connectionInfo.mode === 'local';
    const sideOf = (seat?: number): Side => ((seat === 1) === !isTurned ? 'right' : 'left');
    const seatOf = (side: Side) => ((side === 'right') === !isTurned ? 1 : 2);

    const motion = new Motion();
    const isIcy = style === 'arcade' && arena === 'frosthollow';
    const createPaddle = () => new OwnPaddle(isIcy ? ICE_GRIP : 0);
    const own: Partial<Record<Side, OwnPaddle>> = { right: createPaddle(), ...(shared && { left: createPaddle() }) };
    let shownPowers = '';
    const guide = createBallGuide();

    const table = createTable(container, {
      colors,
      arena,
      view: view ?? connectionInfo.table_position,
      from: isPractice ? [0, 25, 0] : [25, 15, 16],
      flightSeconds: isPractice ? 2 : 3,
      onFrame: (seconds, now) => {
        const positions = motion.positions(now);
        const latest = motion.latest();
        if (positions && latest) {
          motion.takeEvents(now).forEach(({ type, x, z, seat, kind, rally = 0 }) => {
            const place = { x: x * factor, z: z * factor };
            arcade?.play({ type, ...place, kind, side: seat ? sideOf(seat) : undefined });
            if (type === 'serve') {
              own.left?.reset();
              own.right?.reset();
              effects.play({ type });
            } else if (type === 'wall') effects.play({ type, ...place });
            else if (type === 'score' || type === 'hit') {
              const side = sideOf(seat);
              const towards: [number, number] = [place.x > 0 ? -1 : 1, 0];
              // Two people at one keyboard both see and hear a point won
              if (type === 'score') effects.play({ type, ...place, isGood: shared || side === 'right', towards });
              else effects.play({ type, ...place, color: table[side].mesh.material.color, towards, rally });
            }
          });
          if (positions.arcade) {
            const { energy, effects, armed } = positions.arcade;
            const powers = { energy, effects, armed };
            const text = JSON.stringify(powers);
            if (text !== shownPowers) setPowers(powers);
            shownPowers = text;
          }
          table.ball.moveTo(positions.x * factor, positions.z * factor);
          (['left', 'right'] as const).forEach((side) => {
            const index = seatOf(side) === 2 ? 0 : 1;
            // The replay shows where the paddles were
            const paddle = motion.isReplaying ? undefined : own[side];
            if (latest.arcade) {
              const { lengths, effects } = latest.arcade;
              paddle?.change(lengths[index], paceOf(effects[index]));
            }
            const z =
              paddle && motion.isRunning(now)
                ? paddle.update(seconds, now, latest.paddles[index] * factor)
                : paddle?.z ?? positions.paddles[index] * factor;
            table[side].moveTo(z);
          });
          // Two people at one keyboard would hear the same tones for different paddles
          if (!shared && !motion.isReplaying && motion.isRunning(now) && !positions.arcade?.is_hidden)
            guide(now, {
              ball: { x: positions.x * factor, z: positions.z * factor },
              speed: { x: latest.ball_velocity_x * factor, z: latest.ball_velocity_z * factor },
              paddle: {
                z: table.right.mesh.position.z,
                length: latest.arcade?.lengths[seatOf('right') === 2 ? 0 : 1] ?? 1,
              },
              reach: PADDLE_OUT,
              width: WALL,
              hasWalls: true,
            });
          if (positions.arcade) arcade?.show(positions.arcade, seconds, isTurned);
        }
        effects.update(seconds);
      },
    });
    const effects = createEffects(table);
    const arcade = style === 'arcade' ? createArcade(table, arena) : null;
    tableRef.current = table;
    replay.current = () => {
      const length = motionIsReduced() ? 0 : motion.replay(performance.now());
      if (length) effects.slowMotion();
      return length;
    };

    const send = (message: Record<string, string | number>) => {
      if (webSocket.readyState === WebSocket.OPEN) webSocket.send(JSON.stringify(message));
    };
    const stopListening = listenToKeys({
      shared,
      onMove: (side, direction) => {
        const speed = direction * PADDLE_SPEED;
        own[side]?.move(speed);
        const seat = seatOf(side);
        send(direction ? { action: 'paddle_move', seat, speed: speed * factor } : { action: 'paddle_stop', seat });
      },
      onAttack: (side) => send({ action: 'attack', seat: seatOf(side) }),
      onPause: () => send({ action: isPractice && isPaused.current ? 'resume' : 'pause' }),
    });

    const handleMessage = (event: MessageEvent) => {
      const { message } = JSON.parse(event.data);
      if (message.action === 'update') motion.push(message, performance.now());
      else if (message.action === 'pause') isPaused.current = true;
      else if (message.action === 'start_game') isPaused.current = false;
    };
    webSocket.addEventListener('message', handleMessage);

    return () => {
      webSocket.removeEventListener('message', handleMessage);
      stopListening();
      arcade?.dispose();
      effects.dispose();
      table.dispose();
      tableRef.current = null;
    };
  }, []);

  const isLocal = connectionInfo.mode === 'local';
  return (
    <div className={styles.table} dir="ltr">
      <Scoreboard
        connectionInfo={connectionInfo}
        players={players}
        scores={scores}
        powers={powers}
        // Practice is seen from the side, with seat 1 on the right
        first={isPractice ? 2 : 1}
        keys={isLocal ? null : t(style === 'arcade' ? 'access.match.keysArcade' : 'access.match.keys')}
      />
      {style === 'arcade' && <ArenaRule arena={arena} />}
      <div className={styles.canvas} ref={containerRef} role="img" aria-label={t('access.match.table')} />
      <TableControls
        colors={colors}
        hasTableColor={arena === 'court'}
        onColors={(newColors) => {
          setColors(newColors);
          tableRef.current?.paint(newColors);
        }}
        onView={(newView) => {
          tableRef.current?.show(newView);
          onView?.(newView);
        }}
        saveView={!isPractice}
      />
    </div>
  );
};

export default PongGame;
