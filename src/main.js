// Bootstrap + game loop. OWNER: lead/integration. Agents: keep edits here minimal and mention them in your report.
import * as THREE from 'three';
import { createPhysics } from './core/physics.js';
import { createInput } from './core/input.js';
import { createRenderPipeline } from './render/renderer.js';
import { createRange } from './world/range.js';
import { createPlayer } from './character/player.js';
import { createWeapon } from './weapons/weapon.js';
import { createHud } from './ui/hud.js';

const params = new URLSearchParams(location.search);
const canvas = document.getElementById('game');
const overlay = document.getElementById('overlay');

async function boot() {
  const physics = await createPhysics();
  const input = createInput(canvas);
  const render = await createRenderPipeline({ canvas, quality: params.get('quality') || 'high' });
  const { scene } = render;
  const camera = new THREE.PerspectiveCamera(60, 1, 0.05, 500);
  const world = await createRange({ scene, physics, renderer: render.renderer, render });
  const player = await createPlayer({ scene, physics, camera, input, render, world });
  player.setSpawn(world.spawn.position, world.spawn.yaw);
  const hud = createHud(document.getElementById('hud'));
  const weapon = await createWeapon({ scene, physics, player, camera, input, render, world, hud });

  function resize() {
    const w = innerWidth, h = innerHeight;
    camera.aspect = w / h; camera.updateProjectionMatrix();
    render.setSize(w, h);
  }
  addEventListener('resize', resize); resize();

  if (params.has('autoplay')) overlay.classList.add('hidden');
  overlay.addEventListener('click', () => input.requestLock());
  document.addEventListener('pointerlockchange', () => overlay.classList.toggle('hidden', !!document.pointerLockElement || params.has('autoplay')));

  const clock = new THREE.Clock();
  let timeScale = 1;
  // Debug/test API used by automated screenshot scripts.
  const game = window.__game = {
    THREE, scene, camera, physics, input, render, world, player, weapon, hud,
    setTimeScale(s) { timeScale = s; },
    /** Advance the simulation deterministically by `seconds` in fixed frames (for screenshots/tests). */
    advance(seconds, fps = 60) { const n = Math.round(seconds * fps); for (let i = 0; i < n; i++) frame(1 / fps, false); },
    ready: false,
  };

  function frame(dt, draw = true) {
    physics.step(dt);
    player.update(dt);
    weapon.update(dt);
    world.update(dt);
    hud.update(dt);
    render.update(dt, camera);
    input.endFrame();
    if (draw) render.render(camera, dt);
  }

  renderer_loop();
  function renderer_loop() {
    const dt = Math.min(clock.getDelta(), 1 / 20) * timeScale;
    if (!params.has('paused')) frame(dt);
    else render.render(camera, 0);
    requestAnimationFrame(renderer_loop);
  }
  game.ready = true;
}

boot().catch((e) => { console.error(e); document.body.insertAdjacentHTML('beforeend', `<pre style="position:fixed;top:0;color:#f55;background:#000c;padding:1em;white-space:pre-wrap">${e.stack || e}</pre>`); });
