import * as THREE from 'three';
import createRenderer from '@/lib/game/renderer';
import Ball from '@/components/PongGame/Ball';
import { iconTexture, see, windTexture } from '@/components/PongGame/arcade';
import createEffects from '@/components/PongGame/effects';
import Paddle from '@/components/PongGame/Paddle';
import createScenery from '@/components/PongGame/scenery';
import { ArenaId, OrbId, effectColors, lookOf, orbs } from '@/lib/game/arsenal';
import type { Arcade, ServerEvent } from '@/lib/game/motion';
import { TableColors, createTableCamera, seenColors } from '@/lib/game/tableView';
import { motionIsReduced } from '@/lib/preferences';
import { playSound } from '@/lib/sound';
import {
  CORNER,
  GATE_REACH,
  GOAL_WIDTH,
  HALF,
  LIVES,
  PADDLE_LENGTH,
  PADDLE_OUT,
  SEATS,
  angleOf,
  colorOf,
  seenBy,
} from '@/lib/four/table';

interface Options {
  colors: TableColors;
  arena: ArenaId;
  /** Whose side is in front. */
  viewer: number;
  onFrame: (seconds: number, now: number) => void;
}

export type FourScene = ReturnType<typeof createFourScene>;

/* From behind the player's own side, high enough to see all four. */
const VIEW = '7.6,9.6,0';
const WALL_HEIGHT = 0.4;
const guards = ['barrier', 'shield'] as const;
const disc = (radius: number) => new THREE.CircleGeometry(radius, 32).rotateX(-Math.PI / 2);

/** One player's side: a group that is turned so that its x axis points away from the middle, and z along the side. */
function createSide(seat: number, viewer: number) {
  const color = colorOf(seat, viewer);
  const group = new THREE.Group();
  group.rotation.y = -angleOf(seat, viewer);
  const glow = () => new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: 0.7 });

  const paddle = new Paddle(PADDLE_OUT, color);
  paddle.mesh.scale.z = PADDLE_LENGTH;
  const aura = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.34, 1), see('#ffffff', 0.35));
  aura.visible = false;
  const guard = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.6, GOAL_WIDTH), see('#ffffff', 0.45));
  guard.position.set(HALF + 0.12, 0.3, 0);
  guard.visible = false;
  const line = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.03, GOAL_WIDTH), glow());
  line.position.set(HALF, 0.01, 0);

  // The part of the table that this player looks after
  const reach = HALF - 0.05;
  const area = new THREE.BufferGeometry();
  area.setAttribute('position', new THREE.Float32BufferAttribute([0, 0, 0, reach, 0, reach, reach, 0, -reach], 3));
  const tint = new THREE.Mesh(area, see(color, 0.07));
  tint.position.y = 0.006;

  // One light for each life, on the edge of the table
  const lives = Array.from({ length: LIVES }, (_, index) => {
    const light = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.05, 0.42), glow());
    light.position.set(HALF + 0.3, 0.03, (index - (LIVES - 1) / 2) * 0.58);
    return light;
  });

  // It rises when the player is out
  const wall = new THREE.Mesh(
    new THREE.BoxGeometry(0.3, WALL_HEIGHT, GOAL_WIDTH),
    new THREE.MeshStandardMaterial({ color: '#3a4058', emissive: color, emissiveIntensity: 0.12 }),
  );
  wall.position.set(HALF - 0.15, -WALL_HEIGHT, 0);
  wall.visible = false;

  group.add(paddle.mesh, aura, guard, line, tint, wall, ...lives);
  return { group, paddle, aura, guard, line, tint, lives, wall, color: new THREE.Color(color) };
}

