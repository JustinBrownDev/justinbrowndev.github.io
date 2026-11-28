// Traversal graph generator. Pure data — no rendering, no three.js.
//
// The graph is the source of truth; meshes and collision are derived from it.
//
//   node: a flat platform
//     { id, x, z, size, h, sides: { N|E|S|W: edgeId|null } }
//     (x, z) is the centre, size the square footprint, h the walking-surface height.
//
//   edge: a walkable connection between two nodes, leaving from one side of each
//     { id, kind: 'path'|'ramp', from, to, fromSide, toSide,
//       start: {x, z}, end: {x, z}, width, h0, h1 }
//     start/end are the centres of the edge's two ends, at heights h0/h1.
//     'path' is flat (h0 === h1); 'ramp' slopes.
//
// The graph grows from a single root node (graph.root, always 'n0'), which is
// where the player spawns. Nothing touches the floor: every node is at least
// minHeight up.
//
// Coordinates: metres. E = +x, W = -x, S = +z, N = -z. Edges run along the axes.

export const TRAVERSAL_DEFAULTS = Object.freeze({
    seed: 1,
    extent: 60,           // the web stays within ±extent metres of the origin
    edgeCount: 120,       // target number of edges (paths + ramps)
    padSize: [3, 6],      // platform footprint, metres [min, max]
    edgeLength: [4, 12],  // horizontal length of a path/ramp [min, max]
    edgeWidth: [2, 3],    // walkable width of a path/ramp [min, max]
    rampChance: 0.55,     // when extending: ramp vs flat path
    slopeDeg: [8, 25],    // ramp steepness [min, max]
    rootHeight: 6,        // height of the spawn platform
    minHeight: 2,         // lowest platform surface (keeps the web off the floor)
    maxHeight: 18,        // highest platform surface
    headroom: 3,          // min vertical gap between stacked pieces
    loopChance: 0.35,     // chance to try joining an existing platform before building a new one
    slabThickness: 0.4,   // structural thickness of platforms and edges
    maxAttempts: 5000,
});

const SIDES = Object.freeze({
    N: { dx: 0, dz: -1, opposite: 'S' },
    E: { dx: 1, dz: 0, opposite: 'W' },
    S: { dx: 0, dz: 1, opposite: 'N' },
    W: { dx: -1, dz: 0, opposite: 'E' },
});
const SIDE_KEYS = Object.keys(SIDES);
const EPS = 1e-6;

