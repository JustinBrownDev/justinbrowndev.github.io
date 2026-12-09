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
// A white piece (foliage) takes each plant's own tint; any other colour
// (trunks) keeps its colour.
export function part(geo, color, y = 0, sy = 1) {
    const g = geo.index ? geo.toNonIndexed() : geo;
    g.scale(1, sy, 1);
    g.translate(0, y, 0);
    const c = new THREE.Color(color), n = g.attributes.position.count;
    g.setAttribute('color', new THREE.Float32BufferAttribute(Array.from({ length: n * 3 }, (_, i) => [c.r, c.g, c.b][i % 3]), 3));
    g.setAttribute('tint', new THREE.Float32BufferAttribute(new Array(n).fill(color === 0xffffff ? 1 : 0), 1));
    return g;
}
export function merge(parts) {
    const pos = [], nor = [], col = [], tint = [];
    for (const g of parts) {
        g.computeVertexNormals();
        pos.push(...g.attributes.position.array); nor.push(...g.attributes.normal.array); col.push(...g.attributes.color.array);
        tint.push(...(g.attributes.tint?.array ?? new Array(g.attributes.position.count).fill(1)));
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    g.setAttribute('tint', new THREE.Float32BufferAttribute(tint, 1));
    return g;
}

// forms: {name: geometry}. choose(x, z, ix, iz) -> null or
// {form, y, size: [sx, sy, sz] | number, yaw, tilt?, color}.
// cfg: {radius, chunkMeters, spacing, buildPerFrame, fadeMeters?, innerRadius?, innerFadeMeters?}
//   Things are shown in a ring around the player, innerRadius (default 0) to
//   radius; at both edges they shrink away smoothly over the fade distance
//   (so two scatters of the same things at different detail hand over without
//   popping). Chunks wholly inside the ring's inner edge are not built.
// ready(x0, z0, x1, z1): whether what choose() needs has loaded for that
//   square (default: the data tiles at its corners).
export function createScatter({ scene, terrain, forms, choose, cfg, ready }) {
    const names = Object.keys(forms);
    const inner = cfg.innerRadius ?? 0, innerFade = cfg.innerFadeMeters ?? 0, fade = cfg.fadeMeters ?? 0;
    ready ??= (x0, z0, x1, z1) => !!(terrain.groundAt(x0, z0) && terrain.groundAt(x1, z1));
    const uniforms = {
        uPlayer: { value: new THREE.Vector2() },
        uFade: { value: new THREE.Vector4(inner > 0 ? inner - innerFade : -2, inner > 0 ? inner : -1, cfg.radius - fade, cfg.radius + 1e-3) },
    };
    const material = new THREE.MeshLambertMaterial({ vertexColors: true });
    material.onBeforeCompile = (sh) => {   // the instance colour tints only the foliage (attribute tint)
        Object.assign(sh.uniforms, uniforms);
        sh.vertexShader = sh.vertexShader
            .replace('#include <common>', '#include <common>\nattribute float tint;\nuniform vec2 uPlayer;\nuniform vec4 uFade;')
            .replace('#include <begin_vertex>', '#include <begin_vertex>\n#ifdef USE_INSTANCING\n' +
                'float fadeD = distance((modelMatrix * instanceMatrix * vec4(0.0, 0.0, 0.0, 1.0)).xz, uPlayer);\n' +
                'transformed *= smoothstep(uFade.x, uFade.y, fadeD) * (1.0 - smoothstep(uFade.z, uFade.w, fadeD));\n#endif')
            .replace('#include <color_vertex>', '#include <color_vertex>\n#ifdef USE_INSTANCING_COLOR\n' +
                'vColor.xyz = color.xyz * mix(vec3(1.0), instanceColor.xyz, tint);\n#endif\nvInstLight = instLight;')
            .replace('#include <common>', '#include <common>\nattribute vec2 instLight;\nvarying vec2 vInstLight;');
        // the baked light where each one stands (choose(): light = [sky, sun]): terrain
        // shadows take the sun, what hides the sky takes the sky's light
        sh.fragmentShader = sh.fragmentShader
            .replace('#include <common>', '#include <common>\nvarying vec2 vInstLight;')
            .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n' +
                'reflectedLight.directDiffuse *= vInstLight.y;\nreflectedLight.indirectDiffuse *= vInstLight.x;');
    };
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
            // own geometry object (sharing the form's arrays) to carry this chunk's per-instance light
            const geo = new THREE.BufferGeometry();
            for (const [n, a] of Object.entries(forms[f].attributes)) geo.setAttribute(n, a);
            const light = new Float32Array(list.length * 2);
            geo.setAttribute('instLight', new THREE.InstancedBufferAttribute(light, 2));
            const mesh = new THREE.InstancedMesh(geo, material, list.length);
            list.forEach(([x, z, p], k) => {
                q.setFromEuler(e.set(p.tilt ?? 0, p.yaw, 0, 'YXZ'));
                if (typeof p.size === 'number') sc.setScalar(p.size); else sc.set(...p.size);
                m4.compose(at.set(x, p.y, z), q, sc);
                mesh.setMatrixAt(k, m4);
                mesh.setColorAt(k, p.color);
                light[2 * k] = p.light ? p.light[0] : 1;
                light[2 * k + 1] = p.light ? p.light[1] : 1;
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
    const farTo = (cx, cz, x, z) => {   // to the chunk's farthest corner
        const c = cfg.chunkMeters;
        return Math.hypot(Math.max(Math.abs(cx * c - x), Math.abs((cx + 1) * c - x)), Math.max(Math.abs(cz * c - z), Math.abs((cz + 1) * c - z)));
    };

    // Build the nearest missing chunks (whose data has loaded), drop ones outside the ring.
    function update(x, z) {
        const c = cfg.chunkMeters, R = cfg.radius;
        uniforms.uPlayer.value.set(x, z);
        const skip = inner - innerFade;   // chunks wholly inside this are not needed
        const want = [];
        for (let cz = Math.floor((z - R) / c); cz <= Math.floor((z + R) / c); cz++)
            for (let cx = Math.floor((x - R) / c); cx <= Math.floor((x + R) / c); cx++) {
                const d = distTo(cx, cz, x, z);
                if (d <= R && farTo(cx, cz, x, z) >= skip && !chunks.has(`${cx}_${cz}`)) want.push([d, cx, cz]);
            }
        want.sort((a, b) => a[0] - b[0]);
        let built = 0;
        for (const [, cx, cz] of want) {
            if (built >= cfg.buildPerFrame) break;
            if (!ready(cx * c + 1, cz * c + 1, (cx + 1) * c - 1, (cz + 1) * c - 1)) continue;
            const g = buildChunk(cx, cz);
            chunks.set(`${cx}_${cz}`, g);
            group.add(g);
            built++;
        }
        for (const key of [...chunks.keys()]) {
            const [cx, cz] = key.split('_').map(Number);
            if (distTo(cx, cz, x, z) > R + c || farTo(cx, cz, x, z) < skip - c) dispose(key);
        }
    }

    return {
        update,
        get stats() {
            let n = 0, tris = 0;
            for (const g of chunks.values()) g.traverse(o => {
                if (o.isInstancedMesh) { n += o.count; tris += o.count * o.geometry.attributes.position.count / 3; }
            });
            return { chunks: chunks.size, count: n, triangles: tris };
        },
    };
}
