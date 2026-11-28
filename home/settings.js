// Every world-generation choice lives here. Nothing in the generator hardcodes
// a design decision; it reads it from these settings.

export const WORLD_DEFAULTS = Object.freeze({
    seed: 1,

    // --- Chunks ---
    chunkSize: 96,         // metres per chunk side
    margin: 14,            // how far a chunk may reach into a neighbour (one-hop feelers)

    // --- Shapes ---
    padSize: [3, 6],       // node footprint, metres [min, max]
    edgeLength: [4, 12],   // horizontal length of a path/ramp [min, max]
    edgeWidth: [2, 3],     // walkable width of a path/ramp [min, max]
    slabThickness: 0.4,    // structural thickness of everything walkable

    // --- Verticality ---
    rootHeight: [4, 10],   // height range of each chunk's root node
    minHeight: 2,          // lowest walking surface
    maxHeight: 18,         // highest walking surface
    rampChance: 0.55,      // a new branch is a ramp (vs a flat path)
    slopeDeg: [8, 25],     // ramp steepness [min, max]
    headroom: 5,           // min vertical gap between stacked pieces (traversal + visual weight)
    clearance: 2.5,        // min horizontal gap between unrelated pieces

    // --- Growth ---
    attemptsPerPort: 3,    // proposals tried at a port before it is pruned
    joinChance: 0.35,      // a proposal tries to join an existing node first (makes loops)
    sideIntent: 3,         // extra pull toward chunk sides not yet reached by a feeler

    // --- Streaming ---
    meshDistance: 200,     // build geometry for chunks within this distance (≈ fog end)
    graphDistance: 340,    // grow graphs this far (≥ meshDistance + one chunk, for stitching)
    collisionDistance: 48, // register collision for chunks this close to the player
    frameBudgetMs: 6,      // worldgen work allowed per frame
});

export function resolveSettings(overrides = {}) {
    return Object.freeze({ ...WORLD_DEFAULTS, ...overrides });
}

// Directions. E = +x, W = -x, S = +z, N = -z.
export const SIDES = Object.freeze({
    N: Object.freeze({ dx: 0, dz: -1, opposite: 'S', index: 0 }),
    E: Object.freeze({ dx: 1, dz: 0, opposite: 'W', index: 1 }),
    S: Object.freeze({ dx: 0, dz: 1, opposite: 'N', index: 2 }),
    W: Object.freeze({ dx: -1, dz: 0, opposite: 'E', index: 3 }),
});
export const SIDE_KEYS = Object.freeze(['N', 'E', 'S', 'W']);

export const chunkKey = (cx, cz) => `c${cx},${cz}`;
export function parseChunkKey(key) {
    const [cx, cz] = key.slice(1).split(',').map(Number);
    return { cx, cz };
}
export const chunkOfId = (id) => id.slice(0, id.indexOf(':'));
