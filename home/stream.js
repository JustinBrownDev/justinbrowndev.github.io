// Stream: decides *when* worldgen work happens, based on distance from the
// player. Never decides *what* gets generated.
//
//   graphDistance      chunks are grown (prefetch; stitching needs neighbours)
//   meshDistance       chunks are stitched and meshed
//   collisionDistance  meshed chunks are registered with collision
//
// Work runs nearest-first within a per-frame time budget. Meshes and collision
// are dropped again past their distance (+ half a chunk, so they don't flicker).
// Graph data is kept: it is the record of the world.

import * as THREE from 'three';
import { chunkKey, parseChunkKey } from './settings.js';
import { buildChunkGeometry } from './shape-builder.js';
import { buildChunkOverlay } from './overlay.js';

export function createStream({ world, scene, collision, settings }) {
    const s = settings;
    const C = s.chunkSize;
    const meshes = new Map(); // key -> { mesh, overlay }
    const material = new THREE.MeshLambertMaterial({ vertexColors: true });
    let showGraph = false;

    // Distance from (x, z) to the nearest point of a chunk.
    const chunkDistance = (cx, cz, x, z) => Math.hypot(
        Math.max(cx * C - x, 0, x - (cx + 1) * C),
        Math.max(cz * C - z, 0, z - (cz + 1) * C));

    function chunksWithin(x, z, dist) {
        const r = Math.ceil(dist / C) + 1;
        const pcx = Math.floor(x / C), pcz = Math.floor(z / C);
        const out = [];
        for (let cz = pcz - r; cz <= pcz + r; cz++) {
            for (let cx = pcx - r; cx <= pcx + r; cx++) {
                const d = chunkDistance(cx, cz, x, z);
                if (d <= dist) out.push({ cx, cz, key: chunkKey(cx, cz), d });
            }
        }
        return out.sort((a, b) => a.d - b.d);
    }

    function buildMesh(key) {
        const mesh = new THREE.Mesh(buildChunkGeometry(world.store, key, s), material);
        const overlay = buildChunkOverlay(world.store, key);
        overlay.visible = showGraph;
        scene.add(mesh, overlay);
        meshes.set(key, { mesh, overlay });
    }

    function dropMesh(key) {
        const m = meshes.get(key);
        scene.remove(m.mesh, m.overlay);
        m.mesh.geometry.dispose();
        m.overlay.geometry.dispose();
        m.overlay.material.dispose();
        collision.removeOwner(key);
        meshes.delete(key);
    }

    // Bring one chunk all the way to meshed (+ collision if close). Returns false if out of budget.
    function realize({ cx, cz, key, d }, over) {
        while (!meshes.has(key)) {
            if (over()) return false;
            if (world.isStitched(key)) buildMesh(key);
            else world.advance(cx, cz);
        }
        if (d <= s.collisionDistance && !collision.hasOwner(key)) {
            if (over()) return false;
            collision.addMesh(meshes.get(key).mesh, key);
        }
        return true;
    }

    function update(x, z, budgetMs = s.frameBudgetMs) {
        const t0 = performance.now();
        const over = () => performance.now() - t0 > budgetMs;

        for (const key of [...meshes.keys()]) {
            const { cx, cz } = parseChunkKey(key);
            const d = chunkDistance(cx, cz, x, z);
            if (d > s.meshDistance + C / 2) dropMesh(key);
            else if (d > s.collisionDistance + C / 2) collision.removeOwner(key);
        }

        for (const c of chunksWithin(x, z, s.meshDistance)) if (!realize(c, over)) return;
        for (const { cx, cz, key } of chunksWithin(x, z, s.graphDistance)) {
            if (world.hasChunk(key)) continue;
            if (over()) return;
            world.grow(cx, cz);
        }
    }

    return {
        update,
        // Synchronously make every chunk within `radius` of (x, z) meshed and solid.
        // Called each frame for the player's immediate surroundings, so physics
        // never runs where collision isn't ready (teleports, fast flight).
        prime(x, z, radius = s.collisionDistance) {
            for (const c of chunksWithin(x, z, radius)) realize({ ...c, d: Math.min(c.d, s.collisionDistance) }, () => false);
        },
        clear() { for (const key of [...meshes.keys()]) dropMesh(key); },
        setGraphVisible(v) {
            showGraph = v;
            for (const m of meshes.values()) m.overlay.visible = v;
        },
        get meshedCount() { return meshes.size; },
        chunkDistance,
    };
}
