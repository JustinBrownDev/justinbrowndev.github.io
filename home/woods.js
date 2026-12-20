// The woods: every tree past the nearest ones (stand.js), out to where a tree is a few pixels, each the suite's own
// tree (flora.js) at the triangle budget its size in the picture calls for (FLORA.md "The ladder by the picture's
// size"), placed and drawn on the graphics card.
//
// One world: a tree stands where forest.js's crownAt() says (the same spot, kind, height, colour and light as the
// near trees and the crowns' shadows). crownAt() is run once for every cell of a square of the first ring's cells
// round the viewer into three pictures (the sheet), again only when the viewer has gone `snap` cells; the trees'
// points read their tree from the sheet.
//
// A level is one triangle budget. Its trees are four grown individuals a kind (the same four at every level: a tree
// keeps its shape as it steps down), their points held in a picture (a row a tree; five texels a point: flora.js's
// piece numbers), so one drawing serves every kind. A level is drawn in square chunks of cells; a chunk is drawn
// only if it is in view and some tree in it could be at that level's size.
//
// The same machinery draws the other layers (forest.js): the shrubs and the ground layer's plants, each with a sheet
// of its own spots (`sheet`: how a cell's plant is read, from the layer's image) and its own, shorter ladder. Where
// a layer's plants end (`lod`: the distances and the size) is what the ground takes its colour by (terrain.js
// lodGround): the plants' colour comes into the ground as the plants themselves go.
//
// Which level a tree is at: its height in pixels (its own height over its distance, by the lens), a little more or
// less by the tree's own number, against `px`: the same rule in stand.js for the near levels, so a tree is drawn by
// exactly one of them.
import * as THREE from 'three';
import F from './flora.js';

export const WOODS_DEFAULTS = Object.freeze({
    cells: 1280,            // the sheet: cells x cells of forest.js's first ring (8 m: 10 km across)
    snap: 32,               // the sheet is made again when the viewer has gone this many cells
    // the levels drawn here, nearest first: triangles a tree; a chunk's side in cells; chunks each way from the viewer
    levels: [{ tris: 480, block: 16, half: 4 }, { tris: 150, block: 16, half: 8 }, { tris: 48, block: 32, half: 8 }, { tris: 12, block: 64, half: 6 }, { tris: 3, block: 80, half: 8 }],
    fit: true,   // the pieces hide what the plant's leaves do drawn in full (flora.js reference())
    seeds: 4, firstSeed: 42, crowd: 0.5,   // the individuals grown a kind; how forest-grown
    room: 1.15,             // a tree's row holds this many times the budget's triangles (a tree may come out a little over)
    endMeters: [4300, 5000], // the last level's trees end here, each at its own distance between (the sheet's edge)
    minPx: 1.2,             // or where a tree is under this many pixels tall
    // exact: a level draws only the spots that bear a plant which may be at it (the sheet's plants are read back when it
    // is drawn, and each frame every plant in view is listed with the one or two levels its height in the picture may
    // fall in), not every spot of its chunks. For layers of few, small plants among many empty spots (forest.js: the
    // shrubs, the ground layer): the work each frame grows with the plants in reach, so not for the trees' 5 km.
    exact: false,
    listRows: 64,           // ... a level's list holds up to 1024 x this many plants (one number pair a plant; only the part in use is sent each frame)
    pad: 30,                // a chunk is in view with this much room round it (m: its plants' reach past their feet) and `padUp` over the highest ground
    padUp: 60,
    sum: 16,                // the sheet is summed up in blocks of this many cells (the trees' heights there), for leaving out chunks no tree of which can be at a level
    // A plant between two levels is drawn as both for a while, each on its share of the pixels (a fixed irregular
    // pattern of the picture's pixels: where one is drawn the other is not, so together they are one whole plant):
    // from the height in pixels at which it steps down to `band` times over it, the finer one's share goes from none
    // to all. The last level's plants go the same way into the ground, which takes their colour by the same share
    // (terrain.js lodGround: PLANT_END_GLSL), over `band` of the least height and `endBand` of the distance they end at.
    band: 0.3, endBand: 0.08,
    standShade: 0.6,        // in a stand the neighbours shade a tree's sides: this share of its crown's own dying of light, times the cover
});

const HASH_GLSL = `
uint wHash(uvec3 v) {
    uint h = v.x * 0x9E3779B1u ^ v.y * 0x85EBCA77u ^ v.z * 0xC2B2AE3Du;
    h ^= h >> 15; h *= 0x2C1B3C6Du; h ^= h >> 12; h *= 0x297A2D39u; h ^= h >> 15;
    return h;
}
float wRand(vec2 cell, float salt) { return float(wHash(uvec3(ivec3(ivec2(cell), int(salt))))) / 4294967296.0; }   // (forest.js fRand, bit for bit)
`;

