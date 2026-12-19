// The trees nearest the viewer (level 1 of the forest's ladder: "stand"): each tree a mesh of treegen.js
// (~50 triangles: crown masses with rim, cap and underside, a three-sided trunk), one of a small palette of
// seeds per kind, set where forest.js says a tree stands.
//
// One world: the spots, heights, kinds, colours and light are forest.js's crownAt() itself, run on the GPU for
// the cells round the viewer into a small picture and read back when the viewer enters another cell (not each
// frame); the meshes are then placed here. A tree hands over to the next level at its own distance (the same
// number as forest.js cuts its far shape by: nearCut), so there is never both and never neither.
//
// Colour and light: the forest's one rule (see the material below), the same as forest.js's triangle crowns.
import * as THREE from 'three';
import T from './treegen.js';

export const STAND_DEFAULTS = Object.freeze({
    cells: 164,             // the picture of crowns is cells x cells of forest.js's ring 0 (8 m: 1312 m across: past the last level's reach)
    levels: ['stand', 'slope', 'ridge'], // the generator's level of detail at each of nearMeters' bands, nearest first
    seeds: 6,               // meshes per kind (each tree takes one by its spot)
    firstSeed: 42,
    perMesh: [260, 1800, 4500],   // most trees of one mesh at once, per level
    leafFullMeters: 60,     // leaves nearer than this are drawn at full resolution; past it in blocks of 2 pixels (then 4, 8: terrain.js foliagePixelMeters)
    shadeRange: [0.45, 1.3], // the generator's corner shading from .. to: the forest's underside .. top (forest.js underShade)
});

// forest.js's fHash / fRand, bit for bit
function fRand(ci, cj, salt) {
    let h = (Math.imul(ci, 0x9E3779B1) ^ Math.imul(cj, 0x85EBCA77) ^ Math.imul(salt, 0xC2B2AE3D)) >>> 0;
    h ^= h >>> 15; h = Math.imul(h, 0x2C1B3C6D) >>> 0; h ^= h >>> 12; h = Math.imul(h, 0x297A2D39) >>> 0; h ^= h >>> 15;
    return (h >>> 0) / 4294967296;
}

