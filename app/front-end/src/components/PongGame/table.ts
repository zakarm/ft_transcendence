import * as THREE from 'three';
import { TableColors, paint, seenColors } from '@/lib/game/tableView';
import Ball from './Ball';
import Boundary from './Boundary';
import Paddle from './Paddle';
import createStage, { Stage, StageOptions } from './stage';
import Surface from './Surface';
import Wall from './Wall';

export interface Table extends Omit<Stage, 'look'> {
  ball: Ball;
  left: Paddle;
  right: Paddle;
  paint: (colors: TableColors) => void;
}

interface Options extends StageOptions {
  colors: TableColors;
}

const lines: [number, number, number[]][] = [
  [10, 0.05, [0, 0.01, -2.5]],
  [10, 0.05, [0, 0.01, 2.5]],
  [0.05, 5, [-5, 0.01, 0]],
  [0.05, 5, [5, 0.01, 0]],
  [0.05, 5, [0, 0.01, 0]],
];

const hex = (color: string) => new THREE.Color(color).getHex();

/* Draws the 3D table in a container. It knows nothing about the match: whoever creates it moves the ball and the
   paddles. What a hit or a goal looks like is in effects.ts. */
export default function createTable(container: HTMLElement, { colors: chosenColors, ...options }: Options): Table {
  const colors = seenColors(chosenColors);
  const stage = createStage(container, options);
  const { scene, camera, look } = stage;
  // Only the court has the player's own table color
  const tableColor = look.table ?? colors.table_color;

  const surface = new Surface(10, 5, 1, 1, hex(tableColor));
  const walls = [2.6, -2.6].map((z) => new Wall(10, 0.5, 0.1, hex(tableColor), [0, 0.2, z]));
  const boundaries = lines.map(
    ([width, depth, position]) =>
      new Boundary(width, 0.02, depth, position, hex(look.table ? look.glow : colors.paddle_color)),
  );
  const ball = new Ball(0.1, colors.ball_color);
  const left = new Paddle(-4.8, colors.paddle_color);
  const right = new Paddle(4.8, colors.paddle_color);
  [surface, ...walls, ...boundaries, ball, left, right].forEach(({ mesh }) => scene.add(mesh));

  return {
    scene,
    camera,
    ball,
    left,
    right,
    paint: (chosen) => {
      const next = seenColors(chosen);
      if (!look.table) {
        paint([surface.mesh, ...walls.map(({ mesh }) => mesh)], next.table_color);
        paint(
          boundaries.map(({ mesh }) => mesh),
          next.paddle_color,
        );
      }
      paint([ball.mesh], next.ball_color);
      paint([left.mesh, right.mesh], next.paddle_color);
    },
    show: stage.show,
    dispose: stage.dispose,
  };
}
