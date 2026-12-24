import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import Cookies from 'js-cookie';
import ArenaRule from '@/components/PongGame/ArenaRule';
import createArcade from '@/components/PongGame/arcade';
import createEffects from '@/components/PongGame/effects';
import Scoreboard, { Player, Powers } from '@/components/PongGame/Scoreboard';
import TableControls from '@/components/PongGame/TableControls';
import tableStyles from '@/components/PongGame/PongGame.module.css';
import { announce } from '@/lib/announce';
import { ICE_GRIP, arenaRule } from '@/lib/game/arsenal';
import createBallGuide from '@/lib/game/ballGuide';
import type { ConnectionInfo, Scores } from '@/lib/game/messages';
import { Motion, type Place } from '@/lib/game/motion';
import { paceOf } from '@/lib/game/paces';
import { type TableColors, tableViews } from '@/lib/game/tableView';
import useReplay from '@/lib/game/useReplay';
import listenToMallet from '@/lib/hockey/controls';
import {
  GOAL_REACH,
  HALF_LENGTH,
  HALF_WIDTH,
  HOLD_STEPS,
  MALLET_RADIUS,
  OwnMallet,
  PUCK_RADIUS,
  PuckKeeper,
  SERVE_STEPS,
  stayHome,
} from '@/lib/hockey/rink';
import { useMatchMusic } from '@/lib/music';
import { motionIsReduced } from '@/lib/preferences';
import { t } from '@/lib/text';
import styles from './HockeyGame.module.css';
import createRink, { type Rink } from './rink';

interface Props {
  webSocket: WebSocket;
  connectionInfo: ConnectionInfo;
  /** Seat 1, then seat 2. */
  players: Player[];
  scores: Scores;
  /** The match has a winner. The last goal is then shown again, in slow motion. */
  isOver?: boolean;
  onReplayed?: () => void;
}

const VIEW_COOKIE = 'rink_view';
/* The server hears about a moving mouse or finger this often. */
const SEND_MS = 33;
/* On ice, a mallet picks up speed this much faster than a paddle. */
const MALLET_GRIP = 2 * ICE_GRIP;
/* The last seconds with the puck are counted down. */
const WARN_SECONDS = 3;
const NOTICE_MS = 2500;
const HINT_MS = 8000;

/* A phone on its side has the most room when the rink lies on its side too. */
const firstView = () =>
  window.matchMedia('(max-height: 480px) and (orientation: landscape)').matches
    ? tableViews.horizontal
    : tableViews.default;

