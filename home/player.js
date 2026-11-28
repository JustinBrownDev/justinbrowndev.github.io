// First-person walker: mouse-look, WASD, Shift to sprint, gravity, jumping.
//
// The player's body is an axis-aligned box. Every frame the box is moved in
// small steps and pushed out of any geometry it overlaps (see collision.js),
// so nothing can intersect the player and no geometry needs special-casing.
// The camera sits inside the top of the box.
import * as THREE from 'three';

export const PLAYER_DEFAULTS = Object.freeze({
    width: 0.6,            // box footprint, metres (square)
    height: 1.8,           // box height
    eyeHeight: 1.7,        // camera height above the bottom of the box
    walkSpeed: 5,          // m/s
    sprintSpeed: 9,        // m/s while holding Shift on foot
    lookSensitivity: 0.002,
    gravity: 20,           // m/s²
    jumpSpeed: 6.5,        // m/s upward → about a 1 m jump
    snapDown: 0.3,         // stay glued to the ground walking down slopes
    maxStep: 0.1,          // never move more than this per collision step
    flySpeed: 20,          // m/s while flying (F)
    flyFastSpeed: 250,     // m/s while flying with fast flight on (P toggles)
});

export function createPlayer(camera, domElement, collision, overrides = {}) {
    const p = { ...PLAYER_DEFAULTS, ...overrides };
    const half = new THREE.Vector3(p.width / 2, p.height / 2, p.width / 2);
    const center = new THREE.Vector3(0, half.y, 0);
    let vy = 0;
    let grounded = false;
    let flying = false;
    let flyFast = false;

    camera.rotation.order = 'YXZ'; // yaw, then pitch — no roll

    // --- Mouse look (click to capture the pointer, Esc to release) ---
    domElement.addEventListener('click', () => domElement.requestPointerLock());
    document.addEventListener('mousemove', (e) => {
        if (document.pointerLockElement !== domElement) return;
        camera.rotation.y -= e.movementX * p.lookSensitivity;
        camera.rotation.x -= e.movementY * p.lookSensitivity;
        camera.rotation.x = Math.max(-Math.PI / 2 + 0.01, Math.min(Math.PI / 2 - 0.01, camera.rotation.x));
    });

    // --- Keys ---
    const keys = new Set();
    document.addEventListener('keydown', (e) => {
        keys.add(e.code);
        if (e.code === 'Space') e.preventDefault();
        if (e.code === 'KeyF' && !e.repeat) setFlying(!flying);
        if (e.code === 'KeyP' && !e.repeat) flyFast = !flyFast;
    });

    function setFlying(on) {
        flying = on;
        vy = 0;
        grounded = false;
    }

    // Flight: move where you look, Space up, Shift down, no collision.
    const fly = new THREE.Vector3();
    const look = new THREE.Vector3();
    function updateFlying(dt) {
        const forward = (keys.has('KeyW') ? 1 : 0) - (keys.has('KeyS') ? 1 : 0);
        const strafe = (keys.has('KeyD') ? 1 : 0) - (keys.has('KeyA') ? 1 : 0);
        const lift = (keys.has('Space') ? 1 : 0) - (keys.has('ShiftLeft') || keys.has('ShiftRight') ? 1 : 0);
        camera.getWorldDirection(look);
        const yaw = camera.rotation.y;
        fly.set(0, 0, 0)
            .addScaledVector(look, forward)
            .add(new THREE.Vector3(Math.cos(yaw), 0, -Math.sin(yaw)).multiplyScalar(strafe))
            .add(new THREE.Vector3(0, lift, 0));
        if (fly.lengthSq() > 0) center.addScaledVector(fly.normalize(), (flyFast ? p.flyFastSpeed : p.flySpeed) * dt);
        camera.position.set(center.x, center.y - half.y + p.eyeHeight, center.z);
    }
    document.addEventListener('keyup', (e) => keys.delete(e.code));
    window.addEventListener('blur', () => keys.clear());

    const before = new THREE.Vector3();

    function update(dt) {
        if (flying) return updateFlying(dt);
        // Desired horizontal velocity from input (yaw only, so pitch doesn't change speed).
        let vx = 0, vz = 0;
        const forward = (keys.has('KeyW') ? 1 : 0) - (keys.has('KeyS') ? 1 : 0);
        const strafe = (keys.has('KeyD') ? 1 : 0) - (keys.has('KeyA') ? 1 : 0);
        if (forward || strafe) {
            const yaw = camera.rotation.y;
            const mx = -Math.sin(yaw) * forward + Math.cos(yaw) * strafe;
            const mz = -Math.cos(yaw) * forward - Math.sin(yaw) * strafe;
            const sprinting = keys.has('ShiftLeft') || keys.has('ShiftRight');
            const k = (sprinting ? p.sprintSpeed : p.walkSpeed) / Math.hypot(mx, mz);
            vx = mx * k; vz = mz * k;
        }

        if (grounded && keys.has('Space')) vy = p.jumpSpeed;
        vy -= p.gravity * dt;

        // Move in small steps, resolving collisions after each.
        const dx = vx * dt, dy = vy * dt, dz = vz * dt;
        const steps = Math.max(1, Math.ceil(Math.hypot(dx, dy, dz) / p.maxStep));
        const wasGrounded = grounded;
        grounded = false;
        for (let i = 0; i < steps; i++) {
            // Horizontal and vertical motion are resolved separately, each pushing
            // back against its own direction of travel.
            if (dx || dz) {
                center.x += dx / steps; center.z += dz / steps;
                if (collision.resolveBox(center, half, 'side').ground) grounded = true;
            }
            center.y += dy / steps;
            const hit = collision.resolveBox(center, half, dy > 0 ? 'up' : 'down', Math.abs(dy / steps));
            if (hit.ground) { grounded = true; if (vy < 0) vy = 0; }
            if (hit.ceiling && vy > 0) vy = 0;
        }

        // Walking down a slope or off a tiny lip: drop onto the ground rather than floating.
        if (!grounded && wasGrounded && vy <= 0) {
            before.copy(center);
            center.y -= p.snapDown;
            if (collision.resolveBox(center, half, 'down', p.snapDown).ground) { grounded = true; vy = 0; }
            else center.copy(before);
        }

        camera.position.set(center.x, center.y - half.y + p.eyeHeight, center.z);
    }

    return {
        update,
        // Place the bottom of the box at (x, y, z).
        teleport(x, y, z) { center.set(x, y + half.y, z); vy = 0; grounded = false; },
        get feet() { return new THREE.Vector3(center.x, center.y - half.y, center.z); },
        get grounded() { return grounded; },
        get flying() { return flying; },
        setFlying,
    };
}
