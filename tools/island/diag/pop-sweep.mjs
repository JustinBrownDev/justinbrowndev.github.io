// The steps between levels of detail, measured in the island's page: node pop-sweep.mjs <outDir> [query ...]
// The view is held still and the picture's fineness turned (forest.setDetail(k): as if the picture were k times
// finer, so every plant steps down its ladder k times further off and the ground's colour moves with them). With the
// viewer still nothing else changes, so whatever differs between two pictures a small step of k apart is a step
// between levels: a plant that changed its triangles, a plant that ended, the ground's colour coming in.
// For each view and query it prints:
//   null     the same k twice: what the page changes by itself (should be 0)
//   step     the mean change of a pixel over one step of k (0..255, the largest of its three colours), averaged over the sweep
//   worst    the largest such mean of any one step, and its k
//   hard     pixels that change by more than 32 in one step: their share of the picture in a step, averaged (per mille), and the worst step's
//   pops     the picture in blocks of 8 x 8 pixels: blocks whose mean changes by more than 12 in one step (a whole plant
//            changing at once; a plant changing over several steps, on a share of its pixels at a time, stays under
//            it): their share of the picture in a step, averaged (per mille), and the worst step's
//   p999     the change of the block that changes more than 999 in 1000 do, in a step: averaged, and the worst step's
//   drift    the picture in 16 x 9 tiles: a tile's mean light (linear) over the sweep, (highest - lowest) / mean; the
//            middle tile's, the 90th percentile's, the worst (a layer whose colour matches the ground it hands over to
//            does not move a tile's mean; tiles that are all sky do not move at all)
//   tone     the mean light of the picture's lower two thirds at the lowest k over that at the highest (1: the far
//            picture, all ground colour, is as light as the near one, all plants)
// and saves <view>-<query>-lo/mid/hi.png (the lowest k, 1, the highest) and -pop.png (where the picture changed,
// summed over the sweep). Server on $ISLAND_PORT (default 8131); SIZE=1600,900; VIEWS=file.json (default
// pop-views.json beside this file: [{ name, x, z, yaw, pitch, above }]); SWEEP=0.4,1.6,1.04 (from, to, the step's factor);
// ONLY=name,name (those views).
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const [out, ...queries] = process.argv.slice(2);
if (!queries.length) queries.push('');
const port = +(process.env.CHROME_PORT || 8814), base = `http://127.0.0.1:${process.env.ISLAND_PORT || 8131}/`;
const [W, H] = (process.env.SIZE || '1600,900').split(',').map(Number);
const [k0, k1, kf] = (process.env.SWEEP || '0.4,1.6,1.04').split(',').map(Number);
let views = JSON.parse(fs.readFileSync(process.env.VIEWS || path.join(path.dirname(fileURLToPath(import.meta.url)), 'pop-views.json'), 'utf8'));
if (process.env.ONLY) views = views.filter((v) => process.env.ONLY.split(',').includes(v.name));
fs.mkdirSync(out, { recursive: true });
const chrome = spawn(process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe', ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${out}/prof`,
    `--window-size=${W},${H}`, '--hide-scrollbars', '--disable-gpu-vsync', '--disable-frame-rate-limit', '--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', 'about:blank'], { stdio: 'ignore' });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let tab;
for (let i = 0; i < 50 && !tab; i++) { await sleep(300); try { tab = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((t) => t.type === 'page'); } catch {} }
const ws = new WebSocket(tab.webSocketDebuggerUrl); await new Promise((r) => { ws.onopen = r; });
let id = 0; const wait = new Map();
ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id && wait.has(m.id)) { wait.get(m.id)(m); wait.delete(m.id); }
    if (m.method === 'Runtime.exceptionThrown') console.log('[page error]', m.params.exceptionDetails.exception?.description ?? m.params.exceptionDetails.text);
    if (m.method === 'Runtime.consoleAPICalled' && (m.params.type === 'error' || m.params.type === 'warning')) console.log('[page ' + m.params.type + ']', m.params.args.map((a) => a.value ?? a.description ?? '').join(' ').slice(0, 400)); };
