import { generateTraversalGraph, neighbors, TRAVERSAL_DEFAULTS } from '../home/traversal-graph.js';

const failures = [];
const ok = (v, msg) => { if (!v) failures.push(msg); };
const maxSlope = Math.tan(TRAVERSAL_DEFAULTS.slopeDeg[1] * Math.PI / 180) + 1e-9;
const stats = [];

for (let seed = 1; seed <= 50; seed++) {
    const g = generateTraversalGraph({ seed });
    const byId = new Map(g.nodes.map(n => [n.id, n]));

    ok(JSON.stringify(g) === JSON.stringify(generateTraversalGraph({ seed })), `seed ${seed}: not deterministic`);
    ok(g.root === 'n0' && byId.get(g.root), `seed ${seed}: missing root`);
    const t = g.settings.slabThickness;
    ok(g.nodes.every(n => n.h - t > 0) && g.edges.every(e => Math.min(e.h0, e.h1) - t > 0), `seed ${seed}: geometry touches the floor`);
    ok(g.edges.length >= 20, `seed ${seed}: only ${g.edges.length} edges`);

    for (const e of g.edges) {
        const a = byId.get(e.from), b = byId.get(e.to);
        ok(a && b, `seed ${seed} ${e.id}: dangling endpoint`);
        if (!a || !b) continue;
        ok(a.sides[e.fromSide] === e.id && b.sides[e.toSide] === e.id, `seed ${seed} ${e.id}: side bookkeeping wrong`);
        ok(Math.abs(e.h0 - a.h) < 1e-9 && Math.abs(e.h1 - b.h) < 1e-9, `seed ${seed} ${e.id}: heights don't meet platforms`);
        const len = Math.hypot(e.end.x - e.start.x, e.end.z - e.start.z);
        ok(Math.abs(e.h1 - e.h0) / len <= maxSlope, `seed ${seed} ${e.id}: too steep`);
        ok(e.kind === (Math.abs(e.h1 - e.h0) < 1e-6 ? 'path' : 'ramp'), `seed ${seed} ${e.id}: kind mismatch`);
    }

    // Every platform must be reachable from the spawn root by walking the graph.
    const seen = new Set([g.root]);
    const queue = [...seen];
    while (queue.length) {
        for (const { other } of neighbors(g, queue.shift())) {
            if (!seen.has(other)) { seen.add(other); queue.push(other); }
        }
    }
    ok(seen.size === g.nodes.length, `seed ${seed}: ${g.nodes.length - seen.size} unreachable nodes`);

    const loops = g.edges.length - (g.nodes.length - 1); // independent cycles
    stats.push({ nodes: g.nodes.length, edges: g.edges.length, loops, maxH: Math.max(...g.nodes.map(n => n.h)) });
}

if (failures.length) {
    console.error('[home-traversal-graph] FAIL\n' + failures.slice(0, 20).join('\n'));
    process.exit(1);
}
const avg = k => (stats.reduce((t, x) => t + x[k], 0) / stats.length).toFixed(1);
console.log(`[home-traversal-graph] PASS 50 seeds · avg nodes ${avg('nodes')} · edges ${avg('edges')} · loops ${avg('loops')} · max height ${avg('maxH')}m`);
