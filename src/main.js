// Bootstrap + game loop. OWNER: lead/integration. Agents: keep edits here minimal and mention them in your report.
import * as THREE from 'three';
import { createPhysics } from './core/physics.js';
import { createInput } from './core/input.js';

// Modules are loaded dynamically: if one fails to import/initialise (e.g. mid-edit by another dev),
// we fall back to its stub so the rest of the game still runs. Check console for '[fallback]'.
async function load(path, stub, name) {
  try { return (await import(/* @vite-ignore */ path))[name]; }
  catch (e) { console.error('[fallback] import failed', path, e); return (await import(/* @vite-ignore */ stub))[name]; }
}
async function make(fn, stubPath, name, args) {
  try { return await fn(args); }
  catch (e) { console.error('[fallback] init failed', name, e); return (await import(/* @vite-ignore */ stubPath))[name](args); }
}

const params = new URLSearchParams(location.search);
const canvas = document.getElementById('game');
const overlay = document.getElementById('overlay');

async function boot() {
  const createRenderPipeline = await load('./render/renderer.js', './stubs/renderer.js', 'createRenderPipeline');
  const createRange = await load('./world/range.js', './stubs/range.js', 'createRange');
  const createPlayer = await load('./character/player.js', './stubs/player.js', 'createPlayer');
  const createWeapon = await load('./weapons/weapon.js', './stubs/weapon.js', 'createWeapon');
  const createHud = await load('./ui/hud.js', './stubs/hud.js', 'createHud');
  const createAudio = await load('./audio/audio.js', './stubs/audio.js', 'createAudio');
  const physics = await createPhysics();
  const input = createInput(canvas);
  const render = await make(createRenderPipeline, './stubs/renderer.js', 'createRenderPipeline', { canvas, quality: params.get('quality') || 'high' });
  const { scene } = render;
  const camera = new THREE.PerspectiveCamera(60, 1, 0.05, 500);
  const audio = await make(createAudio, './stubs/audio.js', 'createAudio', { camera, scene });
  const world = await make(createRange, './stubs/range.js', 'createRange', { scene, physics, renderer: render.renderer, render, audio });
  const player = await make(createPlayer, './stubs/player.js', 'createPlayer', { scene, physics, camera, input, render, world, audio });
  player.setSpawn(world.spawn.position, world.spawn.yaw);
  const hud = createHud(document.getElementById('hud'));
  const weapon = await make(createWeapon, './stubs/weapon.js', 'createWeapon', { scene, physics, player, camera, input, render, world, hud, audio });

  function resize() {
    const w = innerWidth, h = innerHeight;
    camera.aspect = w / h; camera.updateProjectionMatrix();
    render.setSize(w, h);
  }
  addEventListener('resize', resize); resize();

  if (params.has('autoplay')) overlay.classList.add('hidden');
  overlay.addEventListener('click', () => { audio.unlock?.(); input.requestLock(); });
  document.addEventListener('pointerlockchange', () => overlay.classList.toggle('hidden', !!document.pointerLockElement || params.has('autoplay')));

  const timer = new THREE.Timer();
  let timeScale = 1;
  // Debug/test API used by automated screenshot scripts.
  const game = window.__game = {
    THREE, scene, camera, physics, input, render, world, player, weapon, hud, audio,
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
    audio.update?.(dt);
    render.update(dt, camera);
    input.endFrame();
    if (draw) render.render(camera, dt);
  }

  renderer_loop();
  function renderer_loop() {
    timer.update(); const dt = Math.min(timer.getDelta(), 1 / 20) * timeScale;
    if (!params.has('paused')) frame(dt);
    else render.render(camera, 0);
    requestAnimationFrame(renderer_loop);
  }
  game.ready = true;
}

boot().catch((e) => { console.error(e); document.body.insertAdjacentHTML('beforeend', `<pre style="position:fixed;top:0;color:#f55;background:#000c;padding:1em;white-space:pre-wrap">${e.stack || e}</pre>`); });
