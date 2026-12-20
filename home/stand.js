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
import F from './flora.js';
import { SHARE_GLSL } from './woods.js';
const { PIECE_GLSL, SUN_GLSL } = F;

export const STAND_DEFAULTS = Object.freeze({
    cells: 164,             // the picture of crowns is cells x cells of forest.js's ring 0 (8 m: 1312 m across: past the last level's reach)
    levels: ['stand', 'slope', 'ridge'], // the generator's level of detail at each of nearMeters' bands, nearest first
    seeds: 6,               // meshes per kind (each tree takes one by its spot)
    firstSeed: 42,
    perMesh: [260, 1800, 4500],   // most trees of one mesh at once, per level
    leafFullMeters: 60,     // leaves nearer than this are drawn at full resolution; past it in blocks of 2 pixels (then 4, 8: terrain.js foliagePixelMeters)
    shadeRange: [0.45, 1.3], // the generator's corner shading from .. to: the forest's underside .. top (forest.js underShade)
    // The leaves (LEAF_GLSL): a crown's triangles carry a field of leaf clumps and leaves in space, not flat colour.
    leafLook: [0.9, 0.22, 0.55, 0.7],   // a clump's size (m), a leaf's (m), how far the tone goes either way, how far a clump's facing turns from its triangle's
    leafCut: [1.3, 0.4],    // the crown's outline is cut ragged: by this many leaves, and by this share of a clump
    leafGap: 0.6,           // the dark between clumps (the look into the crown), as a share of the tone
    // The close trees (flora.js, level `close`: FLORA.md "The close tree"): the `count` trees nearest the viewer within
    // `meters` are drawn in full. With the suite's trees (`flora` below) a close tree is the SAME tree the spot has at
    // every other level (its individual of the kind's few, turned and scaled the same), only drawn with more: nothing
    // of it moves when it steps up or down. With the generator's ~50-triangle trees it is the spot's own tree (its
    // kind, its height, its seed by its spot, forest-grown by the cover there). swap: a tree is only replaced by one this much nearer
    // (no flicker between two at like distance); keep: grown trees kept ready; tris: the level's budget (0: its own).
    // sun, sky, ground: the scene's lights (main.js), which this material works out at the points, not the pixels.
    // fade: with the suite's trees a close tree comes and goes over this many seconds, on a growing share of the pixels,
    // the spot's tree of the stand's level on the rest (woods.js SHARE_GLSL: one whole tree throughout)
    close: { count: 2, meters: 40, level: 'close', tris: 0, swap: 0.8, keep: 8, fade: 0.6, sun: [0xfff0da, 1.7], sky: [0xdde8ff, 1.4], ground: 0x5a5444 },
    // The suite's trees for the whole stand (flora.js by its budget rule: FLORA.md "Down the ladder"), in place of the
    // generator's: tris: the triangle budget at each of nearMeters' bands, nearest first; seeds: trees grown per kind
    // and band (each spot takes one, scaled to its height); crowd: how forest-grown they are. null: the generator's.
    // px: a tree steps down a band where its height in the picture falls under these (pixels; each tree a little sooner
    // or later by its own number), in place of nearMeters; past the last band's the tree is woods.js's.
    flora: null,   // e.g. { tris: [4800, 1500], px: [300, 110], seeds: 4, crowd: 0.5, perMesh: [150, 900] }
    standShade: 0.6,        // in a stand the neighbours shade a tree's sides (woods.js standShade)
    leafSize: { laurel: 1.0, heath: 0.6, pine: 0.5, thermophile: 0.9, palm: 1.8, willow: 0.7, mangrove: 1.0 },   // the kinds' leaves and clumps, x those sizes
});