/** A match of air hockey, as one of the two players sees it: their own goal is always in front of them. */
export default function HockeyGame({ webSocket, connectionInfo, players, scores, isOver = false, onReplayed }: Props) {
  useMatchMusic();
  const areaRef = useRef<HTMLDivElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const rinkRef = useRef<Rink | null>(null);
  const isPaused = useRef(false);
  const replay = useReplay(isOver, onReplayed);
  const [colors, setColors] = useState<TableColors>({
    table_color: connectionInfo.table_color,
    ball_color: connectionInfo.ball_color,
    paddle_color: connectionInfo.paddle_color,
  });
  const [powers, setPowers] = useState<Powers | null>(null);
  const [secondsLeft, setSecondsLeft] = useState<number | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [hasHint, setHasHint] = useState(true);
  const { arena, style, mode } = connectionInfo;
  const isPractice = mode === 'computer';
  const mySeat = connectionInfo.index === 2 ? 2 : 1;

  useEffect(() => {
    const [area, container] = [areaRef.current, containerRef.current];
    if (!area || !container) return;

    // Seat 2 plays on the other half, so everything is turned around for them
    const factor = mySeat === 2 ? -1 : 1;
    const turn = ([x, z]: Place): Place => [x * factor, z * factor];
    // The server lists the left player first, who is seat 2
    const [mine, theirs] = mySeat === 2 ? [0, 1] : [1, 0];

    const motion = new Motion({ x: HALF_LENGTH + 0.4, z: HALF_WIDTH - PUCK_RADIUS });
    const mallet = new OwnMallet(style === 'arcade' && arena === 'frosthollow' ? MALLET_GRIP : 0);
    const puck = new PuckKeeper();
    const guide = createBallGuide();
    let shownPowers = '';
    let half = 0;
    let halfSince = 0;
    let shownSeconds: number | null = null;
    let noticeTimer: ReturnType<typeof setTimeout>;

    const countDown = () => {
      const latest = motion.latest();
      if (!latest) return;
      const side = Math.sign(latest.ball_position_x * factor);
      if (latest.events.some(({ type }) => type === 'serve')) {
        half = side;
        halfSince = latest.tick + SERVE_STEPS;
      } else if (side !== half) {
        half = side;
        halfSince = latest.tick;
      }
      const left = Math.ceil((HOLD_STEPS - (latest.tick - halfSince)) / 60);
      const shown = half > 0 && left <= WARN_SECONDS && left > 0 && !motion.isReplaying ? left : null;
      if (shown !== shownSeconds) setSecondsLeft(shown);
      shownSeconds = shown;
    };

    const rink = createRink(container, {
      colors,
      arena,
      view: Cookies.get(VIEW_COOKIE) ?? firstView(),
      from: [16, 18, 9],
      flightSeconds: motionIsReduced() ? 0 : 2,
      onFrame: (seconds, now) => {
        sendTarget(now);
        const positions = motion.positions(now);
        const latest = motion.latest();
        if (positions?.mallets && latest?.mallets) {
          motion.takeEvents(now).forEach(({ type, x, z, seat, kind, rally = 0 }) => {
            const [placeX, placeZ] = turn([x, z]);
            const place = { x: placeX, z: placeZ };
            const isMine = seat === mySeat;
            arcade?.play({ type, ...place, kind, side: seat ? (isMine ? 'right' : 'left') : undefined });
            if (type === 'serve') {
              puck.reset();
              effects.play({ type });
            } else if (type === 'wall') effects.play({ type, ...place });
            else if (type === 'score' || type === 'hit') {
              const towards: Place = [place.x > 0 ? -1 : 1, 0];
              const { color } = (isMine ? rink.own : rink.rival).mesh.material;
              if (type === 'score') effects.play({ type, ...place, isGood: isMine, towards });
              else effects.play({ type, ...place, color, towards, rally });
            } else if (type === 'held') {
              const text = t(isMine ? 'hockey.heldByYou' : 'hockey.heldByRival');
              setNotice(text);
              announce(text);
              clearTimeout(noticeTimer);
              noticeTimer = setTimeout(() => setNotice(null), NOTICE_MS);
            }
          });
          if (positions.arcade) {
            const { energy, effects, armed } = positions.arcade;
            const text = JSON.stringify({ energy, effects, armed });
            if (text !== shownPowers) setPowers({ energy, effects, armed });
            shownPowers = text;
          }

          // How large it is, compared to a usual one
          const length = (latest.arcade?.lengths[mine] ?? 2 * MALLET_RADIUS) / (2 * MALLET_RADIUS);
          mallet.change(length, latest.arcade ? paceOf(latest.arcade.effects[mine]) : 1);
          const isLive = motion.isRunning(now) && !motion.isReplaying;
          const place = isLive
            ? mallet.update(seconds, now, turn(latest.mallets[mine]))
            : mallet.rest(turn(positions.mallets[mine]));
          rink.own.moveTo(...place);
          rink.rival.moveTo(...turn(positions.mallets[theirs]));
          const seen = turn([positions.x, positions.z]);
          const [x, z] = isLive ? puck.update(seconds, seen, place, length) : seen;
          rink.puck.mesh.position.x = x;
          rink.puck.mesh.position.z = z;

          if (isLive && !positions.arcade?.is_hidden) {
            const speed = turn([latest.ball_velocity_x, latest.ball_velocity_z]);
            guide(now, {
              ball: { x, z },
              // A puck that lies still is heard where it lies
              speed: speed[0] > 0.02 ? { x: speed[0], z: speed[1] } : { x: x > 0 ? 1 : -1, z: 0 },
              paddle: { z: place[1], length: length * MALLET_RADIUS * 2 },
              reach: Math.max(place[0], x + 0.01),
              width: HALF_WIDTH - PUCK_RADIUS,
              hasWalls: true,
            });
          }
          if (positions.arcade) arcade?.show(positions.arcade, seconds, mySeat === 2);
          countDown();
        }
        effects.update(seconds);
      },
    });
    const effects = createEffects({ scene: rink.scene, camera: rink.camera, ball: rink.puck });
    const arcade =
      style === 'arcade'
        ? createArcade(
            {
              scene: rink.scene,
              ball: rink.puck,
              left: rink.rival,
              right: rink.own,
              aura: new THREE.CylinderGeometry(MALLET_RADIUS + 0.12, MALLET_RADIUS + 0.12, 0.3, 32, 1, true),
              goalWidth: 2 * GOAL_REACH,
              resize: (mesh, length) => mesh.scale.set(length / (2 * MALLET_RADIUS), 1, length / (2 * MALLET_RADIUS)),
            },
            arena,
          )
        : null;
    rinkRef.current = rink;
    replay.current = () => {
      const length = motionIsReduced() ? 0 : motion.replay(performance.now());
      if (length) effects.slowMotion();
      return length;
    };

    const send = (message: Record<string, string | number>) => {
      if (webSocket.readyState === WebSocket.OPEN) webSocket.send(JSON.stringify({ seat: mySeat, ...message }));
    };

    // ---- Where a mouse or a finger wants the mallet ----

    let target: Place | null = null;
    let isNew = false;
    let sentAt = -Infinity;
    const sendTarget = (now: number) => {
      if (!target || !isNew || now - sentAt < SEND_MS) return;
      const [x, z] = turn(target);
      send({ action: 'mallet_to', x: Number(x.toFixed(3)), z: Number(z.toFixed(3)) });
      isNew = false;
      sentAt = now;
    };
    const aim = (place: Place) => {
      target = stayHome(place);
      isNew = true;
      mallet.moveTo(target);
    };
    const ray = new THREE.Raycaster();
    const ground = new THREE.Plane(new THREE.Vector3(0, 1, 0), -0.1);
    /** The place on the ice under a point of the picture, whose sides are at -1 and 1. */
    const placeAt = (point: THREE.Vector2): Place | null => {
      ray.setFromCamera(point, rink.camera);
      const hit = ray.ray.intersectPlane(ground, new THREE.Vector3());
      return hit && [hit.x, hit.z];
    };

    const stopListening = listenToMallet({
      area,
      onMove: (across, up) => {
        // The directions of the screen, along the sides of the rink
        const right = new THREE.Vector3().setFromMatrixColumn(rink.camera.matrixWorld, 0);
        const isAcross = Math.abs(right.z) > Math.abs(right.x);
        const [rightX, rightZ] = isAcross ? [0, Math.sign(right.z)] : [Math.sign(right.x), 0];
        const way: Place = [rightX * across + rightZ * up, rightZ * across - rightX * up];
        target = null;
        mallet.move(way);
        const [x, z] = turn(way);
        send({ action: 'mallet_move', x, z });
      },
      onPoint: (x, y) => {
        const { left, top, width, height } = container.getBoundingClientRect();
        const place = placeAt(new THREE.Vector2(((x - left) / width) * 2 - 1, 1 - ((y - top) / height) * 2));
        if (place) aim(place);
      },
      onDrag: (byX, byY) => {
        // The mallet moves as far over the screen as the finger does
        const [x, z] = target ?? mallet.place;
        const seen = new THREE.Vector3(x, 0.1, z).project(rink.camera);
        const place = placeAt(
          new THREE.Vector2(seen.x + (byX / container.clientWidth) * 2, seen.y - (byY / container.clientHeight) * 2),
        );
        if (place) aim(place);
      },
      onAttack: () => send({ action: 'attack' }),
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
      clearTimeout(noticeTimer);
      stopListening();
      arcade?.dispose();
      effects.dispose();
      rink.dispose();
      rinkRef.current = null;
    };
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => setHasHint(false), HINT_MS);
    return () => clearTimeout(timer);
  }, []);

  return (
    <div className={`${tableStyles.table} ${styles.area}`} dir="ltr" ref={areaRef}>
      <Scoreboard
        connectionInfo={connectionInfo}
        players={players}
        scores={scores}
        powers={powers}
        first={mySeat}
        keys={t(style === 'arcade' ? 'hockey.keysArcade' : 'hockey.keys')}
        thumb="right"
      />
      {style === 'arcade' && <ArenaRule arena={arena} rule={arenaRule(arena, 'hockey')} />}
      <div
        className={`${tableStyles.canvas} ${styles.canvas}`}
        ref={containerRef}
        role="img"
        aria-label={t('hockey.rink')}
      />
      {!isOver && (
        <p className={styles.notice}>
          {notice ??
            (secondsLeft !== null ? (
              <strong>{t('hockey.shoot', { count: secondsLeft })}</strong>
            ) : (
              hasHint && (
                <>
                  <span className="by-key">{t(style === 'arcade' ? 'hockey.hintArcade' : 'hockey.hint')}</span>
                  <span className="by-touch">{t('hockey.hintTouch')}</span>
                </>
              )
            ))}
        </p>
      )}
      <TableControls
        game="hockey"
        colors={colors}
        hasTableColor={arena === 'court'}
        onColors={(newColors) => {
          setColors(newColors);
          rinkRef.current?.paint(newColors);
        }}
        onView={(view) => {
          rinkRef.current?.show(view);
          Cookies.set(VIEW_COOKIE, view, { expires: 365 });
        }}
      />
    </div>
  );
}