/** Draws the table for four, as one of them sees it. Whoever creates it moves the ball and the paddles. */
export default function createFourScene(container: HTMLElement, { colors, arena, viewer, onFrame }: Options) {
  const scene = new THREE.Scene();
  const scenery = createScenery(scene, arena, { x: HALF + 2.4, z: HALF + 2.4 });
  const look = lookOf(arena);
  const tableColor = look.table ?? colors.table_color;
  const size = () => [container.clientWidth, container.clientHeight] as const;

  const camera = new THREE.PerspectiveCamera(60, container.clientWidth / container.clientHeight, 0.1, 1000);
  camera.position.set(18, 20, 10);
  const renderer = createRenderer(container);
  renderer.setSize(...size());
  const tableCamera = createTableCamera(camera, renderer.domElement, VIEW, {
    reach: [HALF + 0.5, HALF + 0.5],
  });
  tableCamera.show(VIEW, motionIsReduced() ? 0 : 2);

  const surface = new THREE.Mesh(
    new THREE.PlaneGeometry(2 * HALF, 2 * HALF).rotateX(-Math.PI / 2),
    new THREE.MeshPhongMaterial({ color: tableColor, emissive: tableColor, emissiveIntensity: 0.2 }),
  );
  const edge = new THREE.Mesh(
    new THREE.BoxGeometry(2 * HALF + 0.9, 0.3, 2 * HALF + 0.9),
    new THREE.MeshStandardMaterial({ color: tableColor, roughness: 0.7 }),
  );
  edge.position.y = -0.16;
  const middle = new THREE.Mesh(
    new THREE.RingGeometry(0.72, 0.77, 48).rotateX(-Math.PI / 2),
    new THREE.MeshBasicMaterial({ color: look.glow }),
  );
  middle.position.y = 0.012;
  scene.add(surface, edge, middle);

  const blockMaterial = new THREE.MeshStandardMaterial({ color: '#2c3143', roughness: 0.5 });
  const capMaterial = new THREE.MeshBasicMaterial({ color: look.glow });
  const block = new THREE.BoxGeometry(CORNER, WALL_HEIGHT, CORNER);
  const cap = new THREE.BoxGeometry(CORNER * 0.5, 0.02, CORNER * 0.5);
  [-1, 1].forEach((x) =>
    [-1, 1].forEach((z) => {
      const place = HALF - CORNER / 2;
      const body = new THREE.Mesh(block, blockMaterial);
      body.position.set(x * place, WALL_HEIGHT / 2, z * place);
      const top = new THREE.Mesh(cap, capMaterial);
      top.position.set(x * place, WALL_HEIGHT + 0.01, z * place);
      scene.add(body, top);
    }),
  );

  const sides = Object.fromEntries(SEATS.map((seat) => [seat, createSide(seat, viewer)]));
  Object.values(sides).forEach(({ group }) => scene.add(group));
  const ball = new Ball(0.1, seenColors(colors).ball_color);
  scene.add(ball.mesh);
  const sun = new THREE.DirectionalLight(look.light, 2);
  sun.position.set(0, 10, 0);
  scene.add(sun);
  const effects = createEffects({ scene, camera, ball });

  // ---- What the arcade style adds ----

  const icons = Object.fromEntries(
    Object.entries(orbs).map(([id, { icon, color }]) => [id, iconTexture(icon, color)]),
  ) as unknown as Record<OrbId, THREE.Texture>;
  const orb = new THREE.Sprite(new THREE.SpriteMaterial({ map: icons.grow, depthTest: false }));
  orb.scale.setScalar(0.7);
  const orbGlow = new THREE.Mesh(disc(0.55), see('#ffffff', 0.35));
  orbGlow.position.y = 0.02;
  const gate = new THREE.Mesh(
    new THREE.BoxGeometry(2 * GATE_REACH, 0.36, 0.2),
    new THREE.MeshStandardMaterial({ color: look.accent, emissive: look.accent, emissiveIntensity: 0.6 }),
  );
  gate.position.y = 0.18;
  const wind = new THREE.Mesh(new THREE.PlaneGeometry(2 * HALF - 0.2, 2 * HALF - 0.2), see('#ffffff', 0.16));
  wind.material.map = windTexture(look.accent, 4, 4);
  wind.rotation.x = -Math.PI / 2;
  wind.position.y = 0.015;
  [orb, orbGlow, gate, wind].forEach((object) => {
    object.visible = false;
    scene.add(object);
  });

  const rings = Array.from({ length: 6 }, () => {
    const ring = new THREE.Mesh(new THREE.RingGeometry(0.8, 1, 40).rotateX(-Math.PI / 2), see('#ffffff', 0));
    ring.visible = false;
    scene.add(ring);
    return ring;
  });
  let nextRing = 0;
  const ripple = (x: number, z: number, color: THREE.ColorRepresentation) => {
    if (motionIsReduced()) return;
    const ring = rings[nextRing++ % rings.length];
    ring.position.set(x, 0.05, z);
    ring.scale.setScalar(0.3);
    ring.material.color.set(color);
    ring.material.opacity = 0.9;
    ring.visible = true;
  };
  const heat = (color: string | null) => ball.mesh.material.emissive.set(color ?? '#000000');
  const tableTurn = angleOf(1, viewer);

  const resize = () => {
    const [width, height] = size();
    if (!width || !height) return;
    tableCamera.resize(width / height);
    renderer.setSize(width, height);
  };
  const observer = new ResizeObserver(resize);
  observer.observe(container);

  let frame = 0;
  let last = performance.now();
  const animate = () => {
    frame = requestAnimationFrame(animate);
    const now = performance.now();
    const seconds = (now - last) / 1000;
    last = now;
    scenery.update(seconds);
    onFrame(seconds, now);
    Object.values(sides).forEach(({ wall }) => {
      if (wall.visible) wall.position.y += (WALL_HEIGHT / 2 - wall.position.y) * (1 - Math.exp(-6 * seconds));
    });
    rings.forEach((ring) => {
      if (!ring.visible) return;
      ring.scale.addScalar(seconds * 2.5);
      ring.material.opacity -= seconds * 2;
      ring.visible = ring.material.opacity > 0;
    });
    effects.update(seconds);
    renderer.render(scene, camera);
  };
  frame = requestAnimationFrame(animate);

  return {
    moveBall: (x: number, z: number) => ball.moveTo(...seenBy(viewer, x, z)),
    movePaddle: (seat: number, along: number) => sides[seat].paddle.moveTo(along),
    showLives: (lives: Record<number, number>) =>
      SEATS.forEach((seat) => {
        const side = sides[seat];
        const isIn = lives[seat] > 0;
        side.lives.forEach((light, index) => {
          const isLit = index < lives[seat];
          light.material.emissiveIntensity = isLit ? 0.7 : 0;
          light.material.color.set(isLit ? side.color : '#2c3143');
        });
        side.paddle.mesh.visible = side.line.visible = side.tint.visible = isIn;
        side.wall.visible = !isIn;
        if (isIn) side.wall.position.y = -WALL_HEIGHT;
        else side.aura.visible = side.guard.visible = false;
      }),
    showArcade: (state: Arcade, seconds: number) => {
      ball.mesh.visible = !state.is_hidden;
      orb.visible = orbGlow.visible = !!state.orb;
      if (state.orb) {
        const [x, z] = seenBy(viewer, state.orb.x, state.orb.z);
        orb.material.map = icons[state.orb.kind];
        orb.position.set(x, 0.45, z);
        orbGlow.material.color.set(orbs[state.orb.kind].color);
        orbGlow.position.set(x, 0.02, z);
      }
      gate.visible = state.gate !== null;
      gate.rotation.y = -((state.gate ?? 0) + tableTurn);
      wind.visible = state.wind !== null;
      if (state.wind !== null) {
        wind.rotation.z = Math.PI / 2 - (state.wind + tableTurn);
        if (!motionIsReduced()) wind.material.map!.offset.y += seconds * 0.7;
      }
      SEATS.forEach((seat, index) => {
        const { paddle, aura, guard } = sides[seat];
        if (!paddle.mesh.visible) return;
        paddle.mesh.scale.z = THREE.MathUtils.lerp(state.lengths[index], paddle.mesh.scale.z, Math.exp(-14 * seconds));
        const works = state.effects[index];
        const latest = [
          ...works.filter((id) => !(guards as readonly string[]).includes(id)),
          ...state.armed[index],
        ].pop();
        aura.visible = !!latest;
        if (latest) aura.material.color.set(effectColors[latest]);
        aura.position.copy(paddle.mesh.position);
        aura.scale.z = paddle.mesh.scale.z + 0.2;
        const kind = guards.find((id) => works.includes(id));
        guard.visible = !!kind;
        if (kind) guard.material.color.set(effectColors[kind]);
      });
    },
    /** Called when the ball on the screen reaches the moment of the event. */
    play: ({ type, x: tableX, z: tableZ, seat, kind, rally = 0 }: ServerEvent) => {
      const [x, z] = seenBy(viewer, tableX, tableZ);
      const color = kind ? effectColors[kind] : look.accent;
      const angle = seat ? angleOf(seat, viewer) : 0;
      const towards: [number, number] = [-Math.cos(angle), -Math.sin(angle)];
      switch (type) {
        case 'serve':
          heat(null);
          effects.play({ type });
          break;
        case 'wall':
          effects.play({ type, x, z });
          break;
        case 'hit':
          heat(null);
          effects.play({ type, x, z, color: sides[seat!].color, towards, rally });
          break;
        case 'score':
          effects.play({ type, x, z, isGood: seat !== viewer, towards });
          break;
        case 'held':
          // Only air hockey has a rule for that
          break;
        case 'out':
          ripple(-towards[0] * PADDLE_OUT, -towards[1] * PADDLE_OUT, sides[seat!].color);
          playSound('gate');
          break;
        case 'attack': {
          const place = sides[seat!].paddle.mesh.getWorldPosition(new THREE.Vector3());
          ripple(place.x, place.z, color);
          playSound('attack');
          break;
        }
        case 'strike':
          heat(color);
          ripple(x, z, color);
          playSound('strike');
          break;
        default:
          if (type === 'block') heat(null);
          ripple(x, z, color);
          playSound(type);
      }
    },
    slowMotion: effects.slowMotion,
    dispose: () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
      effects.dispose();
      tableCamera.dispose();
      scenery.dispose();
      Object.values(icons).forEach((texture) => texture.dispose());
      wind.material.map?.dispose();
      orb.material.dispose();
      scene.traverse((object) => {
        if (!(object instanceof THREE.Mesh)) return;
        object.geometry.dispose();
        [object.material].flat().forEach((material: THREE.Material) => material.dispose());
      });
      renderer.dispose();
      renderer.domElement.remove();
    },
  };
}