export function createStand({ renderer, shared, crownCommon, ring, sunDir, kinds, nearMeters, group, closed = null, overrides = {} }) {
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
    gl_FragColor = sel == 0 ? vec4(c.xz, c.base, c.height) : sel == 1 ? vec4(c.grow, c.kind, c.light.g, c.light.b) : vec4(c.tint.rgb, c.cover);
}`,
    });
    const passScene = new THREE.Scene(), passCam = new THREE.Camera();
    const tri = new THREE.Mesh(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3)), passMat);
    tri.frustumCulled = false;
    passScene.add(tri);
    const buf = [0, 1, 2].map(() => new Float32Array(G * G * 4));

    // --- the meshes: per kind, cfg.seeds trees of the generator ---
    // The forest's one rule of colour and light (forest.js's triangle crowns: the same lines): the bake's colour of
    // the kind at the spot, a level per tree, darker toward the underside (here: the generator's shading of each
    // corner, brought into that range); the scene's sun and sky on the triangle's flat facing, times the bake's sun
    // and sky light at the spot; brighter looking down-sun; sun through the leaves looking up-sun.
    const uniforms = { sunDir: shared.sunDir, sunTint: shared.sunTint, translucency: shared.translucency, hotspot: shared.hotspot,
        skyFloor: shared.skyFloor, trunkColor: shared.trunkColor, underShade: shared.underShade,
        standShade: { value: new THREE.Vector2(...cfg.shadeRange) }, pixelAt: shared.pixelAt, pixelPx: shared.pixelPx, pxPerRad: shared.pxPerRad, lowerMeters: shared.lowerMeters, leafFull: { value: cfg.leafFullMeters } };
    const material = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide });
    material.onBeforeCompile = (sh) => {
        Object.assign(sh.uniforms, uniforms);
        sh.vertexShader = sh.vertexShader
            .replace('#include <common>', '#include <common>\nattribute float wood, card;\nattribute vec4 aMid;\nattribute vec3 aBary;\nuniform vec3 pixelAt, pixelPx;\nuniform float leafFull;\nuniform vec2 lowerMeters;\nuniform float pxPerRad;\nvarying vec3 vBary;\nvarying float vPix;\nattribute vec3 aTint;\nattribute vec2 aLight;\n' +
                'uniform vec3 trunkColor;\nuniform float underShade;\nuniform vec2 standShade;\nvarying vec3 vNw, vF;\nvarying vec2 vLight;\nvarying float vKind;\n')
            .replace('#include <color_vertex>', '#include <color_vertex>\n' +
                '{ float f = clamp((color.r - standShade.x) / (standShade.y - standShade.x), 0.0, 1.0);\n' +
                '  vColor.rgb = wood > 0.5 ? trunkColor : aTint * mix(1.0 - 2.0 * underShade, 1.0, f);\n' +
                '  vKind = wood; vLight = aLight;\n' +
                '  vNw = normalize(mat3(instanceMatrix) * normal);\n' +
                '  if (card > 0.5) vNw = normalize(vec3(cameraPosition.x - instanceMatrix[3].x, 0.0, cameraPosition.z - instanceMatrix[3].z));\n' +
                '  vF = normalize(cameraPosition - (modelMatrix * instanceMatrix * vec4(position, 1.0)).xyz); }');
        // In pixels with distance, as the rest of the foliage (forest.js PIXEL_GLSL): a leaf triangle is drawn in whole
        // blocks of 2, 4, 8 pixels (a block is in if its middle is), and grown about its middle by about a block so a
        // small triangle keeps its share of the picture and does not thin out.
        sh.vertexShader = sh.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\n' +
            'vBary = aBary; vPix = 1.0;\n' +
            'if (wood < 0.5) {\n' +
            '  float depthV = distance(cameraPosition, instanceMatrix[3].xyz);\n' +
            '  vPix = depthV < leafFull ? 1.0 : depthV < pixelAt.y ? pixelPx.x : depthV < pixelAt.z ? pixelPx.y : pixelPx.z;   // (leaves: 2 pixels from leafFull m on)\n' +
            '  if (vPix > 1.5) {\n' +
            '    float inPx = aMid.w * length(instanceMatrix[0].xyz) * pxPerRad / depthV;\n' +
            '    float sc = min(1.0 + 0.5 * vPix / max(inPx, 0.5), 2.0);\n' +
            '    transformed = aMid.xyz + sc * (transformed - aMid.xyz);\n' +
            '    vBary = vec3(1.0 / 3.0) + sc * (vBary - 1.0 / 3.0);\n' +
            '  }\n}');
        // the trunk of the coarser levels is a card (the generator's: its first two triangles) turned to the viewer
        sh.vertexShader = sh.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\n' +
            'if (card > 0.5) {\n' +
            '  vec3 base = (modelMatrix * instanceMatrix * vec4(0.0, position.y, 0.0, 1.0)).xyz;\n' +
            '  vec3 right = normalize(vec3(cameraPosition.z - base.z, 0.0, base.x - cameraPosition.x) + vec3(1e-6, 0.0, 0.0));\n' +
            '  mvPosition = viewMatrix * vec4(base + right * position.x * length(instanceMatrix[0].xyz), 1.0);\n' +
            '  gl_Position = projectionMatrix * mvPosition;\n' +
            // (a tree loses its bottom before its top: the trunk goes at the tree's own distance in lowerMeters)
            '  float hT = fract(dot(instanceMatrix[3].xz, vec2(0.3183, 0.7071)) * 43.7);\n' +
            '  if (distance(cameraPosition.xz, instanceMatrix[3].xz) > mix(lowerMeters.x, lowerMeters.y, hT)) gl_Position = vec4(2.0, 2.0, 2.0, 1.0);\n}');
        sh.fragmentShader = sh.fragmentShader
            .replace('#include <common>', '#include <common>\nuniform float translucency, hotspot, skyFloor;\nuniform vec3 sunDir, sunTint;\nvarying vec3 vNw, vF, vBary;\nvarying vec2 vLight;\nvarying float vKind, vPix;\n')
            .replace('#include <color_fragment>', '#include <color_fragment>\n' +
                'if (vPix > 1.5) {\n' +
                '  vec2 po = (floor(gl_FragCoord.xy / vPix) + 0.5) * vPix - gl_FragCoord.xy;\n' +
                '  vec3 pb = vBary + dFdx(vBary) * po.x + dFdy(vBary) * po.y;\n' +
                '  if (min(pb.x, min(pb.y, pb.z)) < 0.0) discard;\n}')
            .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize((viewMatrix * vec4(vNw, 0.0)).xyz);')
            .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n' +
                'reflectedLight.directDiffuse *= vLight.y * (1.0 + hotspot * pow(max(0.0, dot(vF, sunDir)), 6.0));\n' +
                'reflectedLight.indirectDiffuse *= max(vLight.x, skyFloor);\n' +
                'if (vKind < 0.5) reflectedLight.directDiffuse += diffuseColor.rgb * sunTint * translucency * vLight.y *\n' +
                '    pow(max(0.0, dot(-vF, sunDir)), 4.0) * (1.0 - clamp(dot(normalize(vNw), vF), 0.0, 1.0));');
    };
    material.customProgramCacheKey = () => 'forest-stand';

    const lin = (v) => Math.pow(v / 255, 2.2);
    const variants = [];   // [kind index in the bake's types][level][seed] -> { mesh, height, tint, light }
    kinds.forEach((name, typeIndex) => {
        if (!T.kinds.includes(name)) return;
        variants[typeIndex] = cfg.levels.map(() => []);
        cfg.levels.forEach((level, L) => { for (let q = 0; q < cfg.seeds; q++) {
            const per = cfg.perMesh[L];
            const m = T.generate(name, cfg.firstSeed + q, level);
            const n = m.vertices.length, pos = new Float32Array(n * 3), col = new Float32Array(n * 3), nor = new Float32Array(n * 3), wood = new Float32Array(n), card = new Float32Array(n), mid = new Float32Array(n * 4), bary = new Float32Array(n * 3);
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
                // (for the pixels: the triangle's middle and the radius of the circle inside it)
                const e1 = Math.hypot(ux, uy, uz), e2 = Math.hypot(vx, vy, vz), e3 = Math.hypot(c[0] - b[0], c[1] - b[1], c[2] - b[2]);
                const inR = len / Math.max(e1 + e2 + e3, 1e-6);
                for (let e = 0; e < 3; e++) {
                    const o4 = (t + e) * 4;
                    mid[o4] = (a[0] + b[0] + c[0]) / 3; mid[o4 + 1] = (a[1] + b[1] + c[1]) / 3; mid[o4 + 2] = (a[2] + b[2] + c[2]) / 3; mid[o4 + 3] = inR;
                    bary[(t + e) * 3 + e] = 1;
                }
                for (let e = 0; e < 3; e++) {
                    const v = m.vertices[t + e], o = (t + e) * 3;
                    pos[o] = v[0]; pos[o + 1] = v[1]; pos[o + 2] = v[2];
                    nor[o] = nx; nor[o + 1] = ny; nor[o + 2] = nz;
                    if (isWood) col[o] = col[o + 1] = col[o + 2] = 1;
                    else col[o] = col[o + 1] = col[o + 2] = v[6];   // the generator's shading of this corner (x the spot's colour: aTint)
                    wood[t + e] = isWood ? 1 : 0;
                    if (m.card && t + e >= m.card.first && t + e < m.card.first + m.card.count) card[t + e] = 1;
                }
            }
            const g = new THREE.BufferGeometry();
            g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
            g.setAttribute('normal', new THREE.BufferAttribute(nor, 3));
            g.setAttribute('color', new THREE.BufferAttribute(col, 3));
            g.setAttribute('wood', new THREE.BufferAttribute(wood, 1));
            g.setAttribute('card', new THREE.BufferAttribute(card, 1));
            g.setAttribute('aMid', new THREE.BufferAttribute(mid, 4));
            g.setAttribute('aBary', new THREE.BufferAttribute(bary, 3));
            const tint = new THREE.InstancedBufferAttribute(new Float32Array(per * 3), 3);
            const light = new THREE.InstancedBufferAttribute(new Float32Array(per * 2), 2);
            g.setAttribute('aTint', tint); g.setAttribute('aLight', light);
            const mesh = new THREE.InstancedMesh(g, material, per);
            mesh.count = 0;
            mesh.frustumCulled = false;
            mesh.matrixAutoUpdate = false;
            group.add(mesh);
            variants[typeIndex][L][q] = { mesh, height: m.height, tint, light, triangles: m.triangles, per };
        } });
    });

    const all = variants.flat(2).filter(Boolean);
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
        for (const v of all) v.mesh.count = 0;
        trees = 0; triangles = 0;
        const [A, B, C] = buf;
        for (let j = 0; j < G; j++) for (let i = 0; i < G; i++) {
            const o = (j * G + i) * 4;
            if (!(B[o] > 0)) continue;
            const byLevel = variants[Math.round(B[o + 1])];
            if (!byLevel) continue;
            const x = A[o], z = A[o + 1], cellI = ci + i, cellJ = cj + j;
            // (the far shape of this tree is cut inside the same distance: forest.js nearCut)
            // its level: by its distance, each band's handover at the tree's own point in it (one hash for all bands)
            const h = fRand(cellI, cellJ, salt + 7), dist = Math.hypot(x - camera.position.x, z - camera.position.z);
            // (in closed forest the canopy units take over early: forest.js units)
            if (closed && C[o + 3] >= closed.cover && dist >= closed.meters[0] + (closed.meters[1] - closed.meters[0]) * h) continue;
            let L = 0;
            while (L < nearMeters.length && dist >= nearMeters[L][0] + (nearMeters[L][1] - nearMeters[L][0]) * h) L++;
            if (L >= nearMeters.length) continue;
            const list = byLevel[L];
            const v = list[Math.floor(fRand(cellI, cellJ, salt + 41) * list.length) % list.length];
            const n = v.mesh.count;
            if (n >= v.per) continue;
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
        for (const v of all) {
            v.mesh.instanceMatrix.needsUpdate = true; v.tint.needsUpdate = true; v.light.needsUpdate = true;
        }
    }
    return {
        // (before the frame is drawn: the crowns' picture is its own small drawing)
        update(camera) {
            // a refresh when the viewer has moved a quarter of the handover band (trees switch level at their own distance)
            const step = Math.max(s, (nearMeters[0][1] - nearMeters[0][0]) / 4);
            const qi = Math.floor(camera.position.x / step), qj = Math.floor(camera.position.z / step);
            if (qi === lastI && qj === lastJ) return;
            lastI = qi; lastJ = qj;
            refresh(Math.floor(camera.position.x / s) - G / 2, Math.floor(camera.position.z / s) - G / 2, camera);
        },
        get stats() { return { trees, triangles }; },
        meshes: all.map(v => v.mesh),
    };
}
