// World: grows chunks and stitches neighbours on demand. Owns the graph store.
// No rendering here — this is pure worldgen, usable from node for tests.
//
// Chunk lifecycle:  grown  →  stitched (all four neighbour pairs done)
// (geometry / features are handled by the stream, which reads this.)

import { chunkKey, parseChunkKey } from './settings.js';
import { createGraphStore } from './graph-store.js';
import { growChunk } from './grower.js';
import { stitchPair } from './stitch.js';

const NEIGHBOURS = [[1, 0], [-1, 0], [0, 1], [0, -1]];

export function createWorld(settings) {
    const store = createGraphStore();
    const drafts = new Map();        // chunk key -> grower output (incl. its space map)
    const stitchedPairs = new Set(); // 'keyA|keyB' (sorted)
    const stitched = new Set();      // chunk keys with all four pairs done
    const stats = { grown: 0, pairs: 0, merged: 0, prunedFeelers: 0, superseded: 0 };

    const pairKey = (a, b) => (a < b ? `${a}|${b}` : `${b}|${a}`);

    function grow(cx, cz) {
        const key = chunkKey(cx, cz);
        if (drafts.has(key)) return false;
        const draft = growChunk(settings, cx, cz);
        drafts.set(key, draft);
        store.addChunk(draft);
        stats.grown++;
        return true;
    }

    // Do one unit of work (grow one chunk or stitch one pair) towards making
    // chunk (cx, cz) stitched. Returns true if work was done, false if already stitched.
    function advance(cx, cz) {
        const key = chunkKey(cx, cz);
        if (stitched.has(key)) return false;
        if (grow(cx, cz)) return true;
        for (const [dx, dz] of NEIGHBOURS) {
            if (grow(cx + dx, cz + dz)) return true;
        }
        for (const [dx, dz] of NEIGHBOURS) {
            const other = chunkKey(cx + dx, cz + dz);
            const pk = pairKey(key, other);
            if (stitchedPairs.has(pk)) continue;
            const [a, b] = key < other ? [key, other] : [other, key];
            const r = stitchPair(store, drafts.get(a), drafts.get(b), settings);
            stitchedPairs.add(pk);
            stats.pairs++;
            stats.merged += r.merged;
            stats.prunedFeelers += r.pruned;
            stats.superseded += r.superseded;
            return true;
        }
        stitched.add(key);
        return true;
    }

    function ensureStitched(cx, cz) {
        while (advance(cx, cz)) { /* keep going */ }
    }

    return {
        settings,
        store,
        stats,
        grow,
        advance,
        ensureStitched,
        hasChunk: (key) => drafts.has(key),
        isStitched: (key) => stitched.has(key),
        draft: (key) => drafts.get(key),
        get chunkKeys() { return [...drafts.keys()]; },
        spawnNode() {
            ensureStitched(0, 0);
            return store.nodes.get(store.chunkRoot(chunkKey(0, 0)));
        },
        parseChunkKey,
    };
}