const send = (method, params = {}) => new Promise((r) => { wait.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
const ev = async (expression) => { const r = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }); if (r.result.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails).slice(0, 900)); return r.result.result.value; };
await send('Runtime.enable');
await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
const save = (name, url) => fs.writeFileSync(`${out}/${name}`, Buffer.from(url.split(',')[1], 'base64'));
for (const q of queries) {
    await send('Page.navigate', { url: `${base}?quality=4&${q}` });
    for (let i = 0; i < 900; i++) { await sleep(500); try { if (await ev('!!(window.__world && window.__world.forest && window.__world.forest.stand)')) break; } catch {} }
    for (const v of views) {
        const r = await ev(`(async () => {
            const W = window.__world, R = W.renderer, gl = R.getContext(), cam = W.camera, v = ${JSON.stringify(v)};
            R.setAnimationLoop(null);
            const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
            const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight, n = w * h;
            let a = new Uint8Array(n * 4), b = new Uint8Array(n * 4);
            const frame = () => { W.forest.update(cam); R.render(W.scene, cam); };
            const read = (to) => { frame(); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, to); };
            W.player.setFlying(true);
            W.forest.setDetail(1);
            const set = () => { W.player.teleport(v.x, (W.terrain.heightAt(v.x, v.z) ?? 0) + (v.above ?? 1.7), v.z); cam.rotation.set(v.pitch ?? 0, v.yaw ?? 0, 0, 'YXZ'); W.tick(0.016); };
            for (let i = 0; i < 400; i++) { set(); await sleep(25); if (i > 4 && (W.terrain.settled ?? true)) break; }
            set();
            for (let i = 0; i < 200; i++) { frame(); await sleep(50); const c = W.forest.stand.stats.close; if (i > 6 && c.trees >= c.wanted) break; }
            if (W.forest.woods) for (let i = 0; i < 1200; i++) { frame(); await sleep(100); const g = [W.forest.woods, ...Object.values(W.forest.layerWoods || {})].map((w) => w.stats); if (g.every((g) => g.grown.every((n) => n >= g.of))) break; }
            const shot = () => R.domElement.toDataURL('image/png');
            const lin = new Float32Array(256); for (let i = 0; i < 256; i++) lin[i] = Math.pow(i / 255, 2.2);
            const TX = 16, TY = 9, tiles = () => { const t = new Float64Array(TX * TY); for (let y = 0; y < h; y++) { const ty = Math.min(TY - 1, (y * TY / h) | 0); for (let x = 0; x < w; x++) { const o = (y * w + x) * 4; t[ty * TX + Math.min(TX - 1, (x * TX / w) | 0)] += 0.2126 * lin[a[o]] + 0.7152 * lin[a[o + 1]] + 0.0722 * lin[a[o + 2]]; } } return t; };
            const diff = (heat) => { let s = 0, hard = 0; for (let i = 0; i < n; i++) { const o = i * 4, d = Math.max(Math.abs(a[o] - b[o]), Math.abs(a[o + 1] - b[o + 1]), Math.abs(a[o + 2] - b[o + 2])); s += d; if (d > 32) hard++; if (heat) heat[i] += d; } return [s / n, hard / n]; };
            // the picture in blocks of 8 x 8 pixels (a plant drawn on a share of its pixels shows there as that share)
            const BW = w >> 3, BH = h >> 3, blocks = (src) => { const t = new Float32Array(BW * BH * 3); for (let y = 0; y < BH * 8; y++) for (let x = 0; x < BW * 8; x++) { const o = (y * w + x) * 4, q = ((y >> 3) * BW + (x >> 3)) * 3; t[q] += src[o]; t[q + 1] += src[o + 1]; t[q + 2] += src[o + 2]; } return t; };
            const blockDiff = (p, q) => { let pops = 0; const d = new Float32Array(BW * BH); for (let i = 0; i < BW * BH; i++) { d[i] = Math.max(Math.abs(p[i * 3] - q[i * 3]), Math.abs(p[i * 3 + 1] - q[i * 3 + 1]), Math.abs(p[i * 3 + 2] - q[i * 3 + 2])) / 64; if (d[i] > 12) pops++; } d.sort(); return [pops / d.length, d[Math.floor(d.length * 0.999)]]; };
            // (a close tree comes and goes over a time of its own, stand.js close.fade: waited out, so a step shows the levels alone)
            const at = async (k) => { W.forest.setDetail(k); frame(); for (let i = 0; i < 100; i++) { const c = W.forest.stand.stats.close; if (c.trees >= c.wanted && !c.fading) break; await sleep(40); frame(); } frame(); };
            const shots = {};
            await at(1); read(b); read(a); const nul = diff(null)[0]; shots.mid = shot();
            const heat = new Float32Array(n), steps = [], lo = [], hi = [];
            let k = ${k0}; await at(k); read(a); shots.lo = shot(); let ba = blocks(a), bb; const first = tiles(); let tmin = Float64Array.from(first), tmax = Float64Array.from(first), tsum = Float64Array.from(first), nk = 1, last = first;
            for (k *= ${kf}; k <= ${k1} * 1.0001; k *= ${kf}) {
                [a, b] = [b, a]; await at(k); read(a);
                const [m, hd] = diff(heat); bb = ba; ba = blocks(a); steps.push([+k.toFixed(3), m, hd, ...blockDiff(ba, bb)]);
                last = tiles(); for (let i = 0; i < last.length; i++) { tmin[i] = Math.min(tmin[i], last[i]); tmax[i] = Math.max(tmax[i], last[i]); tsum[i] += last[i]; } nk++;
            }
            shots.hi = shot();
            // (rows are read bottom up: the picture's lower two thirds are the first two thirds of the tiles)
            let L0 = 0, L1 = 0; for (let i = 0; i < TX * 6; i++) { L0 += first[i]; L1 += last[i]; }
            const drift = Array.from(tmin, (lo, i) => (tmax[i] - lo) / Math.max(tsum[i] / nk, 1e-9)).sort((x, y) => x - y);
            const cv = document.createElement('canvas'); cv.width = w; cv.height = h; const cx = cv.getContext('2d'), im = cx.createImageData(w, h);
            for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const s = Math.min(255, heat[(h - 1 - y) * w + x] * 1.5), o = (y * w + x) * 4; im.data[o] = s; im.data[o + 1] = s * 0.6; im.data[o + 2] = 255 - s; im.data[o + 3] = 255; }
            cx.putImageData(im, 0, 0); shots.pop = cv.toDataURL('image/png');
            W.forest.setDetail(1);
            const worst = steps.reduce((p, c) => c[1] > p[1] ? c : p), mean = (i) => steps.reduce((s, c) => s + c[i], 0) / steps.length;
            return { shots, row: { null: +nul.toFixed(3), step: +mean(1).toFixed(3), worst: [+worst[1].toFixed(3), worst[0]], hard: [+(mean(2) * 1000).toFixed(2), +(Math.max(...steps.map((c) => c[2])) * 1000).toFixed(2)],
                pops: [+(mean(3) * 1000).toFixed(2), +(Math.max(...steps.map((c) => c[3])) * 1000).toFixed(2)], p999: [+mean(4).toFixed(1), +Math.max(...steps.map((c) => c[4])).toFixed(1)],
                drift: [drift[drift.length >> 1], drift[Math.floor(drift.length * 0.9)], drift[drift.length - 1]].map((x) => +x.toFixed(3)), tone: +(L0 / L1).toFixed(3) }, steps: steps.map((c) => [c[0], +c[1].toFixed(2)]) };
        })()`);
        const tag = `${v.name}-${q.replace(/[&=]/g, '-') || 'page'}`;
        for (const [k, url] of Object.entries(r.shots)) save(`${tag}-${k}.png`, url);
        console.log(JSON.stringify({ q, view: v.name, ...r.row }));
        if (process.env.STEPS) console.log('  ' + r.steps.map((c) => c.join(':')).join(' '));
    }
}
ws.close(); chrome.kill();
