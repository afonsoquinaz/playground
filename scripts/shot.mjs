// Screenshot tool for headless verification.
// Usage: node scripts/shot.mjs --port 5173 --query "autoplay" --out shots/x.png [--w 1280 --h 720] [--wait 1500]
//        [--steps steps.js]   (a JS file whose default export is async (page) => {} run before the shot;
//                              inside, use page.evaluate(() => __game....) e.g. __game.input.sim.key('KeyW', true); __game.advance(1))
//        [--eval "js expression run in page before shot"]
import { chromium } from 'playwright';
import { pathToFileURL } from 'node:url';
import path from 'node:path';
const a = Object.fromEntries(process.argv.slice(2).reduce((acc, v, i, arr) => (v.startsWith('--') ? acc.concat([[v.slice(2), arr[i + 1]?.startsWith('--') || arr[i + 1] === undefined ? 'true' : arr[i + 1]]]) : acc), []));
const port = a.port || process.env.PORT || 5173;
const url = `http://127.0.0.1:${port}/?autoplay&${a.query || ''}`;
const browser = await chromium.launch({ executablePath: '/opt/pw-browsers/chromium', args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: +(a.w || 1280), height: +(a.h || 720) }, deviceScaleFactor: +(a.dpr || 1) });
const logs = [];
page.on('console', (m) => logs.push(`[${m.type()}] ${m.text()}`));
page.on('pageerror', (e) => logs.push(`[pageerror] ${e.message}`));
await page.goto(url);
await page.waitForFunction(() => window.__game?.ready, null, { timeout: +(a.timeout || 120000) });
await page.waitForTimeout(+(a.wait || 1500));
if (a.steps) { const mod = await import(pathToFileURL(path.resolve(a.steps)).href); await mod.default(page); }
if (a.eval) await page.evaluate(a.eval);
await page.waitForTimeout(300);
const out = a.out || 'shots/shot.png';
await page.screenshot({ path: out });
console.log('saved', out);
const errs = logs.filter((l) => /error|warn/i.test(l));
if (errs.length) console.log(errs.slice(0, 30).join('\n'));
await browser.close();
