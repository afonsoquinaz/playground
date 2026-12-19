// Physics wrapper around Rapier. OWNER: integration (lead). Other modules may READ/USE but not change the API.
import RAPIER from '@dimforge/rapier3d-compat';
import * as THREE from 'three';

export async function createPhysics() {
  await RAPIER.init();
  const world = new RAPIER.World({ x: 0, y: -9.81, z: 0 });
  const FIXED = 1 / 60;
  let acc = 0;
  // collider handle -> userData ({ tag: 'static'|'vaultable'|'target'|..., object3D, onHit(hit) ... })
  const userData = new Map();

  function register(collider, data = {}) {
    userData.set(collider.handle, { tag: 'static', ...data });
    return collider;
  }

  /** Static oriented box. position: Vector3 (center), halfExtents: Vector3, quaternion?: Quaternion */
  function addBox(position, halfExtents, quaternion = new THREE.Quaternion(), data = {}) {
    const body = world.createRigidBody(RAPIER.RigidBodyDesc.fixed()
      .setTranslation(position.x, position.y, position.z)
      .setRotation({ x: quaternion.x, y: quaternion.y, z: quaternion.z, w: quaternion.w }));
    const col = world.createCollider(RAPIER.ColliderDesc.cuboid(halfExtents.x, halfExtents.y, halfExtents.z), body);
    return register(col, data);
  }

  /** Static box fitted to a mesh's world-space AABB (mesh must have updated matrixWorld). */
  function addMeshBox(mesh, data = {}) {
    mesh.updateWorldMatrix(true, false);
    const box = new THREE.Box3().setFromObject(mesh);
    const c = box.getCenter(new THREE.Vector3());
    const h = box.getSize(new THREE.Vector3()).multiplyScalar(0.5);
    return addBox(c, h, undefined, { object3D: mesh, ...data });
  }

  /** Static triangle-mesh collider from a mesh (world space). */
  function addTrimesh(mesh, data = {}) {
    mesh.updateWorldMatrix(true, false);
    const g = mesh.geometry.index ? mesh.geometry : mesh.geometry.toNonIndexed();
    const pos = g.attributes.position;
    const v = new Float32Array(pos.count * 3);
    const t = new THREE.Vector3();
    for (let i = 0; i < pos.count; i++) {
      t.fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld);
      v[i * 3] = t.x; v[i * 3 + 1] = t.y; v[i * 3 + 2] = t.z;
    }
    const idx = g.index ? new Uint32Array(g.index.array) : Uint32Array.from({ length: pos.count }, (_, i) => i);
    const body = world.createRigidBody(RAPIER.RigidBodyDesc.fixed());
    const col = world.createCollider(RAPIER.ColliderDesc.trimesh(v, idx), body);
    return register(col, { object3D: mesh, ...data });
  }

  const _ray = new RAPIER.Ray({ x: 0, y: 0, z: 0 }, { x: 0, y: 0, z: 1 });
  /** Raycast. Returns { point: Vector3, normal: Vector3, distance, collider, data } or null. */
  function raycast(origin, dir, maxDist = 1000, { excludeCollider, excludeRigidBody, filterPredicate } = {}) {
    _ray.origin = { x: origin.x, y: origin.y, z: origin.z };
    _ray.dir = { x: dir.x, y: dir.y, z: dir.z };
    const hit = world.castRayAndGetNormal(_ray, maxDist, true, undefined, undefined,
      excludeCollider, excludeRigidBody, filterPredicate);
    if (!hit) return null;
    const p = _ray.pointAt(hit.timeOfImpact);
    return {
      point: new THREE.Vector3(p.x, p.y, p.z),
      normal: new THREE.Vector3(hit.normal.x, hit.normal.y, hit.normal.z),
      distance: hit.timeOfImpact,
      collider: hit.collider,
      data: userData.get(hit.collider.handle) || null,
    };
  }

  /** Fixed-step update. Callback `onFixed(dt)` runs before each world step (use for kinematic controllers). */
  const fixedCallbacks = [];
  function onFixed(fn) { fixedCallbacks.push(fn); }
  function step(dt) {
    acc += Math.min(dt, 0.1);
    let steps = 0;
    while (acc >= FIXED && steps < 5) {
      for (const fn of fixedCallbacks) fn(FIXED);
      world.step();
      acc -= FIXED; steps++;
    }
    return acc / FIXED; // interpolation alpha
  }

  return { RAPIER, world, FIXED, addBox, addMeshBox, addTrimesh, raycast, step, onFixed, userData, getData: (c) => userData.get(c.handle) };
}
