import * as THREE from 'three';
import gsap from 'gsap';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls';
import { contrastIsHigh } from '@/lib/preferences';
import fitTable, { Margin, Reach } from './fitTable';

export interface TableColors {
  table_color: string;
  ball_color: string;
  paddle_color: string;
}

export const defaultColors: TableColors = { table_color: '#161625', ball_color: '#ffffff', paddle_color: '#ff4655' };

const highContrastColors: TableColors = { table_color: '#000000', ball_color: '#ffe600', paddle_color: '#00e5ff' };

/** High contrast comes before the player's own colors. */
export const seenColors = (colors: TableColors) => (contrastIsHigh() ? highContrastColors : colors);

/* Camera positions, as the back end stores them */
export const tableViews = { default: '6,8,0', horizontal: '0,10,0', vertical: '1,10,0' };

const parseView = (view: string): THREE.Vector3 => {
  const position = view.split(',').map(Number);
  const isValid = position.length === 3 && position.every(Number.isFinite) && position[1] > 0;
  return isValid ? new THREE.Vector3(...position) : parseView(tableViews.default);
};

/* Lets the player turn, move and zoom the table, and flies the camera to one of the views. */
export function createTableCamera(
  camera: THREE.PerspectiveCamera,
  canvas: HTMLElement,
  startView: string,
  { reach, margin, canTurn = true }: { reach?: Reach; margin?: Margin; canTurn?: boolean } = {},
) {
  let view = parseView(startView);
  camera.fov = fitTable(view, camera.aspect, reach, margin);
  camera.updateProjectionMatrix();

  const controls = new OrbitControls(camera, canvas);
  controls.enabled = canTurn;
  controls.minDistance = 5;
  controls.maxDistance = 20;
  // Never look at the table from below
  controls.maxPolarAngle = Math.PI / 2 - 0.1;

  let flight: gsap.core.Tween | undefined;
  const stop = () => flight?.kill();
  // The player's hand wins over a camera that is still flying
  controls.addEventListener('start', stop);

  const show = (nextView: string, duration = 1) => {
    stop();
    view = parseView(nextView);
    const from = new THREE.Spherical().setFromVector3(camera.position.clone().sub(controls.target));
    const to = new THREE.Spherical().setFromVector3(view);
    // Turn the short way round
    const turn = THREE.MathUtils.euclideanModulo(to.theta - from.theta + Math.PI, 2 * Math.PI) - Math.PI;
    const step = { radius: from.radius, phi: from.phi, theta: from.theta, progress: 0 };
    const startFov = camera.fov;
    controls.target.set(0, 0, 0);
    flight = gsap.to(step, {
      radius: to.radius,
      phi: Math.max(to.phi, 0.001),
      theta: from.theta + turn,
      progress: 1,
      duration,
      onUpdate: () => {
        camera.position.setFromSphericalCoords(step.radius, step.phi, step.theta);
        camera.lookAt(controls.target);
        camera.fov = THREE.MathUtils.lerp(startFov, fitTable(view, camera.aspect, reach, margin), step.progress);
        camera.updateProjectionMatrix();
      },
    });
  };

  const resize = (aspect: number) => {
    camera.aspect = aspect;
    camera.fov = fitTable(view, aspect, reach, margin);
    camera.updateProjectionMatrix();
  };

  const dispose = () => {
    stop();
    controls.dispose();
  };

  return { show, resize, dispose };
}

/* Gives every mesh of a group a new color, without rebuilding the scene. */
export function paint(meshes: THREE.Mesh[], color: string) {
  meshes.forEach(({ material }) => {
    const paintable = material as THREE.MeshStandardMaterial;
    paintable.color.set(color);
    // Only the surface and the paddles glow, and they are the ones with a reduced intensity
    if (paintable.emissiveIntensity < 1) paintable.emissive.set(color);
  });
}
