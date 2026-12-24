import * as THREE from 'three';

/** A ball or a puck. */
export interface Rolling {
  mesh: THREE.Mesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>;
  /** Half as wide as its trail, on a quiet day. */
  trail?: number;
}

const LENGTH = 16;
/* Seconds between two points of the trail, so that it is as long on every screen. */
const STEP = 1 / 60;
const HOT = new THREE.Color('#ff4755');
/* A ball that moves further than this between two pictures was put there. */
const JUMP = 1.5;

/* A flat ribbon behind the ball. It gets wider and redder as the rally goes on. */
export default function createTrail(scene: THREE.Scene, ball: Rolling) {
  const points = Array.from({ length: LENGTH }, () => new THREE.Vector2());
  const positions = new Float32Array(LENGTH * 6);
  const colors = new Float32Array(LENGTH * 6);
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  geometry.setIndex(
    Array.from({ length: LENGTH - 1 }, (_, index) => {
      const at = index * 2;
      return [at, at + 1, at + 2, at + 1, at + 3, at + 2];
    }).flat(),
  );
  const material = new THREE.MeshBasicMaterial({
    vertexColors: true,
    transparent: true,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    side: THREE.DoubleSide,
  });
  const mesh = new THREE.Mesh(geometry, material);
  // Its points move, so the size it was made with says nothing
  mesh.frustumCulled = false;
  scene.add(mesh);

  const color = new THREE.Color();
  let heat = 0;
  let elapsed = 0;

  const reset = () => {
    const { x, z } = ball.mesh.position;
    points.forEach((point) => point.set(x, z));
    heat = 0;
  };
  reset();

  return {
    heat: (value: number) => {
      heat = value;
    },
    reset,
    update: (seconds: number, isHidden: boolean) => {
      mesh.visible = !isHidden;
      const { x, z } = ball.mesh.position;
      if (Math.hypot(points[0].x - x, points[0].y - z) > JUMP) reset();
      elapsed += seconds;
      for (; elapsed >= STEP; elapsed -= STEP) {
        const last = points.pop()!;
        points.unshift(last.copy(points[0]));
      }
      points[0].set(x, z);

      color.copy(ball.mesh.material.color).lerp(HOT, heat * 0.8);
      for (let index = 0; index < LENGTH; index++) {
        const next = points[Math.min(index + 1, LENGTH - 1)];
        const previous = points[Math.max(index - 1, 0)];
        const alongX = previous.x - next.x;
        const alongZ = previous.y - next.y;
        const length = Math.hypot(alongX, alongZ) || 1;
        const fade = 1 - index / (LENGTH - 1);
        const width = ((ball.trail ?? 0.07) + 0.04 * heat) * fade;
        const sideX = (-alongZ / length) * width;
        const sideZ = (alongX / length) * width;
        const at = index * 6;
        positions.set(
          [
            points[index].x + sideX,
            0.09,
            points[index].y + sideZ,
            points[index].x - sideX,
            0.09,
            points[index].y - sideZ,
          ],
          at,
        );
        const strength = 0.55 * fade * fade;
        for (let corner = 0; corner < 2; corner++)
          colors.set([color.r * strength, color.g * strength, color.b * strength], at + corner * 3);
      }
      geometry.attributes.position.needsUpdate = true;
      geometry.attributes.color.needsUpdate = true;
    },
    dispose: () => {
      scene.remove(mesh);
      geometry.dispose();
      material.dispose();
    },
  };
}
