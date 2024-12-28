import { useEffect, useRef, useState } from 'react';
import Avatar from '@/components/Avatar/Avatar';
import ArenaRule from '@/components/PongGame/ArenaRule';
import Energy from '@/components/PongGame/Energy';
import { EffectId, ICE_GRIP } from '@/lib/game/arsenal';
import listenToKeys, { attackKeys } from '@/lib/game/controls';
import { Arcade, Motion, OwnPaddle } from '@/lib/game/motion';
import createBallGuide from '@/lib/game/ballGuide';
import { announce } from '@/lib/announce';
import { useMatchMusic } from '@/lib/music';
import { motionIsReduced } from '@/lib/preferences';
import { t, type TextKey } from '@/lib/text';
import { GOAL_WIDTH, HALF, LIVES, PADDLE_LENGTH, PADDLE_OUT, SEATS, colorOf, seenBy, spotOf } from '@/lib/four/table';
import type { Four } from '@/lib/four/useFour';
import createFourScene, { FourScene } from './scene';
import styles from './FourTable.module.css';

interface Props {
  match: Four;
  /** Called once the last point was shown again. */
  onReplayed: () => void;
}

const BEFORE_REPLAY_MS = 350;
const AFTER_REPLAY_MS = 250;
const PADDLE_SPEED = 0.1;
/* The same numbers as in game/engine/arsenal.py. */
const paces: Partial<Record<EffectId, number>> = { slow: 0.65, stasis: 0.35, crossed: -1 };
const paceOf = (effects: EffectId[]) => effects.reduce((pace, effect) => pace * (paces[effect] ?? 1), 1);

