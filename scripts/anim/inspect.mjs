import { NodeIO } from '@gltf-transform/core';
const io = new NodeIO();
for (const f of process.argv.slice(2)) {
  const doc = await io.read(f);
  const root = doc.getRoot();
  console.log('==', f);
  const skins = root.listSkins(); console.log('skins', skins.length, 'joints', skins[0]?.listJoints().length);
  const parents = new Map();
  for (const n of root.listNodes()) for (const c of n.listChildren()) parents.set(c, n);
  const roots = root.listNodes().filter(n => !parents.has(n));
  const pr = (n, d) => { const t = n.getTranslation().map(v=>+v.toFixed(3)), r = n.getRotation().map(v=>+v.toFixed(3)), s=n.getScale().map(v=>+v.toFixed(3)); console.log(' '.repeat(d) + n.getName(), JSON.stringify(t), JSON.stringify(r), JSON.stringify(s), n.getMesh() ? 'MESH' : ''); n.listChildren().forEach(c => pr(c, d + 1)); };
  roots.forEach(r => pr(r, 0));
  for (const a of root.listAnimations()) console.log('anim', a.getName(), a.listChannels().length, a.listSamplers()[0]?.getInput().getMax([])[0]);
  for (const m of root.listMaterials()) console.log('mat', m.getName(), m.getBaseColorFactor(), m.getRoughnessFactor(), m.getMetallicFactor(), !!m.getBaseColorTexture(), !!m.getNormalTexture(), !!m.getMetallicRoughnessTexture());
  for (const t of root.listTextures()) console.log('tex', t.getName(), t.getMimeType(), t.getSize());
}
