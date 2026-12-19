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
    seeds: 4, firstSeed: 42, crowd: 0.5,   // the individuals grown a kind; how forest-grown
    room: 1.15,             // a tree's row holds this many times the budget's triangles (a tree may come out a little over)
    endMeters: [4300, 5000], // the last level's trees end here, each at its own distance between (the sheet's edge)
    minPx: 1.2,             // or where a tree is under this many pixels tall
    sum: 16,                // the sheet is summed up in blocks of this many cells (the trees' heights there), for leaving out chunks no tree of which can be at a level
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

// px: the heights in pixels at which a tree steps down a level (all levels, the near ones' first); first: the index
// in them of this file's first level. sun, sky, ground: the scene's lights ([colour, strength]).
export function createWoods({ renderer, shared, crownCommon, ring, sunDir, kinds, group, px, first, lights, perRadMax = 1e9, overrides = {} }) {
    const cfg = { ...WOODS_DEFAULTS, ...overrides };
    const M = cfg.cells, s = ring.spacing, nKinds = kinds.length, rows = nKinds * cfg.seeds;

    // --- the sheet ---
    const sheet = new THREE.WebGLRenderTarget(M, M, { count: 3, type: THREE.FloatType, format: THREE.RGBAFormat, depthBuffer: false, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
    sheet.textures[1].type = sheet.textures[2].type = THREE.UnsignedByteType;
    const sheetOrigin = new THREE.Vector2(1e9, 1e9);
    const passUniforms = { ...shared, cellOrigin: { value: new THREE.Vector2() }, ringP: { value: new THREE.Vector4(s, ring.salt, 0, 1) } };
    const passMat = new THREE.ShaderMaterial({
        uniforms: passUniforms, depthTest: false, depthWrite: false, glslVersion: THREE.GLSL3,
        vertexShader: 'void main() { gl_Position = vec4(position.xy, 0.0, 1.0); }',
        fragmentShader: `layout(location = 0) out highp vec4 oA;\nlayout(location = 1) out highp vec4 oB;\nlayout(location = 2) out highp vec4 oC;\n` + crownCommon + `
uniform vec2 cellOrigin;
uniform vec4 ringP;
void main() {
    vec2 cell = cellOrigin + floor(gl_FragCoord.xy);
    Crown c = crownAt(cell, ringP, vec4(-2.0, -1.0, 1e9, 2e9), vec2(0.0));
    oA = vec4(c.xz, c.base, c.height);                             // where it stands, its foot, its height
    oB = vec4(c.grow, c.kind / 255.0, c.light.g, c.light.b);       // whether; its kind; the bake's sky and sun light there
    oC = vec4(c.tint.rgb, c.cover);                                // the bake's colour of the kind there; the tree cover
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
    function drawSheet(ci, cj) {
        sheetOrigin.set(ci, cj);
        passUniforms.cellOrigin.value.set(ci, cj);
        const keep = renderer.getRenderTarget();
        renderer.setRenderTarget(sheet);
        renderer.render(passScene, passCam);
        renderer.setRenderTarget(short);
        renderer.render(shortScene, passCam);
        renderer.readRenderTargetPixels(short, 0, 0, MS, MS, sums);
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
        px: { value: px.concat(Array(8).fill(0)).slice(0, 8) }, nPx: { value: px.length }, endMeters: { value: new THREE.Vector2(...cfg.endMeters) }, minPx: { value: cfg.minPx },
        sunDir: { value: sunDir }, sunCol: { value: new THREE.Color(lights.sun[0]).multiplyScalar(lights.sun[1]) }, skyCol: { value: new THREE.Color(lights.sky[0]).multiplyScalar(lights.sky[1]) },
        groundCol: { value: new THREE.Color(lights.ground).multiplyScalar(lights.sky[1]) }, skyFloor: shared.skyFloor, standShade: { value: cfg.standShade },
    };
    const vertexShader = `
        #include <common>
        #include <fog_pars_vertex>
        #include <logdepthbuf_pars_vertex>
        uniform sampler2D sheetA, sheetB, sheetC, treeTex, treeMeta;
        uniform vec2 chunkOrigin, sheetOrigin;
        uniform float block, sheetCells, salt, seeds, nKinds, pxPerRad, level, nPx, minPx, skyFloor, standShade;
        uniform float px[8];
        uniform vec2 endMeters;
        uniform vec3 sunDir, sunCol, skyCol, groundCol;
        varying vec3 vLit;
        ${HASH_GLSL} ${F.PIECE_GLSL} ${F.SUN_GLSL}
        void main() {
            gl_Position = vec4(2.0, 2.0, 2.0, 1.0);   // (nowhere, until the tree turns out to be this level's)
            vLit = vec3(0.0);
            int ib = int(block);
            vec2 cell = chunkOrigin + vec2(float(gl_InstanceID % ib), float(gl_InstanceID / ib));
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
            if (L != int(level)) return;
            if (L == int(nPx) && (tall < minPx || dist > mix(endMeters.x, endMeters.y, h))) return;
            int kind = int(B.y * 255.0 + 0.5);
            if (kind >= int(nKinds)) return;
            int row = kind * int(seeds) + int(floor(wRand(cell, salt + 41.0) * seeds)) % int(seeds);
            vec4 meta = texelFetch(treeMeta, ivec2(0, row), 0);   // the grown tree's height; whether it is grown yet
            if (meta.y < 0.5) return;
            vec4 crown = texelFetch(treeMeta, ivec2(1, row), 0);
            int v = gl_VertexID * 5;
            vec4 t0 = texelFetch(treeTex, ivec2(v, row), 0), t1 = texelFetch(treeTex, ivec2(v + 1, row), 0), t2 = texelFetch(treeTex, ivec2(v + 2, row), 0),
                 t3 = texelFetch(treeTex, ivec2(v + 3, row), 0), t4 = texelFetch(treeTex, ivec2(v + 4, row), 0);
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
            else { vec3 n = t1.xyz; if (dot(n, eyeL - p) < 0.0) n = -n; pl = vec2(max(dot(n, sunL), 0.0), 0.5 * n.y + 0.5); }
            vLit = (t4.a > 0.5 ? tint * t4.rgb : t4.rgb) * (mix(groundCol, skyCol, pl.y) * max(B.z, skyFloor) + sunCol * sun * pl.x * B.w) * 0.31831;
            vec4 mvPosition = viewMatrix * vec4(world, 1.0);
            gl_Position = projectionMatrix * mvPosition;
            #include <logdepthbuf_vertex>
            #include <fog_vertex>
        }`;
    const fragmentShader = `
        #include <common>
        #include <fog_pars_fragment>
        #include <logdepthbuf_pars_fragment>
        varying vec3 vLit;
        void main() {
            #include <logdepthbuf_fragment>
            gl_FragColor = vec4(vLit, 1.0);
            #include <colorspace_fragment>
            #include <fog_fragment>
        }`;
    const levels = cfg.levels.map((lv, k) => {
        const points = Math.ceil(lv.tris * cfg.room) * 3, data = new Float32Array(points * 5 * rows * 4), meta = new Float32Array(2 * rows * 4);
        const treeTex = new THREE.DataTexture(data, points * 5, rows, THREE.RGBAFormat, THREE.FloatType), treeMeta = new THREE.DataTexture(meta, 2, rows, THREE.RGBAFormat, THREE.FloatType);
        treeTex.needsUpdate = treeMeta.needsUpdate = true;
        const uniforms = { ...THREE.UniformsUtils.clone(THREE.UniformsLib.fog), ...common, treeTex: { value: treeTex }, treeMeta: { value: treeMeta }, chunkOrigin: { value: new THREE.Vector2() }, block: { value: lv.block }, level: { value: first + k } };
        const material = new THREE.ShaderMaterial({ side: THREE.DoubleSide, fog: true, uniforms, vertexShader, fragmentShader });
        const geo = new THREE.InstancedBufferGeometry();
        geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(points * 3), 3));
        geo.instanceCount = lv.block * lv.block;
        const chunks = [];
        for (let j = -lv.half; j < lv.half; j++) for (let i = -lv.half; i < lv.half; i++) {
            const mesh = new THREE.Mesh(geo, material);
            mesh.frustumCulled = false; mesh.matrixAutoUpdate = false; mesh.visible = false; mesh.userData.woods = true;
            const c = { mesh, i, j, ci: 0, cj: 0 };
            mesh.onBeforeRender = () => { uniforms.chunkOrigin.value.set(c.ci, c.cj); material.uniformsNeedUpdate = true; };
            group.add(mesh);
            chunks.push(c);
        }
        return { ...lv, k, points, data, meta, treeTex, treeMeta, material, chunks, ready: 0 };
    });

    // --- the trees, grown off the page's thread, the nearest level's first ---
    const work = [];
    levels.forEach((lv) => kinds.forEach((kind, ki) => { for (let q = 0; q < cfg.seeds; q++) if (kind && F.SPECIES[kind]) work.push({ lv, row: ki * cfg.seeds + q, kind, seed: cfg.firstSeed + q }); }));
    if (typeof Worker !== 'undefined') {
        const grower = new Worker(new URL('./flora-worker.js', import.meta.url), { type: 'module' });
        grower.onerror = (e) => console.warn('[woods] the trees\' worker failed:', e.message);
        grower.onmessage = (e) => {
            const { lv, row } = work[e.data.id], t = e.data, n = Math.min(t.positions.length / 3, lv.points), o0 = row * lv.points * 20, D = lv.data;
            for (let v = 0; v < lv.points; v++) {
                const o = o0 + v * 20;
                if (v >= n) { D[o + 3] = -1; D[o + 19] = -1; continue; }
                const piece = t.aPc[v * 4 + 3] >= 0;
                if (piece) { D.set(t.aPc.subarray(v * 4, v * 4 + 4), o); D.set(t.aPs.subarray(v * 4, v * 4 + 4), o + 4); D.set(t.aPt.subarray(v * 3, v * 3 + 3), o + 8); D.set(t.aPn.subarray(v * 3, v * 3 + 3), o + 12); }
                else { D.set(t.positions.subarray(v * 3, v * 3 + 3), o); D[o + 3] = -1; D.set(t.normals.subarray(v * 3, v * 3 + 3), o + 4); }
                D.set(t.colors.subarray(v * 4, v * 4 + 4), o + 16);
            }
            lv.meta.set([t.height, 1, 0, 0, ...t.crown], row * 8);
            lv.treeTex.needsUpdate = lv.treeMeta.needsUpdate = true;
            lv.ready++;
        };
        work.forEach((w, id) => grower.postMessage({ id, kind: w.kind, seed: w.seed, pieces: true, opts: { level: 'close', tris: w.lv.tris, crowd: cfg.crowd } }));
    }

    const frustum = new THREE.Frustum(), pv = new THREE.Matrix4(), box = new THREE.Box3(), size = new THREE.Vector2();
    let drawn = 0, cells = 0;
    return {
        // (before the frame is drawn) yRange: the lowest and highest ground there is (m)
        update(camera, yRange) {
            renderer.getDrawingBufferSize(size);
            const perRad = Math.min(size.y / (camera.fov * Math.PI / 180), perRadMax);   // (on a finer picture than perRadMax's the trees step down at the same distances, not further off)
            common.pxPerRad.value = perRad;
            const cx = camera.position.x, cz = camera.position.z, snap = cfg.snap;
            const oi = Math.round(cx / s / snap) * snap - M / 2, oj = Math.round(cz / s / snap) * snap - M / 2;
            if (oi !== sheetOrigin.x || oj !== sheetOrigin.y) drawSheet(oi, oj);
            camera.updateMatrixWorld();
            frustum.setFromProjectionMatrix(pv.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
            drawn = 0; cells = 0;
            for (const lv of levels) {
                lv.on = 0;
                const last = first + lv.k === px.length, hi = px[first + lv.k - 1], lo = last ? cfg.minPx : px[first + lv.k];
                const w = lv.block * s, bi = Math.floor(cx / w), bj = Math.floor(cz / w);
                for (const c of lv.chunks) {
                    const x0 = (bi + c.i) * w, z0 = (bj + c.j) * w;
                    const dx = Math.max(x0 - cx, 0, cx - x0 - w), dz = Math.max(z0 - cz, 0, cz - z0 - w), fx = Math.max(Math.abs(x0 - cx), Math.abs(x0 + w - cx)), fz = Math.max(Math.abs(z0 - cz), Math.abs(z0 + w - cz));
                    let on = lv.ready > 0;
                    if (on) {   // (a tree is at this level between these distances at the most: the tallest and the lowest tree of the chunk)
                        const [hLo, hHi, n] = treesIn((bi + c.i) * lv.block, (bj + c.j) * lv.block, lv.block);
                        on = n > 0 && Math.hypot(dx, dz) < Math.min(hHi * 1.2 * perRad / lo, last ? cfg.endMeters[1] : 1e9) && Math.hypot(fx, fz) > hLo * 0.8 * perRad / hi;
                    }
                    if (on) { box.min.set(x0 - 30, yRange[0], z0 - 30); box.max.set(x0 + w + 30, yRange[1] + 60, z0 + w + 30); on = frustum.intersectsBox(box); }
                    c.mesh.visible = on;
                    if (on) { c.ci = (bi + c.i) * lv.block; c.cj = (bj + c.j) * lv.block; drawn++; lv.on++; cells += lv.block * lv.block; }
                }
            }
        },
        get stats() { return { chunks: drawn, cells, byLevel: levels.map((lv) => [lv.tris, lv.on, Math.round(lv.on * lv.block * lv.block * lv.points / 3 / 1e3) + 'k']), grown: levels.map((lv) => lv.ready), of: work.length / levels.length }; },
        meshes: levels.flatMap((lv) => lv.chunks.map((c) => c.mesh)),
        uniforms: common,
    };
}