// How much of a plant of the last level is still drawn (1: all of it; 0: it has ended): tall: its height in the
// picture at its own point in the step (x 0.8 .. 1.2 by its number h); end: the distances the plants end between
// (each at its own, by h), the least height in pixels, and the bands (WOODS_DEFAULTS band, endBand) as (band, endBand).
// The ground reads the same lines for the share of a layer's plants that are gone (terrain.js).
export const PLANT_END_GLSL = `
float plantOn(float tall, float dist, float h, vec2 endMeters, float minPx, vec2 bands) {
    float dEnd = mix(endMeters.x, endMeters.y, h);
    return min(clamp((tall / minPx - 1.0) / bands.x, 0.0, 1.0), clamp((dEnd - dist) / (bands.y * dEnd), 0.0, 1.0));
}
`;
// which pixels a plant that is partly drawn is drawn on: a number 0..1 a pixel, irregular (interleaved gradient
// noise), moved by the plant's own number so neighbours do not share a pattern
export const SHARE_GLSL = `
float pixelShare(vec2 frag, float own) { return fract(52.9829189 * fract(dot(frag + 61.0 * own, vec2(0.06711056, 0.00583715)))); }
`;

// px: the heights in pixels at which a tree steps down a level (all levels, the near ones' first); first: the index
// in them of this file's first level. sun, sky, ground: the scene's lights ([colour, strength]).
// lens: { perRadMax, detail } (read each frame)
// sheet: { pars, body, uniforms }: GLSL for a cell's plant in place of the trees' crownAt() (body: from `cell` and
// `ringP` to oA, oB, oC as below); byTop: a plant is scaled by its top as drawn, not its stems' (flora.js `top`)
export function createWoods({ renderer, shared, crownCommon, ring, sunDir, kinds, group, px, first, lights, lens = null, overrides = {}, sheet: sheetOf = null, byTop = false }) {
    const cfg = { ...WOODS_DEFAULTS, ...overrides };
    const M = cfg.cells, s = ring.spacing, nKinds = kinds.length, rows = nKinds * cfg.seeds;

    // --- the sheet ---
    const sheet = new THREE.WebGLRenderTarget(M, M, { count: 3, type: THREE.FloatType, format: THREE.RGBAFormat, depthBuffer: false, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
    sheet.textures[1].type = sheet.textures[2].type = THREE.UnsignedByteType;
    const sheetOrigin = new THREE.Vector2(1e9, 1e9);
    const passUniforms = { ...shared, ...(sheetOf ? sheetOf.uniforms : {}), cellOrigin: { value: new THREE.Vector2() }, ringP: { value: new THREE.Vector4(s, ring.salt, 0, 1) } };
    const passMat = new THREE.ShaderMaterial({
        uniforms: passUniforms, depthTest: false, depthWrite: false, glslVersion: THREE.GLSL3,
        vertexShader: 'void main() { gl_Position = vec4(position.xy, 0.0, 1.0); }',
        fragmentShader: `layout(location = 0) out highp vec4 oA;\nlayout(location = 1) out highp vec4 oB;\nlayout(location = 2) out highp vec4 oC;\n` + crownCommon + (sheetOf ? sheetOf.pars : '') + `
uniform vec2 cellOrigin;
uniform vec4 ringP;
void main() {
    vec2 cell = cellOrigin + floor(gl_FragCoord.xy);
    ` + (sheetOf ? sheetOf.body : `Crown c = crownAt(cell, ringP, vec4(-2.0, -1.0, 1e9, 2e9), vec2(0.0));
    oA = vec4(c.xz, c.base, c.height);                             // where it stands, its foot, its height
    oB = vec4(c.grow, c.kind / 255.0, c.light.g, c.light.b);       // whether; its kind; the bake's sky and sun light there
    oC = vec4(c.tint.rgb, c.cover);                                // the bake's colour of the kind there; the tree cover`) + `
}`,
    });
    const passScene = new THREE.Scene(), passCam = new THREE.Camera();
    const tri = new THREE.Mesh(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3)), passMat);
    tri.frustumCulled = false;
    passScene.add(tri);
    // the sheet in short, read back for choosing chunks: for each block of `sum` x `sum` cells the lowest and the
    // tallest tree in it and how many there are
    const SUM = cfg.sum, MS = M / SUM, short = new THREE.WebGLRenderTarget(MS, MS, { type: THREE.FloatType, format: THREE.RGBAFormat, depthBuffer: false, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
    const shortMat = new THREE.ShaderMaterial({
        uniforms: { sheetA: { value: sheet.textures[0] }, sheetB: { value: sheet.textures[1] } }, depthTest: false, depthWrite: false,
        vertexShader: 'void main() { gl_Position = vec4(position.xy, 0.0, 1.0); }',
        fragmentShader: `uniform sampler2D sheetA, sheetB;
void main() {
    ivec2 o = ivec2(gl_FragCoord.xy) * ${SUM};
    float lo = 1e9, hi = 0.0, n = 0.0;
    for (int j = 0; j < ${SUM}; j++) for (int i = 0; i < ${SUM}; i++) if (texelFetch(sheetB, o + ivec2(i, j), 0).x > 0.5) { float h = texelFetch(sheetA, o + ivec2(i, j), 0).w; lo = min(lo, h); hi = max(hi, h); n += 1.0; }
    gl_FragColor = vec4(lo, hi, n, 1.0);
}`,
    });
    const shortTri = new THREE.Mesh(tri.geometry, shortMat), shortScene = new THREE.Scene(), sums = new Float32Array(MS * MS * 4);
    shortTri.frustumCulled = false; shortScene.add(shortTri);
    // (exact) the sheet's plants, read back: where each stands, its foot, its height (0: none), and the list of those that are
    const packed = cfg.exact ? new THREE.WebGLRenderTarget(M, M, { type: THREE.FloatType, format: THREE.RGBAFormat, depthBuffer: false, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }) : null;
    const packTri = cfg.exact ? new THREE.Mesh(tri.geometry, new THREE.ShaderMaterial({
        uniforms: { sheetA: { value: sheet.textures[0] }, sheetB: { value: sheet.textures[1] } }, depthTest: false, depthWrite: false,
        vertexShader: 'void main() { gl_Position = vec4(position.xy, 0.0, 1.0); }',
        fragmentShader: `uniform sampler2D sheetA, sheetB;
void main() { vec4 A = texelFetch(sheetA, ivec2(gl_FragCoord.xy), 0); gl_FragColor = vec4(A.xyz, texelFetch(sheetB, ivec2(gl_FragCoord.xy), 0).x > 0.5 ? A.w : 0.0); }`,
    })) : null, packScene = new THREE.Scene(), plants = cfg.exact ? new Float32Array(M * M * 4) : null;
    let present = new Int32Array(0), nPresent = 0;
    const blockAt = new Int32Array(MS * MS + 1), blockBox = new Float32Array(MS * MS * 3);   // (exact) where each block's plants start in present; its lowest foot, highest top, tallest plant
    if (packTri) { packTri.frustumCulled = false; packScene.add(packTri); }
    function drawSheet(ci, cj) {
        sheetOrigin.set(ci, cj);
        passUniforms.cellOrigin.value.set(ci, cj);
        const keep = renderer.getRenderTarget();
        renderer.setRenderTarget(sheet);
        renderer.render(passScene, passCam);
        if (cfg.exact) {
            renderer.setRenderTarget(packed);
            renderer.render(packScene, passCam);
            renderer.readRenderTargetPixels(packed, 0, 0, M, M, plants);
            if (present.length < M * M) present = new Int32Array(M * M);
            nPresent = 0;
            // (in blocks of SUM x SUM cells, each with its box: a frame looks only into the blocks in reach and in view)
            for (let bj = 0; bj < MS; bj++) for (let bi = 0; bi < MS; bi++) {
                const b = bj * MS + bi; let y0 = 1e9, y1 = -1e9, hHi = 0;
                blockAt[b] = nPresent;
                for (let j = bj * SUM; j < (bj + 1) * SUM; j++) for (let i = bi * SUM; i < (bi + 1) * SUM; i++) {
                    const k = j * M + i, H = plants[k * 4 + 3];
                    if (H > 0) { present[nPresent++] = k; const y = plants[k * 4 + 2]; if (y < y0) y0 = y; if (y + H > y1) y1 = y + H; if (H > hHi) hHi = H; }
                }
                blockBox[b * 3] = y0; blockBox[b * 3 + 1] = y1; blockBox[b * 3 + 2] = hHi;
            }
            blockAt[MS * MS] = nPresent;
        } else {
            renderer.setRenderTarget(short);
            renderer.render(shortScene, passCam);
            renderer.readRenderTargetPixels(short, 0, 0, MS, MS, sums);
        }
        renderer.setRenderTarget(keep);
    }
    // the trees of a chunk (its corner cell, its side in cells): [lowest, tallest, how many]; none outside the sheet
    function treesIn(ci, cj, block) {
        let lo = 1e9, hi = 0, n = 0;
        const i0 = Math.max(0, Math.floor((ci - sheetOrigin.x) / SUM)), j0 = Math.max(0, Math.floor((cj - sheetOrigin.y) / SUM)), i1 = Math.min(MS, Math.ceil((ci + block - sheetOrigin.x) / SUM)), j1 = Math.min(MS, Math.ceil((cj + block - sheetOrigin.y) / SUM));
        for (let j = j0; j < j1; j++) for (let i = i0; i < i1; i++) { const o = (j * MS + i) * 4; if (sums[o + 2] > 0) { lo = Math.min(lo, sums[o]); hi = Math.max(hi, sums[o + 1]); n += sums[o + 2]; } }
        return [lo, hi, n];
    }

    // --- the levels ---
    const common = {
        sheetA: { value: sheet.textures[0] }, sheetB: { value: sheet.textures[1] }, sheetC: { value: sheet.textures[2] }, sheetOrigin: { value: sheetOrigin },
        sheetCells: { value: M }, salt: { value: ring.salt }, seeds: { value: cfg.seeds }, nKinds: { value: nKinds }, pxPerRad: { value: 1000 },
        px: { value: px.concat(Array(8).fill(0)).slice(0, 8) }, nPx: { value: px.length }, endMeters: { value: new THREE.Vector2(...cfg.endMeters) }, minPx: { value: cfg.minPx }, bands: { value: new THREE.Vector2(cfg.band, cfg.endBand) }, firstLevel: { value: first },   // (the finer levels are stand.js's, which draws the other share of a tree between its last level and the first here)
        sunDir: { value: sunDir }, sunCol: { value: new THREE.Color(lights.sun[0]).multiplyScalar(lights.sun[1]) }, skyCol: { value: new THREE.Color(lights.sky[0]).multiplyScalar(lights.sky[1]) },
        groundCol: { value: new THREE.Color(lights.ground).multiplyScalar(lights.sky[1]) }, skyFloor: shared.skyFloor, standShade: { value: cfg.standShade },
    };
    const vertexShader = `
        #include <common>
        #include <fog_pars_vertex>
        #include <logdepthbuf_pars_vertex>
        uniform sampler2D sheetA, sheetB, sheetC, treeTex, treeMeta, chunkList;
#ifdef EXACT
        attribute vec2 cellAt;
#endif
        uniform vec2 sheetOrigin;
        uniform float block, sheetCells, salt, seeds, nKinds, pxPerRad, level, firstLevel, nPx, minPx, skyFloor, standShade;
        uniform int texW, rowsPer;
        uniform float px[8];
        uniform vec2 endMeters, bands;
        uniform vec3 sunDir, sunCol, skyCol, groundCol;
        varying vec4 vLit;   // a: the plant's share of the pixels: 1 all; under 1: those whose number is under it; negative: those whose number is not under -it (the other share)
        ${HASH_GLSL} ${F.PIECE_GLSL} ${F.SUN_GLSL} ${PLANT_END_GLSL}
        void main() {
            gl_Position = vec4(2.0, 2.0, 2.0, 1.0);   // (nowhere, until the tree turns out to be this level's)
            vLit = vec4(0.0, 0.0, 0.0, 1.0);
#ifdef EXACT
            vec2 cell = cellAt;   // (a level is one draw: the spots listed for it this frame)
#else
            // (a level is one draw: its chunks in view one after the other, each block x block cells from its corner in chunkList)
            int ib = int(block), per = ib * ib, ch = gl_InstanceID / per, id = gl_InstanceID - ch * per;
            vec2 cell = texelFetch(chunkList, ivec2(ch, 0), 0).xy + vec2(float(id % ib), float(id / ib));
#endif
            ivec2 at = ivec2(cell - sheetOrigin);
            if (at.x < 0 || at.y < 0 || at.x >= int(sheetCells) || at.y >= int(sheetCells)) return;
            vec4 B = texelFetch(sheetB, at, 0);
            if (B.x < 0.5) return;
            vec4 A = texelFetch(sheetA, at, 0);
            float h = wRand(cell, salt + 7.0), dist = distance(A.xy, cameraPosition.xz);
            // its level: by its height in the picture, at its own point in the step (stand.js: the same lines)
            float tall = A.w * pxPerRad / max(dist, 1.0) * (0.8 + 0.4 * h);
            int L = 0;
            for (int i = 0; i < int(nPx); i++) if (tall < px[i]) L++;
            // (between two levels it is both, each on its share of the pixels; the last level's plants end the same way)
            int lv = int(level);
            float from = 0.0, to = 1.0;
            if (L == lv) to = lv < int(nPx) ? clamp((tall / px[lv] - 1.0) / bands.x, 0.0, 1.0) : plantOn(tall, dist, h, endMeters, minPx, bands);
            else if (L == lv - 1 && tall < px[L] * (1.0 + bands.x)) from = clamp((tall / px[L] - 1.0) / bands.x, 0.0, 1.0);
            else return;
            if (to <= from) return;
            int kind = int(B.y * 255.0 + 0.5);
            if (kind >= int(nKinds)) return;
            int row = kind * int(seeds) + int(floor(wRand(cell, salt + 41.0) * seeds)) % int(seeds);
            vec4 meta = texelFetch(treeMeta, ivec2(0, row), 0);   // the grown tree's height; whether it is grown yet
            if (meta.y < 0.5) return;
            vec4 crown = texelFetch(treeMeta, ivec2(1, row), 0);
            int v = gl_VertexID * 5;
            ivec2 tp = ivec2(v % texW, row * rowsPer + v / texW);   // (a tree's points: rowsPer lines of the picture, five texels a point)
            vec4 t0 = texelFetch(treeTex, tp, 0), t1 = texelFetch(treeTex, tp + ivec2(1, 0), 0), t2 = texelFetch(treeTex, tp + ivec2(2, 0), 0),
                 t3 = texelFetch(treeTex, tp + ivec2(3, 0), 0), t4 = texelFetch(treeTex, tp + ivec2(4, 0), 0);
            if (t4.a < -0.5) return;   // (past the tree's last triangle)
            // the tree's own space: its foot at the spot, turned by its own number, as tall as the spot's tree
            float sc = A.w / meta.x, yaw = 6.2832 * wRand(cell, salt + 42.0), cy = cos(yaw), sy = sin(yaw);
            vec3 foot = vec3(A.x, A.z, A.y), d = (cameraPosition - foot) / sc;
            vec3 eyeL = vec3(d.x * cy - d.z * sy, d.y, d.x * sy + d.z * cy), sunL = vec3(sunDir.x * cy - sunDir.z * sy, sunDir.y, sunDir.x * sy + sunDir.z * cy);
            bool isPiece = t0.w > -0.5;
            vec3 p = isPiece ? pieceAt(t0, t1, t2.xyz, eyeL) : t0.xyz;
            vec3 world = foot + sc * vec3(p.x * cy + p.z * sy, p.y, -p.x * sy + p.z * cy);
            // colour and light: the forest's rule, at the points (stand.js): the bake's colour of the kind at the spot times
            // the leaf's own; the scene's sun (what comes through the crown and the stand) and sky, times the bake's light
            vec4 C = texelFetch(sheetC, at, 0);
            vec3 tint = pow(C.rgb, vec3(2.2)) * (1.0 + 0.25 * (wRand(cell, salt + 5.0) - 0.5));
            float sun = crownSun(isPiece ? pieceFront(t0, t1, t2.xyz, eyeL) : p, sunL, crown, vec2(0.97 * meta.x, standShade * crown.w * C.a));
            vec2 pl;
            if (isPiece) pl = pieceLight(t3.xyz, normalize(eyeL - t0.xyz), sunL);
            else { vec3 n = t1.xyz; if (dot(n, eyeL - p) < 0.0) n = -n; pl = t4.a > 0.5 ? faceLight(n, sunL) : vec2(max(dot(n, sunL), 0.0), 0.5 * n.y + 0.5); }   // (a leaf lets light through, wood does not)
            vLit.a = from > 0.0 ? -from : to;
            vLit.rgb = (t4.a > 0.5 ? tint * t4.rgb : t4.rgb) * (mix(groundCol, skyCol, pl.y) * max(B.z, skyFloor) + sunCol * sun * pl.x * B.w) * 0.31831;
            vec4 mvPosition = viewMatrix * vec4(world, 1.0);
            gl_Position = projectionMatrix * mvPosition;
            #include <logdepthbuf_vertex>
            #include <fog_vertex>
        }`;
    const fragmentShader = `
        #include <common>
        #include <fog_pars_fragment>
        #include <logdepthbuf_pars_fragment>
        varying vec4 vLit;
        ${SHARE_GLSL}
        void main() {
            if (vLit.a < 1.0) { float n = pixelShare(gl_FragCoord.xy, 0.0); if (vLit.a < 0.0 ? n < -vLit.a : n >= vLit.a) discard; }
            #include <logdepthbuf_fragment>
            gl_FragColor = vec4(vLit.rgb, 1.0);
            #include <colorspace_fragment>
            #include <fog_fragment>
        }`;
    const levels = cfg.levels.map((lv, k) => {
        // (a picture is at most 4095 texels wide: 819 points a line; a tree of more points takes several lines)
        const points = Math.ceil(lv.tris * cfg.room) * 3, texW = Math.min(points * 5, 4095), rowsPer = Math.ceil(points * 5 / texW);
        const data = new Float32Array(texW * rowsPer * rows * 4), meta = new Float32Array(2 * rows * 4);
        const treeTex = new THREE.DataTexture(data, texW, rowsPer * rows, THREE.RGBAFormat, THREE.FloatType), treeMeta = new THREE.DataTexture(meta, 2, rows, THREE.RGBAFormat, THREE.FloatType);
        treeTex.needsUpdate = treeMeta.needsUpdate = true;
        const nChunks = 4 * lv.half * lv.half, list = new Float32Array(cfg.exact ? 1024 * cfg.listRows * 2 : nChunks * 4);
        const listTex = new THREE.DataTexture(cfg.exact ? new Float32Array(4) : list, cfg.exact ? 1 : nChunks, 1, THREE.RGBAFormat, THREE.FloatType);
        const cellAt = cfg.exact ? new THREE.InstancedBufferAttribute(list, 2) : null;
        if (cellAt) cellAt.setUsage(THREE.DynamicDrawUsage);
        const uniforms = { ...THREE.UniformsUtils.clone(THREE.UniformsLib.fog), ...common, treeTex: { value: treeTex }, treeMeta: { value: treeMeta }, chunkList: { value: listTex }, block: { value: lv.block }, level: { value: first + k }, texW: { value: texW }, rowsPer: { value: rowsPer } };
        const material = new THREE.ShaderMaterial({ side: THREE.DoubleSide, fog: true, uniforms, vertexShader, fragmentShader, defines: cfg.exact ? { EXACT: '' } : {} });
        const geo = new THREE.InstancedBufferGeometry();
        geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(points * 3), 3));
        geo.instanceCount = 0;
        if (cellAt) geo.setAttribute('cellAt', cellAt);
        const mesh = new THREE.Mesh(geo, material);
        mesh.frustumCulled = false; mesh.matrixAutoUpdate = false; mesh.visible = false; mesh.userData.woods = true;
        group.add(mesh);
        const chunks = [];
        for (let j = -lv.half; j < lv.half; j++) for (let i = -lv.half; i < lv.half; i++) chunks.push({ i, j });
        return { ...lv, k, points, texW, rowsPer, data, meta, treeTex, treeMeta, material, chunks, mesh, geo, list, listTex, cellAt, ready: 0 };
    });

    // --- the trees, grown off the page's thread, the nearest level's first ---
    const work = [];
    levels.forEach((lv) => kinds.forEach((kind, ki) => { for (let q = 0; q < cfg.seeds; q++) if (kind && F.SPECIES[kind]) work.push({ lv, row: ki * cfg.seeds + q, kind, seed: cfg.firstSeed + q }); }));
    if (typeof Worker !== 'undefined') {
        const grower = new Worker(new URL('./flora-worker.js', import.meta.url), { type: 'module' });
        grower.onerror = (e) => console.warn('[woods] the trees\' worker failed:', e.message);
        grower.onmessage = (e) => {
            const { lv, row } = work[e.data.id], t = e.data, n = Math.min(t.positions.length / 3, lv.points), D = lv.data;
            for (let v = 0; v < lv.points; v++) {
                const o = ((row * lv.rowsPer + Math.floor(v * 5 / lv.texW)) * lv.texW + (v * 5) % lv.texW) * 4;
                if (v >= n) { D[o + 3] = -1; D[o + 19] = -1; continue; }
                const piece = t.aPc[v * 4 + 3] >= 0;
                if (piece) { D.set(t.aPc.subarray(v * 4, v * 4 + 4), o); D.set(t.aPs.subarray(v * 4, v * 4 + 4), o + 4); D.set(t.aPt.subarray(v * 3, v * 3 + 3), o + 8); D.set(t.aPn.subarray(v * 3, v * 3 + 3), o + 12); }
                else { D.set(t.positions.subarray(v * 3, v * 3 + 3), o); D[o + 3] = -1; D.set(t.normals.subarray(v * 3, v * 3 + 3), o + 4); }
                D.set(t.colors.subarray(v * 4, v * 4 + 4), o + 16);
            }
            lv.meta.set([byTop ? t.top : t.height, 1, 0, 0, ...t.crown], row * 8);
            lv.treeTex.needsUpdate = lv.treeMeta.needsUpdate = true;
            lv.ready++;
        };
        work.forEach((w, id) => grower.postMessage({ id, kind: w.kind, seed: w.seed, pieces: true, byTop, opts: { level: 'close', tris: w.lv.tris, crowd: cfg.crowd, fit: cfg.fit } }));
    }

    const frustum = new THREE.Frustum(), pv = new THREE.Matrix4(), box = new THREE.Box3(), size = new THREE.Vector2();
    let drawn = 0, cells = 0;
    return {
        // (before the frame is drawn) yRange: the lowest and highest ground there is (m)
        update(camera, yRange) {
            renderer.getDrawingBufferSize(size);
            // (on a finer picture than perRadMax's the trees step down at the same distances, not further off; detail: as if the
            // picture were that much finer or coarser, for the measure of the steps: diag/pop-sweep.mjs)
            const perRad = Math.min(size.y / (camera.fov * Math.PI / 180), lens?.perRadMax ?? 1e9) * (lens?.detail ?? 1);
            common.pxPerRad.value = perRad;
            const cx = camera.position.x, cz = camera.position.z, snap = cfg.snap;
            const oi = Math.round(cx / s / snap) * snap - M / 2, oj = Math.round(cz / s / snap) * snap - M / 2;
            if (oi !== sheetOrigin.x || oj !== sheetOrigin.y) drawSheet(oi, oj);
            camera.updateMatrixWorld();
            frustum.setFromProjectionMatrix(pv.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
            drawn = 0; cells = 0;
            if (cfg.exact) {
                // every plant in view, to the one or two levels it may be at: its height in the picture is its own height
                // over its distance x (0.8 .. 1.2: its own point in the step, which the level's shader knows)
                // (plain arithmetic throughout: this runs for every plant of the sheet every frame)
                const n = levels.length, cap = 1024 * cfg.listRows, end2 = cfg.endMeters[1] * cfg.endMeters[1], r = cfg.pad, minPx = cfg.minPx, ox = sheetOrigin.x, oj = sheetOrigin.y;
                const side = []; for (let p = 0; p < 4; p++) { const P = frustum.planes[p]; side.push(P.normal.x, P.normal.y, P.normal.z, P.constant); }   // (the four sides)
                const [a0, b0, c0, k0, a1, b1, c1, k1, a2, b2, c2, k2, a3, b3, c3, k3] = side;
                const tops = levels.map((_, L) => px[first + L - 1] ?? 1e9), bots = levels.map((_, L) => px[first + L] ?? 0);   // (level L: a height from bots[L] up to tops[L])
                const lists = levels.map((lv) => lv.list), on = levels.map((lv) => lv.ready > 0 ? 0 : cap), up = 1 + cfg.band;
                const bw = SUM * s, bx0 = ox * s, bz0 = oj * s, endR = cfg.endMeters[1];
                for (let b = 0; b < MS * MS; b++) {
                    const q0 = blockAt[b], q1 = blockAt[b + 1];
                    if (q0 === q1) continue;
                    // the block: out of reach, too small to show, or out of view (its box against the four sides)
                    const x0 = bx0 + (b % MS) * bw, z0 = bz0 + (b / MS | 0) * bw, x1 = x0 + bw, z1 = z0 + bw;
                    const ddx = Math.max(x0 - cx, 0, cx - x1), ddz = Math.max(z0 - cz, 0, cz - z1), dn = Math.sqrt(ddx * ddx + ddz * ddz);
                    if (dn > endR || blockBox[b * 3 + 2] * perRad * 1.2 / Math.max(dn, 1) < minPx) continue;
                    const y0 = blockBox[b * 3] - r, y1 = blockBox[b * 3 + 1] + r, xa = x0 - r, xb = x1 + r, za = z0 - r, zb = z1 + r;
                    let out = false;
                    for (let p = 0; p < 16 && !out; p += 4) {   // (the box's corner furthest along each side's normal)
                        const a = side[p], bb = side[p + 1], c = side[p + 2];
                        out = a * (a > 0 ? xb : xa) + bb * (bb > 0 ? y1 : y0) + c * (c > 0 ? zb : za) + side[p + 3] < 0;
                    }
                    if (out) continue;
                for (let q = q0; q < q1; q++) {
                    const k = present[q], o = k * 4, x = plants[o], z = plants[o + 1], dx = x - cx, dz = z - cz, d2 = dx * dx + dz * dz;
                    if (d2 > end2) continue;
                    const H = plants[o + 3], y = plants[o + 2] + 0.5 * H, m = -(r + H);
                    if (a0 * x + b0 * y + c0 * z + k0 < m || a1 * x + b1 * y + c1 * z + k1 < m || a2 * x + b2 * y + c2 * z + k2 < m || a3 * x + b3 * y + c3 * z + k3 < m) continue;
                    const tall = H * perRad / Math.max(Math.sqrt(d2), 1), hi = tall * 1.2, lo = tall * 0.8;
                    if (hi < minPx) continue;
                    const ci = ox + k % M, cj = oj + (k / M | 0);
                    for (let L = 0; L < n; L++) {
                        if (lo >= tops[L] * up || hi < bots[L]) continue;   // (up: a plant of the next finer level, while it is both)
                        const c = on[L];
                        if (c < cap) { const l = lists[L]; l[c * 2] = ci; l[c * 2 + 1] = cj; on[L] = c + 1; }
                    }
                }
                }
                levels.forEach((lv, L) => { lv.on = lv.ready > 0 ? on[L] : -1; });
                for (const lv of levels) {
                    if (lv.on < 0) lv.on = 0;
                    lv.mesh.visible = lv.on > 0; lv.geo.instanceCount = lv.on;
                    if (lv.on > 0) { lv.cellAt.clearUpdateRanges(); lv.cellAt.addUpdateRange(0, lv.on * 2); lv.cellAt.needsUpdate = true; }
                    drawn += lv.on; cells += lv.on;
                }
                return;
            }
            for (const lv of levels) {
                lv.on = 0;
                const last = first + lv.k === px.length, hi = px[first + lv.k - 1] ?? 1e9, lo = last ? cfg.minPx : px[first + lv.k];
                const w = lv.block * s, bi = Math.floor(cx / w), bj = Math.floor(cz / w);
                for (const c of lv.chunks) {
                    const x0 = (bi + c.i) * w, z0 = (bj + c.j) * w;
                    const dx = Math.max(x0 - cx, 0, cx - x0 - w), dz = Math.max(z0 - cz, 0, cz - z0 - w), fx = Math.max(Math.abs(x0 - cx), Math.abs(x0 + w - cx)), fz = Math.max(Math.abs(z0 - cz), Math.abs(z0 + w - cz));
                    let on = lv.ready > 0;
                    if (on) {   // (a tree is at this level between these distances at the most: the tallest and the lowest tree of the chunk)
                        const [hLo, hHi, n] = treesIn((bi + c.i) * lv.block, (bj + c.j) * lv.block, lv.block);
                        on = n > 0 && Math.hypot(dx, dz) < Math.min(hHi * 1.2 * perRad / lo, last ? cfg.endMeters[1] : 1e9) && Math.hypot(fx, fz) > hLo * 0.8 * perRad / (hi * (1 + cfg.band));
                    }
                    if (on) { box.min.set(x0 - cfg.pad, yRange[0], z0 - cfg.pad); box.max.set(x0 + w + cfg.pad, yRange[1] + cfg.padUp, z0 + w + cfg.pad); on = frustum.intersectsBox(box); }
                    if (on) { lv.list[lv.on * 4] = (bi + c.i) * lv.block; lv.list[lv.on * 4 + 1] = (bj + c.j) * lv.block; drawn++; lv.on++; cells += lv.block * lv.block; }
                }
                lv.mesh.visible = lv.on > 0; lv.geo.instanceCount = lv.on * lv.block * lv.block; lv.listTex.needsUpdate = true;
            }
        },
        get stats() { return { chunks: drawn, cells, byLevel: levels.map((lv) => [lv.tris, lv.on, Math.round(lv.on * (cfg.exact ? 1 : lv.block * lv.block) * lv.points / 3 / 1e3) + 'k']), grown: levels.map((lv) => lv.ready), of: work.length / levels.length }; },
        meshes: levels.map((lv) => lv.mesh),
        uniforms: common,
        // where these plants end: from, to (m: each plant at its own distance between), the least height in pixels; pixels a radian
        get lod() { return [cfg.endMeters[0], cfg.endMeters[1], cfg.minPx, common.pxPerRad.value]; },
        bands: [cfg.band, cfg.endBand],
    };
}
