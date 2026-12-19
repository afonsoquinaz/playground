// HUD overlay (crosshair, ammo, hints). OWNER: weapon agent.
export function createHud(root) {
  root.innerHTML = '<div style="position:absolute;left:50%;top:50%;width:4px;height:4px;margin:-2px;background:#fff;border-radius:50%;opacity:.8"></div>';
  return { update() {}, set() {} };
}
