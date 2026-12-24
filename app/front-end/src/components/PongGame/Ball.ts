import * as THREE from 'three';
import { contrastIsHigh } from '@/lib/preferences';

export default class Ball {
  mesh: THREE.Mesh<THREE.SphereGeometry, THREE.MeshStandardMaterial>;

  constructor(radius: number, color: string) {
    this.mesh = new THREE.Mesh(new THREE.SphereGeometry(radius, 46, 46), new THREE.MeshStandardMaterial({ color }));
    this.mesh.position.y = radius;
    // Only the picture grows. The server still plays with the usual size.
    if (contrastIsHigh()) this.mesh.scale.setScalar(1.4);
  }

  moveTo(x: number, z: number) {
    this.mesh.position.x = x;
    this.mesh.position.z = z;
  }
}
