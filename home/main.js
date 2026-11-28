// jweb.dev homepage: an endless, procedurally generated traversal web.
// Architecture: see home/README.md.
//
// Keys: click = capture mouse · WASD = walk · Space = jump
//       F = fly (Space up, Shift down) · G = show/hide the graph
//       R = new random seed · T = back to spawn
// URL:  ?seed=123 to load a specific world
import * as THREE from 'three';
import { resolveSettings } from './settings.js';
import { createWorld } from './world.js';
import { createStream } from './stream.js';
import { createPlayer } from './player.js';
import { createCollisionWorld } from './collision.js';

const SKY = 0xc8c8c8;     // light gray
const GROUND = 0x333333;  // dark gray
const FLOOR_SIZE = 1000;  // temporary base floor; follows the player

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(SKY);
scene.fog = new THREE.Fog(SKY, 20, 200);

// Light for the traversal pieces (the floor is unlit).
scene.add(new THREE.HemisphereLight(0xffffff, 0x444444, 1.6));
const sun = new THREE.DirectionalLight(0xffffff, 1.4);
sun.position.set(0.5, 1, 0.3);
scene.add(sun);

const camera = new THREE.PerspectiveCamera(70, window.innerWidth / window.innerHeight, 0.05, 500);

// Faint 1m grid baked into the floor texture so movement is visible on an
// otherwise featureless floor.
function makeGridTexture() {
    const size = 64;
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = size;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#' + GROUND.toString(16).padStart(6, '0');
    ctx.fillRect(0, 0, size, size);
    ctx.fillStyle = '#3d3d3d';
    ctx.fillRect(0, 0, size, 2);
    ctx.fillRect(0, 0, 2, size);
    const tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(FLOOR_SIZE, FLOOR_SIZE);
    tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
    return tex;
}

const ground = new THREE.Mesh(
    new THREE.PlaneGeometry(FLOOR_SIZE, FLOOR_SIZE),
    new THREE.MeshBasicMaterial({ map: makeGridTexture() })
);
ground.rotation.x = -Math.PI / 2;
scene.add(ground);

const collision = createCollisionWorld();
const player = createPlayer(camera, renderer.domElement, collision);

// The temporary floor follows the player in whole-metre steps (so the grid stays put).
function recenterFloor(x, z) {
    const gx = Math.round(x), gz = Math.round(z);
    if (collision.hasOwner('floor') && Math.hypot(gx - ground.position.x, gz - ground.position.z) < FLOOR_SIZE / 4) return;
    ground.position.set(gx, 0, gz);
    collision.removeOwner('floor');
    collision.addMesh(ground, 'floor');
}

// --- World ---
let world, stream, spawn, showGraph = false;

function loadWorld(seed) {
    if (stream) stream.clear();
    const settings = resolveSettings({ seed });
    world = createWorld(settings);
    stream = createStream({ world, scene, collision, settings });
    stream.setGraphVisible(showGraph);
    spawn = world.spawnNode();
    stream.prime(spawn.x, spawn.z);
    recenterFloor(spawn.x, spawn.z);
    player.setFlying(false);
    player.teleport(spawn.x, spawn.h, spawn.z);
    window.__world = { seed, settings, world, stream, player, camera, renderer, scene, collision, tick };
    const url = new URL(location.href);
    url.searchParams.set('seed', seed);
    history.replaceState(null, '', url);
    console.log(`[world] seed ${seed} · spawn ${spawn.id} at (${spawn.x.toFixed(1)}, ${spawn.h.toFixed(1)}, ${spawn.z.toFixed(1)})`);
}

// One frame of simulation + streaming (also driven directly by tests).
function tick(dt, budgetMs) {
    const p = player.feet;
    stream.prime(p.x, p.z, 4); // solid ground right around the player, no matter what
    recenterFloor(p.x, p.z);
    player.update(dt);
    const f = player.feet;
    stream.update(f.x, f.z, budgetMs);
}

const urlSeed = parseInt(new URLSearchParams(location.search).get('seed'), 10);
loadWorld(Number.isFinite(urlSeed) ? urlSeed : 1 + Math.floor(Math.random() * 1e6));

document.addEventListener('keydown', (e) => {
    if (e.repeat) return;
    if (e.code === 'KeyG') { showGraph = !showGraph; stream.setGraphVisible(showGraph); }
    if (e.code === 'KeyR') loadWorld(1 + Math.floor(Math.random() * 1e6));
    if (e.code === 'KeyT') { player.setFlying(false); player.teleport(spawn.x, spawn.h, spawn.z); }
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
