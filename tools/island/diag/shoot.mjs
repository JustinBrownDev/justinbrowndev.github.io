// usage: node shoot.mjs views.json outdir
// views: [{name, x, y, z, lx, ly, lz, fov?, aboveGround?, pre?, post?}]  (y omitted / aboveGround => terrain height + aboveGround)
// pre / post: JS run (with W = window.__world) just before the render and after it, e.g. to hide the sea for a diagnostic shot
import { spawn } from 'node:child_process';
import { readFileSync, writeFileSync, mkdirSync, rmSync } from 'node:fs';
import { setTimeout as delay } from 'node:timers/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const [viewsFile, outDir] = process.argv.slice(2);
const views = JSON.parse(readFileSync(viewsFile, 'utf8'));
mkdirSync(outDir, { recursive: true });
const port = +(process.env.CHROME_PORT || 8521);   // Chrome's debugging port (Windows reserves wide ranges: netsh ... excludedportrange)
const prof = join(tmpdir(), 'island-shoot-' + Date.now());
// Chrome or Chromium: $CHROME, else the usual install path for this platform
const chromePath = process.env.CHROME || ({ win32: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  darwin: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' }[process.platform] ?? 'google-chrome');
const chrome = spawn(chromePath, [
  '--headless=new', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', `--remote-debugging-port=${port}`,
  `--user-data-dir=${prof}`, '--window-size=1600,900', '--no-first-run', 'about:blank'], { stdio: 'ignore' });

let targets;
for (let i = 0; i < 100; i++) { try { targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); break; } catch { await delay(200); } }
const page = targets.find(t => t.type === 'page');
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise(r => ws.onopen = r);
let id = 0; const pending = new Map();
ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id && pending.has(d.id)) { pending.get(d.id)(d); pending.delete(d.id); } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async (expr) => { const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true }); if (r.result.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails)); return r.result.result.value; };

await send('Page.navigate', { url: `http://127.0.0.1:${process.env.ISLAND_PORT || 8123}/` });
for (let i = 0; i < 600; i++) { await delay(1000); try { if (await ev('!!(window.__world && window.__world.terrain)')) break; } catch {} }
await delay(3000);
console.log('loaded');
for (const v of views) {
  const res = await ev(`(async () => {
    const W = window.__world; const v = ${JSON.stringify(v)};
    W.renderer.setAnimationLoop(null);
    const g = W.terrain.heightAt(v.x, v.z) ?? 0;
    const y = v.y ?? (g + (v.aboveGround ?? 2));
    W.player.setFlying(true); W.player.teleport(v.x, y, v.z);
    for (let i=0;i<3;i++) W.tick(0.016);
    for (let i=0;i<60;i++) { W.tick(0.016); await new Promise(r=>setTimeout(r,30)); }
    const c = W.camera; c.fov = v.fov ?? 60; c.updateProjectionMatrix();
    c.position.set(v.x, y, v.z);
    const lg = W.terrain.heightAt(v.lx, v.lz) ?? 0;
    c.lookAt(v.lx, v.ly ?? lg, v.lz);
    W.scene.getObjectByProperty && 0;
    if (v.pre) eval(v.pre);
    W.renderer.render(W.scene, c);
    const url = W.renderer.domElement.toDataURL('image/jpeg', 0.85);
    if (v.post) eval(v.post);
    return { g, lg, url, info: window.__shotInfo };
  })()`);
  writeFileSync(`${outDir}/${v.name}.jpg`, Buffer.from(res.url.split(',')[1], 'base64'));
  console.log(v.name, 'ground', res.g?.toFixed?.(1), 'target ground', res.lg?.toFixed?.(1));
  if (res.info) console.log(JSON.stringify(res.info));
}
ws.close(); chrome.kill();
await delay(500); try { rmSync(prof, { recursive: true, force: true }); } catch {}
