// Worldgen invariants for the homepage: growth, stitching, determinism, islands.
import { resolveSettings, chunkKey, SIDES } from '../home/settings.js';
import { createWorld } from '../home/world.js';
import { growChunk, chunkCore, insideRect } from '../home/grower.js';
import { nodeBox, edgeBox } from '../home/graph-store.js';
import { createSpaceMap } from '../home/space-map.js';

const failures = [];
const ok = (v, msg) => { if (!v) failures.push(msg); };
const R = 3; // check the (2R+1)² block of chunks around the origin
const report = [];

const snapshot = (world, keys) => {
    const out = [];
    for (const key of keys) {
        for (const n of world.store.chunkNodes(key)) out.push(JSON.stringify(n));
        for (const e of world.store.chunkEdges(key)) out.push(JSON.stringify(e));
    }
    return out.join('\n');
};

for (const seed of [1, 2, 3, 42, 777]) {
    const s = resolveSettings({ seed });
    const t = s.slabThickness;
    const tanMax = Math.tan(s.slopeDeg[1] * Math.PI / 180);
    const block = [];
    for (let cz = -R; cz <= R; cz++) for (let cx = -R; cx <= R; cx++) block.push([cx, cz]);
    const keys = block.map(([cx, cz]) => chunkKey(cx, cz));

    // Determinism: same chunk, same graph.
    const g1 = growChunk(s, 2, -1), g2 = growChunk(s, 2, -1);
    ok(JSON.stringify(g1.nodes) === JSON.stringify(g2.nodes) && JSON.stringify(g1.edges) === JSON.stringify(g2.edges),
        `seed ${seed}: chunk growth not deterministic`);

    // Order independence: stitch the block in two different orders.
    const w = createWorld(s);
    for (const [cx, cz] of block) w.ensureStitched(cx, cz);
    const w2 = createWorld(s);
    for (const [cx, cz] of [...block].reverse()) w2.ensureStitched(cx, cz);
    ok(snapshot(w, keys) === snapshot(w2, keys), `seed ${seed}: result depends on stitching order`);

    const { store } = w;
    const nodes = keys.flatMap(k => store.chunkNodes(k));
    const edges = keys.flatMap(k => store.chunkEdges(k));
    const live = nodes.filter(n => n.state !== 'pruned' && !n.feeler);
    const liveEdges = edges.filter(e => e.state === 'active');

    // Every feeler in a stitched chunk is resolved.
    ok(nodes.filter(n => n.feeler).every(n => n.state === 'pruned'), `seed ${seed}: unresolved feelers`);

    // Ownership: real nodes sit in their own chunk's core.
    for (const n of live) {
        const [cx, cz] = n.chunk.slice(1).split(',').map(Number);
        ok(insideRect(chunkCore(s, cx, cz), n.x, n.z), `seed ${seed} ${n.id}: outside its chunk core`);
        ok(n.h >= s.minHeight - 1e-9 && n.h <= s.maxHeight + 1e-9, `seed ${seed} ${n.id}: height out of range`);
    }

    // Edges: live endpoints, consistent ports, slope, attached to faces.
    for (const e of liveEdges) {
        const a = store.nodes.get(e.from), b = store.nodes.get(e.to);
        ok(a && b && a.state !== 'pruned' && b.state !== 'pruned' && !a.feeler && !b.feeler, `seed ${seed} ${e.id}: bad endpoint`);
        if (!a || !b) continue;
        ok(a.ports[e.fromSide]?.edge === e.id && b.ports[e.toSide]?.edge === e.id, `seed ${seed} ${e.id}: ports disagree`);
        ok(Math.abs(e.h0 - a.h) < 1e-9 && Math.abs(e.h1 - b.h) < 1e-9, `seed ${seed} ${e.id}: heights don't meet nodes`);
        const len = Math.hypot(e.end.x - e.start.x, e.end.z - e.start.z);
        ok(Math.abs(e.h1 - e.h0) <= len * tanMax + 1e-9, `seed ${seed} ${e.id}: too steep`);
        const d = SIDES[e.fromSide];
        const faceA = d.dx ? a.x + d.dx * a.size / 2 : a.z + d.dz * a.size / 2;
        const faceB = d.dx ? b.x - d.dx * b.size / 2 : b.z - d.dz * b.size / 2;
        ok(Math.abs((d.dx ? e.start.x : e.start.z) - faceA) < 1e-6 && Math.abs((d.dx ? e.end.x : e.end.z) - faceB) < 1e-6,
            `seed ${seed} ${e.id}: not attached to node faces`);
    }

    // No two pieces of final geometry conflict (connected pieces may touch).
    const space = createSpaceMap(s);
    const touching = new Map();
    const touch = (a, b) => { (touching.get(a) || touching.set(a, new Set()).get(a)).add(b); };
    for (const e of liveEdges) {
        touch(e.id, e.from); touch(e.id, e.to); touch(e.from, e.id); touch(e.to, e.id);
        for (const id of [e.from, e.to]) {
            const n = store.nodes.get(id);
            for (const p of Object.values(n.ports)) if (p?.edge && p.edge !== e.id) touch(e.id, p.edge);
        }
    }
    const boxes = [...live.map(n => nodeBox(n, t)), ...liveEdges.map(e => edgeBox(e, t))];
    for (const b of boxes) space.insert(b);
    let conflicts = 0;
    for (const b of boxes) {
        const near = touching.get(b.owner) || new Set();
        conflicts += space.blockers(b, o => o === b.owner || near.has(o)).length;
    }
    ok(conflicts === 0, `seed ${seed}: ${conflicts / 2} geometry conflicts`);

    // Islands: components of the live graph inside the block.
    const inBlock = new Set(live.map(n => n.id));
    const adj = new Map(live.map(n => [n.id, []]));
    for (const e of liveEdges) if (inBlock.has(e.from) && inBlock.has(e.to)) { adj.get(e.from).push(e.to); adj.get(e.to).push(e.from); }
    const comp = new Map();
    const sizes = [];
    for (const id of inBlock) {
        if (comp.has(id)) continue;
        const q = [id]; comp.set(id, sizes.length); let size = 0;
        while (q.length) { const c = q.pop(); size++; for (const o of adj.get(c)) if (!comp.has(o)) { comp.set(o, sizes.length); q.push(o); } }
        sizes.push(size);
    }
    const spawn = store.chunkRoot(chunkKey(0, 0));
    const main = sizes[comp.get(spawn)];
    // Chunks in the inner block whose root isn't connected to spawn.
    const inner = block.filter(([cx, cz]) => Math.abs(cx) < R && Math.abs(cz) < R);
    const islandChunks = inner.filter(([cx, cz]) => comp.get(store.chunkRoot(chunkKey(cx, cz))) !== comp.get(spawn)).length;

    const merged = nodes.filter(n => n.prune?.reason === 'merged').length;
    const feelerCount = nodes.filter(n => n.feeler).length;
    const prunes = {};
    for (const n of nodes) for (const p of Object.values(n.ports)) if (p?.pruned) prunes[p.pruned.reason] = (prunes[p.pruned.reason] || 0) + 1;
    report.push({
        seed,
        nodesPerChunk: +(live.length / keys.length).toFixed(1),
        edgesPerChunk: +(liveEdges.length / keys.length).toFixed(1),
        feelersMerged: `${merged}/${feelerCount}`,
        reachableFromSpawn: `${(100 * main / inBlock.size).toFixed(1)}%`,
        islandChunks: `${islandChunks}/${inner.length}`,
        components: sizes.length,
        prunes,
    });
}

for (const r of report) console.log(JSON.stringify(r));
if (failures.length) {
    console.error('[home-worldgen] FAIL\n' + failures.slice(0, 25).join('\n'));
    process.exit(1);
}
console.log('[home-worldgen] PASS');
