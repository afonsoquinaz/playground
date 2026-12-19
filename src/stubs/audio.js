// Audio engine: positional SFX, ambience, reverb. OWNER: audio agent.
// Contract: export async function createAudio({ camera }) -> {
//   play(name, { position?: Vector3, volume?: number, rate?: number, detune?: number }) , // one-shots
//   unlock() (called on first user click), update(dt), setListener(camera) }
// Sound names used by other modules (keep these working): 'pistol_shot', 'pistol_reload', 'dry_fire', 'shell_drop',
//   'impact_concrete', 'impact_metal', 'impact_wood', 'impact_paper', 'impact_dirt', 'steel_ding',
//   'footstep_concrete', 'footstep_dirt', 'jump', 'land', 'vault_hand', 'cloth'
export async function createAudio() {
  return { play() {}, unlock() {}, update() {} };
}
