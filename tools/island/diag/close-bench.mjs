// The close trees in the island itself: node close-bench.mjs <outDir> <gpu|cpu> [query ...]
// For each query (e.g. "close=0", "close=2", "close=2&closeTris=90000"; "quality=0" etc. may be added) the page
// is opened, the viewer set on the ground at each view, the close trees waited for, and frames timed with each
// frame finished before the clock stops (a 1 px read-back). Prints median ms, triangles, the close trees drawn;
// saves <view>-<query>-<how>.png. Server on $ISLAND_PORT (default 8131); SIZE=960,540; VIEWS=file.json
// ([{ name, x, z, yaw, pitch, above }]).
import { spawn } from 'node:child_process';
import fs from 'node:fs';
const [out, how, ...queries] = process.argv.slice(2);
const port = +(process.env.CHROME_PORT || 8812), base = `http://127.0.0.1:${process.env.ISLAND_PORT || 8131}/`;
const [W, H] = (process.env.SIZE || '960,540').split(',').map(Number);
const views = process.env.VIEWS ? JSON.parse(fs.readFileSync(process.env.VIEWS, 'utf8')) : [
    // (the middles of the bake's largest stands of each kind, full-g3: tools read from eco-trees.png / eco-cover.png)
    { name: 'laurel', x: 46770, z: 70620, yaw: 0.6, pitch: 0.25 },
    { name: 'pine', x: 57720, z: 55470, yaw: 0.6, pitch: 0.25 },
    { name: 'heath', x: 69030, z: 45900, yaw: 0.6, pitch: 0.1 },
    { name: 'olive', x: 53820, z: 60780, yaw: 0.6, pitch: 0.2 },
    { name: 'mangrove', x: 62520, z: 33030, yaw: 0.6, pitch: 0.15 },
    { name: 'spawn', spawn: true, pitch: 0.1 },
];
fs.mkdirSync(out, { recursive: true });
const chrome = spawn(process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe', ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${out}/prof-${how}`,
    `--window-size=${W},${H}`, '--hide-scrollbars', '--disable-gpu-vsync', '--disable-frame-rate-limit',
    ...(how === 'gpu' ? ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'] : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader']), 'about:blank'], { stdio: 'ignore' });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let tab;
for (let i = 0; i < 50 && !tab; i++) { await sleep(300); try { tab = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((t) => t.type === 'page'); } catch {} }
const ws = new WebSocket(tab.webSocketDebuggerUrl); await new Promise((r) => { ws.onopen = r; });
let id = 0; const wait = new Map();
ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id && wait.has(m.id)) { wait.get(m.id)(m); wait.delete(m.id); }
    if (m.method === 'Runtime.exceptionThrown') console.log('[page error]', m.params.exceptionDetails.exception?.description ?? m.params.exceptionDetails.text);
    if (m.method === 'Runtime.consoleAPICalled' && (m.params.type === 'error' || m.params.type === 'warning')) console.log('[page ' + m.params.type + ']', m.params.args.map((a) => a.value ?? a.description ?? '').join(' ').slice(0, 400)); };
