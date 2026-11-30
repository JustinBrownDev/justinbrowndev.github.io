// The skin: near the player the ground is rebuilt at fine resolution from
// what it is made of, each material with its own kind of polygons:
//   bare rock: angular blocks with flat facets and hard edges (flat-shaded),
//     hard beds standing out as ledges (the rock model, geology.js);
//   soil (grass, forest floor): soft, rounded, gently lumpy, smooth-shaded;
//   sand: smooth, with irregular wind ripples across the wind;
//   snow: smooth soft drifts over whatever is under it.
// Materials blend where they meet (rock breaks out of soil). Everything is a
// fixed function of position, so chunks join seamlessly and the same ground
// is there every visit.
//
// The skin is laid in square chunks over the full-detail (level-0) tiles;
// the tile under a built chunk leaves a hole there, so the skin replaces it.
// Where the skin ends, skirts hide the seam with the coarser ground.
import * as THREE from 'three';
import { hash01, fbm2, strata } from './geology.js';

export const SKIN_DEFAULTS = Object.freeze({
    radius: 300,            // chunks within this distance (m) of the player
    keepMargin: 100,        // ... are kept until this much further away
    chunkCells: 8,          // chunk side, in tile samples (8 × 15 m = 120 m)
    subdiv: 8,              // skin cells per tile sample (15 m / 8 = 1.9 m)
    buildPerFrame: 1,
    skirtMeters: 4,         // depth of the skirts hiding where the skin ends
    collisionRadius: 40,    // chunks within this distance get collision
    waterClearMeters: 4,    // the ground stays undisturbed this close to a river's edge
    sandBiomes: ['sand'],
    rock: {
        blockMeters: 8,     // typical block size (jittered cells)
        blockRelief: 1.4,   // how far blocks stand out from each other (m)
        blockTilt: 0.45,    // how much a block's face is tilted (rise/run)
        ledgeMeters: 2.0,   // hard beds stand out from soft ones by this much
        jitter: 0.2,       // vertex jitter, × cell size (breaks the grid)
        flatShare: 0.5,     // faces more rock than this are flat facets
    },
    soil: { reliefMeters: 0.35, longestMeters: 24, shortestMeters: 4 },
    sand: { rippleMeters: 0.3, wavelength: 9, leeShare: 0.3, warpMeters: 6 },
    snow: { driftMeters: 0.5, longestMeters: 40, shortestMeters: 8 },
});

const smooth = (e0, e1, x) => { const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0))); return t * t * (3 - 2 * t); };
const cr = (p0, p1, p2, p3, t) => 0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * (p1 - p2) + p3 - p0) * t * t * t);

