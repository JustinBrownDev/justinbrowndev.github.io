// The ground in levels of detail: which cells of which level are drawn, and their
// loading. (What the levels are and how they are made: tools/island/build-lod.py.)
//
// The island's surface exists at several levels: level 0 is the baked mesh, each level
// above it the same surface simplified to a looser tolerance, in square cells twice as wide.
// A cell of level L covers the same ground as four cells of level L - 1. Every frame, from the
// coarsest level down: a cell whose tolerance would show as more than `pixelError` pixels at
// its distance is replaced by its four finer cells, if they are loaded; otherwise it is drawn
// itself. So the triangles in a frame are bounded wherever the viewer stands (the
// island at the horizon costs what a hillside underfoot costs), and coarser ground stands in
// for anything still on its way: nothing waits, nothing pops in from empty.
//
// Loading never blocks a frame: files are fetched and unpacked off the main thread (the
// browser's own streams), a cell's arrays are views on the file's bytes (nothing copied or
// computed here), and its buffers go to the GPU a little per frame (`uploadBytesPerFrame`)
// before it is first drawn.
import * as THREE from 'three';

export const GROUND_DEFAULTS = Object.freeze({
    pixelError: 2,              // a level is drawn where its tolerance is at most this many pixels on screen
    // The budget: no frame's ground holds more triangles than this. Where the ground around the viewer is rough
    // enough that pixelError would ask for more, the tolerance on screen is loosened until it fits (stats.strain:
    // how many times looser than pixelError, 1 when the budget isn't reached).
    maxTriangles: 300e3,
    hysteresis: 1.12,           // a cell once replaced by finer ones stays so out to this times that distance (no flicker at the line)
    prefetch: 1.5,              // finer cells are fetched once the viewer is within this times the distance where they are drawn
    maxRequests: 4,             // files in flight at once
    uploadBytesPerFrame: 1.2e6, // buffers sent to the GPU per frame, before a cell is first drawn (at least one cell)
    keepSeconds: 30,            // a file's cells are dropped this long after anything last wanted them
    canopyMeters: 45,           // the tallest stand (the canopy skin raises the ground by up to this: the cells' bounds allow for it)
});

async function inflate(buf) {
    const u = new Uint8Array(buf, 0, 2);
    if (u[0] !== 0x1f || u[1] !== 0x8b) return buf;
    return new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
}
const pad4 = (n) => (n + 3) & ~3;

