// The trees nearest the viewer (level 1 of the forest's ladder: "stand"): each tree a mesh of treegen.js
// (~50 triangles: crown masses with rim, cap and underside, a three-sided trunk), one of a small palette of
// seeds per kind, set where forest.js says a tree stands.
//
// One world: the spots, heights, kinds, colours and light are forest.js's crownAt() itself, run on the GPU for
// the cells round the viewer into a small picture and read back when the viewer enters another cell (not each
// frame); the meshes are then placed here. A tree hands over to the next level at its own distance (the same
// number as forest.js cuts its far shape by: nearCut), so there is never both and never neither.
//
// Colour and light, the forest's one rule: the bake's colour for the kind at the spot, times the generator's own
// shading of each triangle's corners (tops light, rims and undersides dark), times the bake's light at the spot
// (sky, and sun in one of three tones by the triangle's facing: toward the sun, across it, away). No lights are
// worked out per pixel.
import * as THREE from 'three';
import T from './treegen.js';

export const STAND_DEFAULTS = Object.freeze({
    cells: 40,              // the picture of crowns is cells x cells of forest.js's ring 0 (8 m: 320 m across)
    seeds: 6,               // meshes per kind (each tree takes one by its spot)
    firstSeed: 42,
    perMesh: 260,           // most trees of one mesh at once
    sky: 0.45,              // light from the sky (x the bake's sky light at the spot)
    sun: 0.62,              // light from the sun (x the bake's sun light at the spot, x the tone)
    tones: [1.0, 0.62, 0.3], // facing the sun, across it, away
    toneAt: [0.35, -0.1],   // (the facing's cosine where the tones change)
    bark: 0.55,             // the generator's bark colours, darkened to the forest's trunks
});

// forest.js's fHash / fRand, bit for bit
function fRand(ci, cj, salt) {
    let h = (Math.imul(ci, 0x9E3779B1) ^ Math.imul(cj, 0x85EBCA77) ^ Math.imul(salt, 0xC2B2AE3D)) >>> 0;
    h ^= h >>> 15; h = Math.imul(h, 0x2C1B3C6D) >>> 0; h ^= h >>> 12; h = Math.imul(h, 0x297A2D39) >>> 0; h ^= h >>> 15;
    return (h >>> 0) / 4294967296;
}

