import * as THREE from 'three';
import { see } from '@/components/PongGame/arcade';
import type { Rolling } from '@/components/PongGame/trail';
import createStage, { type Stage, type StageOptions } from '@/components/PongGame/stage';
import { type TableColors, paint, seenColors } from '@/lib/game/tableView';
import { CORNER, GOAL_REACH, HALF_LENGTH, HALF_WIDTH, MALLET_RADIUS, PUCK_RADIUS } from '@/lib/hockey/rink';
import { contrastIsHigh } from '@/lib/preferences';

const RIVAL = '#f2c14e';
const RIVAL_HIGH_CONTRAST = '#ff8cf5';
/* The slab around the ice, and the rail on its edge. */
const SLAB = 0.42;
const RAIL = 0.09;
const RAIL_HEIGHT = 0.16;
const GOAL_DEPTH = 0.5;
const GOAL_ARC = 1.3;

/* What the camera keeps in the picture. Over the rink, the score needs some room. */
const REACH: [number, number] = [HALF_LENGTH + 0.6, HALF_WIDTH + SLAB];
const MARGIN: [number, number] = [1.06, 1.16];

type Material = THREE.MeshStandardMaterial;

const flat = (shape: THREE.Shape) => new THREE.ShapeGeometry(shape, 12).rotateX(-Math.PI / 2);
const upright = (shape: THREE.Shape, height: number) =>
  new THREE.ExtrudeGeometry(shape, { depth: height, bevelEnabled: false, curveSegments: 12 }).rotateX(-Math.PI / 2);

/** The rink's outline, larger or smaller by "out". */
function outline(out: number) {
  const [x, z, corner] = [HALF_LENGTH + out, HALF_WIDTH + out, CORNER + out];
  const shape = new THREE.Shape();
  shape.moveTo(-x + corner, -z);
  shape.lineTo(x - corner, -z).absarc(x - corner, -z + corner, corner, -Math.PI / 2, 0, false);
  shape.lineTo(x, z - corner).absarc(x - corner, z - corner, corner, 0, Math.PI / 2, false);
  shape.lineTo(-x + corner, z).absarc(-x + corner, z - corner, corner, Math.PI / 2, Math.PI, false);
  shape.lineTo(-x, -z + corner).absarc(-x + corner, -z + corner, corner, Math.PI, Math.PI * 1.5, false);
  return shape;
}

/** The rail along one long side, from the post of one goal to that of the other. */
function rail(side: 1 | -1) {
  const edge = (out: number) => {
    const [x, z, corner] = [HALF_LENGTH + out, HALF_WIDTH + out, CORNER + out];
    const turn = (from: number) =>
      Array.from({ length: 13 }, (_, index) => {
        const angle = from + (index / 12) * (Math.PI / 2);
        const middle = Math.cos(from + Math.PI / 4) > 0 ? x - corner : corner - x;
        return new THREE.Vector2(middle + Math.cos(angle) * corner, z - corner + Math.sin(angle) * corner);
      });
    return [new THREE.Vector2(x, GOAL_REACH), ...turn(0), ...turn(Math.PI / 2), new THREE.Vector2(-x, GOAL_REACH)];
  };
  const points = [...edge(0), ...edge(RAIL).reverse()];
  return new THREE.Shape(points.map(({ x, y }) => new THREE.Vector2(x, y * side)));
}

/** The small holes that the air comes out of. */
function holes(color: string) {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 64;
  const context = canvas.getContext('2d')!;
  context.fillStyle = color;
  context.arc(32, 32, 5, 0, Math.PI * 2);
  context.fill();
  const texture = new THREE.CanvasTexture(canvas);
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.repeat.set(4, 4);
  texture.anisotropy = 8;
  return texture;
}

/** A disc with a rounded edge and a knob to hold it by. */
const malletShape = () =>
  new THREE.LatheGeometry(
    [
      [0, 0.02],
      [0.33, 0.02],
      [0.35, 0.05],
      [0.35, 0.11],
      [0.31, 0.15],
      [0.2, 0.16],
      [0.13, 0.19],
      [0.12, 0.34],
      [0.09, 0.4],
      [0, 0.42],
    ].map(([x, y]) => new THREE.Vector2((x / 0.35) * MALLET_RADIUS, y)),
    40,
  );

class Mallet {
  mesh: THREE.Mesh<THREE.BufferGeometry, Material>;
  private halo: THREE.Mesh<THREE.CircleGeometry, THREE.MeshBasicMaterial>;

  constructor(x: number, color: string) {
    this.mesh = new THREE.Mesh(
      malletShape(),
      new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: 0.4, roughness: 0.45 }),
    );
    this.mesh.position.x = x;
    this.halo = new THREE.Mesh(new THREE.CircleGeometry(0.5, 40).rotateX(-Math.PI / 2), see(color, 0.32));
    this.halo.position.y = 0.012;
    this.mesh.add(this.halo);
  }

  paint(color: string) {
    paint([this.mesh], color);
    this.halo.material.color.set(color);
  }

  moveTo(x: number, z: number) {
    this.mesh.position.x = x;
    this.mesh.position.z = z;
  }
}