/** The table for four and what is known about its players. */
export default function FourTable({ match, onReplayed }: Props) {
  const { socket, seat: viewer, arena, style, players, lives, placing, colors, mode, phase, send } = match;
  useMatchMusic();
  const containerRef = useRef<HTMLDivElement>(null);
  const sceneRef = useRef<FourScene | null>(null);
  const replayRef = useRef<() => number>(() => 0);
  const [powers, setPowers] = useState<Pick<Arcade, 'energy' | 'effects' | 'armed'> | null>(null);
  // The keys always act on the match as it is now
  const now = useRef(match);
  now.current = match;

  useEffect(() => {
    const { current: container } = containerRef;
    if (!container || !socket) return;
    const mine = SEATS.indexOf(viewer);
    const motion = new Motion({ x: 4.1, z: 4.1 });
    const own = new OwnPaddle(style === 'arcade' && arena === 'frosthollow' ? ICE_GRIP : 0, GOAL_WIDTH);
    let shownPowers = '';
    const guide = createBallGuide();

    const scene = createFourScene(container, {
      colors,
      arena,
      viewer,
      onFrame: (seconds, time) => {
        const positions = motion.positions(time);
        const latest = motion.latest();
        if (!positions || !latest) return;
        motion.takeEvents(time).forEach((event) => {
          if (event.type === 'serve') own.reset();
          scene.play(event);
        });
        scene.moveBall(positions.x, positions.z);
        own.change(latest.arcade?.lengths[mine] ?? PADDLE_LENGTH, paceOf(latest.arcade?.effects[mine] ?? []));
        SEATS.forEach((seat, index) => {
          // The replay shows where the paddles were
          const isMine = seat === viewer && !motion.isReplaying && motion.isRunning(time);
          scene.movePaddle(seat, isMine ? own.update(seconds, time, latest.paddles[index]) : positions.paddles[index]);
        });
        if (
          !motion.isReplaying &&
          motion.isRunning(time) &&
          !positions.arcade?.is_hidden &&
          now.current.lives[viewer]
        ) {
          const [x, z] = seenBy(viewer, positions.x, positions.z);
          const [speedX, speedZ] = seenBy(viewer, latest.ball_velocity_x, latest.ball_velocity_z);
          const length = latest.arcade?.lengths[mine] ?? PADDLE_LENGTH;
          guide(time, {
            ball: { x, z },
            speed: { x: speedX, z: speedZ },
            paddle: { z: own.z, length },
            reach: PADDLE_OUT,
            width: HALF,
            hasWalls: false,
          });
        }
        if (!positions.arcade) return;
        scene.showArcade(positions.arcade, seconds);
        const { energy, effects, armed } = positions.arcade;
        const text = JSON.stringify({ energy, effects, armed });
        if (text !== shownPowers) setPowers({ energy, effects, armed });
        shownPowers = text;
      },
    });
    sceneRef.current = scene;
    scene.showLives(now.current.lives);
    replayRef.current = () => {
      const length = motionIsReduced() ? 0 : motion.replay(performance.now());
      if (length) scene.slowMotion();
      return length;
    };

    const stopListening = listenToKeys({
      shared: false,
      onMove: (_, direction) => {
        own.move(direction * PADDLE_SPEED);
        if (direction) send('paddle_move', { speed: direction * PADDLE_SPEED });
        else send('paddle_stop');
      },
      onAttack: () => send('attack'),
      onPause: () => send(now.current.mode === 'computer' && now.current.phase === 'paused' ? 'resume' : 'pause'),
    });
    const receive = ({ data }: MessageEvent) => {
      const { message } = JSON.parse(data);
      if (message.action === 'update') motion.push(message, performance.now());
    };
    socket.addEventListener('message', receive);
    return () => {
      socket.removeEventListener('message', receive);
      stopListening();
      scene.dispose();
      sceneRef.current = null;
    };
  }, [socket, viewer]);

  useEffect(() => sceneRef.current?.showLives(lives), [lives]);

  const lastLives = useRef(lives);
  useEffect(() => {
    const before = lastLives.current;
    lastLives.current = lives;
    players.forEach(({ seat, name }) => {
      if (lives[seat] >= before[seat]) return;
      announce(t(lives[seat] ? 'access.match.life' : 'access.match.out', { name, count: lives[seat] }));
    });
  }, [lives]);
  useEffect(() => announce(t(style === 'arcade' ? 'access.match.keysArcade' : 'access.match.keys')), []);

  const isOver = phase === 'over';
  useEffect(() => {
    if (!isOver) return;
    let timer = setTimeout(() => {
      timer = setTimeout(onReplayed, replayRef.current() + AFTER_REPLAY_MS);
    }, BEFORE_REPLAY_MS);
    return () => clearTimeout(timer);
  }, [isOver]);

  return (
    <div className={styles.table} dir="ltr">
      <ol className={styles.players} aria-label={t('four.play.players')}>
        {players.map((player) => {
          const index = SEATS.indexOf(player.seat);
          const isMe = player.seat === viewer;
          const place = placing.indexOf(player.seat);
          const isOut = lives[player.seat] === 0;
          return (
            <li
              key={player.seat}
              className={`${styles.player} ${styles[spotOf(player.seat, viewer)]} ${isOut ? styles.out : ''}`}
              style={{ '--seat': colorOf(player.seat, viewer) } as React.CSSProperties}
            >
              <div className={styles.plate}>
                <Avatar className={styles.avatar} src={player.image_url} />
                <strong className="truncate">{player.name}</strong>
                {isOut && place >= 0 ? (
                  <span className={styles.place}>
                    {t(`four.place.${players.length - placing.length + place + 1}` as TextKey)}
                  </span>
                ) : (
                  <span
                    className={styles.lives}
                    role="img"
                    aria-label={t('four.play.lives', { count: lives[player.seat], full: LIVES })}
                  >
                    {Array.from({ length: LIVES }, (_, life) => (
                      <i key={life} data-on={life < lives[player.seat] || undefined} />
                    ))}
                  </span>
                )}
              </div>
              {powers && !isOut && (
                <Energy
                  character={player.character}
                  energy={powers.energy[index]}
                  effects={[...powers.effects[index], ...powers.armed[index]]}
                  floats={isMe ? 'center' : undefined}
                  attackKey={isMe ? attackKeys.right : undefined}
                />
              )}
            </li>
          );
        })}
      </ol>
      {style === 'arcade' && (
        <div className={styles.rule}>
          <ArenaRule arena={arena} rule={arena === 'tidegate' ? t('four.play.gate') : undefined} />
        </div>
      )}
      <div className={styles.canvas} ref={containerRef} role="img" aria-label={t('access.match.table')} />
    </div>
  );
}
