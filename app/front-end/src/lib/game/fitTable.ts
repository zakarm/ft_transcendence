import * as THREE from 'three';

/** How far the table reaches from its middle, with its walls. */
export type Reach = [x: number, z: number];
const pongTable: Reach = [5.1, 2.7];

/** How much larger the picture is than the table, across and down. */
export type Margin = [x: number, y: number];
const usual: Margin = [1.25, 1.25];

/* Vertical field of view that shows the whole table from a position, on any screen shape. */
export default function fitTable(
  position: THREE.Vector3,
  aspect: number,
  [reachX, reachZ] = pongTable,
  [marginX, marginY] = usual,
) {
  const corners = [-reachX, reachX].flatMap((x) => [-reachZ, reachZ].map((z) => new THREE.Vector3(x, 0, z)));
  const camera = new THREE.PerspectiveCamera();
  camera.position.copy(position);
  camera.lookAt(0, 0, 0);
  camera.updateMatrixWorld();
  const slopes = corners.map((corner) => {
    const { x, y, z } = corner.applyMatrix4(camera.matrixWorldInverse);
    return Math.max(Math.abs(y) * marginY, (Math.abs(x) * marginX) / aspect) / -z;
  });
  return THREE.MathUtils.radToDeg(2 * Math.atan(Math.max(...slopes)));
}