function createPuck(color: string, ring: string): Rolling {
  const mesh = new THREE.Mesh<THREE.BufferGeometry, Material>(
    new THREE.CylinderGeometry(PUCK_RADIUS, PUCK_RADIUS, 0.09, 40),
    new THREE.MeshStandardMaterial({ color, roughness: 0.5 }),
  );
  mesh.position.y = 0.06;
  const inlay = new THREE.Mesh(
    new THREE.RingGeometry(0.1, 0.13, 36).rotateX(-Math.PI / 2),
    new THREE.MeshBasicMaterial({ color: ring }),
  );
  inlay.position.y = 0.047;
  mesh.add(inlay);
  return { mesh, trail: 0.14 };
}

export interface Rink extends Omit<Stage, 'look'> {
  puck: Rolling;
  /** The player's own mallet, whose half is the one where x is positive. */
  own: Mallet;
  rival: Mallet;
  paint: (colors: TableColors) => void;
}

interface Options extends Omit<StageOptions, 'reach' | 'margin' | 'canTurn'> {
  colors: TableColors;
}

/* Draws the rink of air hockey in a container. Like the table of Pong, it knows nothing about the match. */
export default function createRink(container: HTMLElement, { colors: chosenColors, ...options }: Options): Rink {
  const colors = seenColors(chosenColors);
  const stage = createStage(container, { ...options, reach: REACH, margin: MARGIN, canTurn: false });
  const { scene, camera, look, show } = stage;
  const rivalColor = contrastIsHigh() ? RIVAL_HIGH_CONTRAST : RIVAL;
  const iceColor = look.table ?? colors.table_color;
  const railColor = () => new THREE.Color(look.table ? look.glow : look.accent);
  const slabColor = (color: string) => new THREE.Color(color).lerp(new THREE.Color('#8fa3c8'), 0.16);

  const slab = new THREE.Mesh(
    upright(outline(SLAB), 0.34),
    new THREE.MeshStandardMaterial({ color: slabColor(iceColor), roughness: 0.6 }),
  );
  slab.position.y = -0.36;
  const ice = new THREE.Mesh(
    flat(outline(0.02)),
    new THREE.MeshPhongMaterial({ color: iceColor, emissive: iceColor, emissiveIntensity: 0.35 }),
  );
  const air = new THREE.Mesh(
    flat(outline(-0.12)),
    new THREE.MeshBasicMaterial({ map: holes('#000'), transparent: true, opacity: 0.28, depthWrite: false }),
  );
  air.position.y = 0.004;
  scene.add(slab, ice, air);

  const railing = new THREE.MeshStandardMaterial({
    color: railColor(),
    emissive: railColor(),
    emissiveIntensity: 0.6,
  });
  scene.add(
    new THREE.Mesh(upright(rail(1), RAIL_HEIGHT), railing),
    new THREE.Mesh(upright(rail(-1), RAIL_HEIGHT), railing),
  );

  // What is painted on the ice
  const ink = new THREE.MeshBasicMaterial({ color: railColor() });
  const onIce = (geometry: THREE.BufferGeometry, material: THREE.Material, x = 0) => {
    const mesh = new THREE.Mesh(geometry.rotateX(-Math.PI / 2), material);
    mesh.position.set(x, 0.008, 0);
    scene.add(mesh);
    return mesh;
  };
  onIce(new THREE.PlaneGeometry(0.05, 2 * HALF_WIDTH), ink);
  onIce(new THREE.RingGeometry(0.76, 0.81, 64), ink);
  onIce(new THREE.CircleGeometry(0.09, 24), ink);

  const ends = ([1, -1] as const).map((side) => {
    const color = side === 1 ? colors.paddle_color : rivalColor;
    const line = new THREE.MeshBasicMaterial({ color });
    const from = side === 1 ? Math.PI / 2 : -Math.PI / 2;
    onIce(new THREE.RingGeometry(GOAL_ARC, GOAL_ARC + 0.05, 64, 1, from, Math.PI), line, side * HALF_LENGTH);
    const mouth = new THREE.Mesh(
      new THREE.BoxGeometry(GOAL_DEPTH, 0.36, 2 * GOAL_REACH),
      new THREE.MeshBasicMaterial({ color: '#04050a' }),
    );
    mouth.position.set(side * (HALF_LENGTH + GOAL_DEPTH / 2), -0.172, 0);
    scene.add(mouth);
    const post = new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: 0.5 });
    [-1, 1].forEach((z) => {
      const mesh = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.1, 0.34, 20), post);
      mesh.position.set(side * (HALF_LENGTH + 0.05), 0.15, z * (GOAL_REACH + 0.05));
      scene.add(mesh);
    });
    return { line, post };
  });

  const own = new Mallet(4, colors.paddle_color);
  const rival = new Mallet(-4, rivalColor);
  const puck = createPuck(colors.ball_color, look.table ?? colors.table_color);
  scene.add(own.mesh, rival.mesh, puck.mesh);

  return {
    scene,
    camera,
    puck,
    own,
    rival,
    paint: (chosen) => {
      const next = seenColors(chosen);
      if (!look.table) {
        ice.material.color.set(next.table_color);
        ice.material.emissive.set(next.table_color);
        slab.material.color.copy(slabColor(next.table_color));
      }
      puck.mesh.material.color.set(next.ball_color);
      own.paint(next.paddle_color);
      ends[0].line.color.set(next.paddle_color);
      ends[0].post.color.set(next.paddle_color);
      ends[0].post.emissive.set(next.paddle_color);
    },
    show,
    dispose: () => {
      air.material.map?.dispose();
      stage.dispose();
    },
  };
}