const send = (method, params = {}) => new Promise((r) => { wait.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
const ev = async (expression) => { const r = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }); if (r.result.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails).slice(0, 600)); return r.result.result.value; };
await send('Runtime.enable');
await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
for (const q of queries) {
    await send('Page.navigate', { url: `${base}?${q}` });
    for (let i = 0; i < 900; i++) { await sleep(500); try { if (await ev('!!(window.__world && window.__world.forest && window.__world.forest.stand)')) break; } catch {} }
    for (const v of views) {
        const r = await ev(`(async () => {
            const W = window.__world, R = W.renderer, gl = R.getContext(), cam = W.camera; let v = ${JSON.stringify(v)};
            R.setAnimationLoop(null);
            if (v.spawn) { const s = W.terrain.manifest.spawn; v = { ...v, x: s.lookout[0], z: s.lookout[1], yaw: Math.atan2(-(s.lookAt[0] - s.lookout[0]), -(s.lookAt[1] - s.lookout[1])) }; }
            const px = new Uint8Array(4), sleep = (ms) => new Promise((r) => setTimeout(r, ms));
            const frame = () => { const t = performance.now(); W.forest.update(cam); R.render(W.scene, cam); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); return performance.now() - t; };
            W.player.setFlying(true);
            const set = () => { W.player.teleport(v.x, (W.terrain.heightAt(v.x, v.z) ?? 0) + (v.above ?? 1.7), v.z); cam.rotation.set(v.pitch ?? 0, v.yaw ?? 0, 0, 'YXZ'); W.tick(0.016); };
            for (let i = 0; i < 400; i++) { set(); await sleep(25); if (i > 4 && (W.terrain.settled ?? true)) break; }
            set();
            const want = W.forest.stand.stats.close;
            let worst = 0;
            for (let i = 0; i < 200; i++) { worst = Math.max(worst, frame()); await sleep(50); const c = W.forest.stand.stats.close; if (i > 6 && c.trees >= c.wanted) break; }
            if (W.forest.woods) for (let i = 0; i < 1200; i++) { frame(); await sleep(100); const g = [W.forest.woods, ...Object.values(W.forest.layerWoods || {})].map((w) => w.stats); if (g.every((g) => g.grown.every((n) => n >= g.of))) break; }   // (the woods' trees grown, and the other layers' plants)
            for (let i = 0; i < 5; i++) frame();
            const t = []; for (let i = 0; i < ${+(process.env.FRAMES || 25)}; i++) t.push(frame());
            t.sort((a, b) => a - b);
            const turn = []; const yaw0 = cam.rotation.y; for (let i = 0; i < 20; i++) { cam.rotation.y += 37 * Math.PI / 180; turn.push(frame()); } cam.rotation.y = yaw0; turn.sort((a, b) => a - b); frame();
            // what each part of the forest costs: the frame again with it hidden
            const med = (n) => { const a = []; for (let i = 0; i < n; i++) a.push(frame()); a.sort((x, y) => x - y); return a[a.length >> 1]; };
            const hide = (list) => { const was = list.map((m) => m.visible); list.forEach((m) => { m.visible = false; }); R.render(W.scene, cam); const ms = med(5); list.forEach((m, i) => { m.visible = was[i]; }); return +ms.toFixed(1); };
            const standMeshes = W.forest.stand.meshes; const closeMeshes = W.forest.group.children.filter((m) => m.userData.close);
            // LAYERS=1: every drawn child of the forest alone hidden in turn (the stand's meshes as one)
            const layers = ${process.env.LAYERS ? 'true' : 'false'} ? W.forest.group.children.filter((m) => m.visible && !standMeshes.includes(m)).map((m, k) => ({ k, key: m.material.customProgramCacheKey ? m.material.customProgramCacheKey() : m.material.type, tris: Math.round((m.geometry.instanceCount ?? 1) * (m.geometry.index ? m.geometry.index.count : m.geometry.attributes.position.count) / 3), saves: 0, m })) : [];
            const full = med(3);
            for (const l of layers) { l.saves = +(full - hide([l.m])).toFixed(1); delete l.m; }
            const parts = { layers, noStandTrees: hide(standMeshes), noCloseTrees: closeMeshes.length ? hide(closeMeshes) : null, noForest: hide([W.forest.group]) };
            frame();
            const dbg = gl.getExtension('WEBGL_debug_renderer_info');
            return { ms: +t[t.length >> 1].toFixed(1), best: +t[0].toFixed(1), turning: +turn[10].toFixed(1), turnWorst: +turn[19].toFixed(1), whileGrowing: +worst.toFixed(1), triangles: R.info.render.triangles, calls: R.info.render.calls, parts,
                close: W.forest.stand.stats.close, standTrees: W.forest.stand.stats.trees, woods: W.forest.woods ? W.forest.woods.stats : null, layers: Object.fromEntries(Object.entries(W.forest.layerWoods || {}).map(([k, w]) => [k, { ...w.stats, lod: w.lod.map((v) => Math.round(v * 10) / 10) }])), groundLod: W.terrain.uniforms.lodGroundL ? [W.terrain.uniforms.lodTrees.value.toArray(), W.terrain.uniforms.lodShrubs.value.toArray(), W.terrain.uniforms.lodGroundL.value.toArray()] : null, quality: W.budget.name, size: [gl.drawingBufferWidth, gl.drawingBufferHeight], renderer: (dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : '?').slice(0, 40) };
        })()`);
        const shot = await send('Page.captureScreenshot', { format: 'png' });
        fs.writeFileSync(`${out}/${v.name}-${q.replace(/[&=]/g, '-')}-${how}.png`, Buffer.from(shot.result.data, 'base64'));
        console.log(JSON.stringify({ how, q, view: v.name, ...r }));
    }
}
ws.close(); chrome.kill();