function mulberry32(seed) {
    let a = seed >>> 0;
    return function () {
        a = (a + 0x6D2B79F5) >>> 0;
        let t = a;
        t = Math.imul(t ^ (t >>> 15), t | 1);
        t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
}

export function generateTraversalGraph(overrides = {}) {
    const s = { ...TRAVERSAL_DEFAULTS, ...overrides };
    const rand = mulberry32(s.seed);
    const range = ([lo, hi]) => lo + rand() * (hi - lo);
    const pick = (list) => list[Math.floor(rand() * list.length)];
    const t = s.slabThickness;

    const nodes = [];
    const edges = [];
    // Every placed piece also gets a box used to keep pieces from intersecting.
    const boxes = []; // { owner, minX, maxX, minZ, maxZ, minY, maxY }

    const nodeBox = (n) => ({
        owner: n.id,
        minX: n.x - n.size / 2, maxX: n.x + n.size / 2,
        minZ: n.z - n.size / 2, maxZ: n.z + n.size / 2,
        minY: n.h - t, maxY: n.h,
    });
    const edgeBox = (e) => {
        const alongX = e.start.z === e.end.z;
        const hw = e.width / 2;
        return {
            owner: e.id,
            minX: Math.min(e.start.x, e.end.x) - (alongX ? 0 : hw),
            maxX: Math.max(e.start.x, e.end.x) + (alongX ? 0 : hw),
            minZ: Math.min(e.start.z, e.end.z) - (alongX ? hw : 0),
            maxZ: Math.max(e.start.z, e.end.z) + (alongX ? hw : 0),
            minY: Math.min(e.h0, e.h1) - t, maxY: Math.max(e.h0, e.h1),
        };
    };
    // Two pieces conflict if their footprints overlap and there isn't enough
    // headroom between them to walk underneath.
    const conflicts = (a, b) => {
        const planOverlap = a.minX < b.maxX - EPS && b.minX < a.maxX - EPS
            && a.minZ < b.maxZ - EPS && b.minZ < a.maxZ - EPS;
        if (!planOverlap) return false;
        return !(a.minY >= b.maxY + s.headroom || b.minY >= a.maxY + s.headroom);
    };
    const fits = (box, ignore = []) => {
        if (Math.max(Math.abs(box.minX), Math.abs(box.maxX), Math.abs(box.minZ), Math.abs(box.maxZ)) > s.extent) return false;
        return boxes.every(b => ignore.includes(b.owner) || !conflicts(box, b));
    };

    const makeNode = (x, z, size, h) => ({
        id: 'n' + nodes.length, x, z, size, h,
        sides: { N: null, E: null, S: null, W: null },
    });
    const addNode = (n) => { nodes.push(n); boxes.push(nodeBox(n)); return n; };
    const addEdge = (e, a, b) => {
        edges.push(e);
        boxes.push(edgeBox(e));
        a.sides[e.fromSide] = e.id;
        b.sides[e.toSide] = e.id;
        return e;
    };
    const freeSides = (n) => SIDE_KEYS.filter(k => !n.sides[k]);
    const maxSlope = Math.tan(s.slopeDeg[1] * Math.PI / 180);

    // Build a new platform off `a`'s `side`.
    function tryExtend(a, side) {
        const d = SIDES[side];
        const length = range(s.edgeLength);
        const width = Math.min(range(s.edgeWidth), a.size);
        const size = Math.max(range(s.padSize), width);

        let h1 = a.h;
        let kind = 'path';
        if (rand() < s.rampChance) {
            kind = 'ramp';
            const rise = length * Math.tan(range(s.slopeDeg) * Math.PI / 180);
            let up = rand() < 0.5;
            if (up && a.h + rise > s.maxHeight) up = false;
            if (!up && a.h - rise < s.minHeight) up = a.h + rise <= s.maxHeight;
            h1 = up ? Math.min(s.maxHeight, a.h + rise) : Math.max(s.minHeight, a.h - rise);
            if (Math.abs(h1 - a.h) < EPS) return false;
        }

        const start = { x: a.x + d.dx * a.size / 2, z: a.z + d.dz * a.size / 2 };
        const end = { x: start.x + d.dx * length, z: start.z + d.dz * length };
        const b = makeNode(end.x + d.dx * size / 2, end.z + d.dz * size / 2, size, h1);
        const e = {
            id: 'e' + edges.length, kind, from: a.id, to: b.id,
            fromSide: side, toSide: d.opposite, start, end, width, h0: a.h, h1,
        };
        if (!fits(nodeBox(b)) || !fits(edgeBox(e), [a.id])) return false;
        addNode(b);
        addEdge(e, a, b);
        return true;
    }

    // Join `a`'s `side` to an existing platform straight ahead (makes loops).
    function tryClose(a, side) {
        const d = SIDES[side];
        const crossIsX = d.dx === 0;
        let best = null;
        for (const b of nodes) {
            if (b === a || b.sides[d.opposite]) continue;
            const along = (b.x - a.x) * d.dx + (b.z - a.z) * d.dz;
            const gap = along - a.size / 2 - b.size / 2;
            if (gap < s.edgeLength[0] || gap > s.edgeLength[1]) continue;
            const rise = Math.abs(b.h - a.h);
            if (rise / gap > maxSlope + EPS) continue;
            // The edge has to fit across both platforms' facing sides.
            const ac = crossIsX ? a.x : a.z;
            const bc = crossIsX ? b.x : b.z;
            const width = Math.min(range(s.edgeWidth), a.size, b.size);
            const lo = Math.max(ac - a.size / 2, bc - b.size / 2) + width / 2;
            const hi = Math.min(ac + a.size / 2, bc + b.size / 2) - width / 2;
            if (lo > hi + EPS) continue;
            const c = (lo + hi) / 2;
            const startAlong = (crossIsX ? a.z : a.x) + (crossIsX ? d.dz : d.dx) * a.size / 2;
            const endAlong = startAlong + (crossIsX ? d.dz : d.dx) * gap;
            const start = crossIsX ? { x: c, z: startAlong } : { x: startAlong, z: c };
            const end = crossIsX ? { x: c, z: endAlong } : { x: endAlong, z: c };
            const e = {
                id: 'e' + edges.length, kind: rise < EPS ? 'path' : 'ramp', from: a.id, to: b.id,
                fromSide: side, toSide: d.opposite, start, end, width, h0: a.h, h1: b.h,
            };
            if (!fits(edgeBox(e), [a.id, b.id])) continue;
            if (!best || gap < best.gap) best = { gap, e, b };
        }
        if (!best) return false;
        addEdge(best.e, a, best.b);
        return true;
    }

    // Root: the spawn platform at the origin. Everything else grows from it.
    const root = addNode(makeNode(0, 0, s.padSize[1], Math.min(Math.max(s.rootHeight, s.minHeight), s.maxHeight)));

    // Grow the web from random platforms that still have an open side.
    for (let attempt = 0; attempt < s.maxAttempts && edges.length < s.edgeCount; attempt++) {
        const open = nodes.filter(n => freeSides(n).length);
        if (!open.length) break;
        const a = pick(open);
        const side = pick(freeSides(a));
        if (rand() < s.loopChance && tryClose(a, side)) continue;
        tryExtend(a, side);
    }

    // Weave: join any still-open side to an aligned platform ahead, so the web has loops.
    for (const a of nodes) {
        for (const side of freeSides(a)) tryClose(a, side);
    }

    return { settings: s, root: root.id, nodes, edges };
}

// Edges touching a node, as { edge, other } pairs.
export function neighbors(graph, nodeId) {
    const out = [];
    for (const edge of graph.edges) {
        if (edge.from === nodeId) out.push({ edge, other: edge.to });
        else if (edge.to === nodeId) out.push({ edge, other: edge.from });
    }
    return out;
}
