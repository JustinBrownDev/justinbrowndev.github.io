// Grows a tree of the suite (flora.js) off the page's own thread: a close tree takes 0.1 to 0.3 s to build, which
// no frame should wait for. In: { id, kind, seed, opts }. Out: { id, positions, normals (each triangle's own),
// colors (rgb linear, a: 1 leaf / 0 wood; a leaf's is its colour as a share of its species' leaf colour, for the
// island to tint by the bake's colour of the kind at the spot), aPc, aPs, aPt, aPn (the pieces' numbers per point:
// flora.js pieceAttributes()), crown (flora.js SUN_GLSL), height, triangles }.
import F from './flora.js';

const lin = (v) => Math.pow(v, 2.2);
// a plant's top (its leaves may stand over its stems), the same whatever the budget it is drawn at: the 1,500's
const tops = new Map();
const topOf = (kind, seed, opts) => { const key = kind + ' ' + seed + ' ' + (opts.crowd || 0); if (!tops.has(key)) tops.set(key, F.build(kind, seed, { ...opts, tris: 1500 }).top); return tops.get(key); };
// The full tree a coarser build's pieces are fitted to (flora.js reference(): they hide what its leaves do), kept a
// kind, seed and standing. opts.fit false: none (the pieces as worked out).
const refs = new Map();
const fitOf = (kind, seed, opts) => {
    if (opts.fit === false || (opts.tris || 1e9) >= 40000) return {};
    const key = kind + ' ' + seed + ' ' + (opts.crowd || 0) + ' ' + (opts.size || 1);
    if (!refs.has(key)) refs.set(key, F.reference(kind, seed, { crowd: opts.crowd, size: opts.size }));
    return refs.get(key) ? { fit: refs.get(key) } : { fit: undefined };
};
onmessage = (e) => {
    const { id, kind, seed } = e.data, opts = { ...e.data.opts, ...fitOf(kind, seed, { ...e.data.opts, ...(e.data.whole ? { tris: 3 } : {}) }) };
    if (e.data.whole) {
        // the whole plant as one piece (the budget rule's last step: one piece and a stem), for the ground's colour where the
        // plants are no longer drawn (terrain.js plantLook): its piece's numbers, its colour as a share of the species', its crown, its top
        const t = F.build(kind, seed, { ...opts, tris: 3 }), P = t.pads, base = [0, 2, 4].map((k) => lin(parseInt(F.SPECIES[kind].leaf.slice(k, k + 2), 16) / 255));
        postMessage({ id, whole: P.length ? { c: P.slice(1, 4), cov: P.slice(4, 10), area: P[10], facing: P.slice(11, 14), color: [0, 1, 2].map((k) => lin(t.colors[P[0] * 3 + k]) / base[k]), crown: t.crown, top: topOf(kind, seed, opts) } : null });
        return;
    }
    const t = F.build(kind, seed, opts), P = t.positions, C = t.colors, n = P.length / 3;
    const base = [0, 2, 4].map((k) => lin(parseInt(F.SPECIES[kind].leaf.slice(k, k + 2), 16) / 255));
    const normals = new Float32Array(n * 3), colors = new Float32Array(n * 4);
    for (let i = 0; i < n; i += 3) {
        const o = i * 3;
        const ux = P[o + 3] - P[o], uy = P[o + 4] - P[o + 1], uz = P[o + 5] - P[o + 2], vx = P[o + 6] - P[o], vy = P[o + 7] - P[o + 1], vz = P[o + 8] - P[o + 2];
        let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
        const l = Math.hypot(nx, ny, nz) || 1;
        nx /= l; ny /= l; nz /= l;
        for (let c = 0; c < 3; c++) {
            const v = i + c, isLeaf = t.leaf[v];
            normals[v * 3] = nx; normals[v * 3 + 1] = ny; normals[v * 3 + 2] = nz;
            for (let k = 0; k < 3; k++) colors[v * 4 + k] = isLeaf ? lin(C[v * 3 + k]) / base[k] : lin(C[v * 3 + k]);
            colors[v * 4 + 3] = isLeaf;
        }
    }
    const A = F.pieceAttributes(t);
    // (opts.toward: the pad each piece closes onto at that coarser budget, aQ; its colour as the leaves' own is)
    if (A.aQ) for (let v = 0; v < n; v++) for (let k = 0; k < 3; k++) A.aQ[v * 20 + 16 + k] = lin(A.aQ[v * 20 + 16 + k]) / base[k];
    postMessage({ id, positions: P, normals, colors, ...A, crown: t.crown, height: t.height, top: e.data.byTop ? topOf(kind, seed, opts) : t.top, triangles: n / 3 }, [P.buffer, normals.buffer, colors.buffer, A.aPc.buffer, A.aPs.buffer, A.aPt.buffer, A.aPn.buffer, ...(A.aQ ? [A.aQ.buffer] : [])]);
};
