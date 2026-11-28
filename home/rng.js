// Seeded randomness. Everything random in worldgen comes from here.

// Mix a list of integers into one 32-bit hash.
export function hashInts(...values) {
    let h = 0x811c9dc5;
    for (const v of values) {
        h = Math.imul(h ^ (v | 0), 0x01000193);
        h ^= h >>> 15;
        h = Math.imul(h, 0x2c1b3c6d);
        h ^= h >>> 12;
        h = Math.imul(h, 0x297a2d39);
        h ^= h >>> 15;
    }
    return h >>> 0;
}

// Small fast PRNG; returns floats in [0, 1).
export function mulberry32(seed) {
    let a = seed >>> 0;
    return function () {
        a = (a + 0x6D2B79F5) >>> 0;
        let t = a;
        t = Math.imul(t ^ (t >>> 15), t | 1);
        t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
}

// Convenience wrapper around a PRNG.
export function createRandom(seed) {
    const next = mulberry32(seed);
    return {
        next,
        range: ([lo, hi]) => lo + next() * (hi - lo),
        pick: (list) => list[Math.floor(next() * list.length)],
        chance: (p) => next() < p,
        weighted(items, weightOf) {
            let total = 0;
            for (const it of items) total += weightOf(it);
            let r = next() * total;
            for (const it of items) { r -= weightOf(it); if (r < 0) return it; }
            return items[items.length - 1];
        },
    };
}
