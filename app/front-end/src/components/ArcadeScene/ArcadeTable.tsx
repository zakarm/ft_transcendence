import { useEffect, useRef } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader';
import createRenderer from '@/lib/game/renderer';
import { motionIsReduced } from '@/lib/preferences';

const far = 30;
const near = 8.5;
/** How long the table takes to come closer, in seconds. */
const arrival = 2;

interface Props {
  className: string;
  /** The table can't be drawn here. */
  onError: () => void;
}

/** The arcade table. It turns by itself, and by dragging it. */
export default function ArcadeTable({ className, onError }: Props) {
  const mountRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const mount = mountRef.current;
    if (!mount) return;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = createRenderer(mount, { alpha: true });
    } catch {
      onError();
      return;
    }

    const isStill = motionIsReduced();
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(75, 1, 0.1, 100);
    camera.position.z = isStill ? near : far;

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    // The page scrolls with a finger or the wheel on the table
    controls.enableZoom = false;
    controls.enablePan = false;
    renderer.domElement.style.touchAction = 'pan-y';
    controls.autoRotate = !isStill;
    controls.autoRotateSpeed = 0.8;

    scene.add(new THREE.AmbientLight(0xffffff, 1));
    // From the front, then a red and a cyan one along the edges
    const lights: [number, number, [number, number, number]][] = [
      [0xffffff, 1, [0, 0, 1]],
      [0xff4655, 5, [-8, 4, 2]],
      [0x4fe3da, 5, [8, 6, -2]],
    ];
    lights.forEach(([color, strength, position]) => {
      const light = new THREE.DirectionalLight(color, strength);
      light.position.set(...position);
      scene.add(light);
    });

    let isGone = false;
    const clock = new THREE.Clock(false);
    new GLTFLoader().load(
      '/3D/arcade.glb',
      ({ scene: table }) => {
        if (isGone) return;
        table.scale.setScalar(0.2);
        table.position.set(0, 1.6, 1);
        table.rotation.x = 95;
        scene.add(table);
        clock.start();
      },
      undefined,
      () => !isGone && onError(),
    );

    renderer.setAnimationLoop(() => {
      const elapsed = clock.running ? clock.getElapsedTime() : 0;
      if (!isStill && elapsed < arrival + 0.5) {
        const progress = Math.min(elapsed / arrival, 1);
        camera.position.setLength(THREE.MathUtils.lerp(far, near, 1 - (1 - progress) ** 3));
      }
      controls.update();
      renderer.render(scene, camera);
    });

    const resize = new ResizeObserver(() => {
      const { clientWidth: width, clientHeight: height } = mount;
      if (!width || !height) return;
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
      renderer.setSize(width, height);
    });
    resize.observe(mount);

    return () => {
      isGone = true;
      resize.disconnect();
      renderer.setAnimationLoop(null);
      controls.dispose();
      scene.traverse((object) => {
        if (!(object instanceof THREE.Mesh)) return;
        object.geometry.dispose();
        [object.material].flat().forEach((material) => material.dispose());
      });
      renderer.dispose();
      renderer.domElement.remove();
    };
    // Only once: a new function for the errors is no reason to load the table again
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return <div ref={mountRef} className={className} aria-hidden />;
}
