// Grower: builds one chunk's graph from its root, as a back-and-forth between
// topology (what to propose) and geometry (whether/how it fits).
//
// For a frontier node, pick an open port and:
//   1. propose — join an existing node ahead, or extend a new branch
//      (length, width, flat path or ramp up/down);
//   2. fit — test against the space map; geometry may modulate the proposal
//      (go over/under whatever blocks it within slope limits, or shorten it);
//   3. commit node + edge + claims together, or after `attemptsPerPort`
//      failures prune the port (the branch just stops; reason recorded).
// Growth continues until every port is resolved — the chunk is saturated.
//
// Pure function of (settings, cx, cz).

import { SIDES, SIDE_KEYS, chunkKey } from './settings.js';
import { createRandom, hashInts } from './rng.js';
import { createSpaceMap } from './space-map.js';
import { nodeBox, edgeBox } from './graph-store.js';

const SALT_GROW = 0x67726f77;
const EPS = 1e-6;

export function chunkCore(s, cx, cz) {
    const C = s.chunkSize;
    return { minX: cx * C, maxX: (cx + 1) * C, minZ: cz * C, maxZ: (cz + 1) * C };
}

export const insideRect = (r, x, z) => x >= r.minX && x < r.maxX && z >= r.minZ && z < r.maxZ;

// Box fully inside rect `r` shrunk by `pad` (negative pad grows it).
export const boxWithin = (box, r, pad) =>
    box.minX >= r.minX + pad - EPS && box.maxX <= r.maxX - pad + EPS &&
    box.minZ >= r.minZ + pad - EPS && box.maxZ <= r.maxZ - pad + EPS;

// A straight connection from `a`'s `side` face to the facing side of `b`,
// centred where both faces overlap. Null if they don't line up.
export function alignedEdge(a, side, b, width) {
    const d = SIDES[side];
    const alongX = d.dx !== 0;
    const dir = alongX ? d.dx : d.dz;
    const along = alongX ? (b.x - a.x) * dir : (b.z - a.z) * dir;
    const gap = along - a.size / 2 - b.size / 2;
    if (gap <= EPS) return null;
    const ac = alongX ? a.z : a.x, bc = alongX ? b.z : b.x;
    const w = Math.min(width, a.size, b.size);
    const lo = Math.max(ac - a.size / 2, bc - b.size / 2) + w / 2;
    const hi = Math.min(ac + a.size / 2, bc + b.size / 2) - w / 2;
    if (lo > hi + EPS) return null;
    const c = (lo + hi) / 2;
    const s0 = (alongX ? a.x : a.z) + dir * a.size / 2;
    const s1 = s0 + dir * gap;
    return {
        start: alongX ? { x: s0, z: c } : { x: c, z: s0 },
        end: alongX ? { x: s1, z: c } : { x: c, z: s1 },
        width: w,
        gap,
    };
}

// The part of a border an edge crosses must stay `margin` away from chunk
// corners, so stitching across one border never interacts with another.
export function crossesAwayFromCorners(core, side, start, width, margin) {
    const alongX = SIDES[side].dx !== 0;
    const c = alongX ? start.z : start.x;
    const lo = alongX ? core.minZ : core.minX;
    const hi = alongX ? core.maxZ : core.maxX;
    return c - width / 2 >= lo + margin - EPS && c + width / 2 <= hi - margin + EPS;
}

// Owners a new edge at node `n` may touch: the node itself and its own edges.
export function incidentOwners(n) {
    const out = new Set([n.id]);
    for (const k of SIDE_KEYS) if (n.ports[k]?.edge) out.add(n.ports[k].edge);
    return out;
}

