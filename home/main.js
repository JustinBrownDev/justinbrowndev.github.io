// jweb.dev homepage: the island. Architecture: see home/README.md.
//
// Keys: click = capture mouse · WASD = walk · Shift = sprint · Space = jump
//       F = fly (Space up, Shift down, P fast on/off) · T = back to spawn
import * as THREE from 'three';
import { createPlayer } from './player.js';
import { createCollisionWorld } from './collision.js';
import { createTerrain } from './terrain.js';
import { createVegetation } from './vegetation.js';
import { createRocks } from './rocks.js';
import { createOutcrops } from './outcrops.js';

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

scene.add(new THREE.HemisphereLight(0xffffff, 0x556655, 1.4));
const sun = new THREE.DirectionalLight(0xffffff, 1.6);
sun.position.set(-0.5, 1, -0.4);
scene.add(sun);

const camera = new THREE.PerspectiveCamera(70, window.innerWidth / window.innerHeight, 0.05, 80000);

const sea = new THREE.Mesh(
    new THREE.PlaneGeometry(SEA_SIZE, SEA_SIZE),
    new THREE.MeshLambertMaterial({ color: SEA })
);
sea.rotation.x = -Math.PI / 2;
scene.add(sea);

const collision = createCollisionWorld();
const player = createPlayer(camera, renderer.domElement, collision);
const terrain = await createTerrain({ scene, collision });
const vegetation = createVegetation({ scene, terrain });
const rocks = createRocks({ scene, terrain });
const outcrops = createOutcrops({ scene, terrain, collision });

// Spawn just back from the shore of the lake with an island in it, looking at the island.
const lake = terrain.manifest.lakes.find(l => l.hasIsland) ?? terrain.manifest.lakes[0];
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
    rocks.update(f.x, f.z);
    outcrops.update(f.x, f.z);
    sea.position.set(f.x, 0, f.z);
}

window.__world = { player, camera, renderer, scene, collision, terrain, vegetation, rocks, outcrops, tick };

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
