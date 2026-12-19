// What a tree keeps as it steps down a level: node flora-steps.mjs [kinds] [flora.js]
// Each of the island's individuals (four seeds a kind, half forest-grown) is built at every budget of the ladder, and
// each level is held against the next finer one, stem by stem (build().axisOf: whose triangle is whose):
//   stems     how many stems are drawn at the finer and at the coarser level
//   path      how far a stem's middle line moves, in pixels of the picture at the size the tree has when it takes the
//             step (PX below: the island's floraPx; the close tree's step taken at 400), mean and worst stem; seen from
//             8 sides at 9 heights: the middle of what the stem covers at that height from that side
//   thick     how much thicker (+) or thinner the stem shows at the coarser level, in pixels likewise; and the stem's
//             own thickness there (px wide), to hold them against
//   back      limbs and boughs drawn at the coarser level that the finer level does not draw, of those the coarser draws
// 0 path, 0 thick, 0 back: nothing of the wood is new at a step but how finely it is drawn. Under about half a pixel
// nothing is seen to move.
import { pathToFileURL, fileURLToPath } from 'url';
const here = fileURLToPath(new URL('.', import.meta.url));
const F = (await import(pathToFileURL(process.argv[3] || here + '../../../home/flora.js').href)).default;
const kinds = (process.argv[2] && process.argv[2] !== 'all' ? process.argv[2] : F.KINDS.join(',')).split(',');
const budgets = [48000, 4800, 1500, 480, 150, 48, 12, 3], PX = [400, 300, 110, 60, 25, 12, 6], seeds = [42, 43, 44, 45], AZ = 8, HS = 9;
function stems(t) {   // per stem (an axis of order 0, or the palm's column): its triangles
    const by = new Map(), P = t.positions, own = t.axisOf, limbs = new Set();
    for (let i = 0; i < own.length; i++) {
        if (t.leaf[i * 3] || own[i] < 0) continue;
        const order = t.axes.length ? t.axes[own[i]][0] : 0;
        if (order > 0) { limbs.add(own[i]); continue; }
        if (!by.has(own[i])) by.set(own[i], []);
        by.get(own[i]).push(i);
    }
    return { by, limbs, P };
}
function cover(P, tris, y) {   // what a stem covers at height y, from AZ sides: [[lo, hi] across the view] or null
    const pts = [];
    for (const i of tris) { const o = i * 9;
        for (const [a, b] of [[0, 3], [3, 6], [6, 0]]) { const ya = P[o + a + 1], yb = P[o + b + 1]; if ((ya - y) * (yb - y) < 0) { const u = (y - ya) / (yb - ya); pts.push([P[o + a] + u * (P[o + b] - P[o + a]), P[o + a + 2] + u * (P[o + b + 2] - P[o + a + 2])]); } } }
    if (pts.length < 2) return null;
    const out = [];
    for (let k = 0; k < AZ; k++) { const a = k * Math.PI / AZ, ex = Math.cos(a), ez = Math.sin(a); let lo = 1e9, hi = -1e9; for (const p of pts) { const v = p[0] * ex + p[1] * ez; lo = Math.min(lo, v); hi = Math.max(hi, v); } out.push([lo, hi]); }
    return out;
}
const rows = [];
for (const kind of kinds) {
    const steps = budgets.slice(1).map(() => ({ stemsA: 0, stemsB: 0, path: [], width: [], wide: [], back: 0, limbs: 0 }));
    for (const seed of seeds) {
        const built = budgets.map((b) => { const t = F.build(kind, seed, { level: 'close', tris: b, crowd: 0.5 }); return { t, ...stems(t) }; });
        for (let s = 0; s + 1 < budgets.length; s++) {
            const A = built[s], B = built[s + 1], R = steps[s];
            R.stemsA += A.by.size; R.stemsB += B.by.size;
            for (const id of B.limbs) { R.limbs++; if (!A.limbs.has(id)) R.back++; }
            for (const [id, trisB] of B.by) {
                const trisA = A.by.get(id); if (!trisA) continue;
                let lo = 1e9, hi = -1e9; for (const i of trisA) for (const e of [1, 4, 7]) { lo = Math.min(lo, A.P[i * 9 + e]); hi = Math.max(hi, A.P[i * 9 + e]); }
                let shift = 0, wA = 0, wB = 0, n = 0;
                for (let h = 0; h < HS; h++) {
                    const y = lo + (hi - lo) * (0.08 + 0.84 * h / (HS - 1)), ca = cover(A.P, trisA, y), cb = cover(B.P, trisB, y);
                    if (!ca) continue;
                    for (let k = 0; k < AZ; k++) { wA += ca[k][1] - ca[k][0]; n++; if (cb) { wB += cb[k][1] - cb[k][0]; shift += Math.abs(0.5 * (cb[k][0] + cb[k][1]) - 0.5 * (ca[k][0] + ca[k][1])); } else shift += ca[k][1] - ca[k][0]; }
                }
                if (n) { const px = PX[s] / A.t.height; R.path.push(shift / n * px); R.width.push((wB - wA) / n * px); R.wide.push(wA / n * px); }
            }
        }
    }
    const mean = (a) => a.length ? a.reduce((x, y) => x + y, 0) / a.length : NaN, f = (v, d = 2) => Number.isFinite(v) ? v.toFixed(d) : '-';
    console.log(`\n${kind}  (4 individuals)\n  step            at px   stems     path mean  worst    thick mean  least   most   px wide    back`);
    steps.forEach((R, s) => {
        console.log(`  ${(budgets[s] + ' > ' + budgets[s + 1]).padEnd(14)}  ${String(PX[s]).padStart(4)}   ${String(R.stemsA).padStart(2)} > ${String(R.stemsB).padEnd(2)}    ${f(mean(R.path)).padStart(6)}  ${f(Math.max(...R.path)).padStart(6)}       ${f(mean(R.width)).padStart(6)} ${f(Math.min(...R.width)).padStart(6)} ${f(Math.max(...R.width)).padStart(6)}   ${f(mean(R.wide), 1).padStart(6)}    ${R.back} of ${R.limbs}`);
        rows.push({ kind, step: budgets[s] + '>' + budgets[s + 1], path: mean(R.path), worst: Math.max(...R.path), width: Math.max(...R.width.map(Math.abs)), back: R.back, limbs: R.limbs, lost: R.stemsA - R.stemsB });
    });
}
const all = (k) => rows.map((r) => r[k]).filter(Number.isFinite);
const worstOf = (k) => rows.reduce((a, r) => Number.isFinite(r[k]) && r[k] > a[k] ? r : a, { [k]: -1 });
console.log(`\nall: path mean ${(all('path').reduce((a, b) => a + b, 0) / all('path').length).toFixed(2)} px, worst ${worstOf('worst').worst.toFixed(2)} px (${worstOf('worst').kind} ${worstOf('worst').step}); thickness worst ${worstOf('width').width.toFixed(2)} px (${worstOf('width').kind} ${worstOf('width').step}); back ${rows.reduce((a, r) => a + r.back, 0)} of ${rows.reduce((a, r) => a + r.limbs, 0)}; stems lost ${rows.reduce((a, r) => a + r.lost, 0)}`);
