# Homepage world — architecture

The homepage (`/`) is an endless, procedurally generated traversal web. The
old city lives at `/world/`, untouched. This file records the agreed
architecture; changes to it are discussed before they are made.

## Principles

- **The graph is the world.** Topology is generated first; geometry is derived
  from it. Connectivity comes from how the graph grows — never from edges added
  afterwards to repair circulation.
- **Pure function of the seed.** Every chunk's graph depends only on
  `(seed, cx, cz)`; stitching depends only on the two chunks involved. Walking
  order never changes the world.
- **Nothing is hardcoded that is a design choice.** Headroom, clearance, sizes,
  slopes, distances, chunk size and margin are all settings.
- **Record every prune with its reason.** The feature builder will read it later.

## Components

### 1. Graph store — topology, source of truth
- Nodes: `id`, parent, depth, role, growth state, ports (where each edge leaves).
- Edges: `id`, two node ids, kind.
- Ids are stable and derived, e.g. `c3,-2:n0.2.1` (chunk + path from that chunk's root).
- Pruned nodes stay on record: reason, and `mergedInto` when stitched into another node.
- Emits events (node added / edge added / node closed / pruned / merged).
- **Architectural changes here are discussed first.**

### 2. Space map — geometric availability
- Placed graph elements claim volumes in a spatial index.
- Answers the grower: is this free; free height above/below; what blocks it.
- **Keep it lean.** No speculative additions (e.g. it does not reserve space for the player).

### 3. Grower — back-and-forth between topology and geometry
For one frontier node:
1. **Propose** (topology rules): how many branches, which directions, what kind.
2. **Fit** (space map): geometry may *modulate* — go over/under within slope
   limits, shorten, turn.
3. **Commit** node + edge + claims atomically, or **prune** (branch just stops;
   reason recorded).

A node's shape is defined by its edges/ports, so it is only built once the node
is **closed** (no more growth possible from it). Growth runs until the chunk is
saturated (no frontier can fit), not to a node count — this keeps density even.

### 4. Chunks, stitching, scheduling
- Each chunk grows over its **core** plus a **margin** reaching into neighbours.
- Nodes a chunk grows inside a neighbour's core are **feelers**.
- Core geometry keeps `clearance / 2` from chunk borders; only feelers cross.
- Growth includes reaching toward each chunk side (a growth intent, not a
  placed portal), so neighbours almost always stitch. Island rate is measured.
- **Stitching (A, B):** a feeler merges into a compatible node of the *other
  chunk's own* graph (never feeler-to-feeler). The feeler is pruned with
  `mergedInto`; its incoming edge is re-pointed to the winner. The re-pointed
  edge is re-fitted against the space map; if it fails, the merge fails and the
  feeler is pruned. Unmerged or conflicting feelers are pruned with a reason.
  A target port held only by the target's *own* feeler counts as free: that
  feeler is pruned as `superseded` (same connection, made from the other side).
- Crossings stay `margin` away from chunk corners, so each border's stitching
  is independent of every other border (order-independent, deterministic).
- **Known issue — border seam:** independently grown border rows rarely line up
  (face alignment × gap × slope), so a border gets ~3 crossings where an
  interior line gets ~15. Connectivity is fine; the seam is visible. Open
  design question.
- Node ownership: the chunk whose core contains it.
- Margin starts at about one edge length (one-hop feelers); configurable.
- Chunk lifecycle by distance from the player:
  `grown` (graph horizon) → `stitched` (needs all neighbours grown) →
  `meshed` (geometry horizon) → `featured` (feature horizon, future).
  Graph horizon ≥ geometry horizon + one chunk. Per-frame time budget, nearest first.
- Collision is registered only for meshed chunks within `collisionDistance`.
  Every frame, before the player moves, chunks within a few metres of the
  player are made meshed + solid synchronously, so physics never runs where
  collision isn't ready (teleports, flight).
- Graph data is never unloaded (it is the record); meshes and collision are.
- Branches may grow back toward already-seen space (pop-in is acceptable at
  geometry distance; features appear only at the shorter feature distance).

### 5. Shape builder — graph → geometry, no decisions
- Node shape = f(node, ports); edge shape = f(its two endpoints).
- Meshes are batched spatially for draw calls only; batches mean nothing to worldgen.

### 6. Collision — `collision.js`
- Generic box-vs-triangle over any registered mesh.
- Needs add/remove by owner for streaming.

### 7. Features — future
- Hang off node/edge ids and roles (and prune records); same topology, shorter horizon.

## Files

| File | Component |
|---|---|
| `settings.js` | every design choice (one block) |
| `rng.js` | seeded randomness |
| `graph-store.js` | 1 · graph store, claim boxes, node roles |
| `space-map.js` | 2 · space map |
| `grower.js` | 3 · grower (one chunk) |
| `stitch.js`, `world.js` | 4 · stitching + chunk lifecycle (pure, node-testable) |
| `stream.js` | 4 · distance scheduling, meshes, collision registration |
| `shape-builder.js` | 5 · shape builder |
| `collision.js`, `player.js` | 6 · collision; walking, jumping, flight (F) |
| `overlay.js` | graph debug view (G) |
| `main.js` | page wiring |

Tests: `tests/home-worldgen-selftest.mjs` (determinism, order independence,
no geometry conflicts, port consistency, island rate).

## Verticality
Traversal must work vertically: routes may pass over/under each other with
enough headroom for physical traversal and visual weight. Headroom and
clearance are configuration, not constants.
