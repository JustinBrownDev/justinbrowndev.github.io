// jweb.dev homepage: an empty world with a generated traversal web.
// Deliberately minimal — new pieces get added here one at a time.
//
// Keys: click = capture mouse · WASD = walk · Space = jump
//       G = show/hide the traversal graph · R = new random seed · T = back to spawn
// URL:  ?seed=123 to load a specific web
import * as THREE from 'three';
import { generateTraversalGraph } from './traversal-graph.js';
import { buildTraversalMeshes, buildGraphOverlay } from './traversal-mesh.js';
import { createPlayer } from './player.js';
import { createCollisionWorld } from './collision.js';

const SKY = 0xc8c8c8;     // light gray
const GROUND = 0x333333;  // dark gray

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
    tex.repeat.set(1000, 1000);
    tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
    return tex;
}

const ground = new THREE.Mesh(
    new THREE.PlaneGeometry(1000, 1000),
    new THREE.MeshBasicMaterial({ map: makeGridTexture() })
);
ground.rotation.x = -Math.PI / 2;
scene.add(ground);

const collision = createCollisionWorld();
const player = createPlayer(camera, renderer.domElement, collision);

// --- Traversal web ---
let traversal = null;
let overlay = null;
let showGraph = false;
let spawn = null;

function disposeGroup(group) {
    group.traverse(o => {
        if (o.geometry) o.geometry.dispose();
        if (o.material) o.material.dispose();
    });
    scene.remove(group);
}

function loadWorld(seed) {
    if (traversal) disposeGroup(traversal);
    if (overlay) disposeGroup(overlay);
    const graph = generateTraversalGraph({ seed });
    traversal = buildTraversalMeshes(graph);
    overlay = buildGraphOverlay(graph);
    overlay.visible = showGraph;
    scene.add(traversal, overlay);
    // Collision is rebuilt from whatever meshes exist — nothing is special-cased.
    collision.clear();
    collision.addMesh(ground);
    traversal.traverse(o => { if (o.isMesh) collision.addMesh(o); });
    spawn = graph.nodes.find(n => n.id === graph.root);
    player.teleport(spawn.x, spawn.h, spawn.z);
    window.__world = { seed, graph, player, camera, renderer, scene, collision }; // for poking at in the console
    const url = new URL(location.href);
    url.searchParams.set('seed', seed);
    history.replaceState(null, '', url);
    console.log(`[world] seed ${seed} · ${graph.nodes.length} nodes · ${graph.edges.length} edges`);
}

const urlSeed = parseInt(new URLSearchParams(location.search).get('seed'), 10);
loadWorld(Number.isFinite(urlSeed) ? urlSeed : 1 + Math.floor(Math.random() * 1e6));

document.addEventListener('keydown', (e) => {
    if (e.repeat) return;
    if (e.code === 'KeyG') { showGraph = !showGraph; overlay.visible = showGraph; }
    if (e.code === 'KeyR') loadWorld(1 + Math.floor(Math.random() * 1e6));
    if (e.code === 'KeyT') player.teleport(spawn.x, spawn.h, spawn.z);
});

window.addEventListener('resize', () => {
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
});

const clock = new THREE.Clock();
renderer.setAnimationLoop(() => {
    const dt = Math.min(clock.getDelta(), 0.1);
    player.update(dt);
    renderer.render(scene, camera);
});
