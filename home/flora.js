// The tree suite: one tree of each kind, built the way the plant is built.
//
// Not a look: a construction. Each kind is a real species' architecture, written as numbers: how many stems, how
// each order of branch leaves its parent (where along it, how often, how many at a node, turned how far round from
// the last node, at what angle, how long, bending up or down), and its leaves as literal triangles of the leaf's
// own outline, set on the twigs in the plant's own leaf arrangement (alternate spiral, opposite pairs, whorls of
// three, needles in bundles of three, leaflets in pairs along a frond). No budget here: this is the truth the
// coarser levels will be reduced from, checkpoint by checkpoint, out to one pixel = one grove.
//
// One world, no randomness: every number a tree needs beyond its species comes from a seeded counter hash.
//
//   build(kind, seed) -> { positions, colors (sRGB 0..1), leaf (per vertex: 1 leaf, 0 wood), height, stats, focus }
//
// The species (Macaronesian, as the island's types; two waterside analogues):
//   laurel       Laurus novocanariensis   several stems, ascending limbs, alternate glossy lance-elliptic leaves
//   heath        Erica arborea            many upright leaders from a burl, needle leaves in whorls of three
//   pine         Pinus canariensis        one straight stem, yearly whorls of limbs, needles 25 cm in threes
//   thermophile  Olea cerasiformis        short gnarled stem forking low, opposite narrow grey-green leaves
//   palm         Phoenix canariensis      unbranched column, a spiral of pinnate fronds, leaflets in pairs
//   willow       Salix canariensis        a few stems, long whippy shoots, alternate lance leaves
//   mangrove     Rhizophora mangle        stem held up on arching prop roots, opposite leathery leaves at twig ends