// index: lod/index.json. materialFor(node): the material a cell is drawn with. group: where the meshes go.
export function createGround({ baseUrl, index, group, materialFor, renderer, overrides = {} }) {
    const cfg = { ...GROUND_DEFAULTS, ...overrides };
    const B = index.blockCells, NB = index.binsPerCell;
    const levels = index.levels.map((lv) => ({ L: lv.level, cell: lv.cellMeters, step: lv.stepMeters, tol: lv.toleranceMeters,
        skirt: lv.skirtMeters, cells: new Map(), refine: 0 }));
    const key = (i, j) => j * 65536 + i;
    const blocks = new Map();   // 'L/bx_bz' -> {id, L, state: idle | loading | ready, nodes, bytes, wanted (time), pinned, waiters}
    for (const [L, lv] of index.levels.entries()) {
        for (const [i, j, yMin, yMax, nt, lake] of lv.cells) {
            const c = levels[L].cell, id = `L${L}/${Math.floor(i / B)}_${Math.floor(j / B)}`;
            let block = blocks.get(id);
            if (!block) blocks.set(id, block = { id, L, state: 'idle', nodes: [], bytes: 0, wanted: 0, pinned: false, waiters: [] });
            const node = { L, i, j, x0: i * c, z0: j * c, x1: (i + 1) * c, z1: (j + 1) * c, yMin, yMax: yMax + cfg.canopyMeters, nt, lake: !!lake,
                block, mesh: null, warm: false, raw: null, children: [], refined: false, drawn: false };
            levels[L].cells.set(key(i, j), node);
            block.nodes.push(node);
        }
    }
    for (let L = 1; L < levels.length; L++) for (const node of levels[L].cells.values())
        for (let b = 0; b < 2; b++) for (let a = 0; a < 2; a++) {
            const ch = levels[L - 1].cells.get(key(2 * node.i + a, 2 * node.j + b));
            if (ch) node.children.push(ch);
        }
    const top = levels[levels.length - 1];
    const roots = [...top.cells.values()];

    // --- loading ---
    let inFlight = 0, bytesLoaded = 0;
    const warmQueue = [];   // nodes loaded, their buffers not yet on the GPU
    function parse(block, buf) {
        const dv = new DataView(buf);
        if (dv.getUint32(0, true) !== 0x334c5349) throw new Error(block.id + ': not ISL3');
        const L = dv.getUint32(4, true), count = dv.getUint32(8, true), lv = levels[L];
        let o = 12;
        for (let c = 0; c < count; c++) {
            const ci = dv.getInt32(o, true), cj = dv.getInt32(o + 4, true), y0 = dv.getFloat32(o + 8, true);
            const nv = dv.getUint32(o + 12, true), nt = dv.getUint32(o + 16, true), ntGround = dv.getUint32(o + 20, true), ib = dv.getUint32(o + 24, true);
            o += 28;
            const bins = new Uint16Array(buf, o, NB * NB); o += pad4(NB * NB * 2);
            const pos = new Uint16Array(buf, o, nv * 4); o += nv * 8;
            const nrm = new Int8Array(buf, o, nv * 3); o += pad4(nv * 3);
            const col = new Uint8Array(buf, o, nv * 3); o += pad4(nv * 3);
            const facet = new Uint8Array(buf, o, nv); o += pad4(nv);
            const surf = new Uint8Array(buf, o, nv * 4); o += nv * 4;
            const paint = new Uint8Array(buf, o, nv * 4); o += nv * 4;
            const idx = ib === 2 ? new Uint16Array(buf, o, nt * 3) : new Uint32Array(buf, o, nt * 3); o += pad4(nt * 3 * ib);
            const node = lv.cells.get(key(ci, cj));
            if (!node) continue;
            const g = new THREE.BufferGeometry();
            const pb = new THREE.InterleavedBuffer(pos, 4);
            g.setAttribute('position', new THREE.InterleavedBufferAttribute(pb, 3, 0, false));
            g.setAttribute('skirt', new THREE.InterleavedBufferAttribute(pb, 1, 3, false));
            g.setAttribute('normal', new THREE.BufferAttribute(nrm, 3, true));
            g.setAttribute('color', new THREE.BufferAttribute(col, 3, true));
            g.setAttribute('rockFacet', new THREE.BufferAttribute(facet, 1, true));
            g.setAttribute('surf', new THREE.BufferAttribute(surf, 4, true));
            g.setAttribute('paint', new THREE.BufferAttribute(paint, 4, true));
            g.setIndex(new THREE.BufferAttribute(idx, 1));
            const s = lv.step, half = 0.5 * lv.cell;
            g.boundingSphere = new THREE.Sphere(
                new THREE.Vector3(half / s, (0.5 * (node.yMin + node.yMax) - y0) / s, half / s),
                Math.hypot(half, half, 0.5 * (node.yMax - node.yMin) + lv.skirt) / s);
            const mesh = new THREE.Mesh(g, materialFor(node));
            mesh.matrixAutoUpdate = false;
            mesh.matrix.set(s, 0, 0, node.x0, 0, s, 0, y0, 0, 0, s, node.z0, 0, 0, 0, 1);
            mesh.matrixWorld.copy(mesh.matrix);
            mesh.matrixWorldAutoUpdate = false;
            mesh.visible = false;
            mesh.userData.water = false;
            mesh.userData.node = node;
            group.add(mesh);
            node.mesh = mesh;
            node.raw = { pos, idx, bins, surf, y0, ntGround, offsets: null, bytes: nv * 23 + nt * 3 * ib };
            node.warm = false;
            warmQueue.push(node);
        }
    }
    function request(block) {
        if (block.state !== 'idle') return;
        block.state = 'loading';
        inFlight++;
        fetch(`${baseUrl}lod/${block.id}.bin.gz?b=${index.build}`)
            .then(r => { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); })
            .then(inflate)
            .then(buf => { parse(block, buf); block.bytes = buf.byteLength; bytesLoaded += buf.byteLength; block.state = 'ready'; })
            .catch(err => { console.warn('[ground] file failed', block.id, err); block.state = 'failed'; setTimeout(() => { if (block.state === 'failed') block.state = 'idle'; }, 4000); })
            .finally(() => { inFlight--; for (const w of block.waiters.splice(0)) w(); });
    }
    const loaded = (block) => block.state === 'ready' ? Promise.resolve() : new Promise(res => { block.waiters.push(res); request(block); });
    function drop(block) {
        for (const n of block.nodes) {
            if (!n.mesh) continue;
            group.remove(n.mesh);
            n.mesh.geometry.dispose();
            n.mesh = null; n.raw = null; n.warm = false; n.drawn = false;
        }
        bytesLoaded -= block.bytes;
        block.bytes = 0;
        block.state = 'idle';
    }

    // A cell's buffers reach the GPU when it is first drawn; here that happens ahead of time, a little per
    // frame, into a one-pixel target (so no frame ever carries a whole region's upload).
    const warmTarget = new THREE.WebGLRenderTarget(1, 1, { depthBuffer: false });
    const warmScene = new THREE.Scene(), warmCam = new THREE.Camera();
    const warmMat = new THREE.MeshBasicMaterial({ colorWrite: false, depthTest: false, depthWrite: false });
    const warmMesh = new THREE.Mesh(new THREE.BufferGeometry(), warmMat);
    warmMesh.frustumCulled = false;
    warmScene.add(warmMesh);
    function warm(all = false) {
        if (!warmQueue.length || !renderer) { for (const n of warmQueue.splice(0)) n.warm = true; return; }
        const prev = renderer.getRenderTarget();
        renderer.setRenderTarget(warmTarget);
        let bytes = 0;
        while (warmQueue.length && (all || bytes === 0 || bytes + warmQueue[0].raw?.bytes <= cfg.uploadBytesPerFrame)) {
            const n = warmQueue.shift();
            if (!n.mesh) continue;   // dropped meanwhile
            warmMesh.geometry = n.mesh.geometry;
            renderer.render(warmScene, warmCam);
            bytes += n.raw.bytes;
            n.warm = true;
        }
        renderer.setRenderTarget(prev);
    }

    // --- which cells are drawn ---
    const eye = new THREE.Vector3();
    let now = 0, drawn = [], wanted = [], strain = 1, stats = { cells: 0, triangles: 0, byLevel: [], strain: 1 };
    const dist = (n) => Math.hypot(Math.max(n.x0 - eye.x, 0, eye.x - n.x1), Math.max(n.yMin - eye.y, 0, eye.y - n.yMax), Math.max(n.z0 - eye.z, 0, eye.z - n.z1));
    function want(block, urgency) {
        block.wanted = now;
        if (block.state === 'idle') wanted.push([urgency, block]);
    }
    function visit(n, out) {
        const lv = levels[n.L];
        if (n.L > 0 && n.children.length) {
            const d = dist(n), r = lv.refine * (n.refined ? cfg.hysteresis : 1);
            if (d < lv.refine * cfg.prefetch) want(n.children[0].block, d / lv.refine);
            if (d < r) {
                let ok = true;
                for (const c of n.children) if (!c.mesh || !c.warm) { ok = false; break; }
                if (ok) { n.refined = true; for (const c of n.children) visit(c, out); return; }
            } else n.refined = false;
        }
        n.block.wanted = now;
        if (n.mesh) out.push(n);
    }
    // eye: the viewer; radPerPixel: the angle one pixel of the picture spans
    function update(eyePosition, radPerPixel, seconds) {
        now = seconds;
        eye.copy(eyePosition);
        for (const lv of levels) lv.refine = lv.tol / (cfg.pixelError * strain * radPerPixel);
        warm();
        wanted = [];
        const out = [];
        for (const r of roots) visit(r, out);
        for (const n of drawn) n.drawn = false;
        for (const n of out) n.drawn = true;
        for (const n of drawn) if (!n.drawn && n.mesh) n.mesh.visible = false;
        let tris = 0;
        const by = levels.map(() => 0);
        for (const n of out) { n.mesh.visible = true; const m = materialFor(n); if (n.mesh.material !== m) n.mesh.material = m; tris += n.nt; by[n.L] += n.nt; }
        drawn = out;
        stats = { cells: out.length, triangles: tris, byLevel: by, strain: +strain.toFixed(2) };
        // hold the budget: a little looser each frame while over it, back toward pixelError once well under
        if (tris > cfg.maxTriangles) strain *= Math.min(1.25, Math.sqrt(tris / cfg.maxTriangles));
        else if (strain > 1 && tris < 0.8 * cfg.maxTriangles) strain = Math.max(1, strain * 0.985);
        wanted.sort((a, b) => a[0] - b[0]);
        for (const [, block] of wanted) { if (inFlight >= cfg.maxRequests) break; request(block); }
        // drop what nothing has wanted for a while
        for (const block of blocks.values())
            if (block.state === 'ready' && !block.pinned && now - block.wanted > cfg.keepSeconds) drop(block);
    }

    // --- the ground under a point ---
    function offsetsOf(raw) {
        if (raw.offsets) return raw.offsets;
        const o = new Uint32Array(NB * NB + 1);
        for (let k = 0; k < NB * NB; k++) o[k + 1] = o[k] + raw.bins[k];
        return (raw.offsets = o);
    }
    // the finest loaded cell over (x, z), or null
    function cellAt(x, z, from = 0) {
        for (let L = from; L < levels.length; L++) {
            const c = levels[L].cell, n = levels[L].cells.get(key(Math.floor(x / c), Math.floor(z / c)));
            if (n && n.mesh) return n;
        }
        return null;
    }
    // The highest ground over (x, z) in the finest loaded cell: {y, node, a, b, e (the triangle's points), u, v} or null
    function topAt(x, z) {
        if (!(x >= 0 && z >= 0)) return null;
        const n = cellAt(x, z);
        if (!n) return null;
        const lv = levels[n.L], raw = n.raw, s = lv.step, pos = raw.pos, idx = raw.idx, off = offsetsOf(raw);
        const lx = (x - n.x0) / s, lz = (z - n.z0) / s;   // in the cell's steps
        const bs = lv.cell / NB, bi = Math.min(NB - 1, Math.floor((x - n.x0) / bs)), bj = Math.min(NB - 1, Math.floor((z - n.z0) / bs));
        let best = null;
        const scan = (t0, t1) => {
            for (let t = t0; t < t1; t++) {
                const a = idx[3 * t] * 4, b = idx[3 * t + 1] * 4, e = idx[3 * t + 2] * 4;
                const ax = pos[a], az = pos[a + 2], bx = pos[b], bz = pos[b + 2], ex = pos[e], ez = pos[e + 2];
                const d = (bz - ez) * (ax - ex) + (ex - bx) * (az - ez);
                if (d === 0) continue;
                const u = ((bz - ez) * (lx - ex) + (ex - bx) * (lz - ez)) / d;
                const v = ((ez - az) * (lx - ex) + (ax - ex) * (lz - ez)) / d;
                if (u < -1e-6 || v < -1e-6 || u + v > 1 + 1e-6) continue;
                const y = u * pos[a + 1] + v * pos[b + 1] + (1 - u - v) * pos[e + 1];
                if (best === null || y > best.y) best = { y, node: n, u, v, a: a / 4, b: b / 4, e: e / 4 };
            }
        };
        // triangles are filed by their middle: the one over the point is in its bin or a neighbour's
        for (let j = Math.max(0, bj - 1); j <= Math.min(NB - 1, bj + 1); j++)
            for (let i = Math.max(0, bi - 1); i <= Math.min(NB - 1, bi + 1); i++) scan(off[j * NB + i], off[j * NB + i + 1]);
        if (!best) scan(0, raw.ntGround);   // (a triangle wider than a bin: under the sea)
        if (best) best.y = raw.y0 + best.y * s;
        return best;
    }
    // The triangles of level 0 around (x, z), bin by bin: each bin within `radius` as {key, count, fill(out)}
    // (fill writes count x 9 floats: the triangles' points in metres). Empty where level 0 isn't loaded.
    function binsNear(x, z, radius, out = []) {
        out.length = 0;
        const lv = levels[0], bs = lv.cell / NB;
        for (let gj = Math.floor((z - radius) / bs); gj <= Math.floor((z + radius) / bs); gj++)
            for (let gi = Math.floor((x - radius) / bs); gi <= Math.floor((x + radius) / bs); gi++) {
                if (gi < 0 || gj < 0) continue;
                const n = lv.cells.get(key(Math.floor(gi / NB), Math.floor(gj / NB)));
                if (!n || !n.mesh) continue;
                const k = (gj % NB) * NB + (gi % NB), off = offsetsOf(n.raw), count = off[k + 1] - off[k];
                if (!count) continue;
                const d = Math.hypot(Math.max(gi * bs - x, 0, x - (gi + 1) * bs), Math.max(gj * bs - z, 0, z - (gj + 1) * bs));
                if (d > radius) continue;
                out.push({ key: `g${gi}_${gj}`, d, count, fill: (f) => {
                    const { pos, idx, y0 } = n.raw, s = lv.step;
                    for (let t = off[k], w = 0; t < off[k + 1]; t++) for (let c = 0; c < 3; c++) {
                        const v = idx[3 * t + c] * 4;
                        f[w++] = n.x0 + pos[v] * s; f[w++] = y0 + pos[v + 1] * s; f[w++] = n.z0 + pos[v + 2] * s;
                    }
                } });
            }
        return out;
    }
    // level 0 is loaded over (x, z) (or there is no ground there at all)
    function solidAt(x, z) {
        const c = levels[0].cell, n = levels[0].cells.get(key(Math.floor(x / c), Math.floor(z / c)));
        return !n || !!n.mesh;
    }

    // All of one level, loaded and kept: resolves with its meshes.
    async function whole(L) {
        const bs = [...blocks.values()].filter(b => b.L === L);
        for (const b of bs) b.pinned = true;
        await Promise.all(bs.map(loaded));
        return bs.flatMap(b => b.nodes).filter(n => n.mesh).map(n => n.mesh);
    }
    // Level 0 (and every level on the way) loaded under (x, z).
    async function prime(x, z) {
        for (let L = levels.length - 1; L >= 0; L--) {
            const c = levels[L].cell, n = levels[L].cells.get(key(Math.floor(x / c), Math.floor(z / c)));
            if (n) await loaded(n.block);
        }
        warm(true);
    }

    return {
        config: cfg, levels, update, topAt, cellAt, binsNear, solidAt, whole, prime,
        ready: whole(top.L).then(() => warm(true)),   // the coarsest level: the whole island, from the first frame
        get settled() { return inFlight === 0 && wanted.length === 0 && warmQueue.length === 0; },
        get stats() { return { ...stats, inFlight, loadedMB: +(bytesLoaded / 1e6).toFixed(1), pending: warmQueue.length }; },
    };
}
