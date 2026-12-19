// Rendering pipeline: renderer, lighting, environment, post-processing. OWNER: graphics agent.
// Contract: export async function createRenderPipeline({ canvas, quality }) ->
//   { renderer, scene, sun (DirectionalLight|null), render(camera, dt), setSize(w, h), update(dt, camera), registerShadowCaster?(obj) }
import * as THREE from 'three';

export async function createRenderPipeline({ canvas }) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x8fa3b8);
  scene.add(new THREE.HemisphereLight(0xdfe8ff, 0x3a3328, 1.2));
  const sun = new THREE.DirectionalLight(0xfff1dd, 3);
  sun.position.set(20, 30, 10);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -30, right: 30, top: 30, bottom: -30, far: 100 });
  scene.add(sun);
  return {
    renderer, scene, sun,
    setSize(w, h) { renderer.setSize(w, h, false); },
    update(dt, camera) {},
    render(camera) { renderer.render(scene, camera); },
  };
}
