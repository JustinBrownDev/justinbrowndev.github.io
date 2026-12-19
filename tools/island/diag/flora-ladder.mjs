// The ladder at the picture's size (ladder.html): node flora-ladder.mjs <outDir> [query ...]
// each query (e.g. "kind=pine&seed=142") is opened in headless Chrome with the graphics card; prints its table
// (rows: the tree's height in pixels; columns: triangle budgets; each figure the picture's distance from the
// reference's as a multiple of the floor) and saves <query>.png. Server on $ISLAND_PORT (default 8131).
import { spawn } from 'node:child_process';
import fs from 'node:fs';
const [out, ...queries] = process.argv.slice(2);
const port = +(process.env.CHROME_PORT || 8813), base = `http://127.0.0.1:${process.env.ISLAND_PORT || 8131}/ladder.html`;
fs.mkdirSync(out, { recursive: true });
const chrome = spawn(process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe', ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${out}/prof-ladder`,
    '--window-size=1600,1400', '--hide-scrollbars', '--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', 'about:blank'], { stdio: 'ignore' });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let tab;
for (let i = 0; i < 50 && !tab; i++) { await sleep(300); try { tab = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((t) => t.type === 'page'); } catch {} }
const ws = new WebSocket(tab.webSocketDebuggerUrl); await new Promise((r) => { ws.onopen = r; });
let id = 0; const wait = new Map();
ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id && wait.has(m.id)) { wait.get(m.id)(m.result); wait.delete(m.id); }
    if (m.method === 'Runtime.exceptionThrown') console.log('[page error]', m.params.exceptionDetails.exception?.description ?? m.params.exceptionDetails.text); };
const send = (method, params = {}) => new Promise((r) => { wait.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
await send('Runtime.enable');
for (const q of queries) {
    await send('Page.navigate', { url: `${base}?${q}` });
    let b = null;
    for (let i = 0; i < 600 && !b; i++) { await sleep(500); const r = await send('Runtime.evaluate', { expression: 'JSON.stringify(window.__match || null)', returnByValue: true }); b = r && r.result && JSON.parse(r.result.value || 'null'); }
    if (!b) { console.log('no result for', q); continue; }
    const size = await send('Runtime.evaluate', { expression: 'JSON.stringify([document.getElementById("sheet").width, document.getElementById("sheet").height])', returnByValue: true });
    const [w, h] = JSON.parse(size.result.value);
    await send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: false });
    await sleep(300);
    const shot = await send('Page.captureScreenshot', { format: 'png', clip: { x: 0, y: 0, width: w, height: h, scale: 1 } });
    fs.writeFileSync(`${out}/${q.replace(/[&=,]/g, '-')}.png`, Buffer.from(shot.data, 'base64'));
    console.log(`${b.kind} ${b.n > 1 ? `stand ${b.n} x ${b.n}` : `seed ${b.seed}`}, ${b.height.toFixed(1)} m, ${q}   (off by, 0..255; brightness as a share of the truth's)`);
    console.log('   px      m ' + b.budgets.map((t) => String(t).padStart(10)).join(''));
    b.sizes.forEach((p, r) => console.log(String(p).padStart(5) + String(b.meters[r]).padStart(7) + ' ' + b.rms[r].map((v, k) => `${v.toFixed(0)} ${b.light[r][k].toFixed(2)}`.padStart(10)).join('')));
    // (COVER=1: the share of the picture the tree hides and its mean light where it shows, each over the truth's)
    if (process.env.COVER && b.cover) { console.log('   cover, tone'); b.sizes.forEach((p, r) => console.log(String(p).padStart(5) + String(b.meters[r]).padStart(7) + ' ' + b.cover[r].map((v, k) => `${v.toFixed(2)} ${b.tone[r][k].toFixed(2)}`.padStart(10)).join(''))); }
}
ws.close(); chrome.kill();