const DEG = Math.PI / 180, UP = [0, 1, 0];
const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const mul = (a, s) => [a[0] * s, a[1] * s, a[2] * s];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const len = (a) => Math.hypot(a[0], a[1], a[2]);
const norm = (a) => { const l = len(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
const perp = (d) => norm(cross(d, Math.abs(d[1]) < 0.9 ? UP : [1, 0, 0]));
const hex = (h) => [parseInt(h.slice(0, 2), 16) / 255, parseInt(h.slice(2, 4), 16) / 255, parseInt(h.slice(4, 6), 16) / 255];
function counter(seed) {   // a seeded counter hash: the n-th number of a tree is always the same
    let s = seed >>> 0;
    return () => { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

// ---------- the species ----------
// orders[k]: the k-th order of axis (0: the stem). Of an axis itself: seg (m a segment), tip (its radius at the
// tip, as a share), up (bends toward the sky per metre; negative: droops), wander (wavers per metre).
// How it leaves its parent: from..to (shares of the parent's length), every (m between nodes), per (axes at a node),
// turn (degrees round the parent from one node to the next), angle (degrees off the parent: [at from, at to]),
// ratio (its length as a share of the parent's), env (how length changes along the parent: 'cone' long at the
// bottom, 'dome', 'flat'), thick (its radius as a share of the parent's there).
// leaves: span (m of each axis' end that carries leaves: this year's and last year's growth), every (m between
// nodes), per, turn, angle, droop, shape ('blade' | 'needle' | 'bundle'), len, wid, wideAt, fold.
export const SPECIES = {
    laurel: {
        name: 'Laurus novocanariensis', height: 14, radius: 0.2, stems: 3, lean: [4, 16], stemLen: [0.75, 1], bark: '4a4238', leaf: '2c4a24',
        orders: [
            { seg: 0.5, tip: 0.12, up: 0.03, wander: 0.09 },
            { from: 0.3, to: 0.97, every: 0.75, per: 1, turn: 137.5, angle: [58, 35], ratio: 0.5, env: 'dome', thick: 0.6, seg: 0.35, tip: 0.2, up: 0.1, wander: 0.14 },
            { from: 0.25, to: 0.97, every: 0.42, per: 1, turn: 137.5, angle: [50, 40], ratio: 0.45, env: 'cone', thick: 0.55, seg: 0.25, tip: 0.3, up: 0.06, wander: 0.2 },
            { from: 0.2, to: 0.98, every: 0.2, per: 1, turn: 137.5, angle: [48, 40], ratio: 0.42, env: 'flat', thick: 0.6, seg: 0.12, tip: 0.5, up: 0.05, wander: 0.3 },
        ],
        // alternate, 2/5 spiral; lance-elliptic, leathery, 8-12 x 3-4 cm, crowded toward the shoot's end
        leaves: { span: 0.45, every: 0.022, per: 1, turn: 144, angle: 55, droop: 0.15, shape: 'blade', len: 0.1, wid: 0.036, wideAt: 0.45, fold: 0.12 },
        close: 0.9,
    },
    heath: {
        name: 'Erica arborea', height: 5.5, radius: 0.055, stems: 6, lean: [6, 24], stemLen: [0.65, 1], bark: '5a4636', leaf: '44582f',
        orders: [
            { seg: 0.3, tip: 0.15, up: 0.12, wander: 0.12 },
            { from: 0.22, to: 0.97, every: 0.3, per: 1, turn: 137.5, angle: [30, 22], ratio: 0.5, env: 'cone', thick: 0.6, seg: 0.2, tip: 0.25, up: 0.3, wander: 0.2 },
            { from: 0.2, to: 0.97, every: 0.16, per: 1, turn: 137.5, angle: [28, 22], ratio: 0.42, env: 'flat', thick: 0.6, seg: 0.1, tip: 0.4, up: 0.3, wander: 0.3 },
            { from: 0.15, to: 0.98, every: 0.055, per: 1, turn: 137.5, angle: [32, 26], ratio: 0.36, env: 'flat', thick: 0.6, seg: 0.04, tip: 0.6, up: 0.4, wander: 0.4 },
        ],
        // needle leaves 3-5 mm in whorls of three, each whorl turned 60 degrees from the last (the real internode
        // is 2-3 mm: here 9 mm, a third of the whorls: the one thinning in the suite)
        leaves: { span: 0.3, every: 0.009, per: 3, turn: 60, angle: 62, droop: 0, shape: 'needle', len: 0.0048, wid: 0.0011 },
        close: 0.09,
    },
    pine: {
        name: 'Pinus canariensis', height: 23, radius: 0.36, stems: 1, lean: [0, 2], stemLen: [1, 1], bark: '6a4a38', leaf: '3d5840',
        orders: [
            { seg: 0.6, tip: 0.06, up: 0.05, wander: 0.015 },
            // a whorl of limbs a year; the lower whorls are shed (a clear stem); low limbs level, upper ones rising
            { from: 0.42, to: 0.985, every: 0.68, per: 5, turn: 36, angle: [84, 48], ratio: 0.3, env: 'cone', thick: 0.3, seg: 0.4, tip: 0.2, up: 0.035, wander: 0.07 },
            { from: 0.25, to: 0.97, every: 0.48, per: 2, turn: 90, angle: [55, 45], ratio: 0.42, env: 'cone', thick: 0.55, seg: 0.25, tip: 0.3, up: 0.06, wander: 0.12 },
            { from: 0.2, to: 0.97, every: 0.3, per: 1, turn: 137.5, angle: [48, 40], ratio: 0.5, env: 'flat', thick: 0.65, seg: 0.12, tip: 0.5, up: 0.1, wander: 0.2 },
        ],
        // needles in bundles of three, 20-30 cm, slender and drooping, in a close spiral on the last years' shoots
        leaves: { span: 0.4, every: 0.011, per: 1, turn: 137.5, angle: 50, droop: 0.55, shape: 'bundle', len: 0.25, wid: 0.0022 },
        close: 1.3,
    },
    thermophile: {
        name: 'Olea cerasiformis', height: 8, radius: 0.3, stems: 1, lean: [3, 10], stemLen: [1, 1], bark: '6b6156', leaf: '56653a',
        orders: [
            { seg: 0.35, tip: 0.1, up: 0.02, wander: 0.3 },
            { from: 0.2, to: 0.95, every: 0.5, per: 1, turn: 137.5, angle: [68, 40], ratio: 0.7, env: 'dome', thick: 0.62, seg: 0.3, tip: 0.2, up: 0.05, wander: 0.25 },
            { from: 0.25, to: 0.97, every: 0.36, per: 1, turn: 137.5, angle: [55, 45], ratio: 0.45, env: 'cone', thick: 0.55, seg: 0.2, tip: 0.3, up: 0.04, wander: 0.3 },
            { from: 0.15, to: 0.98, every: 0.17, per: 2, turn: 90, angle: [50, 42], ratio: 0.4, env: 'flat', thick: 0.6, seg: 0.1, tip: 0.5, up: 0.02, wander: 0.35 },
        ],
        // opposite pairs, each pair at right angles to the last; narrow lance leaves 5-8 x 1-1.5 cm
        leaves: { span: 0.4, every: 0.02, per: 2, turn: 90, angle: 45, droop: 0.05, shape: 'blade', len: 0.065, wid: 0.013, wideAt: 0.5, fold: 0.1 },
        close: 0.6,
    },
    palm: {
        name: 'Phoenix canariensis', height: 14, radius: 0.42, bark: '5c4a3a', leaf: '6b7a3c', palm: true,
        trunk: 10.5, fronds: 96, frondLen: 5.2, turn: 137.5, erect: 8, hang: 118,   // youngest fronds stand, the oldest hang below level
        pairs: 85, leaflet: [0.46, 0.032], spines: 0.16, bases: 55,                 // leaflet pairs a frond; a leaflet's length, width; the base's share that is spines; old leaf bases under the crown
        close: 2.2,
    },
    willow: {
        name: 'Salix canariensis', height: 9, radius: 0.16, stems: 3, lean: [8, 26], stemLen: [0.7, 1], bark: '5e5648', leaf: '587e38',
        orders: [
            { seg: 0.4, tip: 0.12, up: 0.05, wander: 0.14 },
            { from: 0.25, to: 0.97, every: 0.6, per: 1, turn: 137.5, angle: [55, 35], ratio: 0.55, env: 'dome', thick: 0.55, seg: 0.3, tip: 0.2, up: 0.06, wander: 0.18 },
            { from: 0.2, to: 0.97, every: 0.34, per: 1, turn: 137.5, angle: [45, 35], ratio: 0.5, env: 'cone', thick: 0.5, seg: 0.2, tip: 0.3, up: -0.02, wander: 0.22 },
            // long whippy shoots that arch over under their own leaves
            { from: 0.15, to: 0.98, every: 0.16, per: 1, turn: 137.5, angle: [40, 32], ratio: 0.6, env: 'flat', thick: 0.55, seg: 0.1, tip: 0.5, up: -0.22, wander: 0.25 },
        ],
        leaves: { span: 0.7, every: 0.026, per: 1, turn: 144, angle: 48, droop: 0.35, shape: 'blade', len: 0.105, wid: 0.022, wideAt: 0.4, fold: 0.1 },
        close: 0.9,
    },
    mangrove: {
        name: 'Rhizophora mangle', height: 7, radius: 0.13, stems: 1, lean: [2, 8], stemLen: [1, 1], bark: '5a4a40', leaf: '3f5f3a',
        // the stem stands on prop roots that leave it between these heights, arch out and down, and fork above the mud
        props: { n: 12, y: [0.5, 2.6], reach: [0.9, 2.8], fork: 0.55, drops: 7 },
        orders: [
            { seg: 0.3, tip: 0.12, up: 0.04, wander: 0.2 },
            { from: 0.36, to: 0.95, every: 0.45, per: 1, turn: 137.5, angle: [72, 45], ratio: 0.62, env: 'dome', thick: 0.6, seg: 0.25, tip: 0.2, up: 0.05, wander: 0.2 },
            { from: 0.25, to: 0.97, every: 0.34, per: 2, turn: 90, angle: [55, 45], ratio: 0.45, env: 'cone', thick: 0.55, seg: 0.18, tip: 0.3, up: 0.05, wander: 0.25 },
            { from: 0.2, to: 0.98, every: 0.2, per: 2, turn: 90, angle: [50, 42], ratio: 0.4, env: 'flat', thick: 0.6, seg: 0.1, tip: 0.5, up: 0.08, wander: 0.3 },
        ],
        // opposite, elliptic, thick, 8-15 x 4-6 cm, a rosette of a few pairs at each twig's end only
        leaves: { span: 0.14, every: 0.02, per: 2, turn: 90, angle: 50, droop: 0.05, shape: 'blade', len: 0.115, wid: 0.052, wideAt: 0.5, fold: 0.08 },
        close: 1.0,
    },
};
export const KINDS = Object.keys(SPECIES);

// ---------- the mesh ----------
function mesh() {
    const m = { pos: [], col: [], leaf: [], card: [], wood: 0, leaves: 0, leafTris: 0, axes: [0, 0, 0, 0, 0] };
    const none = [0, 0, 0, 0];
    m.tri = (a, b, c, color, isLeaf, ca = none, cb = none, cc = none) => {
        m.pos.push(a[0], a[1], a[2], b[0], b[1], b[2], c[0], c[1], c[2]);
        m.card.push(ca[0], ca[1], ca[2], ca[3], cb[0], cb[1], cb[2], cb[3], cc[0], cc[1], cc[2], cc[3]);
        for (let i = 0; i < 3; i++) { m.col.push(color[0], color[1], color[2]); m.leaf.push(isLeaf); }
        if (isLeaf) m.leafTris++; else m.wood++;
    };
    return m;
}
// a tapering tube along points [{ p, r }]: as many sides as its thickness needs (a twig is three)
function tube(m, pts, color) {
    const r0 = pts[0].r, sides = r0 < 0.012 ? 3 : r0 < 0.05 ? 4 : r0 < 0.14 ? 6 : 9;
    let u = perp(norm(sub(pts[1].p, pts[0].p))), prev = null;
    for (let i = 0; i < pts.length; i++) {
        const d = norm(sub(pts[Math.min(i + 1, pts.length - 1)].p, pts[Math.max(i - 1, 0)].p));
        u = norm(sub(u, mul(d, dot(u, d))));
        const v = cross(d, u), ring = [];
        for (let k = 0; k < sides; k++) {
            const a = k / sides * 2 * Math.PI;
            ring.push(add(pts[i].p, add(mul(u, Math.cos(a) * pts[i].r), mul(v, Math.sin(a) * pts[i].r))));
        }
        if (prev) for (let k = 0; k < sides; k++) {
            const k2 = (k + 1) % sides;
            m.tri(prev[k], prev[k2], ring[k2], color, 0); m.tri(prev[k], ring[k2], ring[k], color, 0);
        }
        prev = ring;
    }
}
// where an axis is at arc length s: its point, its direction, its radius
function along(pts, s) {
    let i = 0;
    while (i < pts.length - 2 && pts[i + 1].s < s) i++;
    const a = pts[i], b = pts[i + 1], t = Math.min(Math.max((s - a.s) / Math.max(b.s - a.s, 1e-9), 0), 1);
    return { p: add(a.p, mul(sub(b.p, a.p), t)), d: norm(sub(b.p, a.p)), r: a.r + (b.r - a.r) * t };
}
const jitter = (c, f) => [c[0] * f, c[1] * f, c[2] * f];

// a leaf: the literal outline, from its base B out along d, its blade across `side`, its face `nrm`
function leaf(m, B, d, side, nrm, L, rnd, color) {
    const c = jitter(color, 0.82 + 0.36 * rnd());
    const l = L.len * (0.8 + 0.4 * rnd());
    if (L.shape === 'needle') { const w = mul(side, L.wid / 2); m.tri(sub(B, w), add(B, w), add(B, mul(d, l)), c, 1); m.leaves++; return; }
    if (L.shape === 'bundle') {   // three needles from one sheath, a few degrees apart
        for (let k = 0; k < 3; k++) {
            const a = k / 3 * 2 * Math.PI, dk = norm(add(d, add(mul(side, 0.1 * Math.cos(a)), mul(nrm, 0.1 * Math.sin(a)))));
            const w = mul(side, L.wid / 2), tip = add(add(B, mul(dk, l)), [0, -L.droop * 0.25 * l, 0]);
            m.tri(sub(B, w), add(B, w), tip, c, 1);
        }
        m.leaves += 3; return;
    }
    // a blade: base, widest at wideAt, tip; folded a little along the midrib (two halves, four triangles)
    const w = L.wid * (0.85 + 0.3 * rnd()) / 2, at = add(B, mul(d, L.wideAt * l));
    const mid = sub(at, mul(nrm, L.fold * w * 2)), lf = sub(at, mul(side, w)), rt = add(at, mul(side, w));
    const tip = add(add(B, mul(d, l)), mul(nrm, -L.droop * 0.3 * l));
    m.tri(B, mid, lf, c, 1); m.tri(B, rt, mid, c, 1); m.tri(lf, mid, tip, c, 1); m.tri(mid, rt, tip, c, 1);
    m.leaves++;
}
// the leaves of an axis: on its last `span` metres, node after node, in the species' arrangement
function leavesAlong(m, pts, total, L, rndAxis, color, st) {
    const rnd = counter(Math.floor(rndAxis() * 4294967296));   // (the leaves' own numbers: the wood is the same however the leaves are drawn)
    if (st.mode === 'spray') { spray(m, pts, total, L, rnd, color); st.tips.push(pts[pts.length - 1].p); return; }
    let phi = rnd() * 2 * Math.PI;
    for (let s = Math.max(total - L.span, 0.02); s < total; s += L.every) {
        const q = along(pts, s), u = perp(q.d), v = cross(q.d, u);
        phi += L.turn * DEG;
        for (let j = 0; j < L.per; j++) {
            const az = phi + j * 2 * Math.PI / L.per, a = L.angle * DEG * (0.85 + 0.3 * rnd());
            const radial = add(mul(u, Math.cos(az)), mul(v, Math.sin(az)));
            let d = norm(add(mul(q.d, Math.cos(a)), mul(radial, Math.sin(a))));
            d = norm(add(d, [0, -L.droop, 0]));
            let side = cross(d, UP);
            side = len(side) < 0.05 ? cross(d, radial) : side;
            side = norm(side);
            leaf(m, add(q.p, mul(radial, q.r)), d, side, cross(side, d), L, rnd, color);
        }
    }
    st.tips.push(pts[pts.length - 1].p);
}

// Step 1 down from the literal tree: the leaves of a shoot without a triangle for each leaf. The wood stays as it
// is; each leafy shoot's end gets two ribbons along it, at right angles (one lying, one standing), and the leaves
// are drawn ON them by the fragment shader (LEAF_SPRAY_GLSL) from the same numbers the literal leaves are built
// from: node after node at the species' spacing, each node turned on by the species' angle, the leaf's own outline.
// Each leaf is drawn on the ribbon nearer its own direction, narrowed by how far it stands out of that ribbon: the
// same leaves in the same places, counted once. card = (metres along the shoot from where leaves begin, metres
// across, the shoot's number, +-its leafy length: + the lying ribbon, - the standing one).
function spray(m, pts, total, L, rnd, color) {
    const s0 = Math.max(total - L.span, 0.02), span = total - s0, a = L.angle * DEG;
    const reach = L.len * 1.2 * Math.cos(a * 0.85), W = L.len * 1.2 * Math.sin(Math.min(a * 1.15, Math.PI / 2)) + L.wid;
    const seed = Math.floor(rnd() * 1e6), n = 3, P = [];
    for (let i = 0; i <= n; i++) { const q = along(pts, s0 + span * i / n); P.push({ p: q.p, d: q.d, u: span * i / n }); }
    P.push({ p: add(P[n].p, mul(P[n].d, reach)), d: P[n].d, u: span + reach });
    let side = cross(P[0].d, UP); side = len(side) < 0.05 ? perp(P[0].d) : norm(side);
    for (let plane = 0; plane < 2; plane++) {
        let prev = null;
        for (const q of P) {
            let s = norm(sub(side, mul(q.d, dot(side, q.d))));
            if (plane) s = cross(q.d, s);
            const w = plane ? -span : span, cur = [sub(q.p, mul(s, W)), add(q.p, mul(s, W)), [q.u, -W, seed, w], [q.u, W, seed, w]];
            if (prev) { m.tri(prev[0], prev[1], cur[1], color, 1, prev[2], prev[3], cur[3]); m.tri(prev[0], cur[1], cur[0], color, 1, prev[2], cur[3], cur[2]); }
            prev = cur;
        }
    }
    m.leaves += Math.ceil(span / L.every) * L.per * (L.shape === 'bundle' ? 3 : 1);
}
// the numbers the shader needs of a species' leaves, and the shader
export function sprayUniforms(kind) {
    const L = SPECIES[kind].leaves;
    if (!L) return { leafA: [1, 1, 0, 0], leafB: [0, 1, 1, 1] };
    return { leafA: [L.every, L.angle * DEG, L.len, L.wid], leafB: [L.shape === 'blade' ? L.wideAt : 0, L.per, L.turn * DEG, L.shape === 'bundle' ? 3 : 1] };
}
export const LEAF_SPRAY_GLSL = `
uniform vec4 leafA;   // metres between nodes, the leaf's angle off the shoot, its length, its width
uniform vec4 leafB;   // where a blade is widest (0: a needle), leaves a node, the turn from node to node, needles a bundle
float sprayHash(uint a, uint b) { uint h = a * 1597334673u ^ b * 3812015801u; h ^= h >> 15; h *= 2246822519u; h ^= h >> 13; return float(h) * (1.0 / 4294967295.0); }
// is this point of a ribbon on a leaf? (card: see spray() in flora.js) tone: that leaf's own level
bool sprayLeaf(vec4 card, out float tone) {
    float every = leafA.x, span = abs(card.w), plane = card.w < 0.0 ? 1.0 : 0.0;
    uint seed = uint(card.z + 0.5);   // (the shoot's number comes through the triangle as a float: round it)
    float phi0 = 6.2832 * sprayHash(seed, 7u);
    int k1 = int(floor(card.x / every)), back = int(ceil(leafA.z * 1.2 * cos(leafA.y * 0.85) / every)) + 1;
    int per = int(leafB.y), nb = int(leafB.w);
    for (int i = 0; i < back; i++) {
        int k = k1 - i;
        if (k < 0) break;
        if (float(k) * every > span) continue;
        for (int j = 0; j < per; j++) {
            float c = cos(phi0 + float(k) * leafB.z + float(j) * 6.2832 / float(per) - plane * 1.5708);
            if (abs(c) < 0.70711) continue;   // (the other ribbon's leaf)
            float l = leafA.z * (0.8 + 0.4 * sprayHash(seed + uint(j), uint(k)));
            for (int b = 0; b < nb; b++) {
                float a = leafA.y + (float(b) - 0.5 * float(nb - 1)) * 0.1;
                vec2 dir = vec2(cos(a), sin(a) * c);
                float lp = l * length(dir);
                dir = normalize(dir);
                vec2 q = vec2(card.x - float(k) * every, card.y);
                float t = dot(q, dir) / lp;
                if (t <= 0.0 || t >= 1.0) continue;
                float w = leafB.x > 0.0 ? (t < leafB.x ? t / leafB.x : (1.0 - t) / (1.0 - leafB.x)) : 1.0 - t;
                if (abs(q.x * dir.y - q.y * dir.x) < 0.5 * leafA.w * w) { tone = 0.82 + 0.36 * sprayHash(seed + uint(j) + 31u, uint(k)); return true; }
            }
        }
    }
    return false;
}
`;

// an axis and everything it bears
function shoot(m, S, o, rnd, st) {
    const A = S.orders[o.order], n = Math.max(2, Math.round(o.len / A.seg)), step = o.len / n;
    let d = o.d, p = o.p;
    const pts = [{ p, r: o.r * (o.order === 0 ? 1.7 : 1), s: 0 }];
    for (let i = 1; i <= n; i++) {
        const t = i / n;
        d = norm(add(d, add([0, A.up * step, 0], mul([rnd() - 0.5, rnd() - 0.5, rnd() - 0.5], 2 * A.wander * step))));
        p = add(p, mul(d, step));
        const flare = o.order === 0 ? 1 + 0.7 * Math.exp(-t * o.len / 0.35) : 1;   // the stem's foot spreads into the roots
        pts.push({ p, r: Math.max(o.r * (1 - (1 - A.tip) * Math.pow(t, 0.85)) * flare, 0.0025), s: t * o.len });
    }
    tube(m, pts, jitter(st.bark, 0.9 + 0.2 * rnd()));
    m.axes[o.order]++;
    if (o.order === 0) st.top = Math.max(st.top, p[1]);
    const C = S.orders[o.order + 1];
    if (C) {
        let phi = rnd() * 2 * Math.PI;
        for (let s = C.from * o.len + C.every * rnd(); s < C.to * o.len; s += C.every * (0.7 + 0.6 * rnd())) {
            const q = along(pts, s), t = (s / o.len - C.from) / (C.to - C.from), u = perp(q.d), v = cross(q.d, u);
            phi += C.turn * DEG * (0.9 + 0.2 * rnd());
            const env = C.env === 'cone' ? 1 - 0.8 * t : C.env === 'dome' ? 0.55 + 0.45 * Math.sin(Math.PI * Math.min(t * 1.25, 1)) : 1;
            for (let j = 0; j < C.per; j++) {
                const az = phi + j * 2 * Math.PI / C.per + (C.per > 2 ? 0.3 * (rnd() - 0.5) : 0);
                const a = (C.angle[0] + (C.angle[1] - C.angle[0]) * t) * DEG * (0.88 + 0.24 * rnd());
                const radial = add(mul(u, Math.cos(az)), mul(v, Math.sin(az)));
                const L = o.len * C.ratio * env * (0.75 + 0.5 * rnd());
                if (L < 0.06 * (S.leaves.span > 0.2 ? 1 : 0.3)) continue;
                shoot(m, S, { p: q.p, d: norm(add(mul(q.d, Math.cos(a)), mul(radial, Math.sin(a)))), len: L,
                    r: Math.max(q.r * C.thick * Math.sqrt(env), 0.003), order: o.order + 1 }, rnd, st);
            }
        }
    }
    if (o.order >= 1) leavesAlong(m, pts, o.len, S.leaves, rnd, st.leaf, st);
    return pts;
}

// the prop roots of a mangrove: each leaves the stem, arches out and down to the mud, most fork on the way
function props(m, S, rnd, st, lean) {
    const P = S.props, root = (from, az, reach, r, fork) => {
        const out = [Math.cos(az), 0, Math.sin(az)], pts = [], n = 9;
        for (let i = 0; i <= n; i++) {
            const t = i / n, x = reach * Math.pow(t, 0.75), y = from[1] * (1 - Math.pow(t, 1.9)) + 0.12 * Math.sin(Math.PI * t) * reach;
            pts.push({ p: [from[0] + out[0] * x, Math.max(y, -0.15) * (i === n ? 0 : 1) - (i === n ? 0.15 : 0), from[2] + out[2] * x], r: r * (1 - 0.45 * t) });
        }
        tube(m, pts, jitter(st.bark, 0.85 + 0.25 * rnd())); m.axes[4]++;
        if (fork && rnd() < P.fork) { const k = 4 + Math.floor(rnd() * 3); root(pts[k].p, az + (rnd() < 0.5 ? -1 : 1) * (0.5 + 0.5 * rnd()), reach * 0.45 * (0.7 + 0.6 * rnd()), pts[k].r * 0.75, false); }
    };
    let phi = rnd() * 6.283;
    for (let i = 0; i < P.n; i++) {
        phi += 137.5 * DEG;
        const y = P.y[0] + (P.y[1] - P.y[0]) * (i + rnd()) / P.n;
        root([lean[0] * y, y, lean[2] * y], phi, (P.reach[0] + (P.reach[1] - P.reach[0]) * (y - P.y[0]) / (P.y[1] - P.y[0])) * (0.8 + 0.4 * rnd()), S.radius * (0.3 + 0.2 * rnd()), true);
    }
}

// the palm: no branching at all. A column of old leaf scars, old leaf bases under the crown, and one spiral of
// fronds: the youngest upright in the middle, each older one lower, the oldest hanging; each frond a rachis
// bending under its weight with leaflets in pairs, the lowest pairs short spines.
function palm(m, S, rnd, st) {
    const pts = [], n = 42, lean = norm([0.05 * (rnd() - 0.5), 1, 0.05 * (rnd() - 0.5)]);
    for (let i = 0; i <= n; i++) {
        const t = i / n, ring = i % 2 ? 1.0 : 0.93;   // the rings of leaf scars
        pts.push({ p: mul(lean, t * S.trunk), r: S.radius * ring * (1 + 0.35 * Math.exp(-t * S.trunk / 0.5) + 0.12 * Math.max(0, t - 0.85) / 0.15) });
    }
    tube(m, pts, st.bark); m.axes[0]++;
    const top = mul(lean, S.trunk);
    let phi = rnd() * 6.283;
    for (let i = 0; i < S.bases; i++) {   // cut leaf bases: the "pineapple" below the crown
        phi += S.turn * DEG;
        const y = S.trunk - 1.5 * (i / S.bases), out = [Math.cos(phi), 0, Math.sin(phi)], b = add(mul(lean, y), mul(out, S.radius * 0.95));
        const d = norm(add(out, [0, 0.9, 0])), s = perp(d);
        const e = add(b, mul(d, 0.3 + 0.2 * rnd()));
        m.tri(add(b, mul(s, 0.09)), sub(b, mul(s, 0.09)), e, jitter(st.bark, 0.8 + 0.3 * rnd()), 0);
        m.tri(add(b, mul(s, 0.09)), e, add(add(b, mul(out, 0.1)), mul(d, 0.1)), jitter(st.bark, 0.7), 0);
    }
    for (let i = 0; i < S.fronds; i++) {
        phi += S.turn * DEG;
        const age = i / (S.fronds - 1), el = (S.erect + (S.hang - S.erect) * Math.pow(age, 1.25)) * DEG * (0.94 + 0.12 * rnd());
        const out = [Math.cos(phi), 0, Math.sin(phi)], L = S.frondLen * (0.82 + 0.3 * rnd()) * (0.75 + 0.25 * Math.sin(Math.PI * Math.min(age * 1.6 + 0.2, 1)));
        let d = norm(add(mul(lean, Math.cos(el)), mul(out, Math.sin(el)))), p = add(top, mul(out, S.radius * 0.5 * age)), R = [], segs = 14;
        for (let k = 0; k <= segs; k++) {
            R.push({ p, r: 0.045 * (1 - 0.85 * k / segs), s: k / segs * L, d });
            d = norm(add(d, [0, -0.085 * (0.4 + age) * (k / segs + 0.3), 0]));   // the rachis arches under its own weight
            p = add(p, mul(d, L / segs));
        }
        tube(m, R, jitter(st.leaf, 0.7)); m.axes[1]++;
        const color = jitter(st.leaf, (0.8 + 0.3 * rnd()) * (1 - 0.25 * Math.max(0, age - 0.8) / 0.2));
        for (let k = 0; k < S.pairs; k++) {
            const t = 0.06 + 0.94 * (k + 0.5) / S.pairs, q = along(R, t * L);
            let side = cross(q.d, UP); side = norm(len(side) < 0.05 ? cross(q.d, out) : side);
            const upv = cross(side, q.d), spine = t < S.spines;
            const ll = spine ? 0.14 : S.leaflet[0] * (0.55 + 0.45 * Math.sin(Math.PI * Math.min((t - S.spines) / (1 - S.spines) * 0.9 + 0.1, 1))) * (0.85 + 0.3 * rnd());
            for (const sg of [-1, 1]) {
                // a leaflet leaves the rachis forward and a little upward (the frond is a shallow V), and droops at its end
                const ld = norm(add(add(mul(q.d, 0.62), mul(side, sg * 0.78)), mul(upv, 0.32 + 0.2 * rnd())));
                const w = mul(q.d, (spine ? 0.006 : S.leaflet[1]) / 2), tip = add(add(q.p, mul(ld, ll)), [0, spine ? 0 : -0.22 * ll, 0]);
                m.tri(sub(q.p, w), add(q.p, w), tip, color, 1); m.leaves++;
            }
        }
        st.tips.push(R[segs].p);
    }
    st.top = S.trunk + S.frondLen * 0.9;
}

export function build(kind, seed = 42, opts = {}) {
    const S = SPECIES[kind], rnd = counter(seed * 7919 + KINDS.indexOf(kind) * 104729 + 1), m = mesh();
    const st = { bark: hex(S.bark), leaf: hex(S.leaf), tips: [], top: 0, mode: opts.leaves || 'literal' };
    if (S.palm) palm(m, S, rnd, st);
    else {
        let phi = rnd() * 6.283;
        for (let k = 0; k < S.stems; k++) {
            phi += 2 * Math.PI / S.stems * (0.8 + 0.4 * rnd());
            const lean = (S.lean[0] + (S.lean[1] - S.lean[0]) * (S.stems > 1 ? rnd() : 0.5)) * DEG;
            const d = [Math.sin(lean) * Math.cos(phi), Math.cos(lean), Math.sin(lean) * Math.sin(phi)];
            const L = S.height * (k === 0 ? 1 : S.stemLen[0] + (S.stemLen[1] - S.stemLen[0]) * rnd());
            const base = S.stems > 1 ? [Math.cos(phi) * S.radius * 1.2, 0, Math.sin(phi) * S.radius * 1.2] : [0, 0, 0];
            if (S.props) props(m, S, rnd, st, d);
            shoot(m, S, { p: base, d, len: L, r: S.radius * (k === 0 ? 1 : 0.6 + 0.3 * rnd()) * (S.props ? 0.8 : 1), order: 0 }, rnd, st);
        }
        if (S.props) for (let i = 0; i < S.props.drops; i++) {   // aerial roots let down from the limbs
            const t = st.tips[Math.floor(rnd() * st.tips.length)];
            if (t[1] > 1.5 && t[1] < S.height * 0.6) { tube(m, [{ p: t, r: 0.012 }, { p: [t[0] + 0.1 * (rnd() - 0.5), t[1] * 0.5, t[2] + 0.1 * (rnd() - 0.5)], r: 0.01 }, { p: [t[0], -0.1, t[2]], r: 0.008 }], st.bark); m.axes[4]++; }
        }
    }
    // a leafy shoot's end on the tree's +x side at mid height: where to stand to look at the leaves
    let focus = st.tips[0], best = -1e9;
    for (const t of st.tips) { const v = t[0] - 0.5 * Math.abs(t[1] - 0.55 * st.top) - 0.3 * Math.abs(t[2]); if (v > best) { best = v; focus = t; } }
    return { kind, name: S.name, positions: new Float32Array(m.pos), colors: new Float32Array(m.col), leaf: new Float32Array(m.leaf), card: new Float32Array(m.card), height: st.top, focus, close: S.close,
        stats: { leaves: m.leaves, leafTriangles: m.leafTris, woodTriangles: m.wood, axes: m.axes.slice() } };
}
export default { SPECIES, KINDS, build, sprayUniforms, LEAF_SPRAY_GLSL };
