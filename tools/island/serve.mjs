#!/usr/bin/env node
// A local static server for the site: node tools/island/serve.mjs [--port 8123]
// Serves the repository root with no caching, so a fresh bake shows on reload.
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const repo = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const i = process.argv.indexOf('--port');
const port = Number(i >= 0 ? process.argv[i + 1] : process.env.ISLAND_PORT || 8123);
const host = '127.0.0.1';
const mime = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
  '.json': 'application/json', '.css': 'text/css; charset=utf-8', '.png': 'image/png', '.jpg': 'image/jpeg',
  '.md': 'text/markdown; charset=utf-8', '.svg': 'image/svg+xml',
};

function resolve(url) {
  let raw;
  try { raw = decodeURIComponent(String(url || '/').split('?')[0]); } catch { return null; }
  if (raw.includes('\0')) return null;
  const file = path.resolve(repo, raw === '/' ? 'index.html' : raw.replace(/^\/+/, ''));
  return file === repo || file.startsWith(repo + path.sep) ? file : null;
}

http.createServer((req, res) => {
  let file = resolve(req.url);
  if (!file) { res.writeHead(403); return res.end('forbidden'); }
  try {
    if (fs.statSync(file).isDirectory()) file = path.join(file, 'index.html');
    fs.statSync(file);
    res.writeHead(200, { 'Content-Type': mime[path.extname(file).toLowerCase()] || 'application/octet-stream', 'Cache-Control': 'no-store' });
    fs.createReadStream(file).pipe(res);
  } catch {
    res.writeHead(404); res.end('not found');
  }
}).listen(port, host, () => console.log(`serving ${repo} at http://${host}:${port}/`));
