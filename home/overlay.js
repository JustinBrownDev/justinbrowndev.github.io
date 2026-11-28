// Debug view of the graph (G key), per chunk:
//   magenta  live edges and node pins
//   blue     chunk roots
//   cyan     edges stitched across a chunk border
//   orange   pruned ports (a short stub pointing where growth stopped)
import * as THREE from 'three';
import { SIDES } from './settings.js';
import { nodeRole } from './graph-store.js';

const C = {
    edge: new THREE.Color(0xff3366),
    node: new THREE.Color(0xff3366),
    root: new THREE.Color(0x3399ff),
    stitch: new THREE.Color(0x00e5ff),
    pruned: new THREE.Color(0xff9900),
};

export function buildChunkOverlay(store, key) {
    const pos = [], col = [];
    const lift = 0.15;
    const seg = (a, b, c) => { pos.push(a[0], a[1], a[2], b[0], b[1], b[2]); col.push(c.r, c.g, c.b, c.r, c.g, c.b); };

    for (const n of store.chunkNodes(key)) {
        if (n.feeler || n.state === 'pruned') continue;
        const c = nodeRole(n) === 'root' ? C.root : C.node;
        seg([n.x, n.h, n.z], [n.x, n.h + (nodeRole(n) === 'root' ? 3 : 1.2), n.z], c);
        for (const [side, p] of Object.entries(n.ports)) {
            if (!p?.pruned) continue;
            const d = SIDES[side];
            const fx = n.x + d.dx * n.size / 2, fz = n.z + d.dz * n.size / 2;
            seg([fx, n.h + lift, fz], [fx + d.dx * 1.5, n.h + lift, fz + d.dz * 1.5], C.pruned);
        }
    }
    for (const e of store.chunkEdges(key)) {
        if (e.state !== 'active') continue;
        const a = store.nodes.get(e.from), b = store.nodes.get(e.to);
        const c = a.chunk !== b.chunk ? C.stitch : C.edge;
        seg([a.x, a.h + lift, a.z], [e.start.x, e.h0 + lift, e.start.z], c);
        seg([e.start.x, e.h0 + lift, e.start.z], [e.end.x, e.h1 + lift, e.end.z], c);
        seg([e.end.x, e.h1 + lift, e.end.z], [b.x, b.h + lift, b.z], c);
    }

    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    const lines = new THREE.LineSegments(g, new THREE.LineBasicMaterial({ vertexColors: true, depthTest: false }));
    lines.renderOrder = 10;
    return lines;
}