// The leaves, as a shader, with no pixels: leaf clumps and leaves are the cells of two irregular lattices in space
// (each cell's point placed by a hash; the nearest point owns the place). A clump has its own tone and its own
// facing to the light (so a flat triangle is lit as a broken surface), the seams between clumps are dark (the look
// into the crown), and the leaves do the same at their size. Each lattice is drawn only as far as its cells are
// wider than a pixel (full at 3 pixels, gone at 1: what a pixel would average to, so nothing sparkles or steps with
// distance). The same field serves any foliage surface: tree triangles, canopy units.
const D = STAND_DEFAULTS;
export const LEAF_GLSL = `
const vec4 leafLook = vec4(${D.leafLook.map((v) => v.toFixed(4)).join(', ')});
const vec2 leafCut = vec2(${D.leafCut.map((v) => v.toFixed(4)).join(', ')});
const float leafGap = ${D.leafGap.toFixed(4)};
vec3 leafTilt = vec3(0.0);
vec3 leafHash(ivec3 c) {
    uvec3 q = uvec3(c) * uvec3(1597334673u, 3812015801u, 2798796415u);
    uint n = (q.x ^ q.y ^ q.z) * 1597334673u;
    return vec3(uvec3(n, n * 3812015801u, n * 2798796415u)) * (1.0 / 4294967295.0);
}
// the nearest point of the lattice: xyz its own three numbers, w how far inside its cell's border (0 on it, in cells)
vec4 leafVor(vec3 p) {
    ivec3 b = ivec3(floor(p - 0.5));
    float d1 = 1e9, d2 = 1e9; vec3 own = vec3(0.5);
    for (int k = 0; k < 8; k++) {
        ivec3 c = b + ivec3(k & 1, (k >> 1) & 1, (k >> 2) & 1);
        vec3 h = leafHash(c);
        vec3 d = vec3(c) + 0.2 + 0.6 * h - p;
        float dd = dot(d, d);
        if (dd < d1) { d2 = d1; d1 = dd; own = h; } else if (dd < d2) d2 = dd;
    }
    return vec4(own, sqrt(d2) - sqrt(d1));
}
// at wp, a pixel there px metres wide, the kind's leaves size x the common: x the tone (x colour), y how far the
// outline is cut back here (m); sets leafTilt (to add to the facing)
vec2 leafField(vec3 wp, float px, float size) {
    float cs = leafLook.x * size, ls = leafLook.y * size;
    float wc = clamp((cs / px - 1.0) * 0.5, 0.0, 1.0), wl = clamp((ls / px - 1.0) * 0.5, 0.0, 1.0);
    float tone = 1.0, cut = 0.0;
    leafTilt = vec3(0.0);
    if (wc > 0.0) {
        vec4 c = leafVor(wp / cs);
        tone += wc * leafLook.z * ((c.x - 0.5) * 1.2 - leafGap * (1.0 - smoothstep(0.0, 0.3, c.w)) + 0.2 * leafGap);
        leafTilt += wc * leafLook.w * (c.xyz - 0.5) * 2.0;
        cut += wc * leafCut.y * cs * c.y;
    }
    if (wl > 0.0) {
        vec4 l = leafVor(wp / ls + 17.0);
        tone += wl * leafLook.z * 0.6 * ((l.x - 0.5) * 1.2 - leafGap * (1.0 - smoothstep(0.0, 0.25, l.w)) + 0.2 * leafGap);
        leafTilt += wl * leafLook.w * 0.6 * (l.xyz - 0.5) * 2.0;
        cut += wl * leafCut.x * ls * l.y;
    }
    return vec2(max(tone, 0.1), cut);
}
`;

// forest.js's fHash / fRand, bit for bit
function fRand(ci, cj, salt) {
    let h = (Math.imul(ci, 0x9E3779B1) ^ Math.imul(cj, 0x85EBCA77) ^ Math.imul(salt, 0xC2B2AE3D)) >>> 0;
    h ^= h >>> 15; h = Math.imul(h, 0x2C1B3C6D) >>> 0; h ^= h >>> 12; h = Math.imul(h, 0x297A2D39) >>> 0; h ^= h >>> 15;
    return (h >>> 0) / 4294967296;
}

