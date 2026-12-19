// Player character: model, animation, locomotion, vault, third-person camera. OWNER: character agent.
// Contract: export async function createPlayer({ scene, physics, camera, input, render }) -> player with:
//   object3D, update(dt), position (Vector3, feet), 
//   isAiming(): bool, getAimRay(): { origin: Vector3, direction: Vector3 } (from camera center),
//   getWeaponSocket(): Object3D (attached to right hand bone, weapon models get added as child),
//   playFire(), playReload(): Promise, addRecoil(pitchRad, yawRad), setSpawn(position, yaw)
import * as THREE from 'three';

export async function createPlayer({ scene, physics, camera, input }) {
  const object3D = new THREE.Mesh(new THREE.CapsuleGeometry(0.3, 1.2), new THREE.MeshStandardMaterial({ color: 0xcccccc }));
  object3D.castShadow = true; scene.add(object3D);
  const position = new THREE.Vector3();
  let yaw = 0, pitch = -0.15;
  const socket = new THREE.Object3D(); object3D.add(socket); socket.position.set(0.3, 0.2, -0.3);
  return {
    object3D, position,
    setSpawn(p, y) { position.copy(p); yaw = y; },
    update(dt) {
      yaw -= input.mouse.dx * 0.002; pitch = THREE.MathUtils.clamp(pitch - input.mouse.dy * 0.002, -1.2, 1.2);
      const f = new THREE.Vector3(-Math.sin(yaw), 0, -Math.cos(yaw)), r = new THREE.Vector3(-f.z, 0, f.x);
      const m = new THREE.Vector3();
      if (input.down('KeyW')) m.add(f); if (input.down('KeyS')) m.sub(f);
      if (input.down('KeyD')) m.add(r); if (input.down('KeyA')) m.sub(r);
      position.addScaledVector(m.normalize(), 4 * dt);
      object3D.position.copy(position).y += 0.9; object3D.rotation.y = yaw;
      camera.position.copy(position).add(new THREE.Vector3(0, 1.7, 0)).addScaledVector(f, -3.5).add(r.multiplyScalar(0.6));
      camera.rotation.set(pitch, yaw, 0, 'YXZ');
    },
    isAiming: () => input.mouseDown(2),
    getAimRay() { const d = new THREE.Vector3(); camera.getWorldDirection(d); return { origin: camera.position.clone(), direction: d }; },
    getWeaponSocket: () => socket,
    playFire() {}, playReload: async () => {}, addRecoil(p, y) { pitch += p; yaw += y; },
  };
}
