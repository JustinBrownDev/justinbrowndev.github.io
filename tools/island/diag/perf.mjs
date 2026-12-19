// What a frame costs: node perf.mjs [--soft] [--size 1920x1080] [--views file.json] [--out result.json]
//   (server on $ISLAND_PORT, default 8123; Chrome as in shoot.mjs)
// --soft: software rendering (SwiftShader: the "no GPU" case); default: the machine's GPU.
//
// Three measures, each with the frame finished before the clock stops (a 1 px read-back):
//   still:  per view, the median frame; triangles and draw calls; and the same frame with each part of
//           the scene hidden in turn (what that part costs) and with every surface drawn flat (overrideMaterial:
//           what the geometry alone costs, without its shading)
//   fling:  per view, the camera turned 37 degrees a frame for two turns: median, p95 and worst frame
//           (the worst is the stutter: buffers uploaded and programs compiled on first sight)
//   fly:    from the first view, straight across the map at flySpeed m/s with the whole tick (streaming,
//           collision): median, p95, worst, and the worst tick alone
import { spawn } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { setTimeout as delay } from 'node:timers/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const arg = (k, d) => { const i = process.argv.indexOf(k); return i >= 0 ? process.argv[i + 1] : d; };
const soft = process.argv.includes('--soft');
const [W, H] = arg('--size', '1920x1080').split('x').map(Number);
const DEFAULT_VIEWS = [
    { name: 'spawn-ground', spawn: true },
    { name: 'forest-low', x: 48600, z: 85250, above: 60, yaw: 0.6, pitch: -0.12 },
    { name: 'mid-600m', x: 52000, z: 60000, above: 600, yaw: 2.2, pitch: -0.2 },
    { name: 'high-3km', x: 30000, z: 30000, y: 3000, yaw: -2.4, pitch: -0.3 },
    { name: 'whole-island', x: 2000, z: 2000, y: 9000, yaw: -2.45, pitch: -0.25 },
];
const views = arg('--views') ? JSON.parse(readFileSync(arg('--views'), 'utf8')) : DEFAULT_VIEWS;
const port = +(process.env.CHROME_PORT || 8522);
const prof = join(tmpdir(), 'island-perf-' + Date.now());
const chromePath = process.env.CHROME || ({ win32: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    darwin: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' }[process.platform] ?? 'google-chrome');
const chrome = spawn(chromePath, [
    '--headless=new', ...(soft ? ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] : ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu']),
    '--disable-gpu-vsync', '--disable-frame-rate-limit', `--remote-debugging-port=${port}`,
    `--user-data-dir=${prof}`, `--window-size=${W},${H}`, '--no-first-run', 'about:blank'], { stdio: 'ignore' });

let targets;
for (let i = 0; i < 100; i++) { try { targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); break; } catch { await delay(200); } }
const page = targets.find(t => t.type === 'page');
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise(r => ws.onopen = r);
let id = 0; const pending = new Map();
ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id && pending.has(d.id)) { pending.get(d.id)(d); pending.delete(d.id); }
  // the page's errors and warnings, as they happen
  if (d.method === 'Runtime.exceptionThrown') console.log('[page error]', d.params.exceptionDetails.exception?.description ?? d.params.exceptionDetails.text);
  if (d.method === 'Runtime.consoleAPICalled' && (d.params.type === 'error' || d.params.type === 'warning')) console.log('[page ' + d.params.type + ']', d.params.args.map(a => a.value ?? a.description ?? '').join(' ').slice(0, 600)); };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async (expr) => { const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true }); if (r.result.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails)); return r.result.result.value; };

await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
const t0 = Date.now();
await send('Runtime.enable');
await send('Page.navigate', { url: `http://127.0.0.1:${process.env.ISLAND_PORT || 8123}/${arg('--query', '')}` });
for (let i = 0; i < 900; i++) { await delay(250); try { if (await ev('!!(window.__world && window.__world.terrain)')) break; } catch {} }
const loadSeconds = (Date.now() - t0) / 1000;   // to the first frame of the island
for (let i = 0; i < 600; i++) { await delay(500); if (await ev('!!window.__world.forest.layers || !window.__world.terrain.topMeshes')) break; }
const forestSeconds = (Date.now() - t0) / 1000; // to the forest's crowns
await delay(2000);

