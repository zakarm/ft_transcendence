import * as THREE from 'three';
import { motionIsReduced } from '@/lib/preferences';
import { playSound } from '@/lib/sound';
import createSparks from './sparks';
import createTrail, { Rolling } from './trail';

/** Something that happened in the match, as this player sees the table. Sparks fly "towards" the middle, and "isGood"
    says whether a point pleases them. */
export type TableEvent =
  | { type: 'hit'; x: number; z: number; color: THREE.Color; towards: [x: number, z: number]; rally: number }
  | { type: 'wall'; x: number; z: number }
  | { type: 'score'; x: number; z: number; isGood: boolean; towards: [x: number, z: number] }
  | { type: 'serve' };

export interface TableEffects {
  /** Called when the ball on the screen reaches the moment of the event. */
  play: (event: TableEvent) => void;
  /** Called before every picture. */
  update: (seconds: number) => void;
  /** The last point is about to be shown again: the camera closes in on the ball. */
  slowMotion: () => void;
  dispose: () => void;
}

/** The parts of a table that move and shake. */
interface Lively {
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  ball: Rolling;
}

const LIGHT = 0.6;
const FLASH = 4;
/* The sound of a hit rises with the rally, by a third at most. */
const RISE = 1 / 3;
const LONG_RALLY = 16;
/* How far the picture jumps, as a part of its height. */
const SHAKE = { hit: 0.0035, longRally: 0.004, score: 0.016 };
const ZOOM = 1.45;

const WON = new THREE.Color('#57d9c1');
const LOST = new THREE.Color('#ff4755');

/* Everything that makes the match feel alive, apart from the table itself: the trail, sparks, shakes and sounds. A
   light follows the ball, and flashes when a paddle hits it. Reduced motion leaves only the light and the sounds. */
export default function createEffects({ scene, camera, ball }: Lively): TableEffects {
  const light = new THREE.PointLight(0xffffff, LIGHT);
  scene.add(light);
  const trail = createTrail(scene, ball);
  const sparks = createSparks(scene);
  let shake = 0;
  let zoom = 1;
  let isSlow = false;
  const place = new THREE.Vector3();

  /* Moves the finished picture, so that it never disturbs where the player turned the camera. */
  const moveCamera = (seconds: number) => {
    if (camera.view?.enabled) camera.clearViewOffset();
    shake = shake > 0.0004 ? shake * Math.exp(-11 * seconds) : 0;
    if (!shake && !isSlow) return;

    const { aspect } = camera;
    const jump = () => (Math.random() - 0.5) * 2 * shake;
    let [x, y] = [jump(), jump()];
    if (isSlow) {
      zoom += (ZOOM - zoom) * (1 - Math.exp(-2.2 * seconds));
      camera.zoom = zoom;
      camera.updateProjectionMatrix();
      // The closer it gets, the closer the ball is to the middle
      const part = ((zoom - 1) / (ZOOM - 1)) * 0.6;
      place.copy(ball.mesh.position).project(camera);
      x += (place.x * aspect * part) / 2;
      y -= (place.y * part) / 2;
    }
    camera.setViewOffset(aspect, 1, x, y, aspect, 1);
  };

  return {
    play: (event) => {
      const isStill = motionIsReduced();
      if (event.type === 'hit') {
        const heat = Math.min(event.rally / LONG_RALLY, 1);
        light.intensity = FLASH;
        playSound('hit', 1 + RISE * heat);
        trail.heat(heat);
        if (isStill) return;
        sparks.burst(event.x, event.z, {
          count: 10 + Math.round(12 * heat),
          color: event.color,
          towards: event.towards,
        });
        shake = Math.max(shake, SHAKE.hit + SHAKE.longRally * heat);
      } else if (event.type === 'score') {
        playSound(event.isGood ? 'score' : 'conceded');
        if (isStill) return;
        sparks.burst(event.x, event.z, {
          count: 64,
          color: event.isGood ? WON : LOST,
          towards: event.towards,
          speed: 2,
          ring: true,
        });
        shake = SHAKE.score;
      } else {
        playSound(event.type);
        if (event.type === 'serve') trail.reset();
        else if (!isStill) sparks.burst(event.x, event.z, { count: 6, color: ball.mesh.material.color });
      }
    },
    update: (seconds) => {
      light.position.copy(ball.mesh.position).y += 0.1;
      light.intensity = LIGHT + (light.intensity - LIGHT) * Math.exp(-8 * seconds);
      trail.update(seconds, motionIsReduced());
      sparks.update(isSlow ? seconds * 0.4 : seconds);
      moveCamera(seconds);
    },
    slowMotion: () => {
      isSlow = true;
      trail.reset();
      sparks.clear();
    },
    dispose: () => {
      scene.remove(light);
      light.dispose();
      trail.dispose();
      sparks.dispose();
    },
  };
}
