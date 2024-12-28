import * as THREE from 'three';
import { ArenaId, arenas, lookOf } from '@/lib/game/arsenal';
import { contrastIsHigh, motionIsReduced } from '@/lib/preferences';

export interface Scenery {
  /** Called before every picture. */
  update: (seconds: number) => void;
  dispose: () => void;
}

/** The room around the table that nothing here may enter. */
interface Clear {
  x: number;
  z: number;
}
/* The table is 10 by 5, with its surface at height 0. */
const CLEAR: Clear = { x: 7, z: 4.4 };
const FLOOR = -4;

/* The same places at every visit, so that an arena is a place and not a pattern. */
function createDice(seed: number) {
  let state = seed;
  return (from = 0, to = 1) => {
    state = (state * 16807) % 2147483647;
    return from + ((state - 1) / 2147483646) * (to - from);
  };
}
type Dice = ReturnType<typeof createDice>;

/** A place on the ground around the table. */
function placeAround(dice: Dice, reach: number, clear: Clear): [number, number] {
  for (;;) {
    const x = dice(-reach, reach);
    const z = dice(-reach, reach);
    if (Math.abs(x) > clear.x || Math.abs(z) > clear.z) return [x, z];
  }
}

function drawTexture(size: number, draw: (context: CanvasRenderingContext2D) => void) {
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  draw(canvas.getContext('2d')!);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

/** Ground broken into plates, with something bright in the cracks. It repeats without a seam. */
function drawPlates(dice: Dice, count: number, plate: string, crack: string, core: string, width: number) {
  const size = 256;
  const centers = Array.from({ length: count }, () => [dice(), dice()]);
  const colors = [plate, crack, core].map((color) => new THREE.Color(color));
  const color = new THREE.Color();
  const texture = drawTexture(size, (context) => {
    const image = context.createImageData(size, size);
    for (let pixel = 0; pixel < size * size; pixel++) {
      let [nearest, second, owner] = [9, 9, 0];
      centers.forEach(([x, y], index) => {
        const across = Math.abs((pixel % size) / size - x);
        const down = Math.abs(Math.floor(pixel / size) / size - y);
        const distance = Math.hypot(Math.min(across, 1 - across), Math.min(down, 1 - down));
        if (distance < nearest) [second, nearest, owner] = [nearest, distance, index];
        else if (distance < second) second = distance;
      });
      const heat = Math.max(0, 1 - (second - nearest) / width);
      color
        .copy(colors[0])
        .multiplyScalar(0.7 + (owner % 5) * 0.12)
        .lerp(colors[1], Math.min(1, heat * 1.3))
        .lerp(colors[2], Math.max(0, heat * 2 - 1.2))
        .convertLinearToSRGB();
      image.data.set([color.r * 255, color.g * 255, color.b * 255, 255], pixel * 4);
    }
    context.putImageData(image, 0, 0);
  });
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.repeat.set(2.5, 2.5);
  return texture;
}

/** Many copies of one shape, each placed by "place". */
function scatter(
  geometry: THREE.BufferGeometry,
  material: THREE.Material,
  count: number,
  place: (object: THREE.Object3D, index: number) => void,
) {
  const mesh = new THREE.InstancedMesh(geometry, material, count);
  const object = new THREE.Object3D();
  for (let i = 0; i < count; i++) {
    object.position.set(0, 0, 0);
    object.rotation.set(0, 0, 0);
    object.scale.set(1, 1, 1);
    place(object, i);
    object.updateMatrix();
    mesh.setMatrixAt(i, object.matrix);
  }
  return mesh;
}

/** Small lights that drift through the air, such as snow or embers. */
function createMotes(
  dice: Dice,
  { color, count, size, drift }: { color: string; count: number; size: number; drift: [number, number, number] },
) {
  const box = [14, 8, 11];
  const places = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    places[i * 3] = dice(-box[0], box[0]);
    places[i * 3 + 1] = dice(-3, box[1] - 3);
    places[i * 3 + 2] = dice(-box[2], box[2]);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(places, 3));
  const map = drawTexture(32, (context) => {
    const glow = context.createRadialGradient(16, 16, 0, 16, 16, 16);
    glow.addColorStop(0, '#fff');
    glow.addColorStop(1, 'transparent');
    context.fillStyle = glow;
    context.fillRect(0, 0, 32, 32);
  });
  const material = new THREE.PointsMaterial({
    color,
    size,
    map,
    transparent: true,
    opacity: 0.8,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const points = new THREE.Points(geometry, material);
  points.frustumCulled = false;
  const wrap = (value: number, low: number, high: number) =>
    THREE.MathUtils.euclideanModulo(value - low, high - low) + low;
  const update = (seconds: number) => {
    for (let i = 0; i < count; i++) {
      // Each one has a pace of its own
      const pace = seconds * (0.6 + (i % 7) / 8);
      places[i * 3] = wrap(places[i * 3] + drift[0] * pace, -box[0], box[0]);
      places[i * 3 + 1] = wrap(places[i * 3 + 1] + drift[1] * pace, -3, box[1] - 3);
      places[i * 3 + 2] = wrap(places[i * 3 + 2] + drift[2] * pace, -box[2], box[2]);
    }
    geometry.attributes.position.needsUpdate = true;
  };
  return { points, update };
}

type Build = (group: THREE.Group, dice: Dice, clear: Clear) => ((seconds: number) => void) | void;

const builders: Partial<Record<ArenaId, Build>> = {
  /* Roofs of a city at night, far below. */
  skyline: (group, dice, clear) => {
    const { glow, accent } = arenas.skyline;
    const windows = drawTexture(128, (context) => {
      context.fillStyle = '#150d33';
      context.fillRect(0, 0, 128, 128);
      for (let y = 4; y < 128; y += 10)
        for (let x = 4; x < 128; x += 10) {
          if (dice() < 0.55) continue;
          context.fillStyle = dice() < 0.5 ? glow : accent;
          context.globalAlpha = dice(0.35, 1);
          context.fillRect(x, y, 5, 4);
        }
    });
    const wall = new THREE.MeshBasicMaterial({ map: windows });
    const roof = new THREE.MeshStandardMaterial({ color: '#1d1445', roughness: 0.9 });
    const box = new THREE.BoxGeometry(1, 1, 1);
    const tops: [number, number, number, number, number][] = [];
    const towers = scatter(box, [wall, wall, roof, roof, wall, wall] as unknown as THREE.Material, 90, (tower) => {
      const [x, z] = placeAround(dice, 17, clear);
      const [width, depth, height] = [dice(1.4, 2.8), dice(1.4, 2.8), dice(2, 7)];
      tower.position.set(x, FLOOR - 5 + height / 2, z);
      tower.scale.set(width, height, depth);
      tops.push([x, FLOOR - 5 + height, z, width, depth]);
    });
    group.add(towers);
    // A lit edge around the roofs, which is what is seen from above
    const edge = drawTexture(64, (context) => {
      context.strokeStyle = '#fff';
      context.lineWidth = 3;
      context.strokeRect(3, 3, 58, 58);
    });
    [glow, accent].forEach((color, turn) => {
      const lit = tops.filter((_, index) => index % 3 === turn);
      const material = new THREE.MeshBasicMaterial({ color, map: edge, transparent: true, depthWrite: false });
      group.add(
        scatter(new THREE.PlaneGeometry(1, 1), material, lit.length, (plane, index) => {
          const [x, y, z, width, depth] = lit[index];
          plane.position.set(x, y + 0.02, z);
          plane.rotation.x = -Math.PI / 2;
          plane.scale.set(width, depth, 1);
        }),
      );
    });
    const { points, update } = createMotes(dice, { color: accent, count: 120, size: 0.12, drift: [0.4, 0, 2.2] });
    group.add(points);
    return update;
  },

  /* A forge inside a mountain, over a lake of lava. */
  emberforge: (group, dice, clear) => {
    const { glow, accent } = arenas.emberforge;
    const lava = drawPlates(dice, 45, '#1f0b07', glow, accent, 0.05);
    const ground = new THREE.MeshBasicMaterial({ map: lava });
    const lake = new THREE.Mesh(new THREE.PlaneGeometry(44, 44, 22, 22), ground);
    lake.rotation.x = -Math.PI / 2;
    lake.position.y = FLOOR;
    group.add(lake);
    const rock = new THREE.MeshStandardMaterial({ color: '#5a2f22', roughness: 1, flatShading: true });
    group.add(
      scatter(new THREE.ConeGeometry(1, 1, 5), rock, 46, (cone) => {
        const [x, z] = placeAround(dice, 16, clear);
        const height = dice(2, 6);
        cone.position.set(x, FLOOR + height / 2, z);
        cone.rotation.set(dice(-0.15, 0.15), dice(0, 3), dice(-0.15, 0.15));
        cone.scale.set(dice(0.8, 1.9), height, dice(0.8, 1.9));
      }),
    );
    const fire = new THREE.PointLight(glow, 260, 30);
    fire.position.set(0, FLOOR + 1.5, 0);
    group.add(fire);
    const { points, update } = createMotes(dice, { color: accent, count: 160, size: 0.14, drift: [0.15, 1.1, 0.1] });
    group.add(points);
    let time = 0;
    return (seconds) => {
      time += seconds;
      ground.color.setScalar(0.5 + 0.1 * Math.sin(time * 1.4));
      update(seconds);
    };
  },

  /* A frozen hollow, with crystals that grow out of the ice. */
  frosthollow: (group, dice, clear) => {
    const { glow, accent } = arenas.frosthollow;
    const ice = drawPlates(dice, 30, '#1d5273', '#8fd4f0', accent, 0.016);
    const lake = new THREE.Mesh(
      new THREE.PlaneGeometry(44, 44, 22, 22),
      new THREE.MeshStandardMaterial({ map: ice, roughness: 0.3 }),
    );
    lake.rotation.x = -Math.PI / 2;
    lake.position.y = FLOOR;
    group.add(lake);
    const crystal = new THREE.MeshStandardMaterial({
      color: '#8fdcf7',
      emissive: '#2f86b0',
      emissiveIntensity: 0.55,
      roughness: 0.15,
      flatShading: true,
      transparent: true,
      opacity: 0.88,
    });
    group.add(
      scatter(new THREE.OctahedronGeometry(1), crystal, 70, (shard) => {
        const [x, z] = placeAround(dice, 16, clear);
        const height = dice(1, 3.6);
        shard.position.set(x, FLOOR + height * 0.5, z);
        shard.rotation.set(dice(-0.45, 0.45), dice(0, 3), dice(-0.45, 0.45));
        shard.scale.set(dice(0.3, 0.8), height, dice(0.3, 0.8));
      }),
    );
    const { points, update } = createMotes(dice, { color: accent, count: 220, size: 0.11, drift: [0.25, -0.7, 0.1] });
    group.add(points);
    return update;
  },

  /* A sunken temple. Its columns stand in the water. */
  tidegate: (group, dice) => {
    const { glow, accent } = arenas.tidegate;
    const water = drawTexture(512, (context) => {
      context.fillStyle = '#04272a';
      context.fillRect(0, 0, 512, 512);
      context.strokeStyle = glow;
      for (let ring = 0; ring < 26; ring++) {
        context.globalAlpha = dice(0.06, 0.28);
        context.lineWidth = dice(1, 3);
        const [x, y, size] = [dice(0, 512), dice(0, 512), dice(14, 80)];
        [1, 0.7, 0.4].forEach((part) => {
          context.beginPath();
          context.arc(x, y, size * part, 0, Math.PI * 2);
          context.stroke();
        });
      }
    });
    const ground = new THREE.MeshBasicMaterial({ map: water });
    const sea = new THREE.Mesh(new THREE.PlaneGeometry(44, 44, 22, 22), ground);
    sea.rotation.x = -Math.PI / 2;
    sea.position.y = FLOOR;
    group.add(sea);
    const stone = new THREE.MeshStandardMaterial({ color: '#2f6f6a', roughness: 0.8 });
    const gold = new THREE.MeshStandardMaterial({ color: accent, emissive: accent, emissiveIntensity: 0.35 });
    const columns = [-12, -8.5, -4, 0, 4, 8.5, 12].flatMap((x) => [-6.4, 6.4].map((z) => [x, z, dice(3, 6.2)]));
    columns.push(...[-9.5, 9.5].flatMap((x) => [-2.4, 2.4].map((z) => [x, z, dice(3, 6.2)])));
    const stand =
      (y: (height: number) => number, scale: (height: number) => [number, number, number]) =>
      (object: THREE.Object3D, index: number) => {
        const [x, z, height] = columns[index];
        object.position.set(x, FLOOR + y(height), z);
        object.scale.set(...scale(height));
      };
    group.add(
      scatter(
        new THREE.CylinderGeometry(0.55, 0.65, 1, 10),
        stone,
        columns.length,
        stand(
          (h) => h / 2,
          (h) => [1, h, 1],
        ),
      ),
      scatter(
        new THREE.BoxGeometry(1.7, 0.35, 1.7),
        stone,
        columns.length,
        stand(
          (h) => h + 0.15,
          () => [1, 1, 1],
        ),
      ),
      scatter(
        new THREE.TorusGeometry(0.62, 0.07, 6, 20).rotateX(Math.PI / 2),
        gold,
        columns.length,
        stand(
          (h) => h - 0.3,
          () => [1, 1, 1],
        ),
      ),
      scatter(
        new THREE.RingGeometry(0.35, 0.5, 4).rotateX(-Math.PI / 2),
        gold,
        columns.length,
        stand(
          (h) => h + 0.34,
          () => [1, 1, 1],
        ),
      ),
    );
    const { points, update } = createMotes(dice, { color: glow, count: 130, size: 0.13, drift: [0.1, 0.35, 0.05] });
    group.add(points);
    let time = 0;
    return (seconds) => {
      time += seconds;
      water.offset.set(Math.sin(time * 0.15) * 0.03, time * 0.004);
      water.wrapS = water.wrapT = THREE.RepeatWrapping;
      update(seconds);
    };
  },
};

/* Draws what surrounds a table in an arena: its sky, ground, light and air. The court has only a dark background. */
export default function createScenery(scene: THREE.Scene, arena: ArenaId, clear = CLEAR): Scenery {
  const { background, light } = lookOf(arena);
  scene.background = new THREE.Color(background);
  const group = new THREE.Group();
  // High contrast leaves out everything that isn't part of the match
  const update = contrastIsHigh() ? undefined : builders[arena]?.(group, createDice(7), clear) ?? undefined;
  if (update) scene.fog = new THREE.Fog(background, 12, 34);
  const ambient = new THREE.AmbientLight(light, 1);
  group.add(ambient);
  scene.add(group);

  return {
    update: (seconds) => {
      if (update && !motionIsReduced()) update(seconds);
    },
    dispose: () => {
      scene.remove(group);
      scene.fog = null;
      group.traverse((object) => {
        if (object instanceof THREE.InstancedMesh) object.dispose();
        if (!(object instanceof THREE.Mesh || object instanceof THREE.Points)) return;
        object.geometry.dispose();
        [object.material].flat().forEach((material: THREE.Material & { map?: THREE.Texture | null }) => {
          material.map?.dispose();
          material.dispose();
        });
      });
    },
  };
}
