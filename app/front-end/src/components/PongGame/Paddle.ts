import * as THREE from 'three';

export default class Paddle {
  mesh: THREE.Mesh<THREE.BoxGeometry, THREE.MeshStandardMaterial>;

  constructor(x: number, color: string) {
    this.mesh = new THREE.Mesh(
      new THREE.BoxGeometry(0.2, 0.2, 1),
      new THREE.MeshStandardMaterial({
        color,
        emissive: color,
        emissiveIntensity: 0.5,
        side: THREE.DoubleSide,
      }),
    );
    this.mesh.position.set(x, 0.15, 0);
  }

  moveTo(z: number) {
    this.mesh.position.z = z;
  }
}
