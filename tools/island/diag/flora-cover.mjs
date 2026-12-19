// Canopy cover of a stand of the suite's trees, seen from straight above: the share of the ground (the stand's
// inner part, 10 cm cells) with a leaf over it; and the leaf area over that ground (the stand's leaf area index).
// node flora-cover.mjs <kind[,kind]> <n> <spacing m> <crowd> [level] [understorey kind[,kind]] [its spacing m]
import F from '../../../home/flora.js';
const [kinds, n, spacing, crowd, level = 't3', underKinds, underSpacing = 2.5] = process.argv.slice(2), N = +n, S = +spacing;
const half = (N - 2) * S / 2, G = Math.ceil(2 * half / 0.1), grid = new Uint8Array(G * G); let area = 0, tris = 0, hs = [];
for (const o of F.stand(kinds.split(','), N, S, 1, underKinds ? { kinds: underKinds.split(','), spacing: +underSpacing } : null)) {
    const t = F.build(o.kind, o.seed, { level, crowd: o.under ? 0.5 : +crowd, size: o.size }), P = t.positions, c = Math.cos(o.yaw), s = Math.sin(o.yaw);
    tris += P.length / 9; hs.push(t.height);
    for (let i = 0; i < P.length; i += 9) {
        if (!t.leaf[i / 3]) continue;
        const X = [], Z = [], Y = [];
        for (let e = 0; e < 3; e++) { const x = P[i + 3 * e], z = P[i + 3 * e + 2]; X.push(o.x + c * x + s * z); Z.push(o.z - s * x + c * z); Y.push(P[i + 3 * e + 1]); }
        const cx = (X[0] + X[1] + X[2]) / 3, cz = (Z[0] + Z[1] + Z[2]) / 3;
        if (Math.abs(cx) < half && Math.abs(cz) < half) { const ax = X[1] - X[0], ay = Y[1] - Y[0], az = Z[1] - Z[0], bx = X[2] - X[0], by = Y[2] - Y[0], bz = Z[2] - Z[0]; area += 0.5 * Math.hypot(ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx); }
        const x0 = Math.max(0, Math.floor((Math.min(...X) + half) / 0.1)), x1 = Math.min(G - 1, Math.floor((Math.max(...X) + half) / 0.1)), z0 = Math.max(0, Math.floor((Math.min(...Z) + half) / 0.1)), z1 = Math.min(G - 1, Math.floor((Math.max(...Z) + half) / 0.1));
        const d = (X[1] - X[0]) * (Z[2] - Z[0]) - (X[2] - X[0]) * (Z[1] - Z[0]);
        for (let gz = z0; gz <= z1; gz++) for (let gx = x0; gx <= x1; gx++) {
            const px = gx * 0.1 - half + 0.05, pz = gz * 0.1 - half + 0.05;
            const u = ((px - X[0]) * (Z[2] - Z[0]) - (X[2] - X[0]) * (pz - Z[0])) / d, v = ((X[1] - X[0]) * (pz - Z[0]) - (px - X[0]) * (Z[1] - Z[0])) / d;
            if (u >= -0.02 && v >= -0.02 && u + v <= 1.02) grid[gz * G + gx] = 1;
        }
    }
}
let on = 0; for (const g of grid) on += g;
console.log(`${kinds}${underKinds ? ' over ' + underKinds : ''} ${N}x${N} at ${S} m, crowd ${crowd}, ${level}: cover ${(100 * on / grid.length).toFixed(0)}%  stand LAI ${(area / (4 * half * half)).toFixed(1)}  ${Math.round(10000 / (S * S))} trees/ha  mean height ${(hs.reduce((a, b) => a + b) / hs.length).toFixed(1)} m  triangles ${Math.round(tris / 1000)}k (${Math.round(tris / N / N / 1000)}k a tree)`);
