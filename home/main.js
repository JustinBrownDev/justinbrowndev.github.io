// jweb.dev homepage: the island. Architecture: see home/README.md.
//
// Keys: click = capture mouse · WASD = walk · Shift = sprint · Space = jump
//       F = fly (Space up, Shift down, P fast on/off) · T = back to spawn
import * as THREE from 'three';
import { createPlayer } from './player.js';
import { createCollisionWorld } from './collision.js';
import { createTerrain, SEA_MASK_GLSL } from './terrain.js';
import { createVegetation } from './vegetation.js';
import { createForest } from './forest.js';

const SKY = 0xbfd3e0;
const SEA = 0x1f6fa8;
const SEA_SIZE = 200000;  // the sea follows the player, so it never ends

const renderer = new THREE.WebGLRenderer({ antialias: true, logarithmicDepthBuffer: true });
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
const deep = new THREE.Mesh(
    new THREE.PlaneGeometry(SEA_SIZE, SEA_SIZE),
    new THREE.MeshBasicMaterial({ color: new THREE.Color(0x0b4f78) })
);
deep.rotation.x = -Math.PI / 2;
deep.position.y = -31;   // just under the volume's own floor (volume.seaFloorMeters -30)
scene.add(deep);

const collision = createCollisionWorld();
const player = createPlayer(camera, renderer.domElement, collision);
// lakes: the sea's surface over their bed (everywhere on their mesh: no sea mask)
const terrain = await createTerrain({ scene, collision, renderer, lakeSurface: sea.material.clone() });
for (const k of ['seaMask', 'seaMaskSize', 'seaMaskMeters', 'seaMaskOn']) sea.material.uniforms[k].value = terrain.seaMask[k].value;
const vegetation = createVegetation({ scene, terrain });
const forest = createForest({ scene, renderer, terrain });
deep.material.color.set(terrain.config.seaScatter);   // the deep water's own colour, as the ground under the sea fades to it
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

// One frame of simulation + streaming (also driven directly by tests).
function tick(dt) {
    if (ready) player.update(dt);
    const f = player.feet;
    terrain.update(f.x, f.y, f.z, dt);
    vegetation.update(f.x, f.z);
    sea.position.set(f.x, 0, f.z);
    deep.position.set(f.x, -31, f.z);
}

window.__world = { player, camera, renderer, scene, collision, terrain, vegetation, forest, tick };

document.addEventListener('keydown', (e) => {
    if (e.repeat) return;
    if (e.code === 'KeyT' && ready) toSpawn();
});

window.addEventListener('resize', () => {
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
});

const clock = new THREE.Clock();
renderer.setAnimationLoop(() => {
    tick(Math.min(clock.getDelta(), 0.1));
    renderer.render(scene, camera);
});
