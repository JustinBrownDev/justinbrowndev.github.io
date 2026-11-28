// jweb.dev homepage: an empty world.
// Deliberately minimal — new pieces get added here one at a time.
import * as THREE from 'three';

const SKY = 0xc8c8c8;     // light gray
const GROUND = 0x333333;  // dark gray
const EYE_HEIGHT = 1.7;
const WALK_SPEED = 5;     // metres per second
const LOOK_SENSITIVITY = 0.002;

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(SKY);
scene.fog = new THREE.Fog(SKY, 20, 200);

const camera = new THREE.PerspectiveCamera(70, window.innerWidth / window.innerHeight, 0.1, 500);
camera.position.set(0, EYE_HEIGHT, 0);
camera.rotation.order = 'YXZ'; // yaw, then pitch — no roll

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

// --- Mouse look (click to capture the pointer, Esc to release) ---
renderer.domElement.addEventListener('click', () => renderer.domElement.requestPointerLock());
document.addEventListener('mousemove', (e) => {
    if (document.pointerLockElement !== renderer.domElement) return;
    camera.rotation.y -= e.movementX * LOOK_SENSITIVITY;
    camera.rotation.x -= e.movementY * LOOK_SENSITIVITY;
    camera.rotation.x = Math.max(-Math.PI / 2 + 0.01, Math.min(Math.PI / 2 - 0.01, camera.rotation.x));
});

// --- WASD ---
const keys = new Set();
document.addEventListener('keydown', (e) => keys.add(e.code));
document.addEventListener('keyup', (e) => keys.delete(e.code));
window.addEventListener('blur', () => keys.clear());

const move = new THREE.Vector3();
function updateMovement(dt) {
    const forward = (keys.has('KeyW') ? 1 : 0) - (keys.has('KeyS') ? 1 : 0);
    const strafe = (keys.has('KeyD') ? 1 : 0) - (keys.has('KeyA') ? 1 : 0);
    if (!forward && !strafe) return;
    const yaw = camera.rotation.y;
    // Walk along the ground plane using yaw only, so looking up/down doesn't change speed.
    move.set(
        -Math.sin(yaw) * forward + Math.cos(yaw) * strafe,
        0,
        -Math.cos(yaw) * forward - Math.sin(yaw) * strafe
    ).normalize().multiplyScalar(WALK_SPEED * dt);
    camera.position.add(move);
}

window.addEventListener('resize', () => {
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
});

const clock = new THREE.Clock();
renderer.setAnimationLoop(() => {
    const dt = Math.min(clock.getDelta(), 0.1);
    updateMovement(dt);
    renderer.render(scene, camera);
});