// t: what terrain.js shares with the skin (see createTerrain).
export function createSkin(t, overrides = {}) {
    const cfg = { ...SKIN_DEFAULTS, ...overrides };
    const { man, N, V, mps, hScale, group, material, collision } = t;
    const tcfg = t.config, geo = man.geology;
    const s = cfg.subdiv, C = cfg.chunkCells * s;          // skin cells per chunk side
    const cell = mps / s, chunkMeters = cfg.chunkCells * mps;
    const perTile = N / cfg.chunkCells;
    const sandOf = man.biomes.map(n => cfg.sandBiomes.includes(n) ? 1 : 0);
    const wind = ((man.windFromDegrees ?? 270) + 180) * Math.PI / 180;   // direction it blows to
    const wx = Math.sin(wind), wz = -Math.cos(wind);                    // (0° = from the north)

    // --- the ground under the skin, from a level-0 tile ---
    // Height: bicubic through the tile's samples (apron included), so soil
    // is smooth rather than faceted at the tile's 15 m.
    function hv(d, i, j) {  // sample i, j in -2..N+2 (linear beyond the apron)
        if (i < -1) return 2 * hv(d, -1, j) - hv(d, 0, j);
        if (i > N + 1) return 2 * hv(d, N + 1, j) - hv(d, N, j);
        if (j < -1) return 2 * hv(d, i, -1) - hv(d, i, 0);
        if (j > N + 1) return 2 * hv(d, i, N + 1) - hv(d, i, N);
        return man.minHeight + d.h[(j + 1) * V + (i + 1)] * hScale;
    }
    function baseHeight(d, u, v) {  // u, v: tile-local sample coordinates
        const i = Math.min(N - 1, Math.floor(u)), j = Math.min(N - 1, Math.floor(v));
        const tu = u - i, tv = v - j, row = [];
        for (let q = -1; q <= 2; q++) row.push(cr(hv(d, i - 1, j + q), hv(d, i, j + q), hv(d, i + 1, j + q), hv(d, i + 2, j + q), tu));
        return cr(row[0], row[1], row[2], row[3], tv);
    }
    function bil(a, u, v) {
        const i = Math.min(N, Math.max(-1, Math.floor(u))), j = Math.min(N, Math.max(-1, Math.floor(v)));
        const tu = Math.min(1, Math.max(0, u - i)), tv = Math.min(1, Math.max(0, v - j)), k = (j + 1) * V + (i + 1);
        return (a[k] * (1 - tu) + a[k + 1] * tu) * (1 - tv) + (a[k + V] * (1 - tu) + a[k + V + 1] * tu) * tv;
    }
    const nearest = (u, v) => (Math.min(N + 1, Math.max(-1, Math.round(v))) + 1) * V + Math.min(N + 1, Math.max(-1, Math.round(u))) + 1;

    // --- each material's shape: displacement (m) from the ground ---
    // Bare rock is blocks: each block (a jittered cell) is one flat face, the
    // plane of the ground at its centre, tilted and set forward or back a
    // little, hard beds forward. Blocks meet in steps (the joints).
    let blockCache = new Map();
    function rock(d, x0, z0, x, z) {
        const r = cfg.rock, P = r.blockMeters;
        const cx = Math.floor(x / P), cz = Math.floor(z / P);
        let best = Infinity, bx = 0, bz = 0, px = 0, pz = 0;
        for (let dj = -1; dj <= 1; dj++) for (let di = -1; di <= 1; di++) {
            const ix = cx + di, iz = cz + dj;
            const qx = (ix + 0.5 + 0.45 * hash01(ix, iz, 40)) * P, qz = (iz + 0.5 + 0.45 * hash01(ix, iz, 41)) * P;
            const d2 = (x - qx) ** 2 + (z - qz) ** 2;
            if (d2 < best) { best = d2; bx = ix; bz = iz; px = qx; pz = qz; }
        }
        const key = bx + ',' + bz;
        let b = blockCache.get(key);
        if (!b) {
            const u = (px - x0) / mps, v = (pz - z0) / mps, e = 0.5 * P / mps;
            const cy = baseHeight(d, u, v);
            const gx = (baseHeight(d, u + e, v) - baseHeight(d, u - e, v)) / P + r.blockTilt * hash01(bx, bz, 43);
            const gz = (baseHeight(d, u, v + e) - baseHeight(d, u, v - e)) / P + r.blockTilt * hash01(bx, bz, 44);
            const y = cy + 0.5 * r.blockRelief * hash01(bx, bz, 42) + r.ledgeMeters * (strata(cy, px, pz, geo) - 0.5);
            b = [y, gx, gz, px, pz];
            if (blockCache.size > 50000) blockCache.clear();
            blockCache.set(key, b);
        }
        return b[0] + b[1] * (x - b[3]) + b[2] * (z - b[4]);   // height of the block's face
    }
    const soil = (x, z) => cfg.soil.reliefMeters * fbm2(x, z, cfg.soil.longestMeters, cfg.soil.shortestMeters, 1, 50);
    function sand(x, z) {
        const r = cfg.sand;
        const u = (x * wx + z * wz + r.warpMeters * fbm2(x, z, 4 * r.wavelength, r.wavelength, 1, 51)) / r.wavelength;
        const i = Math.floor(u), f = u - i;
        // long gentle windward side, short steep lee side; each crest its own height
        const p = f < 1 - r.leeShare ? f / (1 - r.leeShare) : (1 - f) / r.leeShare;
        return r.rippleMeters * (0.6 + 0.4 * hash01(i, 0, 52)) * (p - 0.5);
    }
    const snow = (x, z) => cfg.snow.driftMeters * fbm2(x, z, cfg.snow.longestMeters, cfg.snow.shortestMeters, 1.2, 53);

    // The surface at (x, z) on tile data d (tile origin x0, z0): height,
    // and what it's made of. slope: of the ground (for snow).
    function surface(d, x0, z0, x, z, slope, out) {
        const u = (x - x0) / mps, v = (z - z0) / mps;
        const y = baseHeight(d, u, v), k = nearest(u, v);
        const so = bil(d.so, u, v) * t.soilScale;
        const bare = 1 - smooth(0, tcfg.bareSoil, so);
        const snowW = t.share(d, k, t.snowOf) * (1 - smooth(tcfg.snowSlope[0], tcfg.snowSlope[1], slope));
        const sandW = t.share(d, k, sandOf);
        const lake = d.w[k] && man.minHeight + d.w[k] * hScale > y;
        const calm = lake ? 0 : smooth(0, cfg.waterClearMeters, t.riverEdgeDistance(x, z)) * smooth(0, 1.5, y);
        let disp = 0;
        if (calm > 0) {
            const under = bare * (rock(d, x0, z0, x, z) - y) + (1 - bare) * (sandW * sand(x, z) + (1 - sandW) * soil(x, z));
            disp = calm * (snowW * snow(x, z) + (1 - snowW) * under);
        }
        out.y = y + disp; out.base = y; out.k = k; out.soil = so; out.mo = bil(d.mo, u, v) / 255;
        out.rock = bare * (1 - snowW) * calm;
        return out;
    }

    // --- chunks ---
    const chunks = new Map(); // "cx_cz" -> {cx, cz, tile, mesh}
    const tileKey = (cx, cz) => `${Math.floor(cx / perTile)}_${Math.floor(cz / perTile)}`;

    function buildChunk(cx, cz, d) {
        blockCache = new Map();
        const ttx = Math.floor(cx / perTile), tty = Math.floor(cz / perTile);
        const x0 = ttx * N * mps, z0 = tty * N * mps;          // tile origin
        const gx0 = cx * chunkMeters, gz0 = cz * chunkMeters;   // chunk origin
        const E = C + 3;                                        // vertices per side, with a 1-vertex apron for normals
        const base = new Float32Array(E * E);
        for (let j = 0; j < E; j++) for (let i = 0; i < E; i++)
            base[j * E + i] = baseHeight(d, (gx0 + (i - 1) * cell - x0) / mps, (gz0 + (j - 1) * cell - z0) / mps);
        const px = new Float32Array(E * E), pz = new Float32Array(E * E), py = new Float32Array(E * E);
        const rk = new Float32Array(E * E), col = new Float32Array(E * E * 3);
        const sf = {}, c = new THREE.Color();
        for (let j = 0; j < E; j++) for (let i = 0; i < E; i++) {
            const a = j * E + i;
            const ii = Math.min(E - 2, Math.max(1, i)), jj = Math.min(E - 2, Math.max(1, j));
            const slope = Math.hypot(base[jj * E + ii + 1] - base[jj * E + ii - 1], base[(jj + 1) * E + ii] - base[(jj - 1) * E + ii]) / (2 * cell);
            let x = gx0 + (i - 1) * cell, z = gz0 + (j - 1) * cell;
            surface(d, x0, z0, x, z, slope, sf);
            // rock: break the grid (not on the chunk's border, so chunks still meet)
            if (sf.rock > 0 && i > 1 && i < E - 2 && j > 1 && j < E - 2) {
                const gi = Math.round(x / cell), gj = Math.round(z / cell);
                x += cfg.rock.jitter * cell * sf.rock * hash01(gi, gj, 60);
                z += cfg.rock.jitter * cell * sf.rock * hash01(gi, gj, 61);
                sf.y = surface(d, x0, z0, x, z, slope, {}).y;
            }
            px[a] = x; pz[a] = z; py[a] = sf.y; rk[a] = sf.rock;
            t.groundColor(c, d, sf.k, sf.soil, sf.mo, sf.base, x, z, slope);
            col[a * 3] = c.r; col[a * 3 + 1] = c.g; col[a * 3 + 2] = c.b;
        }
        // smooth normals (for soil, sand, snow) from the neighbouring vertices
        const nrm = new Float32Array(E * E * 3);
        for (let j = 1; j < E - 1; j++) for (let i = 1; i < E - 1; i++) {
            const a = j * E + i;
            const nx = py[a - 1] - py[a + 1], nz = py[a - E] - py[a + E], ny = 2 * cell, l = Math.hypot(nx, ny, nz);
            nrm[a * 3] = nx / l; nrm[a * 3 + 1] = ny / l; nrm[a * 3 + 2] = nz / l;
        }

        const P = [], Nn = [], Cc = [];
        const fn = new THREE.Vector3(), e1 = new THREE.Vector3(), e2 = new THREE.Vector3();
        const tri = (a, b, e) => {
            const flat = (rk[a] + rk[b] + rk[e]) / 3 > cfg.rock.flatShare;
            if (flat) {
                e1.set(px[b] - px[a], py[b] - py[a], pz[b] - pz[a]);
                e2.set(px[e] - px[a], py[e] - py[a], pz[e] - pz[a]);
                fn.crossVectors(e1, e2).normalize();
                if (fn.y < 0) fn.negate();
            }
            for (const v of [a, b, e]) {
                P.push(px[v], py[v], pz[v]);
                if (flat) {
                    Nn.push(fn.x, fn.y, fn.z);
                    for (let q = 0; q < 3; q++) Cc.push((col[a * 3 + q] + col[b * 3 + q] + col[e * 3 + q]) / 3);
                } else {
                    Nn.push(nrm[v * 3], nrm[v * 3 + 1], nrm[v * 3 + 2]);
                    Cc.push(col[v * 3], col[v * 3 + 1], col[v * 3 + 2]);
                }
            }
        };
        for (let j = 1; j <= C; j++) for (let i = 1; i <= C; i++) {
            const a = j * E + i, b = a + 1, cc = a + E, e = cc + 1;
            if (hash01(Math.round(px[a] / cell), Math.round(pz[a] / cell), 62) > 0) { tri(a, cc, b); tri(b, cc, e); }
            else { tri(a, cc, e); tri(a, e, b); }
        }
        // skirts: hang down from the border (both windings, seen from either side)
        const skirt = (a, b) => {
            const sy = cfg.skirtMeters;
            for (const [p, q] of [[a, b], [b, a]]) {
                P.push(px[p], py[p], pz[p], px[q], py[q], pz[q], px[p], py[p] - sy, pz[p]);
                P.push(px[q], py[q], pz[q], px[q], py[q] - sy, pz[q], px[p], py[p] - sy, pz[p]);
                for (let r = 0; r < 6; r++) {
                    const v = r === 1 || r === 3 || r === 4 ? q : p;
                    Nn.push(nrm[v * 3], nrm[v * 3 + 1], nrm[v * 3 + 2]);
                    Cc.push(col[v * 3], col[v * 3 + 1], col[v * 3 + 2]);
                }
            }
        };
        for (let k = 1; k <= C; k++) {
            skirt(1 * E + k, 1 * E + k + 1);             // north
            skirt((C + 1) * E + k, (C + 1) * E + k + 1); // south
            skirt(k * E + 1, (k + 1) * E + 1);           // west
            skirt(k * E + C + 1, (k + 1) * E + C + 1);   // east
        }
        const g = new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3));
        g.setAttribute('normal', new THREE.Float32BufferAttribute(Nn, 3));
        g.setAttribute('color', new THREE.Float32BufferAttribute(Cc, 3));
        g.computeBoundingSphere();
        const mesh = new THREE.Mesh(g, material);
        mesh.matrixAutoUpdate = false;
        mesh.name = `skin ${cx}_${cz}`;
        return mesh;
    }

    function holesFor(tk) {
        const set = new Set();
        for (const ch of chunks.values()) if (ch.tile === tk) set.add(`${ch.cx % perTile}_${ch.cz % perTile}`);
        return set;
    }
    function drop(key) {
        const ch = chunks.get(key);
        group.remove(ch.mesh);
        ch.mesh.geometry.dispose();
        if (collision.hasOwner('skin:' + key)) collision.removeOwner('skin:' + key);
        chunks.delete(key);
        return ch.tile;
    }

    // x, z: the player. drawn0(tx, ty): is that level-0 tile drawn; data0: its data.
    function update(x, z) {
        const dirty = new Set();
        for (const [key, ch] of chunks) {
            const dx = Math.max(ch.cx * chunkMeters - x, 0, x - (ch.cx + 1) * chunkMeters);
            const dz = Math.max(ch.cz * chunkMeters - z, 0, z - (ch.cz + 1) * chunkMeters);
            if (Math.hypot(dx, dz) > cfg.radius + cfg.keepMargin || !t.data0(...ch.tile.split('_').map(Number))) dirty.add(drop(key));
        }
        const want = [];
        const r = Math.ceil(cfg.radius / chunkMeters);
        const pcx = Math.floor(x / chunkMeters), pcz = Math.floor(z / chunkMeters);
        for (let cz = pcz - r; cz <= pcz + r; cz++) for (let cx = pcx - r; cx <= pcx + r; cx++) {
            if (cx < 0 || cz < 0 || chunks.has(`${cx}_${cz}`)) continue;
            const dx = Math.max(cx * chunkMeters - x, 0, x - (cx + 1) * chunkMeters);
            const dz = Math.max(cz * chunkMeters - z, 0, z - (cz + 1) * chunkMeters);
            const dist = Math.hypot(dx, dz);
            const ttx = Math.floor(cx / perTile), tty = Math.floor(cz / perTile);
            if (dist <= cfg.radius && t.drawn0(ttx, tty) && t.data0(ttx, tty)) want.push([dist, cx, cz]);
        }
        want.sort((a, b) => a[0] - b[0]);
        for (const [, cx, cz] of want.slice(0, cfg.buildPerFrame)) {
            const tk = tileKey(cx, cz);
            const mesh = buildChunk(cx, cz, t.data0(...tk.split('_').map(Number)));
            group.add(mesh);
            chunks.set(`${cx}_${cz}`, { cx, cz, tile: tk, mesh });
            dirty.add(tk);
        }
        for (const tk of dirty) t.setHoles(tk, holesFor(tk));
        // shown only over a drawn level-0 tile (else the coarser ground is there)
        for (const [key, ch] of chunks) {
            const [tx, ty] = ch.tile.split('_').map(Number);
            ch.mesh.visible = t.drawn0(tx, ty);
            const dx = Math.max(ch.cx * chunkMeters - x, 0, x - (ch.cx + 1) * chunkMeters);
            const dz = Math.max(ch.cz * chunkMeters - z, 0, z - (ch.cz + 1) * chunkMeters);
            const near = ch.mesh.visible && Math.hypot(dx, dz) <= cfg.collisionRadius;
            const has = collision.hasOwner('skin:' + key);
            if (near && !has) collision.addMesh(ch.mesh, 'skin:' + key);
            else if (!near && has) collision.removeOwner('skin:' + key);
        }
    }

    // The skin's height at (x, z) (null where no full-detail tile is loaded).
    function heightAt(x, z) {
        const span = N * mps, tx = Math.floor(x / span), ty = Math.floor(z / span), d = t.data0(tx, ty);
        if (!d) return null;
        const x0 = tx * span, z0 = ty * span, e = mps / 2;
        const slope = Math.hypot(baseHeight(d, (x + e - x0) / mps, (z - z0) / mps) - baseHeight(d, (x - e - x0) / mps, (z - z0) / mps),
            baseHeight(d, (x - x0) / mps, (z + e - z0) / mps) - baseHeight(d, (x - x0) / mps, (z - e - z0) / mps)) / (2 * e);
        return surface(d, x0, z0, x, z, slope, {}).y;
    }

    return { update, heightAt, config: cfg, get chunkCount() { return chunks.size; } };
}
