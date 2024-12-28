import * as THREE from 'three';

const COUNT = 160;
const LIFE = 0.55;
const RING_LIFE = 0.5;

interface Burst {
  count: number;
  color: THREE.Color;
  /** A direction on the table, with a length of 1. Left out, they go everywhere. */
  towards?: [x: number, z: number];
  speed?: number;
  /** Also sends a ring over the table. */
  ring?: boolean;
}

/* Square sparks that fly off, fall and fade. The oldest ones are used again when there are too many. */
export default function createSparks(scene: THREE.Scene) {
  const positions = new Float32Array(COUNT * 3).fill(-100);
  const colors = new Float32Array(COUNT * 3);
  const sparks = Array.from({ length: COUNT }, () => ({
    age: LIFE,
    velocity: new THREE.Vector3(),
    color: new THREE.Color(),
  }));
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  const shared = { transparent: true, blending: THREE.AdditiveBlending, depthWrite: false } as const;
  const material = new THREE.PointsMaterial({ size: 0.09, vertexColors: true, ...shared });
  const cloud = new THREE.Points(geometry, material);
  cloud.frustumCulled = false;

  const ring = new THREE.Mesh(
    new THREE.RingGeometry(0.9, 1, 48),
    new THREE.MeshBasicMaterial({ side: THREE.DoubleSide, ...shared }),
  );
  ring.rotation.x = -Math.PI / 2;
  ring.visible = false;
  let ringAge = RING_LIFE;
  let next = 0;
  scene.add(cloud, ring);

  return {
    burst: (x: number, z: number, { count, color, towards, speed = 1, ring: hasRing = false }: Burst) => {
      for (let index = 0; index < count; index++) {
        const spark = sparks[next];
        spark.age = Math.random() * LIFE * 0.4;
        spark.color.copy(color);
        const [x1, z1] = towards ?? [1, 0];
        const ahead = (towards ? 0.5 + Math.random() * 3.5 : (Math.random() - 0.5) * 4) * speed;
        const across = (Math.random() - 0.5) * 5 * speed;
        spark.velocity.set(ahead * x1 - across * z1, (0.6 + Math.random() * 2.2) * speed, ahead * z1 + across * x1);
        positions.set([x, 0.12, z], next * 3);
        next = (next + 1) % COUNT;
      }
      if (hasRing) {
        ringAge = 0;
        ring.position.set(x, 0.05, z);
        ring.material.color.copy(color);
      }
    },
    update: (seconds: number) => {
      sparks.forEach((spark, index) => {
        if (spark.age >= LIFE) return;
        spark.age += seconds;
        spark.velocity.y -= 9 * seconds;
        const at = index * 3;
        positions[at] += spark.velocity.x * seconds;
        // They bounce off the table
        positions[at + 1] += spark.velocity.y * seconds;
        if (positions[at + 1] < 0.04) {
          positions[at + 1] = 0.04;
          spark.velocity.y *= -0.4;
        }
        positions[at + 2] += spark.velocity.z * seconds;
        const strength = Math.max(0, 1 - spark.age / LIFE);
        colors[at] = spark.color.r * strength;
        colors[at + 1] = spark.color.g * strength;
        colors[at + 2] = spark.color.b * strength;
      });
      geometry.attributes.position.needsUpdate = true;
      geometry.attributes.color.needsUpdate = true;

      ringAge += seconds;
      ring.visible = ringAge < RING_LIFE;
      if (!ring.visible) return;
      const part = ringAge / RING_LIFE;
      ring.scale.setScalar(0.2 + 1.8 * (1 - (1 - part) ** 3));
      ring.material.opacity = 0.9 * (1 - part);
    },
    clear: () => {
      sparks.forEach((spark) => {
        spark.age = LIFE;
      });
      colors.fill(0);
      ringAge = RING_LIFE;
    },
    dispose: () => {
      scene.remove(cloud, ring);
      [geometry, material, ring.geometry, ring.material].forEach((item) => item.dispose());
    },
  };
}
