// Graph store: the source of truth for the world's topology.
//
//   node {
//     id        'c3,-2:n0.1.3' — chunk + path of port indices from that chunk's root
//     chunk     owning chunk key (the chunk whose core it was grown in / lies in)
//     parent    id of the node it grew from (null for a chunk root)
//     depth     hops from the chunk root
//     x, z, h   footprint centre and walking-surface height
//     size      square footprint (the node's claim; its shape lives inside it)
//     feeler    true if grown into a neighbouring chunk's core, only to stitch
//     state     'open' (still growing) | 'closed' | 'pruned'
//     prune     null | { reason, mergedInto? }
//     ports     { N|E|S|W: null | { edge, before? } | { pruned: { reason, ... } } }
//   }
//   edge {
//     id        '<from node id>>E' — the port it leaves from
//     chunk     chunk of its `from` node (that chunk builds it)
//     kind      'path' (flat) | 'ramp'
//     from, to, fromSide, toSide
//     start, end   {x, z} centres of its two ends; h0, h1 their heights
//     width
//     state     'active' | 'pruned';  prune: null | { reason }
//   }
//
// Nothing is deleted: pruned nodes/edges stay on record with their reason.

import { chunkOfId } from './settings.js';

export function createGraphStore() {
    const nodes = new Map();
    const edges = new Map();
    const chunks = new Map(); // key -> { nodeIds: [], edgeIds: [], rootId }
    const listeners = new Set();
    const emit = (type, data) => { for (const fn of listeners) fn(type, data); };

    return {
        nodes,
        edges,
        on(fn) { listeners.add(fn); return () => listeners.delete(fn); },

        addChunk(draft) {
            for (const n of draft.nodes) nodes.set(n.id, n);
            for (const e of draft.edges) edges.set(e.id, e);
            chunks.set(draft.key, {
                nodeIds: draft.nodes.map(n => n.id),
                edgeIds: draft.edges.map(e => e.id),
                rootId: draft.rootId,
            });
            emit('chunk-grown', { key: draft.key });
        },
        hasChunk: (key) => chunks.has(key),
        chunkRoot: (key) => chunks.get(key)?.rootId,
        // Elements this chunk is responsible for building.
        chunkNodes: (key) => (chunks.get(key)?.nodeIds || []).map(id => nodes.get(id)),
        chunkEdges: (key) => (chunks.get(key)?.edgeIds || []).map(id => edges.get(id)),

        // Stitching: the feeler is pruned into `target`; its incoming edge now ends at target.
        merge(feelerId, targetId, edgeUpdate) {
            const feeler = nodes.get(feelerId);
            const target = nodes.get(targetId);
            const edge = edges.get(edgeUpdate.id);
            feeler.state = 'pruned';
            feeler.prune = { reason: 'merged', mergedInto: targetId };
            Object.assign(edge, edgeUpdate, { to: targetId });
            target.ports[edge.toSide] = { edge: edge.id, before: target.ports[edge.toSide] };
            emit('merged', { feelerId, targetId, edgeId: edge.id });
        },
        // Stitching: a node's own feeler gives way to a merge arriving from the
        // other side at the same port. Its port is about to be refilled by merge().
        supersedeFeeler(feelerId, byEdgeId) {
            const feeler = nodes.get(feelerId);
            const edge = edges.get(feeler.ports[incomingSide(feeler)].edge);
            feeler.state = 'pruned';
            feeler.prune = { reason: 'superseded', by: byEdgeId };
            edge.state = 'pruned';
            edge.prune = { reason: 'superseded', by: byEdgeId };
            emit('pruned', { feelerId, reason: 'superseded' });
        },
        // Stitching found no partner: the branch stops at its parent's port.
        pruneFeeler(feelerId, reason) {
            const feeler = nodes.get(feelerId);
            const edge = edges.get(feeler.ports[incomingSide(feeler)].edge);
            const parent = nodes.get(edge.from);
            feeler.state = 'pruned';
            feeler.prune = { reason };
            edge.state = 'pruned';
            edge.prune = { reason };
            parent.ports[edge.fromSide] = { pruned: { reason, feeler: feelerId, edge: edge.id } };
            emit('pruned', { feelerId, reason });
        },
    };
}

export function incomingSide(feeler) {
    for (const k of Object.keys(feeler.ports)) if (feeler.ports[k]?.edge) return k;
    return null;
}

export const activePorts = (node) =>
    Object.entries(node.ports).filter(([, p]) => p && p.edge).map(([side, p]) => ({ side, edge: p.edge }));

// What a node is, derived from its place in the graph.
export function nodeRole(node) {
    if (node.feeler) return 'feeler';
    if (!node.parent) return 'root';
    const degree = activePorts(node).length;
    return degree <= 1 ? 'end' : degree === 2 ? 'link' : 'junction';
}

// --- Claim boxes (shared by grower, stitching and tests) ---

export function nodeBox(n, t, owner = n.id) {
    return {
        owner,
        minX: n.x - n.size / 2, maxX: n.x + n.size / 2,
        minZ: n.z - n.size / 2, maxZ: n.z + n.size / 2,
        minY: n.h - t, maxY: n.h,
    };
}

export function edgeBox(e, t, owner = e.id) {
    const alongX = Math.abs(e.start.z - e.end.z) < 1e-9;
    const hw = e.width / 2;
    return {
        owner,
        minX: Math.min(e.start.x, e.end.x) - (alongX ? 0 : hw),
        maxX: Math.max(e.start.x, e.end.x) + (alongX ? 0 : hw),
        minZ: Math.min(e.start.z, e.end.z) - (alongX ? hw : 0),
        maxZ: Math.max(e.start.z, e.end.z) + (alongX ? hw : 0),
        minY: Math.min(e.h0, e.h1) - t, maxY: Math.max(e.h0, e.h1),
    };
}

export { chunkOfId };