export function growChunk(s, cx, cz) {
    const key = chunkKey(cx, cz);
    const rng = createRandom(hashInts(s.seed, cx, cz, SALT_GROW));
    const t = s.slabThickness;
    const core = chunkCore(s, cx, cz);
    const inset = s.clearance / 2;
    const tanMax = Math.tan(s.slopeDeg[1] * Math.PI / 180);
    const space = createSpaceMap(s);
    const nodes = [];
    const edges = [];
    const reached = { N: false, E: false, S: false, W: false }; // chunk sides a feeler has crossed

    const makeNode = (parent, side, x, z, size, h, feeler) => ({
        id: parent ? `${parent.id}.${SIDES[side].index}` : `${key}:n0`,
        chunk: key,
        parent: parent ? parent.id : null,
        depth: parent ? parent.depth + 1 : 0,
        x, z, size, h,
        feeler,
        state: feeler ? 'closed' : 'open',
        prune: null,
        ports: { N: null, E: null, S: null, W: null },
    });

    const makeEdge = (n, side, to, geo, h1) => ({
        id: `${n.id}>${side}`,
        chunk: key,
        kind: Math.abs(h1 - n.h) < EPS ? 'path' : 'ramp',
        from: n.id, to: to.id,
        fromSide: side, toSide: SIDES[side].opposite,
        start: geo.start, end: geo.end, width: geo.width,
        h0: n.h, h1,
        state: 'active', prune: null,
    });

    function commitEdge(n, side, b, e) {
        edges.push(e);
        space.insert(edgeBox(e, t));
        n.ports[side] = { edge: e.id };
        b.ports[SIDES[side].opposite] = { edge: e.id };
    }

    // --- Fit a new branch: n --side--> new node at height h1, edge length L ---
    function fitExtend(n, side, L, w, size, h1) {
        if (h1 < s.minHeight - EPS || h1 > s.maxHeight + EPS) return { reason: 'height' };
        if (Math.abs(h1 - n.h) > L * tanMax + EPS) return { reason: 'slope' };
        const d = SIDES[side];
        const start = { x: n.x + d.dx * n.size / 2, z: n.z + d.dz * n.size / 2 };
        const end = { x: start.x + d.dx * L, z: start.z + d.dz * L };
        const bx = end.x + d.dx * size / 2, bz = end.z + d.dz * size / 2;
        const feeler = !insideRect(core, bx, bz);
        const b = makeNode(n, side, bx, bz, size, h1, feeler);
        const e = makeEdge(n, side, b, { start, end, width: w }, h1);
        const nb = nodeBox(b, t), eb = edgeBox(e, t);
        if (!feeler) {
            if (!boxWithin(nb, core, inset) || !boxWithin(eb, core, inset)) return { reason: 'border' };
        } else {
            // One hop across one border, clear of corners, ending inside the margin.
            if (!boxWithin(nb, core, -s.margin)) return { reason: 'margin' };
            if (!crossesAwayFromCorners(core, side, start, w, s.margin)) return { reason: 'corner' };
        }
        const touching = incidentOwners(n);
        const blockers = [...space.blockers(nb), ...space.blockers(eb, o => touching.has(o))];
        if (blockers.length) return { reason: 'blocked', blockers };
        return { ok: true, b, e };
    }

    function tryExtend(n, side) {
        const L0 = rng.range(s.edgeLength);
        const w = Math.min(rng.range(s.edgeWidth), n.size);
        const size = Math.max(rng.range(s.padSize), w);
        let rise = 0;
        if (rng.chance(s.rampChance)) {
            rise = L0 * Math.tan(rng.range(s.slopeDeg) * Math.PI / 180) * (rng.chance(0.5) ? 1 : -1);
            const h = n.h + rise;
            if (h > s.maxHeight || h < s.minHeight) rise = -rise; // turn around at the height limits
        }
        let last = { reason: 'none' };
        const lengths = [L0];
        if (L0 * 0.6 >= s.edgeLength[0]) lengths.push(L0 * 0.6);
        for (const L of lengths) {
            // Proposed height first, then over/under whatever blocks it.
            const heights = [n.h + rise * L / L0];
            const tried = [];
            while (heights.length && tried.length < 6) {
                const h1 = heights.shift();
                if (tried.some(h => Math.abs(h - h1) < 1e-3)) continue;
                tried.push(h1);
                const r = fitExtend(n, side, L, w, size, h1);
                if (r.ok) return r;
                last = r;
                if (r.reason === 'blocked') {
                    for (const bl of r.blockers) heights.push(bl.maxY + s.headroom + t, bl.minY - s.headroom);
                }
            }
        }
        return last;
    }

    // --- Join an existing node straight ahead (a loop) ---
    function tryJoin(n, side) {
        const opp = SIDES[side].opposite;
        const width = rng.range(s.edgeWidth);
        let best = null;
        for (const b of nodes) {
            if (b === n || b.feeler || b.ports[opp] !== null) continue;
            const geo = alignedEdge(n, side, b, width);
            if (!geo || geo.gap < s.edgeLength[0] - EPS || geo.gap > s.edgeLength[1] + EPS) continue;
            if (Math.abs(b.h - n.h) > geo.gap * tanMax + EPS) continue;
            const e = makeEdge(n, side, b, geo, b.h);
            const eb = edgeBox(e, t);
            if (!boxWithin(eb, core, inset)) continue;
            const touching = new Set([...incidentOwners(n), ...incidentOwners(b)]);
            if (space.blockers(eb, o => touching.has(o)).length) continue;
            if (!best || geo.gap < best.gap) best = { gap: geo.gap, b, e };
        }
        if (!best) return false;
        commitEdge(n, side, best.b, best.e);
        return true;
    }

    function resolvePort(n, side) {
        let last = null;
        for (let i = 0; i < s.attemptsPerPort; i++) {
            if (rng.chance(s.joinChance) && tryJoin(n, side)) return;
            const r = tryExtend(n, side);
            if (r.ok) {
                nodes.push(r.b);
                space.insert(nodeBox(r.b, t));
                commitEdge(n, side, r.b, r.e);
                if (r.b.feeler) reached[side] = true;
                else frontier.push(r.b);
                return;
            }
            last = r;
        }
        n.ports[side] = {
            pruned: {
                reason: last.reason,
                ...(last.blockers ? { blockers: [...new Set(last.blockers.map(b => b.owner))].slice(0, 4) } : {}),
            },
        };
    }

    // --- Root ---
    const rootSize = s.padSize[1];
    const pad = inset + rootSize / 2;
    const root = makeNode(null, null,
        core.minX + pad + rng.next() * (s.chunkSize - 2 * pad),
        core.minZ + pad + rng.next() * (s.chunkSize - 2 * pad),
        rootSize,
        Math.min(Math.max(rng.range(s.rootHeight), s.minHeight), s.maxHeight),
        false);
    nodes.push(root);
    space.insert(nodeBox(root, t));

    // --- Grow until saturated ---
    const frontier = [root];
    while (frontier.length) {
        const i = Math.floor(rng.next() * frontier.length);
        const n = frontier[i];
        const open = SIDE_KEYS.filter(k => n.ports[k] === null);
        if (!open.length) {
            n.state = 'closed';
            frontier.splice(i, 1);
            continue;
        }
        const side = rng.weighted(open, k => 1 + (reached[k] ? 0 : s.sideIntent));
        resolvePort(n, side);
    }

    return { key, cx, cz, core, rootId: root.id, nodes, edges, space };
}
