// Shape builder: graph → geometry. Makes no decisions of its own.
//
//   node shape = f(node, its ports)
//     - a dead end or a chunk root is a full landing pad (its whole footprint);
//     - anything else is a hub plus one arm per port, reaching the face where
//       that port's edge attaches. So corners, T-junctions, crossings and
//       straight-throughs all fall out of the graph.
//     Shapes stay inside the node's claimed footprint, so edges never move.
//   edge shape = slab from its start to its end, top rising from h0 to h1,
//     ends vertical (flush with the node faces).
//
// One merged mesh per chunk (batching for draw calls only).

import * as THREE from 'three';
import { SIDES } from './settings.js';
import { activePorts, nodeRole } from './graph-store.js';

const COLORS = {
    pad: new THREE.Color(0x8c8c8c),
    root: new THREE.Color(0x9a9a9a),
    path: new THREE.Color(0x7a7a7a),
    ramp: new THREE.Color(0x6a6a6a),
};

// Where an edge meets one of its nodes: the cross-axis interval on that face.
function portInterval(node, side, edge) {
    const p = edge.from === node.id ? edge.start : edge.end;
    const c = SIDES[side].dx !== 0 ? p.z : p.x;
    return [c - edge.width / 2, c + edge.width / 2];
}

// Axis-aligned slabs (minX, maxX, minZ, maxZ) making up a node's walkable top.
export function nodeShape(node, edgeOf) {
    const half = node.size / 2;
    const role = nodeRole(node);
    const ports = activePorts(node);
    if (role === 'end' || role === 'root' || ports.length === 0) {
        return [[node.x - half, node.x + half, node.z - half, node.z + half]];
    }
    // Hub: covers every port's attachment interval, at least as wide as the widest edge.
    let maxW = 0;
    const intervals = {};
    for (const { side, edge } of ports) {
        const e = edgeOf(edge);
        intervals[side] = portInterval(node, side, e);
        maxW = Math.max(maxW, e.width);
    }
    const hx = [node.x - maxW / 2, node.x + maxW / 2];
    const hz = [node.z - maxW / 2, node.z + maxW / 2];
    for (const side of ['N', 'S']) if (intervals[side]) { hx[0] = Math.min(hx[0], intervals[side][0]); hx[1] = Math.max(hx[1], intervals[side][1]); }
    for (const side of ['E', 'W']) if (intervals[side]) { hz[0] = Math.min(hz[0], intervals[side][0]); hz[1] = Math.max(hz[1], intervals[side][1]); }
    const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
    hx[0] = clamp(hx[0], node.x - half, node.x + half); hx[1] = clamp(hx[1], node.x - half, node.x + half);
    hz[0] = clamp(hz[0], node.z - half, node.z + half); hz[1] = clamp(hz[1], node.z - half, node.z + half);

    const parts = [[hx[0], hx[1], hz[0], hz[1]]];
    const arm = { E: [hx[1], node.x + half], W: [node.x - half, hx[0]], S: [hz[1], node.z + half], N: [node.z - half, hz[0]] };
    for (const side of Object.keys(intervals)) {
        const [a, b] = arm[side];
        if (b - a < 1e-6) continue;
        const [c0, c1] = intervals[side];
        parts.push(SIDES[side].dx !== 0 ? [a, b, c0, c1] : [c0, c1, a, b]);
    }
    return parts;
}

// --- Geometry assembly ---

function createBuilder() {
    const pos = [], nor = [], col = [];
    const tmpA = new THREE.Vector3(), tmpB = new THREE.Vector3(), n = new THREE.Vector3();
    const center = new THREE.Vector3(), faceCenter = new THREE.Vector3();

    // Eight corners: bottom 0-3 then top 4-7, same order around. Faces get
    // outward normals by checking against the prism centre.
    function prism(c, color) {
        center.set(0, 0, 0);
        for (const p of c) center.add(p);
        center.multiplyScalar(1 / 8);
        const faces = [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]];
        for (let [a, b, cc, d] of faces) {
            tmpA.subVectors(c[b], c[a]);
            tmpB.subVectors(c[cc], c[a]);
            n.crossVectors(tmpA, tmpB);
            faceCenter.copy(c[a]).add(c[b]).add(c[cc]).add(c[d]).multiplyScalar(0.25).sub(center);
            if (n.dot(faceCenter) < 0) { [b, d] = [d, b]; n.negate(); }
            n.normalize();
            for (const i of [a, b, cc, a, cc, d]) {
                pos.push(c[i].x, c[i].y, c[i].z);
                nor.push(n.x, n.y, n.z);
                col.push(color.r, color.g, color.b);
            }
        }
    }

    function slab(minX, maxX, minZ, maxZ, top, t, color) {
        const y0 = top - t, y1 = top;
        prism([
            new THREE.Vector3(minX, y0, minZ), new THREE.Vector3(maxX, y0, minZ),
            new THREE.Vector3(maxX, y0, maxZ), new THREE.Vector3(minX, y0, maxZ),
            new THREE.Vector3(minX, y1, minZ), new THREE.Vector3(maxX, y1, minZ),
            new THREE.Vector3(maxX, y1, maxZ), new THREE.Vector3(minX, y1, maxZ),
        ], color);
    }

    function edgeSlab(e, t, color) {
        const dx = e.end.x - e.start.x, dz = e.end.z - e.start.z;
        const len = Math.hypot(dx, dz);
        const px = -dz / len * e.width / 2, pz = dx / len * e.width / 2;
        const S = e.start, E = e.end;
        prism([
            new THREE.Vector3(S.x - px, e.h0 - t, S.z - pz), new THREE.Vector3(E.x - px, e.h1 - t, E.z - pz),
            new THREE.Vector3(E.x + px, e.h1 - t, E.z + pz), new THREE.Vector3(S.x + px, e.h0 - t, S.z + pz),
            new THREE.Vector3(S.x - px, e.h0, S.z - pz), new THREE.Vector3(E.x - px, e.h1, E.z - pz),
            new THREE.Vector3(E.x + px, e.h1, E.z + pz), new THREE.Vector3(S.x + px, e.h0, S.z + pz),
        ], color);
    }

    function finish() {
        const g = new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
        g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
        g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
        g.computeBoundingSphere();
        return g;
    }
    return { slab, edgeSlab, finish };
}

// Everything chunk `key` is responsible for: its own live nodes, and the live
// edges leaving them (including edges stitched into a neighbour's node).
export function buildChunkGeometry(store, key, settings) {
    const t = settings.slabThickness;
    const b = createBuilder();
    const edgeOf = (id) => store.edges.get(id);
    for (const node of store.chunkNodes(key)) {
        if (node.feeler || node.state === 'pruned') continue;
        const color = nodeRole(node) === 'root' ? COLORS.root : COLORS.pad;
        for (const [x0, x1, z0, z1] of nodeShape(node, edgeOf)) b.slab(x0, x1, z0, z1, node.h, t, color);
    }
    for (const e of store.chunkEdges(key)) {
        if (e.state !== 'active') continue;
        b.edgeSlab(e, t, e.kind === 'ramp' ? COLORS.ramp : COLORS.path);
    }
    return b.finish();
}
