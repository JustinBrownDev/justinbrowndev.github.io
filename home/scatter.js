// Shared machinery for things scattered over the ground around the player
// (plants, boulders): candidate spots on a jittered grid, a rule that decides
// what (if anything) stands on each, built into instanced meshes in square
// chunks near the player and dropped when far.
// Everything is a fixed function of position (no seed): the same things in
// the same places every time.
import * as THREE from 'three';

// Fixed hash of an integer pair (+ salt) -> [0, 1)
export function hash(ix, iz, salt) {
    let h = Math.imul(ix, 0x9E3779B1) ^ Math.imul(iz, 0x85EBCA77) ^ Math.imul(salt, 0xC2B2AE3D);
    h ^= h >>> 15; h = Math.imul(h, 0x2C1B3C6D);
    h ^= h >>> 12; h = Math.imul(h, 0x297A2D39);
    h ^= h >>> 15;
    return (h >>> 0) / 4294967296;
}
export const smooth = (e0, e1, x) => { const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0))); return t * t * (3 - 2 * t); };

// Low-poly form helpers: `part` colours one piece, `merge` joins pieces.
export function part(geo, color, y = 0, sy = 1) {
    const g = geo.index ? geo.toNonIndexed() : geo;
    g.scale(1, sy, 1);
    g.translate(0, y, 0);
    const c = new THREE.Color(color), n = g.attributes.position.count;
    g.setAttribute('color', new THREE.Float32BufferAttribute(Array.from({ length: n * 3 }, (_, i) => [c.r, c.g, c.b][i % 3]), 3));
    return g;
}
export function merge(parts) {
    const pos = [], nor = [], col = [];
    for (const g of parts) {
        g.computeVertexNormals();
        pos.push(...g.attributes.position.array); nor.push(...g.attributes.normal.array); col.push(...g.attributes.color.array);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    return g;
}

// forms: {name: geometry}. choose(x, z, ix, iz) -> null or
// {form, y, size: [sx, sy, sz] | number, yaw, tilt?, color}.
// cfg: {radius, chunkMeters, spacing, buildPerFrame}.
export function createScatter({ scene, terrain, forms, choose, cfg }) {
    const names = Object.keys(forms);
    const material = new THREE.MeshLambertMaterial({ vertexColors: true });
    const group = new THREE.Group();
    scene.add(group);
    const chunks = new Map(); // "cx_cz" -> Group

    function buildChunk(cx, cz) {
        const c = cfg.chunkMeters, s = cfg.spacing;
        const lists = Object.fromEntries(names.map(f => [f, []]));
        const i0 = Math.floor(cx * c / s), i1 = Math.floor((cx + 1) * c / s);
        const j0 = Math.floor(cz * c / s), j1 = Math.floor((cz + 1) * c / s);
        for (let iz = j0; iz < j1; iz++) for (let ix = i0; ix < i1; ix++) {
            const x = (ix + hash(ix, iz, 6)) * s, z = (iz + hash(ix, iz, 7)) * s;
            const p = choose(x, z, ix, iz);
            if (p) lists[p.form].push([x, z, p]);
        }
        const out = new THREE.Group();
        const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), sc = new THREE.Vector3(), at = new THREE.Vector3();
        for (const f of names) {
            const list = lists[f];
            if (!list.length) continue;
            const mesh = new THREE.InstancedMesh(forms[f], material, list.length);
            list.forEach(([x, z, p], k) => {
                q.setFromEuler(e.set(p.tilt ?? 0, p.yaw, 0, 'YXZ'));
                if (typeof p.size === 'number') sc.setScalar(p.size); else sc.set(...p.size);
                m4.compose(at.set(x, p.y, z), q, sc);
                mesh.setMatrixAt(k, m4);
                mesh.setColorAt(k, p.color);
            });
            mesh.computeBoundingSphere();
            out.add(mesh);
        }
        return out;
    }

    function dispose(key) {
        const g = chunks.get(key);
        g.traverse(o => o.isInstancedMesh && o.dispose());
        group.remove(g);
        chunks.delete(key);
    }

    const distTo = (cx, cz, x, z) => {
        const c = cfg.chunkMeters;
        return Math.hypot(Math.max(cx * c - x, 0, x - (cx + 1) * c), Math.max(cz * c - z, 0, z - (cz + 1) * c));
    };

    // Build the nearest missing chunks (whose full-detail ground has loaded), drop far ones.
    function update(x, z) {
        const c = cfg.chunkMeters, R = cfg.radius;
        const want = [];
        for (let cz = Math.floor((z - R) / c); cz <= Math.floor((z + R) / c); cz++)
            for (let cx = Math.floor((x - R) / c); cx <= Math.floor((x + R) / c); cx++) {
                const d = distTo(cx, cz, x, z);
                if (d <= R && !chunks.has(`${cx}_${cz}`)) want.push([d, cx, cz]);
            }
        want.sort((a, b) => a[0] - b[0]);
        let built = 0;
        for (const [, cx, cz] of want) {
            if (built >= cfg.buildPerFrame) break;
            if (!terrain.groundAt(cx * c + 1, cz * c + 1) || !terrain.groundAt((cx + 1) * c - 1, (cz + 1) * c - 1)) continue;
            const g = buildChunk(cx, cz);
            chunks.set(`${cx}_${cz}`, g);
            group.add(g);
            built++;
        }
        for (const key of [...chunks.keys()]) {
            const [cx, cz] = key.split('_').map(Number);
            if (distTo(cx, cz, x, z) > R + c) dispose(key);
        }
    }

    return {
        update,
        get stats() {
            let n = 0;
            for (const g of chunks.values()) g.traverse(o => { if (o.isInstancedMesh) n += o.count; });
            return { chunks: chunks.size, count: n };
        },
    };
}
