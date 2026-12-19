// Times and photographs suite.html in headless Chrome: node suite-bench.mjs <outDir> <gpu|cpu> <query>...
// each query (e.g. "kind=laurel&leaves=spray") is drawn with &bench=40; prints the median frame time; saves <name>.png
import { spawn } from 'node:child_process';
import fs from 'node:fs';
const [out, how, ...queries] = process.argv.slice(2);
const port = +(process.env.CHROME_PORT || 8811), base = `http://127.0.0.1:${process.env.ISLAND_PORT || 8131}/suite.html`;
const size = (process.env.SIZE || '1000,1000');
const chrome = spawn(process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe', ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${out}/prof-${how}`,
    `--window-size=${size}`, '--hide-scrollbars', ...(how === 'gpu' ? ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'] : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--disable-gpu']), 'about:blank'], { stdio: 'ignore' });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let tab;
for (let i = 0; i < 50 && !tab; i++) { await sleep(300); try { tab = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((t) => t.type === 'page'); } catch {} }
const ws = new WebSocket(tab.webSocketDebuggerUrl); await new Promise((r) => { ws.onopen = r; });
let id = 0; const wait = new Map();
ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id && wait.has(m.id)) { wait.get(m.id)(m.result); wait.delete(m.id); } };
const send = (method, params = {}) => new Promise((r) => { wait.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
for (const q of queries) {
    await send('Page.navigate', { url: `${base}?${q}&bench=${process.env.FRAMES || 40}` });
    let b = null;
    for (let i = 0; i < 600 && !b; i++) { await sleep(500); const r = await send('Runtime.evaluate', { expression: 'JSON.stringify(window.__bench || null)', returnByValue: true }); b = r && r.result && JSON.parse(r.result.value || 'null'); }
    const name = q.replace(/[&=]/g, '-');
    const shot = await send('Page.captureScreenshot', { format: 'png' });
    fs.writeFileSync(`${out}/${name}-${how}.png`, Buffer.from(shot.data, 'base64'));
    console.log(JSON.stringify({ how, q, ms: b && +b.median.toFixed(2), best: b && +b.best.toFixed(2), triangles: b && b.triangles, renderer: b && b.renderer.slice(0, 60) }));
}
ws.close(); chrome.kill();
