// Weapon + shooting + impacts + target reactions + audio. OWNER: weapon agent.
// Contract: export async function createWeapon({ scene, physics, player, camera, input, render, world, hud }) -> { update(dt) }
import * as THREE from 'three';

export async function createWeapon({ physics, player, input }) {
  return {
    update(dt) {
      if (player.isAiming() && input.mousePressed(0)) {
        const { origin, direction } = player.getAimRay();
        const hit = physics.raycast(origin, direction, 200);
        hit?.data?.onHit?.(hit);
        player.playFire();
      }
    },
  };
}
