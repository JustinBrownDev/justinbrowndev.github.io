// jweb.dev homepage: the island. Architecture: see home/README.md.
//
// Keys: click = capture mouse · WASD = walk · Shift = sprint · Space = jump
//       F = fly (Space up, Shift down, P fast on/off) · T = back to spawn · X = pixel size (1, 2, 3, 4) · H = leaves in pixels, on/off (?leaf=0 off, ?leafAt=200,1500,12000 where the 2, 4, 8 pixel blocks start)
// Address: ?pixel=N draws the picture in pixels N screen pixels wide (kept sharp-edged: a look, and N x N fewer pixels to shade) · ?quality=0..4 fixes what is drawn (home/budget.js; default: what the machine holds) · ?stats shows the frame's numbers
import * as THREE from 'three';
import { createBudget } from './budget.js';
import { createPlayer } from './player.js';
import { createCollisionWorld } from './collision.js';
import { createTerrain, SEA_MASK_GLSL } from './terrain.js';
import { createVegetation } from './vegetation.js';
import { createForest, FOREST_DEFAULTS } from './forest.js';

const SKY = 0xbfd3e0;
const SEA = 0x1f6fa8;
const SEA_SIZE = 200000;  // the sea follows the player, so it never ends

// Without a GPU (the browser's software renderer) every pixel is the processor's work: no multisampling there.
const softwareRenderer = (() => {
    try {
        const gl = document.createElement('canvas').getContext('webgl2');
        const info = gl.getExtension('WEBGL_debug_renderer_info');
        const name = info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : '';
        gl.getExtension('WEBGL_lose_context')?.loseContext();
        return /swiftshader|llvmpipe|software|basic render/i.test(name);
    } catch { return false; }
})();
const renderer = new THREE.WebGLRenderer({ antialias: !softwareRenderer, logarithmicDepthBuffer: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(SKY);
scene.fog = new THREE.Fog(SKY, 2000, 45000);

// Sky light (slightly blue from above) and a warm afternoon sun; the sun's
// direction is the bake's (manifest.lighting), so the baked terrain shadows match.
scene.add(new THREE.HemisphereLight(0xdde8ff, 0x5a5444, 1.4));
const sun = new THREE.DirectionalLight(0xfff0da, 1.7);
sun.position.set(-0.5, 1, -0.4);
scene.add(sun);

const camera = new THREE.PerspectiveCamera(70, window.innerWidth / window.innerHeight, 0.05, 80000);

// The sea's surface: nearly clear looking down (the ground under it is drawn through its water by
// terrain.js: seaAbsorb, seaScatter), the sky reflected as the view grazes it (Fresnel). Under it, past
// the baked ground, an opaque floor of the deep water's colour (terrain.js seaScatter), so the ocean
// beyond the island never shows the sky through it.
// The planes reach past the far plane, where they are cut a hair under the horizon. With antialiasing a pixel on
// that cut edge is shaded at its middle, which can lie past the horizon: there the plane's depth is worked out
// from behind the eye (a negative number, whose logarithm is nothing), the depth test passes, and one line of
// sea was drawn at eye level over everything, trees in front of the viewer too. Such a pixel is not drawn.
const BEHIND_EYE_GLSL = `
#ifdef USE_LOGDEPTHBUF
                if (!(vFragDepth > 1.0)) discard;
#endif`;
const SEA_NADIR_ALPHA = 0.12;
const sea = new THREE.Mesh(
    new THREE.PlaneGeometry(SEA_SIZE, SEA_SIZE),
    new THREE.ShaderMaterial({
        transparent: true, depthWrite: false, fog: true,
        uniforms: THREE.UniformsUtils.merge([THREE.UniformsLib.fog, {
            seaColor: { value: new THREE.Color(SEA) }, skyColor: { value: new THREE.Color(SKY) },
            nadirAlpha: { value: SEA_NADIR_ALPHA },
            seaMask: { value: null }, seaMaskSize: { value: new THREE.Vector2(1, 1) }, seaMaskMeters: { value: 1 }, seaMaskOn: { value: 0 },
        }]),
        vertexShader: `
            #include <common>
            #include <fog_pars_vertex>
            #include <logdepthbuf_pars_vertex>
            varying vec3 vWorld;
            void main() {
                vWorld = (modelMatrix * vec4(position, 1.0)).xyz;
                vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
                gl_Position = projectionMatrix * mvPosition;
                #include <logdepthbuf_vertex>
                #include <fog_vertex>
            }`,
        fragmentShader: `
            #include <common>
            #include <fog_pars_fragment>
            #include <logdepthbuf_pars_fragment>
            uniform vec3 seaColor, skyColor;
            uniform float nadirAlpha;
            varying vec3 vWorld;
            ${SEA_MASK_GLSL}
            void main() {
                ${BEHIND_EYE_GLSL}
                #include <logdepthbuf_fragment>
                if (!seaAt(vWorld.xz)) discard;   // ground below 0 m behind a rim: land or a lake, not sea
                vec3 v = normalize(cameraPosition - vWorld);
                float fr = 0.02 + 0.98 * pow(1.0 - clamp(abs(v.y), 0.0, 1.0), 5.0);
                gl_FragColor = vec4(mix(seaColor, skyColor, fr), mix(nadirAlpha, 1.0, fr));
                #include <fog_fragment>
            }`,
    })
);
sea.rotation.x = -Math.PI / 2;
scene.add(sea);
// The deep water past the meshed ground (which stops at volume.seaFloorMeters, -30 m): the sea floor at
// its true depth (the bake's sea-depth.png), seen through the same water as the meshed bed (terrain.js:
// down to the bed and back up the eye's ray, each colour fading at its own rate, the water's own colour
// scattered back), so where the mesh ends the two meet at the same shade and the floor then fades on as
// it falls away. (A plain floor of the deep water's colour showed the mesh's edge: the bed at 30 m still
// shows through ~20% in blue.)
const deep = new THREE.Mesh(
    new THREE.PlaneGeometry(SEA_SIZE, SEA_SIZE),
    new THREE.ShaderMaterial({
        fog: true,
        uniforms: THREE.UniformsUtils.merge([THREE.UniformsLib.fog, {
            seaAbsorb: { value: new THREE.Vector3(0.35, 0.09, 0.055) }, seaScatter: { value: new THREE.Color(0x0b4f78) },
            bedColor: { value: new THREE.Color(0x6e6a5c) },
            seaDepth: { value: null }, seaDepthSize: { value: new THREE.Vector2(1, 1) }, seaDepthMeters: { value: 1 }, seaDepthOn: { value: 0 },
        }]),
        vertexShader: `
            #include <common>
            #include <fog_pars_vertex>
            #include <logdepthbuf_pars_vertex>
            varying vec3 vWorld;
            void main() {
                vWorld = (modelMatrix * vec4(position, 1.0)).xyz;
                vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
                gl_Position = projectionMatrix * mvPosition;
                #include <logdepthbuf_vertex>
                #include <fog_vertex>
            }`,
        fragmentShader: `
            #include <common>
            #include <fog_pars_fragment>
            #include <logdepthbuf_pars_fragment>
            uniform vec3 seaAbsorb, seaScatter, bedColor;
            uniform sampler2D seaDepth;
            uniform vec2 seaDepthSize;
            uniform float seaDepthMeters, seaDepthOn;
            varying vec3 vWorld;
            void main() {
                ${BEHIND_EYE_GLSL}
                #include <logdepthbuf_fragment>
                float wd = 1000.0;   // off the map: the open ocean
                vec2 uv = vWorld.xz / (seaDepthMeters * seaDepthSize);
                if (seaDepthOn > 0.5 && all(greaterThanEqual(uv, vec2(0.0))) && all(lessThan(uv, vec2(1.0))))
                    wd = texture2D(seaDepth, uv).r * 255.0;
                wd = max(wd, 31.0);
                vec3 r = cameraPosition - vWorld;
                float up = r.y > 1e-3 ? wd * length(r) / r.y : length(r);
                vec3 tDown = exp(-seaAbsorb * wd), tUp = exp(-seaAbsorb * min(up, 400.0));
                gl_FragColor = vec4(bedColor * tDown * tUp + seaScatter * (1.0 - tUp), 1.0);
                #include <colorspace_fragment>
                #include <fog_fragment>
            }`,
    })
);
deep.rotation.x = -Math.PI / 2;
deep.position.y = -31;   // just under the volume's own floor (volume.seaFloorMeters -30)
scene.add(deep);

const collision = createCollisionWorld();
const player = createPlayer(camera, renderer.domElement, collision);
// lakes: the sea's surface over their bed (everywhere on their mesh: no sea mask)
const terrain = await createTerrain({ scene, collision, renderer, lakeSurface: sea.material.clone(),
    // (?lodGround=0: the ground coloured by all its plants at every distance, as before the plants' levels governed it)
    overrides: { ...(softwareRenderer ? { anisotropy: 1 } : {}),
        lodGround: (() => { const q = new URLSearchParams(location.search); return (q.has('flora') ? q.get('flora') !== '0' : !softwareRenderer) && q.get('woods') !== '0' && q.get('lodGround') !== '0'; })() } });
for (const k of ['seaMask', 'seaMaskSize', 'seaMaskMeters', 'seaMaskOn']) sea.material.uniforms[k].value = terrain.seaMask[k].value;
const vegetation = createVegetation({ scene, terrain });
// the forest draws itself once the island's top view exists (forest.js); until then there is the ground and its canopy skin
let forest = { update() {}, stats: {} };
// ?flora=0: the old generator's trees near the viewer (default: the suite's trees, flora.js, where there is a graphics card; ?flora=1 forces them)
// ?close=N: how many of the nearest trees are drawn in full (flora.js; 0: none) · ?closeTris=N: their triangle budget · ?closeMeters=N: within how far · ?only=close: no other forest layer
const closeQ = new URLSearchParams(location.search);
const floraOn = closeQ.has('flora') ? closeQ.get('flora') !== '0' : !softwareRenderer;
// ?floraPx=300,110,60,25,12,6: the heights in pixels at which a tree steps down (4800, 1500 triangles: stand.js; 480, 150, 48, 12, 3: woods.js) · ?woods=0: no trees past the stand's · ?woodsExact=0: the woods drawn in whole chunks (as before 2026-12-20) · ?floraDetail=0.7: as if the picture were that much coarser (1: a 1080-pixel picture's distances, which a finer picture keeps)
const floraPx = (closeQ.get('floraPx') || '300,110,60,25,12,6').split(',').map(Number);
createForest({ scene, renderer, terrain, overrides: { stand: {
    // (the trees in full, 48,000 triangles, are off since 2026-12-19: the nearest trees are the stand's 4,800. ?close=16 draws
    // the 16 nearest in full again: half a millisecond a frame on a GTX 1060; 32 up to 2.5)
    close: { count: closeQ.has('close') ? +closeQ.get('close') : 0, ...(closeQ.has('closeTris') ? { tris: +closeQ.get('closeTris') } : {}), ...(closeQ.has('closeMeters') ? { meters: +closeQ.get('closeMeters') } : {}) },
    ...(floraOn ? { flora: { tris: [4800, 1500], px: floraPx.slice(0, 2), perRadMax: 900 * +(closeQ.get('floraDetail') || 1), seeds: 4, crowd: 0.5, perMesh: [200, 1200], woods: closeQ.get('woods') === '0' ? null : { px: floraPx, overrides: { exact: closeQ.get('woodsExact') !== '0', listRows: 256 } } } } : {}) },
    // (the bands the stand's trees hand over in, nearest first: one a budget)
    // ?layers=0: no shrubs or ground plants drawn (the ground carries their colour) · ?layers=shrub or ground: that layer alone
    // ?band=0.3: how far over a step a plant is drawn as both levels (woods.js band; 0.001: no blending, as before)
    ...(closeQ.has('band') ? { band: +closeQ.get('band') } : {}),
    // ?fit=0: the plants' pieces as worked out, not fitted to hide what the plant's leaves do in full (flora.js reference())
    ...(closeQ.get('fit') === '0' ? { fit: false } : {}),
    ...(closeQ.get('layers') === '0' ? { layers: null } : closeQ.has('layers') ? { layers: Object.fromEntries(Object.entries(FOREST_DEFAULTS.layers).filter(([k]) => k === closeQ.get('layers'))) } : {}),
    angular: !new URLSearchParams(location.search).has('round'), onlyType: new URLSearchParams(location.search).get('tree'),
    ...(new URLSearchParams(location.search).has('fringe') ? { fringe: new URLSearchParams(location.search).get('fringe') === '0' ? null : new URLSearchParams(location.search).get('fringe').split(',').map(Number) } : {}) } }).then(f => { forest = f; window.__world.forest = f; applyQuality(); });
deep.material.uniforms.seaAbsorb.value.set(...terrain.config.seaAbsorb);   // the same water as over the meshed bed
deep.material.uniforms.seaScatter.value.set(terrain.config.seaScatter);
for (const k of ['seaDepth', 'seaDepthSize', 'seaDepthMeters', 'seaDepthOn']) deep.material.uniforms[k].value = terrain.seaDepth[k].value;
if (terrain.manifest.lighting?.sunDirection) sun.position.set(...terrain.manifest.lighting.sunDirection);

// Spawn just back from the shore of the spawn lake (the bake's choice: island.json spawnNear), looking across it;
// with no lake, the bake gives spawnNear looking at the highest ground. (A manifest with neither: the map's middle.)
const lake = terrain.manifest.spawn ?? terrain.manifest.lakes.find(l => l.hasIsland) ?? terrain.manifest.lakes[0] ?? (() => {
    const [w, h] = terrain.manifest.samples, s = terrain.manifest.metersPerSample;
    return { lookout: [w * s / 2, h * s / 2], lookAt: [w * s / 2, 0], surface: 0 };
})();
const [spawnX, spawnZ] = lake.lookout;
const [lookX, lookZ] = lake.lookAt;
let ready = false;

function toSpawn() {
    player.setFlying(false);
    player.teleport(spawnX, (terrain.heightAt(spawnX, spawnZ) ?? lake.surface) + 0.2, spawnZ);
    camera.rotation.set(0, Math.atan2(-(lookX - spawnX), -(lookZ - spawnZ)), 0);
}
toSpawn(); // provisional, until full-detail ground has streamed in under the spawn
terrain.prime(spawnX, spawnZ).then(() => { toSpawn(); ready = true; });

// What is drawn beyond the base, by what the machine holds (budget.js): applied to whatever exists so far.
// Pixel size (X, ?pixel=N): the picture drawn in square pixels this many screen pixels wide, shown sharp-edged.
// A look of its own (it suits the far ground and the haze), and the cheapest thing there is: N x N fewer pixels shaded.
let pixelSize = Math.max(1, Math.min(8, Math.round(+(new URLSearchParams(location.search).get('pixel') ?? (() => { try { return localStorage.getItem('island.pixelSize'); } catch { return null; } })() ?? 1)) || 1));
let quality = null, pictureScale = 1, pixelRatio = 0;
function applyQuality(lv = quality, renderScale = pictureScale) {
    if (!lv) return;
    quality = lv;
    pictureScale = renderScale;
    // (with a pixel size the picture is exactly 1 / N of the screen's, whatever the level's own scale)
    const pr = pixelSize > 1 ? 1 / pixelSize : Math.min(window.devicePixelRatio, lv.maxPixelRatio) * renderScale;
    if (pr !== pixelRatio) renderer.setPixelRatio(pixelRatio = pr);
    renderer.domElement.style.imageRendering = pixelSize > 1 ? 'pixelated' : '';
    terrain.ground.config.pixelError = lv.pixelError;
    terrain.quality.shadows = lv.shadows;
    terrain.quality.light = !!lv.light;
    terrain.uniforms.skinMeters?.value.set(...lv.skinMeters);
    if (forest.layers) {
        forest.layers.crowns.forEach((m, k) => { m.visible = k < lv.crowns; });
        for (const m of forest.layers.trees) m.visible = lv.trees;
        for (const m of forest.layers.shrubs) m.visible = lv.shrubs;
        forest.setQuality(lv);
        if (closeQ.get('only') === 'close') forest.onlyClose();   // ?only=close: of the forest, the close trees alone
    }
}
const budget = createBudget({ apply: applyQuality, softwareRenderer });

// Leaves in pixels (terrain.js foliagePixelMeters): H, ?leaf=0, ?leafAt=a,b,c
const leafAt = terrain.uniforms.pixelAt.value.clone(), leafOff = new THREE.Vector3(1e9, 1e9, 1e9);
(new URLSearchParams(location.search).get('leafAt') || '').split(',').forEach((v, k) => { if (k < 3 && +v > 0) leafAt.setComponent(k, +v); });
let leafPixels = new URLSearchParams(location.search).get('leaf') !== '0';
terrain.uniforms.pixelAt.value.copy(leafPixels ? leafAt : leafOff);

// One frame of simulation + streaming (also driven directly by tests).
function tick(dt) {
    // (a walker waits for the baked ground to load under them; flying needs none)
    if (ready && (player.flying || terrain.solidAt(player.feet.x, player.feet.z))) player.update(dt);
    const f = player.feet;
    terrain.update(f.x, f.y, f.z, dt, camera);
    vegetation.update(f.x, f.z);
    sea.position.set(f.x, 0, f.z);
    deep.position.set(f.x, -31, f.z);
}

window.__world = { player, camera, renderer, scene, collision, terrain, vegetation, forest, tick, budget };

document.addEventListener('keydown', (e) => {
    if (e.repeat) return;
    if (e.code === 'KeyT' && ready) toSpawn();
    if (e.code === 'KeyH') { leafPixels = !leafPixels; terrain.uniforms.pixelAt.value.copy(leafPixels ? leafAt : leafOff); }
    if (e.code === 'KeyX') { pixelSize = pixelSize % 4 + 1; try { localStorage.setItem('island.pixelSize', pixelSize); } catch { /* fine */ } applyQuality(); }
});

window.addEventListener('resize', () => {
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
});

// ?stats: the frame's numbers in a corner (what is drawn, how long frames take, the level held)
const statsBox = new URLSearchParams(location.search).has('stats') ? document.body.appendChild(Object.assign(document.createElement('pre'), {
    style: 'position:fixed;left:8px;top:8px;margin:0;padding:6px 8px;font:12px/1.35 monospace;color:#fff;background:rgba(0,0,0,.55);pointer-events:none;white-space:pre' })) : null;
const recent = [];
const clock = new THREE.Clock();
renderer.setAnimationLoop(() => {
    const dt = clock.getDelta();
    budget.frame(dt * 1000);
    tick(Math.min(dt, 0.1));
    if (forest.update) forest.update(camera);
    renderer.render(scene, camera);
    if (statsBox) {
        recent.push(dt * 1000);
        if (recent.length >= 30) {
            const s = [...recent].sort((a, b) => a - b), g = terrain.stats, r = renderer.info.render;
            statsBox.textContent = `${(1000 / s[15]).toFixed(0)} fps  (frame ${s[15].toFixed(1)} ms, worst ${s[29].toFixed(1)})\n` +
                `${(r.triangles / 1e3).toFixed(0)} k triangles, ${r.calls} calls\n` +
                `ground ${(g.triangles / 1e3).toFixed(0)} k in ${g.cells} cells  [${g.byLevel.map(n => (n / 1e3).toFixed(0)).join(' ')}]\n` +
                `quality ${budget.level} ${budget.name}${budget.fixed ? ' (fixed)' : ''}, picture x${pixelRatio.toFixed(2)}\n` +
                `${g.loadedMB} MB ground loaded${g.inFlight ? ', loading' : ''}`;
            recent.length = 0;
        }
    }
});
