// The island's rock in the browser: the same fixed functions as the bake's
// tools/island/geology.py (check.py verifies they agree). Only what the
// browser uses so far: the layered beds (strata), and the fixed noise the
// skin (skin.js) shapes the ground with.

// Fixed integer hash of (ix, iy, salt) -> [-1, 1)
export function hash01(ix, iy, salt) {
    let h = (Math.imul(ix, 0x9E3779B1) ^ Math.imul(iy, 0x85EBCA77) ^ Math.imul(salt, 0xC2B2AE3D)) >>> 0;
    h = (h ^ (h >>> 15)) >>> 0;
    h = Math.imul(h, 0x2C1B3C6D) >>> 0;
    h = (h ^ (h >>> 12)) >>> 0;
    h = Math.imul(h, 0x297A2D39) >>> 0;
    h = (h ^ (h >>> 15)) >>> 0;
    return h / 2 ** 31 - 1;
}

const fade = (t) => t * t * t * (t * (t * 6 - 15) + 10);
const smooth = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

export function vnoise2(x, z, salt) {
    const ix = Math.floor(x), iz = Math.floor(z);
    const tx = fade(x - ix), tz = fade(z - iz);
    const a = hash01(ix, iz, salt) * (1 - tx) + hash01(ix + 1, iz, salt) * tx;
    const b = hash01(ix, iz + 1, salt) * (1 - tx) + hash01(ix + 1, iz + 1, salt) * tx;
    return a * (1 - tz) + b * tz;
}

export function fbm2(x, z, longest, shortest, falloff, salt) {
    let out = 0, total = 0, lam = longest, o = 0;
    while (lam >= shortest) {
        const a = (lam / longest) ** falloff;
        out += a * vnoise2(x / lam + 0.37 * o, z / lam + 0.71 * o, salt * 16 + o);
        total += a * a;
        lam /= 2;
        o += 1;
    }
    return out / Math.sqrt(total) / 0.6;
}

export const fold = (x, z, geo) => geo.foldMeters * fbm2(x, z, geo.foldWavelength, geo.foldShortestMeters, 1, 1);

function bedTone(k, hardShare) {
    const v = (hash01(k, 0, 3) + 1) / 2, w = (hash01(k, 0, 4) + 1) / 2;
    return v < hardShare ? 0.6 + 0.4 * w : 0.4 * w;
}

// Hardness of the layered rock at elevation b, position (x, z): 0 soft .. 1 hard.
export function strata(b, x, z, geo) {
    const d = (b + geo.dipEast * x + geo.dipSouth * z + fold(x, z, geo)) / geo.bedMeters;
    const jit = geo.bedJitter, hs = geo.hardShare;
    const lo = (k) => k + 0.5 * jit * hash01(k, 0, 2);
    let k = Math.floor(d);
    if (d < lo(k)) k -= 1; else if (d >= lo(k + 1)) k += 1;
    const soft = geo.bedSoftMeters / geo.bedMeters;
    let tone = bedTone(k, hs);
    tone += (0.5 * (bedTone(k - 1, hs) + tone) - tone) * (1 - smooth(0, soft, d - lo(k)));
    tone += (0.5 * (bedTone(k + 1, hs) + tone) - tone) * (1 - smooth(0, soft, lo(k + 1) - d));
    return tone;
}
