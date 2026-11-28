// Bedrock outcrops: the bake's big jointed blocks (tools/island/outcrops.py),
// mostly buried, breaking through where erosion has thinned the soil. They are
// part of the terrain: water was routed around them in the bake, and the
// player collides with the ones nearby. Drawn per loaded full-detail tile as
// instanced rock, coloured by the bed each block belongs to.
import * as THREE from 'three';
import { hash, part, merge } from './scatter.js';
import { strataTone } from './terrain.js';

export const OUTCROPS_DEFAULTS = Object.freeze({
    radius: 1200,           // blocks are drawn on full-detail tiles within this distance (m)
    collisionRadius: 40,    // blocks this close (edge) to the player are solid
    collisionMoveMeters: 8, // rebuild the solid set after moving this far
    shapes: 4,              // matches tools/island/outcrops.py SHAPES
    detail: 1,              // icosahedron subdivision of each block shape
    roughness: 0.22,        // how lumpy each block is (share of its radius)
    tint: 0.18,             // per-block brightness variation
});

// Fixed lumpy blocks: a subdivided icosahedron, each vertex pushed in or out by
// a fixed hash of its direction, flat-shaded.
function blockShape(k, cfg) {
    const g = new THREE.IcosahedronGeometry(1, cfg.detail);
    const p = g.attributes.position;
    const seen = new Map();
    for (let i = 0; i < p.count; i++) {
        const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
        const key = `${x.toFixed(4)},${y.toFixed(4)},${z.toFixed(4)}`;
        if (!seen.has(key)) {
            const h = hash(Math.round(x * 1000) + 7919 * k, Math.round(y * 1000) * 31 + Math.round(z * 1000), 40 + k);
            // flatter top and bottom, like a jointed block
            const f = 1 + cfg.roughness * (h - 0.5) * 2;
            seen.set(key, [x * f, Math.sign(y) * Math.pow(Math.abs(y), 0.75) * f, z * f]);
        }
        p.setXYZ(i, ...seen.get(key));
    }
    return merge([part(g, 0xffffff)]);
}

export function createOutcrops({ scene, terrain, collision, overrides = {} }) {
    const cfg = { ...OUTCROPS_DEFAULTS, ...overrides };
    const tcfg = terrain.config, geo = terrain.manifest.geology;
    const soft = new THREE.Color(tcfg.rockSoftColor), hard = new THREE.Color(tcfg.rockHardColor);
    const shapes = Array.from({ length: cfg.shapes }, (_, k) => blockShape(k, cfg));
    const nShapes = shapes.length;
    const material = new THREE.MeshLambertMaterial({ vertexColors: true });
    const group = new THREE.Group();
    scene.add(group);
    const built = new Map(); // tile key -> Group

    const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), s = new THREE.Vector3(), at = new THREE.Vector3();
    const place = (o, i) => {
        q.setFromEuler(e.set(0, o.yaw[i], 0));
        const r = o.r[i];
        return m4.compose(at.set(o.x[i], o.cy[i], o.z[i]), q, s.set(r * o.sx[i], r * o.sy[i], r * o.sz[i]));
    };

    function buildTile(n) {
        const o = n.outcrops, out = new THREE.Group();
        const byShape = Array.from({ length: nShapes }, () => []);
        for (let i = 0; i < o.count; i++) byShape[o.shape[i] % nShapes].push(i);
        const c = new THREE.Color();
        byShape.forEach((list, k) => {
            if (!list.length) return;
            const mesh = new THREE.InstancedMesh(shapes[k], material, list.length);
            list.forEach((i, j) => {
                mesh.setMatrixAt(j, place(o, i));
                const top = o.cy[i] + o.r[i] * o.sy[i] * 0.5;
                c.copy(soft).lerp(hard, strataTone(top, o.x[i], o.z[i], geo))
                    .multiplyScalar(1 - cfg.tint / 2 + cfg.tint * hash(i, n.tx * 977 + n.ty, 41));
                mesh.setColorAt(j, c);
            });
            mesh.computeBoundingSphere();
            out.add(mesh);
        });
        return out;
    }

    // Solid blocks near the player: one merged mesh, rebuilt as the player moves.
    let solidAt = null, solidTiles = 0;
    const tmp = new THREE.Vector3();
    function updateCollision(x, z, tiles) {
        if (solidAt && tiles.length === solidTiles && Math.hypot(x - solidAt[0], z - solidAt[1]) < cfg.collisionMoveMeters) return;
        solidAt = [x, z];
        solidTiles = tiles.length;
        const pos = [];
        const R = cfg.collisionRadius + cfg.collisionMoveMeters;
        for (const n of tiles) {
            const o = n.outcrops;
            for (let i = 0; i < o.count; i++) {
                const reach = o.r[i] * Math.max(o.sx[i], o.sz[i]) * 1.3;
                if (Math.hypot(o.x[i] - x, o.z[i] - z) > R + reach) continue;
                place(o, i);
                const src = shapes[o.shape[i] % nShapes].attributes.position;
                for (let v = 0; v < src.count; v++) {
                    tmp.fromBufferAttribute(src, v).applyMatrix4(m4);
                    pos.push(tmp.x, tmp.y, tmp.z);
                }
            }
        }
        collision.removeOwner('outcrops');
        if (!pos.length) return;
        const g = new THREE.BufferGeometry();
        g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
        const mesh = new THREE.Mesh(g);
        mesh.updateMatrixWorld();
        collision.addMesh(mesh, 'outcrops');
    }

    function update(x, z) {
        const tiles = terrain.fullDetailTiles().filter(n => n.outcrops);
        const near = new Set();
        for (const n of tiles) {
            const d = Math.hypot(Math.max(n.x0 - x, 0, x - (n.x0 + n.size)), Math.max(n.z0 - z, 0, z - (n.z0 + n.size)));
            if (d > cfg.radius) continue;
            near.add(n.key);
            if (!built.has(n.key)) { const g = buildTile(n); built.set(n.key, g); group.add(g); }
        }
        for (const [key, g] of built) {
            if (near.has(key)) continue;
            g.traverse(o => o.isInstancedMesh && o.dispose());
            group.remove(g);
            built.delete(key);
        }
        updateCollision(x, z, tiles);
    }

    return {
        update,
        get stats() {
            let count = 0;
            for (const g of built.values()) g.traverse(o => { if (o.isInstancedMesh) count += o.count; });
            return { tiles: built.size, count };
        },
    };
}
