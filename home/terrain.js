// Streams the baked island (assets/island, built by tools/island/) as a
// quadtree of tiles. The coarsest tile (the whole island) loads first; finer
// tiles load nearest-first as you approach, and a node only switches to its
// children once all of them have arrived, so there are never holes or overlaps.
// Every level samples the same grid, so where a tile meets a coarser neighbour
// its edge vertices are snapped onto the neighbour's edge line: no cracks.
//
// Tile format: see tools/island/build-tiles.py.
// World space: x east, z south, metres; sample (col, row) sits at (col, row) * metersPerSample.
import * as THREE from 'three';
import { strata } from './geology.js';
import { createSkin } from './skin.js';

export const TERRAIN_DEFAULTS = Object.freeze({
    baseUrl: 'assets/island/',
    splitDistance: 1.6,     // split a tile when the player is closer than this × its size
    maxRequests: 6,         // tile downloads in flight at once
    collisionRadius: 40,    // drawn tiles within this many metres of the player get collision
    meshLingerSec: 5,       // keep a tile's mesh this long after it stops being drawn
    waterColor: 0x3a86c8,   // lakes and rivers (the sea is a plane in main.js)
    waterOpacity: 0.85,
    riverLift: 0.15,        // rivers are draped at least this far above the drawn ground,
    riverLiftPerCell: 0.02, // plus this × the tile's cell size (coarse tiles are smoother)
    biomeColors: {
        sand: 0xe8d9a0,
        sandgrass: 0xc4d36a,
        jungle: 0x4d7a2a,
        forest: 0x2f8f45,
        dense: 0x3fae55,
        sparse: 0x8fcf8f,
        grassland: 0xc8bd7a,
        rock: 0x8c8c88,
        peak: 0xf2f4f6,
        sea: 0xcbbf8e,      // sea floor
    },
    // Ground is what lies on top: soil (coloured by the drawn biome) or, where
    // erosion has stripped it, the bedrock, banded by its beds.
    bareSoil: 0.3,          // soil depth (m) under which the bedrock shows through fully
    rockSoftColor: 0x8a7866,// soft beds (browner)
    rockHardColor: 0xaaa69c,// hard beds (paler grey, the ledges)
    meadowColor: 0x6e9a46,  // where deep soil has collected in the high country
    meadowBiomes: ['sparse', 'grassland', 'rock', 'peak'],
    meadowSoil: [0.6, 2.0], // soil depth over which the meadow green comes in
    snowBiomes: ['peak'],   // drawn snow: lies on soil and rock, but not on steep faces
    snowSlope: [0.55, 1.0], // slope (rise/run) over which snow gives way to rock
});

