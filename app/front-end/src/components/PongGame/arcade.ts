import * as THREE from 'three';
import { ArenaId, OrbId, effectColors, lookOf, orbs } from '@/lib/game/arsenal';
import type { Arcade, ServerEvent } from '@/lib/game/motion';
import { motionIsReduced } from '@/lib/preferences';
import { playSound } from '@/lib/sound';

type Side = 'left' | 'right';
const sides: Side[] = ['left', 'right'];
const signs = { left: -1, right: 1 };

/** An event as this player sees the table. */
export type ArcadeEvent = Pick<ServerEvent, 'type' | 'x' | 'z' | 'kind'> & { side?: Side };

export interface ArcadeTable {
  /** Draws the state of the match. "turned" is for a player who sits on the left and sees the table turned around. */
  show: (state: Arcade, seconds: number, turned: boolean) => void;
  /** Called when the ball on the screen reaches the moment of the event. */
  play: (event: ArcadeEvent) => void;
  dispose: () => void;
}

/** Something a player moves: a paddle, or a mallet. */
interface Mover {
  mesh: THREE.Mesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>;
}

/** What the arcade style is added to. */
export interface ArcadeOptions {
  scene: THREE.Scene;
  ball: Mover;
  left: Mover;
  right: Mover;
  /** What glows around a paddle while something works on it. */
  aura?: THREE.BufferGeometry;
  /** How wide the gap is that a barrier or a shield closes. */
  goalWidth?: number;
  /** Makes a paddle as large as the server says. */
  resize?: (mesh: THREE.Mesh, length: number) => void;
}

const guards = ['barrier', 'shield'] as const;
const resizePaddle = (mesh: THREE.Mesh, length: number) => {
  mesh.scale.z = length;
};