const result = await ev(`(async () => {
    const W = window.__world, R = W.renderer, gl = R.getContext(), cam = W.camera, views = ${JSON.stringify(views)};
    const THREE = await import('/vendor/three/three.module.js');
    R.setAnimationLoop(null);
    const px = new Uint8Array(4);
    const frame = () => { const t = performance.now(); R.render(W.scene, cam); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); return performance.now() - t; };
    const stat = (a) => { const s = [...a].sort((x, y) => x - y); const q = (p) => s[Math.min(s.length - 1, Math.floor(p * s.length))];
        return { median: +q(0.5).toFixed(2), p95: +q(0.95).toFixed(2), worst: +s[s.length - 1].toFixed(2), n: s.length }; };
    const dbg = gl.getExtension('WEBGL_debug_renderer_info');
    const out = { renderer: dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : '?', size: [gl.drawingBufferWidth, gl.drawingBufferHeight],
        terrain: W.terrain.stats, forest: W.forest.stats, still: [], fling: [], fly: null };
    const place = (v) => {
        W.player.setFlying(true);
        if (v.spawn) { const s = W.terrain.manifest.spawn; v = { ...v, x: s.lookout[0], z: s.lookout[1], above: 2,
            yaw: Math.atan2(-(s.lookAt[0] - s.lookout[0]), -(s.lookAt[1] - s.lookout[1])), pitch: 0 }; }
        const y = v.y ?? ((W.terrain.heightAt(v.x, v.z) ?? 0) + (v.above ?? 2));
        W.player.teleport(v.x, y, v.z);
        cam.rotation.set(v.pitch ?? 0, v.yaw ?? 0, 0);
        W.tick(0.016);
        return v;
    };
    // streaming done for where the viewer stands (the old site: everything is loaded from the start)
    const settle = async () => { for (let i = 0; i < 400; i++) { W.tick(0.016); await new Promise(r => setTimeout(r, 25)); if (i > 4 && (W.terrain.settled ?? true)) break; } };
    // the scene's parts: each top-level child that draws something
    const parts = W.scene.children.filter(c => c.isMesh || c.isGroup).map((c, i) => ({ c,
        name: c.isMesh ? (c.position.y < -1 || i === 1 ? 'deep sea floor' : 'sea surface') : (c.children.some(m => m.userData.water !== undefined) ? 'ground' : (c.children.length ? 'forest' : 'vegetation')) }));
    for (const v0 of views) {
        const v = place(v0);
        await settle();
        for (let i = 0; i < 4; i++) { frame(); await new Promise(r => setTimeout(r, 20)); }
        const times = []; for (let i = 0; i < 9; i++) times.push(frame());
        const row = { name: v.name, ms: stat(times).median, triangles: R.info.render.triangles, calls: R.info.render.calls, ground: W.terrain.stats, without: {}, alone: {} };
        for (const p of parts) {
            if ((!p.c.children.length && !p.c.isMesh) || !p.c.visible) continue;
            p.c.visible = false; frame(); const t = []; for (let i = 0; i < 5; i++) t.push(frame());
            row.without[p.name] = +(row.ms - stat(t).median).toFixed(2);
            p.c.visible = true;
        }
        {   // each forest layer alone (its draw is one instanced call): what it costs on top of the rest
            const forest = parts.find(p => p.name === 'forest');
            if (forest) for (const [k, m] of forest.c.children.entries()) {
                if (!m.visible) continue;
                m.visible = false; frame(); const t = []; for (let i = 0; i < 5; i++) t.push(frame());
                row.alone['forest[' + k + '] ' + (m.geometry.instanceCount * m.geometry.index.count / 3) + ' tri'] = +(row.ms - stat(t).median).toFixed(2);
                m.visible = true;
            }
        }
        {   // geometry alone: everything drawn with one flat material
            const flat = new THREE.MeshBasicMaterial();
            const forest = parts.find(p => p.name === 'forest'), was = forest?.c.visible;
            if (forest) forest.c.visible = false;   // (its geometry is made in its own vertex shaders)
            W.scene.overrideMaterial = flat; frame(); const t = []; for (let i = 0; i < 5; i++) t.push(frame());
            row.flatGroundMs = stat(t).median; W.scene.overrideMaterial = null;
            if (forest) forest.c.visible = was;
        }
        frame();
        out.still.push(row);
        // fling: two turns at 37 degrees a frame
        const t = [];
        for (let i = 0; i < 20; i++) { cam.rotation.y += 37 * Math.PI / 180; t.push(frame()); }
        out.fling.push({ name: v.name, ...stat(t) });
    }
    // fly: across the map from the first view, the whole tick (--still: skipped)
    if (${!process.argv.includes('--still')}) {
        const v = place(views[0]);
        await settle();
        const speed = 250, dt = 1 / 60, dir = [Math.SQRT1_2, Math.SQRT1_2];
        let x = v.x, z = v.z; const y = (W.terrain.heightAt(x, z) ?? 0) + 80;
        const ft = [], tt = [], worst = [];
        for (let i = 0; i < 600; i++) {
            x += dir[0] * speed * dt * 4; z += dir[1] * speed * dt * 4;   // (4 frames' travel a step: 10 km in 600 frames)
            const a = performance.now();
            W.player.teleport(x, y, z); cam.rotation.set(-0.15, -2.36 + 0.5 * Math.sin(i / 23), 0);
            W.tick(dt);
            const b = performance.now();
            const f = frame();
            tt.push(b - a); ft.push(b - a + f);
            if (b - a + f > 25) worst.push({ i, ms: +(b - a + f).toFixed(1), tick: +(b - a).toFixed(1), programs: R.info.programs.length, geometries: R.info.memory.geometries, ...W.terrain.stats });
            await new Promise(r => setTimeout(r, 0));   // let downloads land
        }
        out.fly = { frame: stat(ft), tick: stat(tt), slow: worst };
    }
    out.memory = performance.memory ? Math.round(performance.memory.usedJSHeapSize / 1e6) + ' MB JS heap' : null;
    return out;
})()`);
result.loadSeconds = loadSeconds; result.forestSeconds = forestSeconds;
result.mode = soft ? 'software' : 'gpu';
if (arg('--out')) writeFileSync(arg('--out'), JSON.stringify(result, null, 1));
console.log(`${result.mode}: ${result.renderer}  ${result.size.join('x')}  first frame ${loadSeconds.toFixed(1)} s, forest ${forestSeconds.toFixed(1)} s  ${result.memory ?? ''}`);
console.log('terrain', JSON.stringify(result.terrain), 'forest', JSON.stringify(result.forest));
for (const r of result.still) {
    console.log(`\n${r.name}: ${r.ms} ms  (${(1000 / r.ms).toFixed(0)} fps)  ${(r.triangles / 1e6).toFixed(2)} M triangles, ${r.calls} calls; ground geometry alone ${r.flatGroundMs} ms`);
    if (r.ground.byLevel) console.log(`   ground: ${r.ground.cells} cells, ${(r.ground.triangles / 1e3).toFixed(0)} k triangles chosen; by level ${r.ground.byLevel.map(n => (n / 1e3).toFixed(0)).join(' ')} k; ${r.ground.loadedMB} MB loaded`);
    console.log('   part costs (ms): ' + Object.entries(r.without).map(([k, v]) => `${k} ${v}`).join(' | '));
    console.log('   forest layers (ms): ' + Object.entries(r.alone).map(([k, v]) => `${k}: ${v}`).join(' | '));
}
console.log('\nfling (ms/frame):'); for (const r of result.fling) console.log(`   ${r.name}: median ${r.median}  p95 ${r.p95}  worst ${r.worst}`);
if (result.fly) console.log(`fly: frame median ${result.fly.frame.median}  p95 ${result.fly.frame.p95}  worst ${result.fly.frame.worst} | tick median ${result.fly.tick.median}  p95 ${result.fly.tick.p95}  worst ${result.fly.tick.worst}`);
for (const w of (result.fly?.slow ?? []).sort((a, b) => b.ms - a.ms).slice(0, 4)) console.log('   slow frame', JSON.stringify(w));
ws.close(); chrome.kill();