export function createStand({ renderer, shared, crownCommon, ring, sunDir, kinds, nearMeters, group, closed = null, overrides = {} }) {
    const cfg = { ...STAND_DEFAULTS, ...overrides, close: overrides.close === false ? null : { ...STAND_DEFAULTS.close, ...(overrides.close || {}) } };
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
            .replace('#include <common>', '#include <common>\nattribute float wood, card, aLeaf;\nvarying vec3 vWpL;\nvarying float vLeaf, vInR;\nattribute vec4 aMid;\nattribute vec3 aBary;\nuniform vec3 pixelAt, pixelPx;\nuniform float leafFull;\nuniform vec2 lowerMeters;\nuniform float pxPerRad;\nvarying vec3 vBary;\nvarying float vPix;\nattribute vec3 aTint;\nattribute vec2 aLight;\n' +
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
            'vBary = aBary; vPix = 1.0; vLeaf = aLeaf; vInR = aMid.w * length(instanceMatrix[0].xyz);\n' +
            'if (wood < 0.5) {\n' +
            '  float depthV = distance(cameraPosition, instanceMatrix[3].xyz);\n' +
            '  vPix = depthV < leafFull ? 1.0 : depthV < pixelAt.y ? pixelPx.x : depthV < pixelAt.z ? pixelPx.y : pixelPx.z;   // (leaves: 2 pixels from leafFull m on)\n' +
            '  if (vPix > 1.5) {\n' +
            '    float inPx = aMid.w * length(instanceMatrix[0].xyz) * pxPerRad / depthV;\n' +
            '    float sc = min(1.0 + 0.5 * vPix / max(inPx, 0.5), 2.0);\n' +
            '    transformed = aMid.xyz + sc * (transformed - aMid.xyz);\n' +
            '    vBary = vec3(1.0 / 3.0) + sc * (vBary - 1.0 / 3.0);\n' +
            '  }\n}\nvWpL = (modelMatrix * instanceMatrix * vec4(transformed, 1.0)).xyz;');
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
            .replace('#include <common>', '#include <common>\nuniform float translucency, hotspot, skyFloor;\nuniform vec3 sunDir, sunTint;\nvarying vec3 vNw, vF, vBary, vWpL;\nvarying vec2 vLight;\nvarying float vKind, vPix, vLeaf, vInR;\n' + LEAF_GLSL)
            .replace('#include <color_fragment>', '#include <color_fragment>\n' +
                'if (vPix > 1.5) {\n' +
                '  vec2 po = (floor(gl_FragCoord.xy / vPix) + 0.5) * vPix - gl_FragCoord.xy;\n' +
                '  vec3 pb = vBary + dFdx(vBary) * po.x + dFdy(vBary) * po.y;\n' +
                '  if (min(pb.x, min(pb.y, pb.z)) < 0.0) discard;\n}\n' +
                // the leaves: tone and facing by the clump and the leaf here; the triangle's edge cut back raggedly by them
                'if (vKind < 0.5) {\n' +
                '  vec2 lf = leafField(vWpL, max(length(dFdx(vWpL)), length(dFdy(vWpL))), vLeaf);\n' +
                '  if (min(vBary.x, min(vBary.y, vBary.z)) * 3.0 * vInR < lf.y) discard;\n' +
                '  diffuseColor.rgb *= lf.x;\n}')
            .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize((viewMatrix * vec4(normalize(vNw) + leafTilt, 0.0)).xyz);')
            .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n' +
                'reflectedLight.directDiffuse *= vLight.y * (1.0 + hotspot * pow(max(0.0, dot(vF, sunDir)), 6.0));\n' +
                'reflectedLight.indirectDiffuse *= max(vLight.x, skyFloor);\n' +
                'if (vKind < 0.5) reflectedLight.directDiffuse += diffuseColor.rgb * sunTint * translucency * vLight.y *\n' +
                '    pow(max(0.0, dot(-vF, sunDir)), 4.0) * (1.0 - clamp(dot(normalize(vNw), vF), 0.0, 1.0));');
    };
    material.customProgramCacheKey = () => 'forest-stand-leaf';

    const lin = (v) => Math.pow(v / 255, 2.2);
    const variants = [];   // [kind index in the bake's types][level][seed] -> { mesh, height, tint, light }
    const flora = cfg.flora && typeof Worker !== 'undefined' ? cfg.flora : null;
    if (flora) cfg.levels = flora.tris.map((t) => 'flora ' + t);
    const floraWork = [];   // the trees still to grow, nearest band first
    kinds.forEach((name, typeIndex) => {
        if (flora) {
            // (each a mesh with nothing in it until its tree is grown, off the page's thread: growTrees below)
            if (!F.SPECIES[name]) return;
            variants[typeIndex] = cfg.levels.map(() => []);
            flora.tris.forEach((tris, L) => { for (let q = 0; q < flora.seeds; q++) {
                const per = flora.perMesh[L], mesh = new THREE.InstancedMesh(new THREE.BufferGeometry(), null, per);
                mesh.count = 0; mesh.frustumCulled = false; mesh.matrixAutoUpdate = false; mesh.visible = false; mesh.userData.close = true;
                const v = { mesh, height: 1, tint: null, light: null, triangles: 0, per, ready: false };
                variants[typeIndex][L][q] = v;
                floraWork.push({ v, L, kind: name, seed: cfg.firstSeed + q, tris });   // (the same individuals at every band: a tree keeps its shape as it steps down)
            } });
            return;
        }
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
            g.setAttribute('aLeaf', new THREE.BufferAttribute(new Float32Array(n).fill(cfg.leafSize[name] || 1), 1));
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

    // --- the close trees ---
    // near: the spots within reach as of the last refresh; grown: spot -> its tree (building, or a mesh); wanted: the
    // spots that should be close trees now; drawn: those of them whose mesh is ready (the refresh leaves the
    // generator's tree out at exactly these spots, so there is never both and never neither).
    const close = cfg.close && cfg.close.count > 0 && typeof Worker !== 'undefined' ? cfg.close : null;
    let near = [], wanted = [], drawn = '', worker = null, jobs = 0;
    const grown = new Map();
    // shapes: with the suite's trees, a kind's individual grown in full, shared by every spot that has it (shape key ->
    // { data: the worker's answer or null while it grows, spots: the spots waiting or drawn with it })
    const shapes = new Map();
    const place = (g, data, geo) => {
        const material = treeMaterial(data);
        material.uniforms.tint.value.set(...g.spot.tint); material.uniforms.light.value.set(...g.spot.light, g.spot.cover);
        const mesh = new THREE.Mesh(geo, material);
        // (scaled to the spot's height: the same scale as the spot's tree at every other level)
        const sc = g.spot.height / data.height;
        mesh.position.set(g.spot.x, g.spot.base, g.spot.z); mesh.rotation.y = g.spot.yaw; mesh.scale.setScalar(sc);
        mesh.visible = false; mesh.updateMatrixWorld(); mesh.userData.close = true;
        if (!geo.boundingSphere) geo.computeBoundingSphere();
        group.add(mesh);
        g.mesh = mesh; g.triangles = data.triangles;
    };
    const lit = cfg.close || STAND_DEFAULTS.close;   // (the scene's lights)
    const band = flora ? flora.band ?? 0 : 0, perRadU = { value: 1000 };   // (band: woods.js's, which forest.js hands on)
    const closeMaterial = close || flora ? new THREE.ShaderMaterial({
        side: THREE.DoubleSide, fog: true,
        uniforms: THREE.UniformsUtils.merge([THREE.UniformsLib.fog, { tint: { value: new THREE.Vector3(1, 1, 1) }, light: { value: new THREE.Vector3(1, 1, 0) }, crown: { value: new THREE.Vector4(1, 1, 1, 0) }, treeTop: { value: 1 }, standShade: { value: cfg.standShade }, skyFloor: { value: 0 }, stepPx: { value: new THREE.Vector2(0, 1e9) }, band: { value: 0 }, pxPerRad: { value: 1000 }, closeShare: { value: 1 },
            sunDir: { value: new THREE.Vector3(0, 1, 0) }, sunCol: { value: new THREE.Color(lit.sun[0]).multiplyScalar(lit.sun[1]) },
            skyCol: { value: new THREE.Color(lit.sky[0]).multiplyScalar(lit.sky[1]) }, groundCol: { value: new THREE.Color(lit.ground).multiplyScalar(lit.sky[1]) } }]),
        // The forest's rule of colour and light, at the points: the bake's colour of the kind at the spot times the
        // leaf's own level (its shade in the crown, its own tone); the scene's sky on the triangle's facing (turned to
        // the eye) and its sun on it, as much as comes through the crown (flora.js SUN_GLSL), times the bake's sun
        // and sky light at the spot. A piece (flora.js) is turned to the eye and lit as its leaves are.
        vertexShader: `
            #include <common>
            #include <fog_pars_vertex>
            #include <logdepthbuf_pars_vertex>
            attribute vec4 aCol, aPc, aPs;
            attribute vec3 aPt, aPn;
            uniform vec3 tint, sunDir, sunCol, skyCol, groundCol, light;
            uniform vec4 crown;
            uniform float skyFloor, treeTop, standShade, band, pxPerRad, closeShare;
            uniform vec2 stepPx;   // this level's trees: from this height in pixels up to that
            varying vec3 vLit;
            varying vec3 vShare;   // drawn on the pixels whose number is from x up to y; z: the tree's own number (woods.js)
            #ifdef USE_INSTANCING
            attribute vec3 aTint, aLight;
            attribute vec2 aOwn;   // the spot's tree's height (m); its own number, plus 1 for each hundredth of the tree that the spot's close tree has taken
            #endif
            ${PIECE_GLSL} ${SUN_GLSL}
            void main() {
                // (a tree of its own: its spot's colour and light are the mesh's; one of many: each tree's own)
                #ifdef USE_INSTANCING
                mat4 toWorld = modelMatrix * instanceMatrix; vec3 tintHere = aTint, lightHere = aLight;
                // its level, by its height in the picture at its own point in the step (the same lines as woods.js: each
                // frame, so between two levels it is both, each on its share of the pixels; refresh() puts a tree in
                // every level it may be at before the next refresh)
                float own = fract(aOwn.y);
                vShare = vec3(0.0, 1.0, own);
                if (band > 0.0) {
                    float tall = aOwn.x * pxPerRad / max(distance(toWorld[3].xz, cameraPosition.xz), 1.0) * (0.8 + 0.4 * own);
                    if (tall < stepPx.x || tall >= stepPx.y * (1.0 + band)) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); vLit = vec3(0.0); return; }
                    if (tall >= stepPx.y) vShare.x = clamp((tall / stepPx.y - 1.0) / band, 0.0, 1.0);
                    else vShare.y = clamp((tall / stepPx.x - 1.0) / band, 0.0, 1.0);
                }
                vShare.x = max(vShare.x, floor(aOwn.y) / 100.0);   // (the close tree's share)
                if (vShare.x >= vShare.y) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); vLit = vec3(0.0); return; }
                #else
                vShare = vec3(0.0, closeShare, 0.0);
                mat4 toWorld = modelMatrix; vec3 tintHere = tint, lightHere = light;
                #endif
                // the eye and the sun in the tree's own space; a piece is turned to the eye (flora.js)
                mat3 m3 = mat3(toWorld);
                vec3 eyeL = (cameraPosition - toWorld[3].xyz) * m3 / dot(m3[0], m3[0]), sunL = normalize(sunDir * m3);
                bool isPiece = aPc.w > -0.5;
                vec3 p = isPiece ? pieceAt(aPc, aPs, aPt, eyeL) : position;
                vec4 world = toWorld * vec4(p, 1.0);
                vec3 c = aCol.a > 0.5 ? tintHere * aCol.rgb : aCol.rgb;
                // the sun: what comes through the crown, and in a stand through the neighbours (by the tree cover at the spot)
                float sun = crownSun(isPiece ? pieceFront(aPc, aPs, aPt, eyeL) : position, sunL, crown, vec2(0.97 * treeTop, standShade * crown.w * lightHere.z));
                vec2 pl;
                if (isPiece) pl = pieceLight(aPn, normalize(eyeL - aPc.xyz), sunL);
                else { vec3 n = normal; if (dot(n, eyeL - position) < 0.0) n = -n; pl = aCol.a > 0.5 ? faceLight(n, sunL) : vec2(max(dot(n, sunL), 0.0), 0.5 * n.y + 0.5); }   // (a leaf lets light through, wood does not)
                vLit = c * (mix(groundCol, skyCol, pl.y) * max(lightHere.x, skyFloor) + sunCol * sun * pl.x * lightHere.y) * 0.31831;
                vec4 mvPosition = viewMatrix * world;
                gl_Position = projectionMatrix * mvPosition;
                #include <logdepthbuf_vertex>
                #include <fog_vertex>
            }`,
        fragmentShader: `
            #include <common>
            #include <fog_pars_fragment>
            #include <logdepthbuf_pars_fragment>
            varying vec3 vLit;
            varying vec3 vShare;
            ${SHARE_GLSL}
            void main() {
                // (the same pattern as woods.js's: a tree is shared between this file's last level and its first)
                if (vShare.y - vShare.x < 1.0) { float n = pixelShare(gl_FragCoord.xy, 0.0); if (n < vShare.x || n >= vShare.y) discard; }
                #include <logdepthbuf_fragment>
                gl_FragColor = vec4(vLit, 1.0);
                #include <colorspace_fragment>
                #include <fog_fragment>
            }`,
    }) : null;
    const treeGeometry = (d) => {
        const geo = new THREE.BufferGeometry();
        geo.setAttribute('position', new THREE.BufferAttribute(d.positions, 3));
        geo.setAttribute('normal', new THREE.BufferAttribute(d.normals, 3));
        geo.setAttribute('aCol', new THREE.BufferAttribute(d.colors, 4));
        geo.setAttribute('aPc', new THREE.BufferAttribute(d.aPc, 4)); geo.setAttribute('aPs', new THREE.BufferAttribute(d.aPs, 4));
        geo.setAttribute('aPt', new THREE.BufferAttribute(d.aPt, 3)); geo.setAttribute('aPn', new THREE.BufferAttribute(d.aPn, 3));
        return geo;
    };
    const treeMaterial = (d) => {   // (each grown tree its own crown's numbers)
        const material = closeMaterial.clone();
        material.uniforms.sunDir.value.copy(sunDir); material.uniforms.skyFloor.value = shared.skyFloor.value;
        material.uniforms.crown.value.set(...d.crown); material.uniforms.treeTop.value = d.height;
        return material;
    };
    // the stand's trees, grown one after another by a worker of their own; each joins the picture when it is ready
    // (flora.top: the finest level drawn; the trees over its step are drawn at it: budget.js treeTop)
    const stepOf = (L) => [flora.px[L], L > (flora.top ?? 0) ? flora.px[L - 1] : 1e9];
    if (flora) {
        floraWork.sort((a, b) => a.L - b.L);
        const grower = new Worker(new URL('./flora-worker.js', import.meta.url), { type: 'module' });
        grower.onerror = (e) => console.warn('[stand] the trees\' worker failed:', e.message);
        grower.onmessage = (e) => {
            const { v, L } = floraWork[e.data.id], geo = treeGeometry(e.data);
            v.tint = new THREE.InstancedBufferAttribute(new Float32Array(v.per * 3), 3); v.light = new THREE.InstancedBufferAttribute(new Float32Array(v.per * 3), 3);
            v.own = new THREE.InstancedBufferAttribute(new Float32Array(v.per * 2), 2);
            geo.setAttribute('aTint', v.tint); geo.setAttribute('aLight', v.light); geo.setAttribute('aOwn', v.own);
            v.mesh.geometry = geo; v.mesh.material = treeMaterial(e.data); v.mesh.visible = true;
            // (the level's own steps; the last level's trees go on as woods.js's first, which draws the other share)
            v.mesh.material.uniforms.stepPx.value.set(...stepOf(L)); v.mesh.material.uniforms.band.value = band; v.mesh.material.uniforms.pxPerRad = perRadU;
            v.height = e.data.height; v.triangles = e.data.triangles; v.ready = true;
            group.add(v.mesh);
            lastI = null;   // (place it: the next update refreshes)
        };
        floraWork.forEach((w, id) => grower.postMessage({ id, kind: w.kind, seed: w.seed, opts: { level: 'close', tris: w.tris, crowd: flora.crowd, fit: flora.fit } }));
    }
    function grow(c) {
        if (!worker) {
            worker = new Worker(new URL('./flora-worker.js', import.meta.url), { type: 'module' });
            worker.onerror = (e) => console.warn('[stand] the close trees\' worker failed:', e.message);
            worker.onmessage = (e) => {
                jobs--;
                const shape = shapes.get(e.data.id);
                if (shape) {   // (an individual: every spot waiting for it)
                    shape.data = e.data; shape.geo = treeGeometry(e.data);
                    for (const key of shape.spots) { const g = grown.get(key); if (g && !g.mesh) place(g, shape.data, shape.geo); }
                    return;
                }
                const g = grown.get(e.data.id);
                if (g) place(g, e.data, treeGeometry(e.data));
            };
        }
        const S = F.SPECIES[c.name], crowd = Math.min(Math.max((c.cover - 0.3) / 0.5, 0), 1);
        if (flora) {
            // the spot's individual: the same pick, the same seed and the same growing as the stand's and the woods' levels
            const q = Math.floor(fRand(c.ci, c.cj, salt + 41) * flora.seeds) % flora.seeds, key = c.name + ' ' + q;
            const g = { spot: c, mesh: null, triangles: 0, shape: key, fade: 0, inst: [] };
            grown.set(c.key, g);
            let shape = shapes.get(key);
            if (shape) { shape.spots.add(c.key); if (shape.data) place(g, shape.data, shape.geo); return; }
            shapes.set(key, shape = { data: null, geo: null, spots: new Set([c.key]) });
            jobs++;
            worker.postMessage({ id: key, kind: c.name, seed: cfg.firstSeed + q, opts: { level: close.level, tris: close.tris || undefined, crowd: flora.crowd } });
            return;
        }
        grown.set(c.key, { spot: c, mesh: null, triangles: 0 });
        jobs++;
        worker.postMessage({ id: c.key, kind: c.name, seed: 1 + Math.floor(fRand(c.ci, c.cj, salt + 43) * 1e6),
            opts: { level: close.level, tris: close.tris || undefined, crowd, size: Math.min(Math.max(c.height / (S.height * (1 + 0.3 * crowd)), 0.35), 1.8) } });
    }
    // which spots are the close trees now; true: the set that can be drawn has changed (a refresh is due)
    function pickClose(camera) {
        const cx = camera.position.x, cz = camera.position.z, was = new Set(wanted);
        const ranked = near.map((c) => ({ c, d: Math.hypot(c.x - cx, c.z - cz) })).filter((o) => o.d < close.meters * (was.has(o.c.key) ? 1.15 : 1))
            .sort((a, b) => a.d * (was.has(a.c.key) ? close.swap : 1) - b.d * (was.has(b.c.key) ? close.swap : 1)).slice(0, close.count);
        wanted = ranked.map((o) => o.c.key);
        for (const o of ranked) if (!grown.has(o.c.key) && jobs < 2) grow(o.c);
        const keep = Math.max(close.keep, close.count + 4);
        if (grown.size > keep) for (const [key, g] of grown) {   // (the oldest grown that is not wanted goes)
            if (wanted.includes(key) || !g.mesh || g.fade > 0) continue;
            group.remove(g.mesh); g.mesh.material.dispose(); grown.delete(key);
            const shape = g.shape ? shapes.get(g.shape) : null;   // (an individual's shape goes with the last spot that has it)
            if (shape) { shape.spots.delete(key); if (!shape.spots.size) { shape.geo.dispose(); shapes.delete(g.shape); } } else g.mesh.geometry.dispose();
            if (grown.size <= keep) break;
        }
        const now = wanted.filter((k) => grown.get(k)?.mesh).sort().join(' ');
        if (now === drawn) return false;
        drawn = now;
        return true;
    }
    const mat = new THREE.Matrix4(), quat = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0), pos3 = new THREE.Vector3(), scl = new THREE.Vector3();
    const bufSize = new THREE.Vector2();
    function refresh(ci, cj, camera) {
        renderer.getDrawingBufferSize(bufSize);
        const perRad = Math.min(bufSize.y / (camera.fov * Math.PI / 180), flora?.perRadMax ?? 1e9) * (flora?.detail ?? 1);
        perRadU.value = perRad;
        const reach = band > 0 ? 1.5 * (flora.every ?? s) : 0;   // (the viewer goes up to a cell's diagonal before the next refresh)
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
        const closeNow = new Set(drawn ? drawn.split(' ') : []);
        near = [];
        for (const [key, g] of grown) { if (g.mesh) g.mesh.visible = flora ? g.fade > 0 : closeNow.has(key); g.inst = []; }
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
            if (closed && !flora && C[o + 3] >= closed.cover && dist >= closed.meters[0] + (closed.meters[1] - closed.meters[0]) * h) continue;
            let L = 0, L1 = 0, closeG = null;
            if (flora) {   // (by its height in the picture, at its own point in the step: woods.js, the same lines)
                // (every level it may be at until the next refresh, the viewer up to `reach` nearer or further: the level's
                // shader draws it or not, and on which share of the pixels, each frame)
                const t = A[o + 3] * perRad * (0.8 + 0.4 * h), most = t / Math.max(dist - reach, 1), least = t / (dist + reach);
                while (L < flora.px.length && most < flora.px[L]) L++;
                if (L >= flora.tris.length) continue;   // (woods.js's)
                L = Math.max(L, Math.min(flora.top ?? 0, flora.tris.length - 1));
                L1 = L;
                while (L1 + 1 < flora.tris.length && least < flora.px[L1] * (1 + band)) L1++;
            } else {
                while (L < nearMeters.length && dist >= nearMeters[L][0] + (nearMeters[L][1] - nearMeters[L][0]) * h) L++;
                if (L >= nearMeters.length) continue;
            }
            if (close && dist < close.meters + 3 * s && F.SPECIES[kinds[Math.round(B[o + 1])]]) {
                const key = cellI + ',' + cellJ, jit = 1 + 0.25 * (fRand(cellI, cellJ, salt + 5) - 0.5);
                near.push({ key, ci: cellI, cj: cellJ, name: kinds[Math.round(B[o + 1])], x, z, base: A[o + 2], height: A[o + 3], cover: C[o + 3], yaw: 6.2832 * fRand(cellI, cellJ, salt + 42),
                    tint: [Math.pow(C[o], 2.2) * jit, Math.pow(C[o + 1], 2.2) * jit, Math.pow(C[o + 2], 2.2) * jit], light: [B[o + 2], B[o + 3]] });
                if (!flora && closeNow.has(key)) continue;   // (this spot's tree is drawn in full)
                closeG = flora ? grown.get(key) : null;   // (the suite's: both, each on its share of the pixels: fadeClose)
            }
            for (let l = L; l <= (flora ? L1 : L); l++) {
            const list = flora ? byLevel[l].filter((u) => u.ready) : byLevel[l];
            if (!list.length) continue;   // (its trees are not grown yet)
            const v = list[Math.floor(fRand(cellI, cellJ, salt + 41) * list.length) % list.length];
            const n = v.mesh.count;
            if (n >= v.per) continue;
            const sc = A[o + 3] / v.height;
            quat.setFromAxisAngle(up, 6.2832 * fRand(cellI, cellJ, salt + 42));
            mat.compose(pos3.set(x, A[o + 2], z), quat, scl.set(sc, sc, sc));
            v.mesh.setMatrixAt(n, mat);
            const jit = 1 + 0.25 * (fRand(cellI, cellJ, salt + 5) - 0.5);
            v.tint.setXYZ(n, Math.pow(C[o], 2.2) * jit, Math.pow(C[o + 1], 2.2) * jit, Math.pow(C[o + 2], 2.2) * jit);
            if (flora) { v.light.setXYZ(n, B[o + 2], B[o + 3], C[o + 3]); v.own.setXY(n, A[o + 3], h + (closeG ? Math.floor(closeG.fade * 100) : 0)); if (closeG) closeG.inst.push({ v, n, h }); } else v.light.setXY(n, B[o + 2], B[o + 3]);
            v.mesh.count = n + 1;
            trees++; triangles += v.triangles;
            }
        }
        for (const v of all) if (v.tint) {
            v.mesh.instanceMatrix.needsUpdate = true; v.tint.needsUpdate = true; v.light.needsUpdate = true; if (v.own) v.own.needsUpdate = true;
        }
    }
    // the close trees coming and going: each toward all of its pixels while it is one of the drawn, toward none after
    let fadeAt = 0;
    function fadeClose() {
        const now = performance.now(), dt = Math.min((now - fadeAt) / 1000, 0.1), on = new Set(drawn ? drawn.split(' ') : []);
        fadeAt = now;
        for (const [key, g] of grown) {
            if (!g.mesh) continue;
            const to = on.has(key) ? 1 : 0;
            if (g.fade === to) continue;
            g.fade = to > g.fade ? Math.min(1, g.fade + dt / close.fade) : Math.max(0, g.fade - dt / close.fade);
            g.mesh.visible = g.fade > 0; g.mesh.material.uniforms.closeShare.value = g.fade;
            for (const { v, n, h } of g.inst) { v.own.setY(n, h + Math.floor(g.fade * 100)); v.own.needsUpdate = true; }
        }
    }
    return {
        // (before the frame is drawn: the crowns' picture is its own small drawing)
        update(camera) {
            if (close && flora) fadeClose();
            // a refresh when the viewer has moved a quarter of the handover band (trees switch level at their own distance)
            const step = flora ? flora.every ?? s : Math.max(s, (nearMeters[0][1] - nearMeters[0][0]) / 4);
            const qi = Math.floor(camera.position.x / step), qj = Math.floor(camera.position.z / step);
            const turn = close ? pickClose(camera) : false;
            if (qi === lastI && qj === lastJ && !turn) return;
            lastI = qi; lastJ = qj;
            refresh(Math.floor(camera.position.x / s) - G / 2, Math.floor(camera.position.z / s) - G / 2, camera);
        },
        stale() { lastI = 1e9; },
        // (after flora.top changed: each level's step again)
        restep() { if (flora) for (const w of floraWork) if (w.v.ready) w.v.mesh.material.uniforms.stepPx.value.set(...stepOf(w.L)); lastI = 1e9; },   // (the next update places the trees again)
        get stats() { let n = 0, t = 0, fading = 0; for (const g of grown.values()) { if (g.mesh?.visible) { n++; t += g.triangles; } if (g.fade > 0 && g.fade < 1) fading++; } return { trees, triangles, close: { trees: n, triangles: t, fading, grown: grown.size, wanted: wanted.length } }; },
        meshes: all.map(v => v.mesh),
    };
}
