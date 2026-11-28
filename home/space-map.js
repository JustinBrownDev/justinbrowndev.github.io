// Space map: which volumes are already claimed. Kept deliberately lean.
//
// A claim is an axis-aligned box { owner, minX, maxX, minY, maxY, minZ, maxZ }.
// Two claims conflict when they are closer than `clearance` horizontally AND
// closer than `headroom` vertically — i.e. you couldn't walk between or under them.

export function createSpaceMap({ clearance, headroom, cellSize = 8 }) {
    const grid = new Map();
    const all = [];
    const cells = (b, fn) => {
        const pad = clearance;
        const x0 = Math.floor((b.minX - pad) / cellSize), x1 = Math.floor((b.maxX + pad) / cellSize);
        const z0 = Math.floor((b.minZ - pad) / cellSize), z1 = Math.floor((b.maxZ + pad) / cellSize);
        for (let x = x0; x <= x1; x++) for (let z = z0; z <= z1; z++) fn(x + ',' + z);
    };

    function conflicts(a, b) {
        const gapX = Math.max(a.minX - b.maxX, b.minX - a.maxX);
        const gapZ = Math.max(a.minZ - b.maxZ, b.minZ - a.maxZ);
        if (Math.max(gapX, gapZ) >= clearance - 1e-9) return false;
        return !(a.minY - b.maxY >= headroom - 1e-9 || b.minY - a.maxY >= headroom - 1e-9);
    }

    return {
        insert(box) {
            all.push(box);
            cells(box, (k) => {
                let list = grid.get(k);
                if (!list) grid.set(k, list = []);
                list.push(box);
            });
        },
        // Claims that would conflict with `box`. `skip(owner)` excludes owners.
        blockers(box, skip = () => false) {
            const out = new Set();
            cells(box, (k) => {
                for (const b of grid.get(k) || []) if (!out.has(b) && !skip(b.owner) && conflicts(box, b)) out.add(b);
            });
            return [...out];
        },
        get claims() { return all; },
        conflicts,
    };
}
