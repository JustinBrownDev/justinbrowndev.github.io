// Stitching two neighbouring chunks.
//
// Each feeler (a node one chunk grew into the other's core) looks for a node of
// the other chunk's own graph straight ahead of its parent. If the re-pointed
// edge fits — slope, alignment, clear of corners, clear of both chunks' claims
// and of crossings already made — the feeler merges into that node: the feeler
// is pruned with `mergedInto`, its incoming edge now ends at the target. If not,
// the feeler is pruned and its branch stops.
//
// Depends only on the two chunks, in a fixed order, so the result is the same
// no matter when or in which order pairs are stitched.

import { SIDES } from './settings.js';
import { edgeBox, incomingSide } from './graph-store.js';
import { alignedEdge, crossesAwayFromCorners, incidentOwners, insideRect } from './grower.js';

const EPS = 1e-6;

export function stitchPair(store, A, B, s) {
    const t = s.slabThickness;
    const tanMax = Math.tan(s.slopeDeg[1] * Math.PI / 180);

    // Feeler claims are provisional: they never block a stitch.
    const provisional = new Set();
    for (const draft of [A, B]) {
        for (const n of draft.nodes) {
            if (!n.feeler) continue;
            provisional.add(n.id);
            provisional.add(n.ports[incomingSide(n)].edge);
        }
    }

    const feelers = [
        ...A.nodes.filter(n => n.feeler && insideRect(B.core, n.x, n.z)).map(n => [n, A, B]),
        ...B.nodes.filter(n => n.feeler && insideRect(A.core, n.x, n.z)).map(n => [n, B, A]),
    ].sort((a, b) => (a[0].id < b[0].id ? -1 : 1));

    // A port is free for a merge if it has no edge, or only a provisional
    // (feeler) edge — that feeler gives way to the connection from the other side.
    const portFree = (q, side) => !q.ports[side]?.edge || provisional.has(q.ports[side].edge);

    const crossings = [];
    const stats = { merged: 0, pruned: 0, superseded: 0 };
    for (const [f, X, Y] of feelers) {
        if (f.state === 'pruned') continue; // superseded by a merge from the other side
        const edge = store.edges.get(f.ports[incomingSide(f)].edge);
        const P = store.nodes.get(edge.from);
        const side = edge.fromSide;
        const opp = SIDES[side].opposite;
        const touchingP = incidentOwners(P);

        let best = null;
        for (const q of Y.nodes) {
            if (q.feeler || !portFree(q, opp)) continue;
            const geo = alignedEdge(P, side, q, edge.width);
            if (!geo || geo.gap < s.edgeLength[0] - EPS || geo.gap > s.edgeLength[1] + EPS) continue;
            if (Math.abs(q.h - P.h) > geo.gap * tanMax + EPS) continue;
            if (!crossesAwayFromCorners(X.core, side, geo.start, geo.width, s.margin)) continue;
            const candidate = { ...edge, start: geo.start, end: geo.end, width: geo.width, h1: q.h };
            const box = edgeBox(candidate, t);
            const touchingQ = incidentOwners(q);
            if (X.space.blockers(box, o => provisional.has(o) || touchingP.has(o)).length) continue;
            if (Y.space.blockers(box, o => provisional.has(o) || touchingQ.has(o)).length) continue;
            if (crossings.some(c => X.space.conflicts(box, c))) continue;
            if (!best || geo.gap < best.geo.gap) best = { q, geo, box };
        }

        if (best) {
            const held = best.q.ports[opp]?.edge;
            if (held) {
                store.supersedeFeeler(store.edges.get(held).to, edge.id);
                stats.superseded++;
            }
            store.merge(f.id, best.q.id, {
                id: edge.id,
                start: best.geo.start, end: best.geo.end, width: best.geo.width,
                h1: best.q.h,
                kind: Math.abs(best.q.h - P.h) < EPS ? 'path' : 'ramp',
                toSide: opp,
            });
            crossings.push(best.box);
            stats.merged++;
        } else {
            store.pruneFeeler(f.id, 'no-partner');
            stats.pruned++;
        }
    }
    return stats;
}