export function createStand({ renderer, shared, crownCommon, ring, sunDir, kinds, nearMeters, group, overrides = {} }) {
    const cfg = { ...STAND_DEFAULTS, ...overrides };
    const G = cfg.cells, s = ring.spacing, salt = ring.salt;

    // --- the crowns of the cells round the viewer, from crownAt() ---
    const target = new THREE.WebGLRenderTarget(G, G, { type: THREE.FloatType, format: THREE.RGBAFormat, depthBuffer: false,
        minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
    const passUniforms = { ...shared, cellOrigin: { value: new THREE.Vector2() }, sel: { value: 0 },
        ringP: { value: new THREE.Vector4(s, salt, 0, 1) } };
    const passMat = new THREE.ShaderMaterial({
        uniforms: passUniforms, depthTest: false, depthWrite: false,
        vertexShader: 'void main() { gl_Position = vec4(position.xy, 0.0, 1.0); }',
        fragmentShader: crownCommon + `
uniform vec2 cellOrigin;
uniform vec4 ringP;
uniform int sel;
void main() {
    vec2 cell = cellOrigin + floor(gl_FragCoord.xy);
    Crown c = crownAt(cell, ringP, vec4(-2.0, -1.0, 1e9, 2e9), vec2(0.0));
    gl_FragColor = sel == 0 ? vec4(c.xz, c.base, c.height) : sel == 1 ? vec4(c.grow, c.kind, c.light.g, c.light.b) : vec4(c.tint.rgb, c.halfW);
}`,
    });
    const passScene = new THREE.Scene(), passCam = new THREE.Camera();
    const tri = new THREE.Mesh(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3)), passMat);
    tri.frustumCulled = false;
    passScene.add(tri);
    const buf = [0, 1, 2].map(() => new Float32Array(G * G * 4));

    // --- the meshes: per kind, cfg.seeds trees of the generator ---
    const uniforms = {
        standSun: { value: sunDir }, standLight: { value: new THREE.Vector2(cfg.sky, cfg.sun) },
        standTones: { value: new THREE.Vector3(...cfg.tones) }, standToneAt: { value: new THREE.Vector2(...cfg.toneAt) },
    };
    const material = new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.DoubleSide });
    material.onBeforeCompile = (sh) => {
        Object.assign(sh.uniforms, uniforms);
        sh.vertexShader = sh.vertexShader
            .replace('#include <common>', '#include <common>\nattribute float wood;\nattribute vec3 aTint;\nattribute vec2 aLight;\n' +
                'uniform vec3 standSun, standTones;\nuniform vec2 standLight, standToneAt;\n')
            .replace('#include <color_vertex>', '#include <color_vertex>\n' +
                '{ vec3 wn = normalize(mat3(instanceMatrix) * normal);\n' +
                '  float d = dot(wn, standSun);\n' +
                '  float tone = d > standToneAt.x ? standTones.x : d > standToneAt.y ? standTones.y : standTones.z;\n' +
                '  vColor.rgb = (wood > 0.5 ? color : color * aTint) * (standLight.x * aLight.x + standLight.y * aLight.y * tone); }');
    };
    material.customProgramCacheKey = () => 'forest-stand';

    const lin = (v) => Math.pow(v / 255, 2.2);
    const variants = [];   // [kind index in the bake's types][seed] -> { mesh, height, tint, light }
    kinds.forEach((name, typeIndex) => {
        if (!T.kinds.includes(name)) return;
        variants[typeIndex] = [];
        for (let q = 0; q < cfg.seeds; q++) {
            const m = T.generate(name, cfg.firstSeed + q, 'stand');
            const n = m.vertices.length, pos = new Float32Array(n * 3), col = new Float32Array(n * 3), nor = new Float32Array(n * 3), wood = new Float32Array(n);
            for (let t = 0; t < n; t += 3) {
                const [a, b, c] = [m.vertices[t], m.vertices[t + 1], m.vertices[t + 2]];
                const ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2], vx = c[0] - a[0], vy = c[1] - a[1], vz = c[2] - a[2];
                let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
                const len = Math.hypot(nx, ny, nz) || 1;
                // (the triangles are open and two-sided: the facing that counts is the one away from the tree's axis)
                const mx = (a[0] + b[0] + c[0]) / 3, mz = (a[2] + b[2] + c[2]) / 3;
                const flip = (nx * mx + nz * mz + ny * 0.35 * len) < 0 ? -1 : 1;
                nx *= flip / len; ny *= flip / len; nz *= flip / len;
                const isWood = m.wood[t / 3];
                for (let e = 0; e < 3; e++) {
                    const v = m.vertices[t + e], o = (t + e) * 3;
                    pos[o] = v[0]; pos[o + 1] = v[1]; pos[o + 2] = v[2];
                    nor[o] = nx; nor[o + 1] = ny; nor[o + 2] = nz;
                    if (isWood) { col[o] = lin(v[3]) * cfg.bark; col[o + 1] = lin(v[4]) * cfg.bark; col[o + 2] = lin(v[5]) * cfg.bark; }
                    else col[o] = col[o + 1] = col[o + 2] = v[6];   // the generator's shading of this corner (x the spot's colour: aTint)
                    wood[t + e] = isWood ? 1 : 0;
                }
            }
            const g = new THREE.BufferGeometry();
            g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
            g.setAttribute('normal', new THREE.BufferAttribute(nor, 3));
            g.setAttribute('color', new THREE.BufferAttribute(col, 3));
            g.setAttribute('wood', new THREE.BufferAttribute(wood, 1));
            const tint = new THREE.InstancedBufferAttribute(new Float32Array(cfg.perMesh * 3), 3);
            const light = new THREE.InstancedBufferAttribute(new Float32Array(cfg.perMesh * 2), 2);
            g.setAttribute('aTint', tint); g.setAttribute('aLight', light);
            const mesh = new THREE.InstancedMesh(g, material, cfg.perMesh);
            mesh.count = 0;
            mesh.frustumCulled = false;
            mesh.matrixAutoUpdate = false;
            group.add(mesh);
            variants[typeIndex][q] = { mesh, height: m.height, tint, light, triangles: m.triangles };
        }
    });

    let lastI = null, lastJ = null, trees = 0, triangles = 0;
    const mat = new THREE.Matrix4(), quat = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0), pos3 = new THREE.Vector3(), scl = new THREE.Vector3();
    function refresh(ci, cj, camera) {
        passUniforms.cellOrigin.value.set(ci, cj);
        const keep = renderer.getRenderTarget();
        for (let k = 0; k < 3; k++) {
            passUniforms.sel.value = k;
            renderer.setRenderTarget(target);
            renderer.render(passScene, passCam);
            renderer.readRenderTargetPixels(target, 0, 0, G, G, buf[k]);
        }
        renderer.setRenderTarget(keep);
        for (const list of variants) if (list) for (const v of list) v.mesh.count = 0;
        trees = 0; triangles = 0;
        const [A, B, C] = buf;
        for (let j = 0; j < G; j++) for (let i = 0; i < G; i++) {
            const o = (j * G + i) * 4;
            if (!(B[o] > 0)) continue;
            const list = variants[Math.round(B[o + 1])];
            if (!list) continue;
            const x = A[o], z = A[o + 1], cellI = ci + i, cellJ = cj + j;
            // (the far shape of this tree is cut inside the same distance: forest.js nearCut)
            const cut = nearMeters[0] + (nearMeters[1] - nearMeters[0]) * fRand(cellI, cellJ, salt + 7);
            if (Math.hypot(x - camera.position.x, z - camera.position.z) >= cut) continue;
            const v = list[Math.floor(fRand(cellI, cellJ, salt + 41) * list.length) % list.length];
            const n = v.mesh.count;
            if (n >= cfg.perMesh) continue;
            const sc = A[o + 3] / v.height;
            quat.setFromAxisAngle(up, 6.2832 * fRand(cellI, cellJ, salt + 42));
            mat.compose(pos3.set(x, A[o + 2], z), quat, scl.set(sc, sc, sc));
            v.mesh.setMatrixAt(n, mat);
            const jit = 1 + 0.25 * (fRand(cellI, cellJ, salt + 5) - 0.5);
            v.tint.setXYZ(n, Math.pow(C[o], 2.2) * jit, Math.pow(C[o + 1], 2.2) * jit, Math.pow(C[o + 2], 2.2) * jit);
            v.light.setXY(n, B[o + 2], B[o + 3]);
            v.mesh.count = n + 1;
            trees++; triangles += v.triangles;
        }
        for (const list of variants) if (list) for (const v of list) {
            v.mesh.instanceMatrix.needsUpdate = true; v.tint.needsUpdate = true; v.light.needsUpdate = true;
        }
    }
    return {
        // (before the frame is drawn: the crowns' picture is its own small drawing)
        update(camera) {
            // a refresh when the viewer has moved a quarter of the handover band (trees switch level at their own distance)
            const step = Math.max(s, (nearMeters[1] - nearMeters[0]) / 4);
            const qi = Math.floor(camera.position.x / step), qj = Math.floor(camera.position.z / step);
            if (qi === lastI && qj === lastJ) return;
            lastI = qi; lastJ = qj;
            refresh(Math.floor(camera.position.x / s) - G / 2, Math.floor(camera.position.z / s) - G / 2, camera);
        },
        get stats() { return { trees, triangles }; },
        meshes: variants.flat().filter(Boolean).map(v => v.mesh),
    };
}
