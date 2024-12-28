import * as THREE from 'three';
import { ArenaId, ArenaLook, lookOf } from '@/lib/game/arsenal';
import type { Margin, Reach } from '@/lib/game/fitTable';
import createRenderer from '@/lib/game/renderer';
import { createTableCamera } from '@/lib/game/tableView';
import createScenery from './scenery';

export interface Stage {
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  look: ArenaLook;
  show: (view: string) => void;
  dispose: () => void;
}

export interface StageOptions {
  arena?: ArenaId;
  view: string;
  /** Where the camera flies in from. */
  from: [number, number, number];
  flightSeconds: number;
  /** How far the table reaches, when it isn't the one of Pong. */
  reach?: Reach;
  margin?: Margin;
  /** Whether the player turns the table by dragging it. */
  canTurn?: boolean;
  /** Runs before every picture, with the time since the last one. */
  onFrame?: (seconds: number, now: number) => void;
}

/* A 3D picture of an arena in a container, with a camera that keeps the table in view. The table itself comes from
   whoever creates the stage. */
export default function createStage(
  container: HTMLElement,
  { arena = 'court', view, from, flightSeconds, reach, margin, canTurn, onFrame }: StageOptions,
): Stage {
  const scene = new THREE.Scene();
  const scenery = createScenery(scene, arena);
  const look = lookOf(arena);

  const camera = new THREE.PerspectiveCamera(75, container.clientWidth / container.clientHeight, 0.1, 1000);
  camera.position.set(...from);

  const renderer = createRenderer(container);
  renderer.setSize(container.clientWidth, container.clientHeight);

  const tableCamera = createTableCamera(camera, renderer.domElement, view, { reach, margin, canTurn });
  tableCamera.show(view, flightSeconds);

  const sun = new THREE.DirectionalLight(look.light, 2);
  sun.position.set(0, 10, 0);
  scene.add(sun);

  const resize = () => {
    if (!container.clientWidth || !container.clientHeight) return;
    tableCamera.resize(container.clientWidth / container.clientHeight);
    renderer.setSize(container.clientWidth, container.clientHeight);
  };
  // Turning a phone changes the layout around the table too, not only the window
  const observer = new ResizeObserver(resize);
  observer.observe(container);

  let frame = 0;
  let last = performance.now();
  const animate = () => {
    frame = requestAnimationFrame(animate);
    const now = performance.now();
    scenery.update((now - last) / 1000);
    onFrame?.((now - last) / 1000, now);
    last = now;
    renderer.render(scene, camera);
  };
  frame = requestAnimationFrame(animate);

  return {
    scene,
    camera,
    look,
    show: tableCamera.show,
    dispose: () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
      tableCamera.dispose();
      scenery.dispose();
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
