import * as THREE from 'three';
import { NO_GRAPHICS } from '@/lib/errors';

/** Draws into a container, as sharp as the screen allows without wasting the battery of a phone. */
export default function createRenderer(container: HTMLElement, options: THREE.WebGLRendererParameters = {}) {
  let renderer: THREE.WebGLRenderer;
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, ...options });
  } catch {
    throw new Error(NO_GRAPHICS);
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  container.appendChild(renderer.domElement);
  return renderer;
}
