// Input: keyboard + mouse + pointer lock. OWNER: character agent (may extend, keep API backward compatible).
export function createInput(canvas) {
  const keys = new Set();
  const pressed = new Set();   // pressed this frame
  const mouse = { dx: 0, dy: 0, buttons: new Set(), pressed: new Set(), released: new Set(), wheel: 0 };
  let locked = false;

  addEventListener('keydown', (e) => { if (!keys.has(e.code)) pressed.add(e.code); keys.add(e.code); if (['Space','Tab'].includes(e.code)) e.preventDefault(); });
  addEventListener('keyup', (e) => keys.delete(e.code));
  addEventListener('blur', () => { keys.clear(); mouse.buttons.clear(); });
  addEventListener('mousemove', (e) => { if (locked) { mouse.dx += e.movementX; mouse.dy += e.movementY; } });
  addEventListener('mousedown', (e) => { if (!locked) return; mouse.buttons.add(e.button); mouse.pressed.add(e.button); });
  addEventListener('mouseup', (e) => { mouse.buttons.delete(e.button); mouse.released.add(e.button); });
  addEventListener('wheel', (e) => { mouse.wheel += Math.sign(e.deltaY); }, { passive: true });
  addEventListener('contextmenu', (e) => e.preventDefault());
  document.addEventListener('pointerlockchange', () => { locked = document.pointerLockElement === canvas; });

  return {
    get locked() { return locked; },
    requestLock() { canvas.requestPointerLock?.({ unadjustedMovement: true })?.catch?.(() => canvas.requestPointerLock()); },
    down: (code) => keys.has(code),
    pressed: (code) => pressed.has(code),
    mouseDown: (b) => mouse.buttons.has(b),
    mousePressed: (b) => mouse.pressed.has(b),
    mouseReleased: (b) => mouse.released.has(b),
    get mouse() { return mouse; },
    // Simulation hooks for automated tests/screenshots: input.sim.key('KeyW', true)
    sim: {
      key(code, on) { if (on) { if (!keys.has(code)) pressed.add(code); keys.add(code); } else keys.delete(code); },
      button(b, on) { if (on) { mouse.buttons.add(b); mouse.pressed.add(b); } else { mouse.buttons.delete(b); mouse.released.add(b); } },
      look(dx, dy) { mouse.dx += dx; mouse.dy += dy; },
    },
    endFrame() { pressed.clear(); mouse.pressed.clear(); mouse.released.clear(); mouse.dx = 0; mouse.dy = 0; mouse.wheel = 0; },
  };
}
