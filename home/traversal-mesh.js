// Turns a traversal graph into meshes. Each mesh keeps a link back to its
// graph element in userData ({ nodeId } or { edgeId }).
import * as THREE from 'three';

const PAD_COLOR = 0x8c8c8c;
const PATH_COLOR = 0x7a7a7a;
const RAMP_COLOR = 0x6a6a6a;

export function buildTraversalMeshes(graph) {
    const t = graph.settings.slabThickness;
    const group = new THREE.Group();
    const mat = (color) => new THREE.MeshLambertMaterial({ color });
    const padMat = mat(PAD_COLOR), pathMat = mat(PATH_COLOR), rampMat = mat(RAMP_COLOR);

    for (const n of graph.nodes) {
        const mesh = new THREE.Mesh(new THREE.BoxGeometry(n.size, t, n.size), padMat);
        mesh.position.set(n.x, n.h - t / 2, n.z);
        mesh.userData.nodeId = n.id;
        group.add(mesh);
    }

    for (const e of graph.edges) {
        const dx = e.end.x - e.start.x, dz = e.end.z - e.start.z;
        const length = Math.hypot(dx, dz);
        // A slab along local +x, sheared so its top rises from h0 to h1 while its
        // ends stay vertical (flush with the platform edges).
        const geo = new THREE.BoxGeometry(length, t, e.width);
        geo.translate(0, -t / 2, 0);
        const pos = geo.attributes.position;
        const slope = (e.h1 - e.h0) / length;
        for (let i = 0; i < pos.count; i++) pos.setY(i, pos.getY(i) + pos.getX(i) * slope);
        geo.computeVertexNormals();
        geo.rotateY(Math.atan2(-dz, dx));
        geo.translate((e.start.x + e.end.x) / 2, (e.h0 + e.h1) / 2, (e.start.z + e.end.z) / 2);
        geo.computeBoundingSphere();
        const mesh = new THREE.Mesh(geo, e.kind === 'ramp' ? rampMat : pathMat);
        mesh.userData.edgeId = e.id;
        group.add(mesh);
    }
    return group;
}

// Debug view of the graph itself: a marker per node, a line per edge.
export function buildGraphOverlay(graph) {
    const group = new THREE.Group();
    const lift = 0.15;
    const byId = new Map(graph.nodes.map(n => [n.id, n]));
    const points = [];
    for (const e of graph.edges) {
        const a = byId.get(e.from), b = byId.get(e.to);
        points.push(a.x, a.h + lift, a.z, e.start.x, e.h0 + lift, e.start.z);
        points.push(e.start.x, e.h0 + lift, e.start.z, e.end.x, e.h1 + lift, e.end.z);
        points.push(e.end.x, e.h1 + lift, e.end.z, b.x, b.h + lift, b.z);
    }
    const lineGeo = new THREE.BufferGeometry();
    lineGeo.setAttribute('position', new THREE.Float32BufferAttribute(points, 3));
    const lines = new THREE.LineSegments(lineGeo, new THREE.LineBasicMaterial({ color: 0xff3366, depthTest: false }));
    lines.renderOrder = 10;
    group.add(lines);

    const dot = new THREE.SphereGeometry(0.25, 10, 6);
    const nodeMat = new THREE.MeshBasicMaterial({ color: 0xff3366, depthTest: false });
    const rootMat = new THREE.MeshBasicMaterial({ color: 0x33aaff, depthTest: false });
    for (const n of graph.nodes) {
        const m = new THREE.Mesh(dot, n.id === graph.root ? rootMat : nodeMat);
        m.position.set(n.x, n.h + lift, n.z);
        m.renderOrder = 11;
        group.add(m);
    }
    return group;
}
