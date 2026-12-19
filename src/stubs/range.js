// Shooting range environment. OWNER: environment agent.
// Contract: export async function createRange({ scene, physics, renderer }) ->
//   { spawn: { position: Vector3, yaw: number }, update(dt), targets: Array }
// Register colliders with physics.addBox / addMeshBox / addTrimesh. Tag data:
//   { tag: 'static' } ground/walls, { tag: 'vaultable', height } for boxes the player can vault,
//   { tag: 'target', onHit(hit) } for shootable targets, { surface: 'concrete'|'metal'|'wood'|'paper'|'dirt' } for impact FX.
import * as THREE from 'three';

export async function createRange({ scene, physics }) {
  const ground = new THREE.Mesh(new THREE.BoxGeometry(60, 1, 60), new THREE.MeshStandardMaterial({ color: 0x777777, roughness: 0.9 }));
  ground.position.y = -0.5; ground.receiveShadow = true; scene.add(ground);
  physics.addMeshBox(ground, { tag: 'static', surface: 'concrete' });

  const box = new THREE.Mesh(new THREE.BoxGeometry(1.2, 1, 0.8), new THREE.MeshStandardMaterial({ color: 0x8a6a45, roughness: 0.8 }));
  box.position.set(0, 0.5, -5); box.castShadow = box.receiveShadow = true; scene.add(box);
  physics.addMeshBox(box, { tag: 'vaultable', height: 1, surface: 'wood' });

  return { spawn: { position: new THREE.Vector3(0, 0, 0), yaw: 0 }, targets: [], update() {} };
}
