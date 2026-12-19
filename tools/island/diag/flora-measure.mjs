// Measures the suite's trees (home/flora.js): node flora-measure.mjs [level] [seed,seed,...] [crowd]
// height, crown width (the leaves' 95% radius about the stem x 2), clear stem (the leaves' 2% height), leaf area (one
// side), leaf area index over the crown's own footprint, triangles.
import F from '../../../home/flora.js';
const level = process.argv[2] || 't2', seeds = (process.argv[3] || '42').split(',').map(Number), crowd = +(process.argv[4] || 0);
export function measure(t) {
    const P = t.positions, L = t.leaf, r = [], y = []; let area = 0, top = 0;
    for (let i = 0; i < P.length; i += 9) {
        if (!L[i / 3]) { top = Math.max(top, P[i + 1]); continue; }
        const ax = P[i + 3] - P[i], ay = P[i + 4] - P[i + 1], az = P[i + 5] - P[i + 2], bx = P[i + 6] - P[i], by = P[i + 7] - P[i + 1], bz = P[i + 8] - P[i + 2];
        area += 0.5 * Math.hypot(ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx);
        r.push(Math.hypot(P[i], P[i + 2])); y.push(P[i + 1]); top = Math.max(top, P[i + 1]);
    }
    r.sort((a, b) => a - b); y.sort((a, b) => a - b);
    const R = r[Math.floor(r.length * 0.95)] || 0;
    return { height: top, width: 2 * R, clear: y[Math.floor(y.length * 0.02)] || 0, leafArea: area, lai: area / (Math.PI * R * R || 1), triangles: P.length / 9 };
}
if (process.argv[1].endsWith('flora-measure.mjs')) for (const k of F.KINDS) for (const s of seeds) {
    const m = measure(F.build(k, s, { level, crowd }));
    console.log(k.padEnd(12), String(s).padEnd(4), `h ${m.height.toFixed(1)}  crown ${m.width.toFixed(1)} m  clear stem ${m.clear.toFixed(1)}  leaf area ${m.leafArea.toFixed(0)} m2  LAI ${m.lai.toFixed(2)}  tris ${m.triangles}`);
}