export async function createTerrain({ scene, collision, overrides = {}, skinOverrides = {} }) {
    const cfg = { ...TERRAIN_DEFAULTS, ...overrides };
    const man = await (await fetch(cfg.baseUrl + 'manifest.json', { cache: 'no-cache' })).json();
    const N = man.tileCells, V = N + 3, mps = man.metersPerSample;
    const top = man.levels - 1;
    const exists = man.tiles; // level -> ["tx_ty", ...]
    const existSet = Object.fromEntries(Object.entries(exists).map(([l, a]) => [l, new Set(a)]));
    const hScale = (man.maxHeight - man.minHeight) / 65535;

    const palette = man.biomes.map(n => new THREE.Color(cfg.biomeColors[n] ?? 0xff00ff));
    const seaColor = new THREE.Color(cfg.biomeColors.sea);
    const colorOf = (b) => b === man.biomeSea ? seaColor : palette[b] ?? seaColor;
    const flag = (list) => man.biomes.map(n => list.includes(n) ? 1 : 0);
    const meadowOf = flag(cfg.meadowBiomes), snowOf = flag(cfg.snowBiomes);
    const rockSoft = new THREE.Color(cfg.rockSoftColor), rockHard = new THREE.Color(cfg.rockHardColor);
    const meadow = new THREE.Color(cfg.meadowColor);
    const smooth = (e0, e1, x) => { const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0))); return t * t * (3 - 2 * t); };
    const soilScale = man.soilMetersPerStep;
    // share of the drawn biomes at sample k that are in `flags` (per biome 0/1)
    const share = (d, k, f) => {
        const tb = d.wb[k] / 255, tc = d.wc[k] / 255;
        return (f[d.a[k]] ?? 0) * (1 - tb - tc) + (f[d.b[k]] ?? 0) * tb + (f[d.c[k]] ?? 0) * tc;
    };
    // Ground colour at sample k of tile data d, for the given soil depth (m),
    // moisture (0..1), ground height y, position and slope (rise/run).
    const rockC = new THREE.Color();
    function groundColor(out, d, k, soil, mo, y, x, z, slope) {
        // Soil surface: the three strongest drawn biomes, weighted (biomeA
        // gets what B and C leave); in the high country deep soil greens it.
        const tb = d.wb[k] / 255, tc = d.wc[k] / 255, ta = 1 - tb - tc;
        const A = colorOf(d.a[k]), Bc = colorOf(d.b[k]), C = colorOf(d.c[k]);
        out.setRGB(A.r * ta + Bc.r * tb + C.r * tc, A.g * ta + Bc.g * tb + C.g * tc, A.b * ta + Bc.b * tb + C.b * tc);
        if (d.a[k] === man.biomeSea) return out;
        out.lerp(meadow, share(d, k, meadowOf) * smooth(cfg.meadowSoil[0], cfg.meadowSoil[1], soil) * (0.5 + 0.5 * mo));
        // Bare rock where the soil is gone, coloured by its bed ...
        rockC.copy(rockSoft).lerp(rockHard, strata(y - soil, x, z, man.geology));
        out.lerp(rockC, 1 - smooth(0, cfg.bareSoil, soil));
        // ... and drawn snow over both, except on steep faces.
        const snow = share(d, k, snowOf) * (1 - smooth(cfg.snowSlope[0], cfg.snowSlope[1], slope));
        if (snow > 0) out.lerp(colorOf(snowOf.indexOf(1)), snow);
        return out;
    }

    const material = new THREE.MeshLambertMaterial({ vertexColors: true });
    const waterMaterial = new THREE.MeshLambertMaterial({ color: cfg.waterColor, transparent: true, opacity: cfg.waterOpacity });
    const group = new THREE.Group();
    scene.add(group);

    // Rivers: smooth courses [x, z, surface, half width] from the bake, drawn as
    // ribbons (not from the height grid, which is too coarse for a river's edge).
    const rivers = (await (await fetch(`${cfg.baseUrl}rivers.json?b=${man.build}`)).json()).map(pts => {
        const n = pts.length, r = { n, x: new Float32Array(n), z: new Float32Array(n), s: new Float32Array(n),
            h: new Float32Array(n), nx: new Float32Array(n), nz: new Float32Array(n) };
        pts.forEach(([x, z, s, h], i) => { r.x[i] = x; r.z[i] = z; r.s[i] = s; r.h[i] = h; });
        for (let i = 0; i < n; i++) {
            const a = Math.max(0, i - 1), b = Math.min(n - 1, i + 1);
            const tx = r.x[b] - r.x[a], tz = r.z[b] - r.z[a], l = Math.hypot(tx, tz) || 1;
            r.nx[i] = -tz / l; r.nz[i] = tx / l;
        }
        r.minX = Math.min(...r.x) - Math.max(...r.h); r.maxX = Math.max(...r.x) + Math.max(...r.h);
        r.minZ = Math.min(...r.z) - Math.max(...r.h); r.maxZ = Math.max(...r.z) + Math.max(...r.h);
        return r;
    });
    // River segments bucketed on a coarse grid, for "is this spot in a river?"
    const RB = 100, riverBuckets = new Map();
    rivers.forEach((r, ri) => {
        for (let i = 0; i < r.n - 1; i++) {
            const pad = Math.max(r.h[i], r.h[i + 1]);
            const x0 = Math.floor((Math.min(r.x[i], r.x[i + 1]) - pad) / RB), x1 = Math.floor((Math.max(r.x[i], r.x[i + 1]) + pad) / RB);
            const z0 = Math.floor((Math.min(r.z[i], r.z[i + 1]) - pad) / RB), z1 = Math.floor((Math.max(r.z[i], r.z[i + 1]) + pad) / RB);
            for (let bz = z0; bz <= z1; bz++) for (let bx = x0; bx <= x1; bx++) {
                const key = bx + ',' + bz;
                if (!riverBuckets.has(key)) riverBuckets.set(key, []);
                riverBuckets.get(key).push(ri, i);
            }
        }
    });
    // How far (m) (x, z) is outside the nearest river's water edge (<= 0: in it).
    function riverEdgeDistance(x, z) {
        const list = riverBuckets.get(Math.floor(x / RB) + ',' + Math.floor(z / RB));
        let best = Infinity;
        if (!list) return best;
        for (let k = 0; k < list.length; k += 2) {
            const r = rivers[list[k]], i = list[k + 1];
            const ax = r.x[i], az = r.z[i], dx = r.x[i + 1] - ax, dz = r.z[i + 1] - az;
            const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz || 1)));
            const d = Math.hypot(x - ax - dx * t, z - az - dz * t) - (r.h[i] + (r.h[i + 1] - r.h[i]) * t);
            if (d < best) best = d;
        }
        return best;
    }

    // --- Nodes ---
    const nodes = new Map(); // key -> node
    function node(L, tx, ty) {
        const key = `${L}/${tx}_${ty}`;
        let n = nodes.get(key);
        if (!n) {
            const span = N * 2 ** L * mps;
            n = { key, L, tx, ty, x0: tx * span, z0: ty * span, size: span,
                state: 'none', data: null, mesh: null, coll: null, lastDrawn: 0, maxH: man.maxHeight };
            nodes.set(key, n);
        }
        return n;
    }
    const has = (L, tx, ty) => existSet[L]?.has(`${tx}_${ty}`);
    function children(n) {
        if (n.L === 0) return [];
        const out = [];
        for (let j = 0; j < 2; j++) for (let i = 0; i < 2; i++) {
            const tx = n.tx * 2 + i, ty = n.ty * 2 + j;
            if (has(n.L - 1, tx, ty)) out.push(node(n.L - 1, tx, ty));
        }
        return out;
    }

    // --- Loading ---
    const queue = new Map(); // key -> {node, priority}
    let inFlight = 0;
    function want(n, priority) {
        if (n.state !== 'none') return;
        const q = queue.get(n.key);
        if (!q || priority < q.priority) queue.set(n.key, { node: n, priority });
    }
    function pump() {
        if (inFlight >= cfg.maxRequests || !queue.size) return;
        const list = [...queue.values()].sort((a, b) => a.priority - b.priority);
        for (const { node: n } of list) {
            if (inFlight >= cfg.maxRequests) break;
            queue.delete(n.key);
            n.state = 'loading';
            inFlight++;
            fetch(`${cfg.baseUrl}tiles/${n.L}/${n.tx}_${n.ty}.bin.gz?b=${man.build}`)
                .then(r => { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); })
                .then(inflate)
                .then(buf => {
                    const VV = V * V;
                    const h = new Uint16Array(buf.slice(0, VV * 2));
                    const w = new Uint16Array(buf.slice(VV * 2, VV * 4));
                    const a = new Uint8Array(buf, VV * 4, VV);
                    const b = new Uint8Array(buf, VV * 5, VV);
                    const c = new Uint8Array(buf, VV * 6, VV);
                    const wb = new Uint8Array(buf, VV * 7, VV);
                    const wc = new Uint8Array(buf, VV * 8, VV);
                    const mo = new Uint8Array(buf, VV * 9, VV);
                    const so = new Uint8Array(buf, VV * 10, VV);
                    let mx = 0;
                    for (let i = 0; i < h.length; i++) if (h[i] > mx) mx = h[i];
                    n.data = { h, w, a, b, c, wb, wc, mo, so };
                    n.maxH = man.minHeight + mx * hScale;
                    n.state = 'ready';
                })
                .catch(err => { console.warn('[terrain] tile failed', n.key, err); n.state = 'none'; })
                .finally(() => { inFlight--; });
        }
        queue.clear(); // re-prioritised from scratch every update
    }

    // Tiles are gzipped files; inflate them here (unless the server already did).
    async function inflate(buf) {
        const u = new Uint8Array(buf);
        if (u[0] !== 0x1f || u[1] !== 0x8b) return buf;
        return new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
    }

    // --- Meshes ---
    const heightAtVertex = (d, i, j) => man.minHeight + d.h[(j + 1) * V + (i + 1)] * hScale; // i,j in -1..N+1
    // The ground's triangles, minus the cells the skin has replaced (n.holes:
    // "ci_cj" of the skin chunks built over this level-0 tile).
    function groundIndex(n) {
        const E = N + 1, idx = [], hc = skin.config.chunkCells;
        for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
            if (n.holes?.has(`${Math.floor(i / hc)}_${Math.floor(j / hc)}`)) continue;
            const a = j * E + i, b = a + 1, c = a + E, e = c + 1;
            idx.push(a, c, b, b, c, e);
        }
        return idx;
    }
    function setHoles(tk, holes) {
        const n = nodes.get('0/' + tk);
        if (!n) return;
        n.holes = holes;
        if (!n.mesh) return;
        n.mesh.geometry.setIndex(groundIndex(n));
        if (collOwners.has(n.key)) { collision.removeOwner(n.key); collOwners.delete(n.key); } // re-added with the holes
    }

    function buildMesh(n) {
        const d = n.data, cell = 2 ** n.L * mps;
        const E = N + 1;                      // surface vertices per side
        const pos = [], nor = [], col = [];
        const tmp = new THREE.Vector3(), soilC = new THREE.Color();
        for (let j = 0; j <= N; j++) for (let i = 0; i <= N; i++) {
            const y = heightAtVertex(d, i, j);
            pos.push(n.x0 + i * cell, y, n.z0 + j * cell);
            tmp.set(heightAtVertex(d, i - 1, j) - heightAtVertex(d, i + 1, j), 2 * cell,
                heightAtVertex(d, i, j - 1) - heightAtVertex(d, i, j + 1)).normalize();
            nor.push(tmp.x, tmp.y, tmp.z);
            const slope = Math.sqrt(1 - tmp.y * tmp.y) / Math.max(tmp.y, 1e-3);
            const k = (j + 1) * V + (i + 1);
            groundColor(soilC, d, k, d.so[k] * soilScale, d.mo[k] / 255, y, n.x0 + i * cell, n.z0 + j * cell, slope);
            col.push(soilC.r, soilC.g, soilC.b);
        }
        const vi = (i, j) => j * E + i;
        // Edges stitch onto coarser neighbours (see stitchEdges), so no skirts are needed.
        n.edgeVerts = [
            Array.from({ length: E }, (_, k) => vi(k, 0)),   // north (z0)
            Array.from({ length: E }, (_, k) => vi(N, k)),   // east
            Array.from({ length: E }, (_, k) => vi(k, N)),   // south
            Array.from({ length: E }, (_, k) => vi(0, k)),   // west
        ];
        n.baseY = Float32Array.from({ length: E * E }, (_, v) => pos[v * 3 + 1]);
        const g = new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
        g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
        g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
        g.setIndex(groundIndex(n));
        g.computeBoundingSphere();
        const mesh = new THREE.Mesh(g, material);
        mesh.matrixAutoUpdate = false;
        mesh.name = n.key;
        n.coll = mesh; // collision reads the same surface (copied at registration)

        // Lakes: a surface over every cell whose four corners have
        // water. The bake extends water a little under the banks, so the visible
        // shoreline is wherever this surface meets the terrain.
        const wpos = [], widx = [];
        const wat = (i, j) => d.w[(j + 1) * V + (i + 1)];
        const wv = new Int32Array(E * E).fill(-1);
        const wvert = (i, j) => {
            const v = vi(i, j);
            if (wv[v] < 0) { wv[v] = wpos.length / 3; wpos.push(n.x0 + i * cell, man.minHeight + wat(i, j) * hScale, n.z0 + j * cell); }
            return wv[v];
        };
        for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
            if (!wat(i, j) || !wat(i + 1, j) || !wat(i, j + 1) || !wat(i + 1, j + 1)) continue;
            const a = wvert(i, j), b = wvert(i + 1, j), c = wvert(i, j + 1), e = wvert(i + 1, j + 1);
            widx.push(a, c, b, b, c, e);
        }
        if (widx.length) {
            const wg = new THREE.BufferGeometry();
            wg.setAttribute('position', new THREE.Float32BufferAttribute(wpos, 3));
            wg.setIndex(widx);
            wg.computeVertexNormals();
            const water = new THREE.Mesh(wg, waterMaterial);
            water.matrixAutoUpdate = false;
            mesh.add(water);
        }
        const ribbons = buildRivers(n, cell);
        if (ribbons) mesh.add(ribbons);
        return mesh;
    }

    // The part of every river whose course runs through this tile, as ribbons
    // draped no lower than this tile's ground.
    function buildRivers(n, cell) {
        const d = n.data, x0 = n.x0, z0 = n.z0, x1 = x0 + n.size, z1 = z0 + n.size;
        const lift = cfg.riverLift + cfg.riverLiftPerCell * cell;
        const ground = (x, z) => {  // bilinear on this tile's vertices (apron included)
            const u = Math.min(N + 0.999, Math.max(-1, (x - x0) / cell)), v = Math.min(N + 0.999, Math.max(-1, (z - z0) / cell));
            const i = Math.floor(u), j = Math.floor(v), tu = u - i, tv = v - j;
            const flat = (heightAtVertex(d, i, j) * (1 - tu) + heightAtVertex(d, i + 1, j) * tu) * (1 - tv) +
                (heightAtVertex(d, i, j + 1) * (1 - tu) + heightAtVertex(d, i + 1, j + 1) * tu) * tv;
            return n.L === 0 ? Math.max(flat, skin.heightAt(x, z) ?? flat) : flat; // (the skin is calm near rivers)
        };
        const pos = [], nor = [], idx = [];
        const at = (r, i, t) => {
            const j = Math.min(i + 1, r.n - 1), l = (a) => a[i] + (a[j] - a[i]) * t;
            let nx = l(r.nx), nz = l(r.nz); const m = Math.hypot(nx, nz) || 1;
            return { x: l(r.x), z: l(r.z), s: l(r.s), h: l(r.h), nx: nx / m, nz: nz / m };
        };
        const emit = (strip) => {
            if (strip.length < 2) return;
            const base = pos.length / 3;
            for (const p of strip) for (const side of [1, -1]) {
                const x = p.x + p.nx * p.h * side, z = p.z + p.nz * p.h * side;
                pos.push(x, Math.max(p.s, ground(x, z) + lift), z);
                nor.push(0, 1, 0);
            }
            for (let k = 0; k < strip.length - 1; k++) {
                const a = base + 2 * k;
                idx.push(a, a + 2, a + 1, a + 1, a + 2, a + 3);
            }
        };
        for (const r of rivers) {
            if (r.maxX < x0 || r.minX > x1 || r.maxZ < z0 || r.minZ > z1) continue;
            let strip = null;
            for (let i = 0; i < r.n - 1; i++) {
                // clip the course segment i..i+1 to the tile (Liang-Barsky on the centre line)
                const ax = r.x[i], az = r.z[i], dx = r.x[i + 1] - ax, dz = r.z[i + 1] - az;
                let t0 = 0, t1 = 1;
                for (const [p, q] of [[-dx, ax - x0], [dx, x1 - ax], [-dz, az - z0], [dz, z1 - az]]) {
                    if (p === 0) { if (q < 0) { t0 = 1; t1 = 0; } continue; }
                    const t = q / p;
                    if (p < 0) t0 = Math.max(t0, t); else t1 = Math.min(t1, t);
                }
                if (t0 > t1) { if (strip) emit(strip); strip = null; continue; }
                if (!strip || t0 > 0) { if (strip) emit(strip); strip = [at(r, i, t0)]; }
                strip.push(at(r, i, t1));
                if (t1 < 1) { emit(strip); strip = null; }
            }
            if (strip) emit(strip);
        }
        if (!idx.length) return null;
        const g = new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
        g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
        g.setIndex(idx);
        g.computeBoundingSphere();
        const m = new THREE.Mesh(g, waterMaterial);
        m.matrixAutoUpdate = false;
        return m;
    }
    function disposeMesh(n) {
        if (!n.mesh) return;
        group.remove(n.mesh);
        n.mesh.traverse(o => o.geometry?.dispose());
        n.mesh = null;
        n.coll = null;
    }

    // --- Selection ---
    const drawn = new Set();
    let clock = 0;
    function distTo(n, x, y, z) {
        const dx = Math.max(n.x0 - x, 0, x - (n.x0 + n.size));
        const dz = Math.max(n.z0 - z, 0, z - (n.z0 + n.size));
        const dy = Math.max(0, y - n.maxH);
        return Math.hypot(dx, dy, dz);
    }
    function select(n, x, y, z, out) {
        const d = distTo(n, x, y, z);
        if (n.L > 0 && d < cfg.splitDistance * n.size) {
            const kids = children(n);
            for (const k of kids) want(k, distTo(k, x, y, z)); // nearest first
            if (kids.length && kids.every(k => k.state === 'ready')) {
                for (const k of kids) select(k, x, y, z, out);
                return;
            }
            if (!kids.length) return; // open sea: nothing finer to draw
        }
        if (n.state === 'ready') out.add(n);
        else want(n, d);
    }

    // Level of the drawn tile covering (x, z), or -1.
    const drawnKeys = new Set();
    function drawnLevelAt(x, z) {
        for (let L = 0; L <= top; L++) {
            const span = N * 2 ** L * mps;
            if (drawnKeys.has(`${L}/${Math.floor(x / span)}_${Math.floor(z / span)}`)) return L;
        }
        return -1;
    }
    const SIDES = [[0.5, -1e-3], [1 + 1e-3, 0.5], [0.5, 1 + 1e-3], [-1e-3, 0.5]]; // N E S W, in tile units
    const CORNERS = [[0, 0], [1, 0], [1, 1], [0, 1]];
    const drawnNodeAt = (L, x, z) => {
        const span = N * 2 ** L * mps;
        return nodes.get(`${L}/${Math.floor(x / span)}_${Math.floor(z / span)}`);
    };
    // Where a tile meets a coarser one, its border vertices are moved onto the
    // coarser tile's border (edges) and onto the coarsest touching tile's corner
    // (corners), so there are no cracks. Coarse tiles go first, so finer ones
    // read their final borders.
    function stitchEdges() {
        drawnKeys.clear();
        for (const n of drawn) drawnKeys.add(n.key);
        const E = N + 1, eps = 1e-3;
        for (const n of [...drawn].sort((a, b) => b.L - a.L)) {
            const pos = n.mesh.geometry.attributes.position;
            const want = Float32Array.from(n.baseY);
            for (let s = 0; s < 4; s++) {
                const px = n.x0 + SIDES[s][0] * n.size, pz = n.z0 + SIDES[s][1] * n.size;
                const lv = drawnLevelAt(px, pz);
                if (lv <= n.L) continue;
                const m = drawnNodeAt(lv, px, pz), mp = m.mesh.geometry.attributes.position;
                const verts = n.edgeVerts[s], mv = m.edgeVerts[(s + 2) % 4], cm = m.size / N, cn = n.size / N;
                const along = s % 2 === 0;  // N/S edges run along x, E/W along z
                for (let k = 0; k <= N; k++) {
                    const u = along ? (n.x0 + k * cn - m.x0) / cm : (n.z0 + k * cn - m.z0) / cm;
                    const a = Math.min(N - 1, Math.floor(u)), t = u - a;
                    want[verts[k]] = mp.getY(mv[a]) * (1 - t) + mp.getY(mv[a + 1]) * t;
                }
            }
            for (const [ci, cj] of CORNERS) {
                const cx = n.x0 + ci * n.size, cz = n.z0 + cj * n.size;
                let lv = n.L, px = 0, pz = 0;
                for (const [dx, dz] of [[-eps, -eps], [eps, -eps], [-eps, eps], [eps, eps]]) {
                    const l = drawnLevelAt(cx + dx, cz + dz);
                    if (l > lv) { lv = l; px = cx + dx; pz = cz + dz; }
                }
                if (lv === n.L) continue;
                const m = drawnNodeAt(lv, px, pz), cm = m.size / N;
                const i = Math.round((cx - m.x0) / cm), j = Math.round((cz - m.z0) / cm);
                want[cj * N * E + ci * N] = m.mesh.geometry.attributes.position.getY(j * E + i);
            }
            let dirty = false;
            for (const v of n.edgeVerts.flat()) {
                if (pos.getY(v) !== want[v]) { pos.setY(v, want[v]); dirty = true; }
            }
            if (dirty) {
                pos.needsUpdate = true;
                if (collOwners.has(n.key)) { collision.removeOwner(n.key); collOwners.delete(n.key); } // re-added below
            }
        }
    }

    const root = node(top, 0, 0);
    const collOwners = new Set();
    const drawn0 = (tx, ty) => drawnKeys.has(`0/${tx}_${ty}`);
    const data0 = (tx, ty) => nodes.get(`0/${tx}_${ty}`)?.data ?? null;
    const skin = createSkin({ man, N, V, mps, hScale, group, material, collision, config: cfg, soilScale,
        share, snowOf, groundColor, riverEdgeDistance, setHoles, drawn0, data0 }, skinOverrides);

    function update(x, y, z, dt = 0) {
        clock += dt;
        const next = new Set();
        select(root, x, y, z, next);
        pump();

        for (const n of next) {
            if (!n.mesh) { n.mesh = buildMesh(n); group.add(n.mesh); }
            n.mesh.visible = true;
            n.lastDrawn = clock;
        }
        let changed = next.size !== drawn.size;
        for (const n of drawn) if (!next.has(n)) { n.mesh.visible = false; changed = true; }
        drawn.clear();
        for (const n of next) drawn.add(n);
        if (changed) stitchEdges();
        skin.update(x, z);
        for (const n of nodes.values()) {
            if (n.mesh && !drawn.has(n) && clock - n.lastDrawn > cfg.meshLingerSec) disposeMesh(n);
        }

        // Collision: drawn tiles near the player.
        const nearby = new Set();
        for (const n of drawn) if (distTo(n, x, -Infinity, z) <= cfg.collisionRadius) nearby.add(n.key);
        for (const key of collOwners) if (!nearby.has(key)) { collision.removeOwner(key); collOwners.delete(key); }
        for (const n of drawn) if (nearby.has(n.key) && !collOwners.has(n.key)) {
            collision.addMesh(n.coll, n.key); collOwners.add(n.key);
        }
    }

    // The finest drawn tile under (x, z), or null.
    function drawnAt(x, z) {
        for (const n of drawn) if (x >= n.x0 && x <= n.x0 + n.size && z >= n.z0 && z <= n.z0 + n.size) return n;
        return null;
    }

    // Ground height under (x, z): the skin's where a full-detail tile is
    // loaded, else from whatever is drawn there (bilinear).
    function heightAt(x, z) {
        const sk = skin.heightAt(x, z);
        if (sk !== null) return sk;
        const n = drawnAt(x, z);
        if (!n) return null;
        const cell = 2 ** n.L * mps;
        const fx = (x - n.x0) / cell, fz = (z - n.z0) / cell;
        const i = Math.min(N - 1, Math.floor(fx)), j = Math.min(N - 1, Math.floor(fz));
        const u = fx - i, v = fz - j;
        const h = (a, b) => heightAtVertex(n.data, a, b);
        return (h(i, j) * (1 - u) + h(i + 1, j) * u) * (1 - v) + (h(i, j + 1) * (1 - u) + h(i + 1, j + 1) * u) * v;
    }

    // Resolves once full-resolution terrain is drawn under (x, z).
    // Full-detail ground at (x, z), from a loaded level-0 tile (null if none is
    // loaded there): height and moisture (bilinear), the three biomes with
    // their weights at the nearest sample, and the distance to open water
    // (0 = under a lake; rivers by their edge; Infinity = no water near),
    // and the soil depth over the bedrock (m).
    const span0 = N * mps;
    function groundAt(x, z) {
        const n = nodes.get(`0/${Math.floor(x / span0)}_${Math.floor(z / span0)}`);
        if (!n || !n.data) return null;
        const d = n.data, u = (x - n.x0) / mps, v = (z - n.z0) / mps;
        const i = Math.min(N - 1, Math.floor(u)), j = Math.min(N - 1, Math.floor(v)), tu = u - i, tv = v - j;
        const k = (j + 1) * V + (i + 1);
        const bil = (a) => (a[k] * (1 - tu) + a[k + 1] * tu) * (1 - tv) + (a[k + V] * (1 - tu) + a[k + V + 1] * tu) * tv;
        const kn = (j + Math.round(tv) + 1) * V + (i + Math.round(tu) + 1);
        const height = skin.heightAt(x, z) ?? man.minHeight + bil(d.h) * hScale;
        const lake = d.w[kn] && man.minHeight + d.w[kn] * hScale > height;
        return {
            height,
            water: lake ? 0 : Math.max(0, riverEdgeDistance(x, z)),
            moisture: bil(d.mo) / 255,
            soil: bil(d.so) * soilScale,
            biomes: [d.a[kn], d.b[kn], d.c[kn]],
            weights: [1 - (d.wb[kn] + d.wc[kn]) / 255, d.wb[kn] / 255, d.wc[kn] / 255],
        };
    }

    function prime(x, z) {
        return new Promise(resolve => {
            const step = () => {
                update(x, 2, z);
                const n = drawnAt(x, z);
                if (n && n.L === 0) resolve(); else setTimeout(step, 30);
            };
            step();
        });
    }

    return {
        manifest: man, config: cfg, skin, update, prime, heightAt, groundAt,
        get stats() {
            const byLevel = {};
            for (const n of drawn) byLevel[n.L] = (byLevel[n.L] || 0) + 1;
            return { drawn: drawn.size, byLevel, loaded: [...nodes.values()].filter(n => n.state === 'ready').length, inFlight };
        },
    };
}