export function iconTexture(path: string, color: string) {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 128;
  const context = canvas.getContext('2d')!;
  context.beginPath();
  context.arc(64, 64, 60, 0, Math.PI * 2);
  context.fillStyle = '#0d0d17';
  context.fill();
  context.lineWidth = 8;
  context.strokeStyle = color;
  context.stroke();
  context.translate(28, 28);
  context.scale(3, 3);
  context.fillStyle = color;
  context.fill(new Path2D(path), 'evenodd');
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

/** Arrows on the table, for the wind. They point down the picture. */
export function windTexture(color: string, across = 5, down = 2.5) {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 128;
  const context = canvas.getContext('2d')!;
  context.strokeStyle = color;
  context.lineWidth = 9;
  context.beginPath();
  context.moveTo(36, 48);
  context.lineTo(64, 76);
  context.lineTo(92, 48);
  context.stroke();
  const texture = new THREE.CanvasTexture(canvas);
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.repeat.set(across, down);
  return texture;
}

/** For something that shines and can be seen through. */
export const see = (color: string, opacity: number) =>
  new THREE.MeshBasicMaterial({ color, opacity, transparent: true, depthWrite: false, side: THREE.DoubleSide });

/* Everything the arcade style adds to the table: orbs, the gate, the wind, what stands behind a paddle, and what attacks
   do to paddles and the ball. */
export default function createArcade(
  {
    scene,
    ball,
    left,
    right,
    aura: auraShape = new THREE.BoxGeometry(0.42, 0.34, 1.2),
    goalWidth = 5.1,
    resize = resizePaddle,
  }: ArcadeOptions,
  arena: ArenaId,
): ArcadeTable {
  const look = lookOf(arena);
  const group = new THREE.Group();
  scene.add(group);

  const icons = Object.fromEntries(
    Object.entries(orbs).map(([id, { icon, color }]) => [id, iconTexture(icon, color)]),
  ) as unknown as Record<OrbId, THREE.Texture>;
  const orb = new THREE.Sprite(new THREE.SpriteMaterial({ map: icons.grow, depthTest: false }));
  orb.scale.setScalar(0.62);
  const orbGlow = new THREE.Mesh(new THREE.CircleGeometry(0.5, 32).rotateX(-Math.PI / 2), see('#ffffff', 0.35));
  orbGlow.position.y = 0.02;
  group.add(orb, orbGlow);

  const gate = new THREE.Mesh(
    new THREE.BoxGeometry(0.2, 0.36, 1.2),
    new THREE.MeshStandardMaterial({ color: look.accent, emissive: look.accent, emissiveIntensity: 0.6 }),
  );
  gate.position.y = 0.18;
  group.add(gate);

  const wind = new THREE.Mesh(new THREE.PlaneGeometry(9.8, 4.9), see('#ffffff', 0.16));
  wind.material.map = windTexture(look.accent);
  wind.rotation.x = -Math.PI / 2;
  wind.position.y = 0.015;
  group.add(wind);

  const paddles = { left, right };
  const lengths = { left: 1, right: 1 };
  // A glow around a paddle shows what works on it
  const auras = { left: see('#ffffff', 0.35), right: see('#ffffff', 0.35) };
  const auraMeshes = {} as Record<Side, THREE.Mesh>;
  const walls = {} as Record<Side, THREE.Mesh<THREE.BoxGeometry, THREE.MeshBasicMaterial>>;
  sides.forEach((side) => {
    auraMeshes[side] = new THREE.Mesh(auraShape, auras[side]);
    walls[side] = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.6, goalWidth), see('#ffffff', 0.45));
    walls[side].position.set(signs[side] * 5.12, 0.3, 0);
    group.add(auraMeshes[side], walls[side]);
  });

  const rings = Array.from({ length: 4 }, () => {
    const ring = new THREE.Mesh(new THREE.RingGeometry(0.8, 1, 40).rotateX(-Math.PI / 2), see('#ffffff', 0));
    ring.visible = false;
    group.add(ring);
    return ring;
  });
  let nextRing = 0;
  const ripple = (x: number, z: number, color: string) => {
    if (motionIsReduced()) return;
    const ring = rings[nextRing++ % rings.length];
    ring.position.set(x, 0.05, z);
    ring.scale.setScalar(0.3);
    ring.material.color.set(color);
    ring.material.opacity = 0.9;
    ring.visible = true;
  };

  const heat = (color: string | null) => {
    ball.mesh.material.emissive.set(color ?? '#000000');
  };

  return {
    show: (state, seconds, turned) => {
      const factor = turned ? -1 : 1;
      ball.mesh.visible = !state.is_hidden;

      orb.visible = orbGlow.visible = !!state.orb;
      if (state.orb) {
        const { kind, x, z } = state.orb;
        orb.material.map = icons[kind];
        orb.position.set(x * factor, 0.45, z * factor);
        orbGlow.material.color.set(orbs[kind].color);
        orbGlow.position.x = x * factor;
        orbGlow.position.z = z * factor;
      }

      gate.visible = state.gate !== null;
      gate.position.z = (state.gate ?? 0) * factor;

      const direction = (state.wind ?? 0) * factor;
      wind.visible = direction !== 0;
      wind.rotation.z = direction > 0 ? 0 : Math.PI;
      if (direction && !motionIsReduced()) wind.material.map!.offset.y += seconds * 0.7;

      sides.forEach((side) => {
        const index = (side === 'left') === !turned ? 0 : 1;
        const { mesh } = paddles[side];
        lengths[side] = THREE.MathUtils.lerp(state.lengths[index], lengths[side], Math.exp(-14 * seconds));
        resize(mesh, lengths[side]);

        const effects = state.effects[index];
        const latest = [
          ...effects.filter((id) => !(guards as readonly string[]).includes(id)),
          ...state.armed[index],
        ].pop();
        const aura = auraMeshes[side];
        aura.visible = !!latest;
        if (latest) auras[side].color.set(effectColors[latest]);
        aura.position.copy(mesh.position);
        aura.scale.copy(mesh.scale);

        const guard = guards.find((id) => effects.includes(id));
        walls[side].visible = !!guard;
        if (guard) walls[side].material.color.set(effectColors[guard]);
      });

      rings.forEach((ring) => {
        if (!ring.visible) return;
        ring.scale.addScalar(seconds * 2.5);
        ring.material.opacity -= seconds * 2;
        ring.visible = ring.material.opacity > 0;
      });
    },
    play: ({ type, x, z, kind, side }) => {
      const color = kind ? effectColors[kind] : look.accent;
      if (type === 'attack' && side) {
        ripple(paddles[side].mesh.position.x, paddles[side].mesh.position.z, color);
        playSound('attack');
      } else if (type === 'strike') {
        heat(color);
        ripple(x, z, color);
        playSound('strike');
      } else if (type === 'orb' || type === 'gate' || type === 'block') {
        if (type === 'block') heat(null);
        ripple(x, z, color);
        playSound(type);
      } else if (type === 'hit' || type === 'serve') heat(null);
    },
    dispose: () => {
      heat(null);
      scene.remove(group);
      Object.values(icons).forEach((texture) => texture.dispose());
      wind.material.map?.dispose();
      orb.material.dispose();
      group.traverse((object) => {
        if (!(object instanceof THREE.Mesh)) return;
        object.geometry.dispose();
        object.material.dispose();
      });
    },
  };
}
