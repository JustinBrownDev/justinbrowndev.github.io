# Streaming World Architecture

> Scope: this describes the old city runtime, now served at `/world/`. The homepage (`/`) is the island; see `home/ISLAND.md`. Where this file says `/` it means the city route.

This file records the contracts that should survive the next major pickup of the project.
The shipping implementation is intentionally a single-player browser runtime. It contains no
speculative networking framework, but deterministic world identity and explicit ownership stay
separate from rendering so a later authoritative server does not require a world rewrite.

## Primary invariant

The world is never a boot phase.

Startup may block on exactly one logical unit: authored spawn chunk `0,0`. That chunk must be
complete enough for the normal runtime before the startup overlay leaves: visuals, collision,
interaction registrations, local optimization, and every regular control. Everything outside
`0,0` is permanent runtime streaming work selected around the current player.

There is one interactive runtime route: `/`. `/old/` is the regular portfolio/escape target.
There is deliberately no `/test/` or `/synchronous/` runtime to drift out of date.

## World identity

`world-contract.js` is renderer-independent and is the durable identity seam.

- `WORLD_FORMAT_VERSION` versions deterministic world identity.
- Chunk identity is integer-coordinate based and avoids 32-bit coordinate coercion.
- Stable IDs exist for chunks, chunk owners, ordinary entities, and singular entities.
- Scheduling order is not part of world identity.
- A chunk may be unloaded completely and regenerated later from the same seed/coordinate contract.

If procedural rules change incompatibly, bump the world format version rather than silently
changing the meaning of existing IDs.

## Singular authored world

World-singular content is confined to the authored spawn neighborhood around `(0,0)`:

- Art Gallery
- AS/400 Archive
- Justin Index
- Systems Workshop
- Lore Shrine
- one reserved `futurePlaceholder` area

`createSpawnSingularManifest()` records their stable identities. Chunk `0,0` is pinned while
the runtime is active, so the authored district stays resident while procedural chunks churn.
No generic chunk may manufacture another copy of a singular.

## Repeatable district landmarks

The infinite city also has disposable district landmarks. They are **not** singulars. Exactly one
landmark chunk is chosen deterministically per small macrocell (currently 3x3 chunks), yielding
recurring spires/stacks/gatehouses/archives/beacons without crowding every block. They unload,
regenerate, and retain the same stable identity like ordinary chunk content.

This is the correct place to add future non-unique visual anchors. Do not expand the singular
manifest merely because something is large or visually important.

## Chunk lifecycle

The streaming lifecycle is:

`PLANNED -> QUEUED -> BUILDING -> COMMITTING -> READY -> UNLOADING -> deleted`

The authoritative chunk root and owned physics are built off-scene. Commit remains the atomic
authority boundary: final render objects and collision become authoritative together. While a
current render-ring chunk is still `BUILDING`, the fabric engine may attach a separate render-only
speculative preview root at selected cooperative frame-yield/building checkpoints. That preview uses cheap
color-preserving materials, has no collision or traversal authority, is never used for `READY`, and
is removed before commit begins. A failed or unloaded build removes the preview as well. Prefetch-only
chunks do not publish previews. Seeing a provisional visual get replaced by the final authoritative
geometry is therefore permitted; seeing ghost collision or stale rejected geometry is not.

Unloading removes owned scene and physics state, then the scheduler record itself is deleted.
Queue/planned/failed metadata outside retention is also pruned. Resident memory therefore depends on
local retention distance, not distance traveled.

## Runtime loading policy

Control handoff does **not** reduce loader intensity. Once spawn is READY, the runtime continuously
maintains a local READY neighborhood:

- 5x5 render ring (`renderRadiusChunks = 2`);
- 7x7 warm prefetch ring (`prefetchRadiusChunks = 3`);
- larger retention ring only to prevent churn while crossing boundaries.

The browser keeps one cooperative multi-chunk pump in flight. Missing render-ring chunks get the
highest work budget, then prefetch chunks. Generation yields when the main-thread frame/input budget
requires it; there is no fixed 120 ms gap between chunks. Queue selection refreshes between chunks,
so a moving player pulls the stream with them. Current view/movement heading is a priority bias among
similarly-near chunks, never part of deterministic world identity.

Do not replace this with a whole-world loading phase.

## Ownership

A chunk owns what it creates. Chunk-owned render and physics data must be removable by owner ID.
Do not add future procedural features that can only be found by traversing the entire scene on
unload. If a new subsystem creates per-chunk state (audio, interactions, AI, particles, saves),
give it the same explicit owner lifecycle.

## Boundary contract

Adjacent procedural chunks independently derive matching road portals from shared boundary keys.
The four boundaries touching authored spawn are centered to line up with the spawn district's
cardinal gateways. New cross-chunk systems should follow the same rule: derive a shared contract
from coordinates, then let each chunk realize its own side.

Do not make one chunk's deterministic plan depend on which neighboring chunk happened to build first.

## Weirdness gradient

`worldWeirdnessAt()` is a permanent extension seam. It exposes a deterministic distance-from-spawn
trend from conventional near spawn toward increasingly strange far-world generation, plus a small
coordinate-stable local grain. Future architecture, signage, topology, props, physics oddities,
lore density, etc. can consume the same value without changing chunk identity or save addressing.

## Startup performance contract

The large archival noise corpora are not static startup imports. Spawn uses the compact bootstrap
corpus. Full noise data hydrates only after the normal runtime is already live and should affect only
future/unloaded work where practical.

Traversal audits and other QA checks are not startup gates. There is no whole-world static
optimization phase: procedural chunks optimize locally before READY; authored spawn is optimized
as its own startup chunk.

The startup GUI is observation + escape, not another gate: one unified fast terminal with stream
filters and one `Escape to regular website` link. Do not reintroduce a redundant "load/continue" button.

## Future multiplayer seam (deliberately minimal)

No multiplayer framework is implemented. Useful preparation already present is:

- deterministic/versioned world identity separate from render scheduling;
- stable chunk/entity/owner IDs;
- off-scene build separated from atomic client commit;
- explicit removable ownership;
- singular identity in a small manifest.

A future server can therefore become authoritative for descriptors/state/deltas without making
Three.js object identity the network protocol. Do not prematurely turn the current client into an
ECS or add network abstractions until there is an actual multiplayer design.

## Deliberately not implemented yet

- floating-origin/render-origin rebasing (identity is safe; renderer rebasing seam remains reserved);
- persistence of player-modified chunk deltas;
- server authority/network replication;
- infinite authored singular placement outside spawn.

These are extensions, not prerequisites for the shipping client.

## Post-handoff CPU policy

Generic infinite construction is cooperatively sliced at the fabric generator's existing
structural checkpoints. Do not add arbitrary nested `requestAnimationFrame`/idle sleeps around tiny
operations: the world streamer still owns the scheduling budget, and the fabric engine yields only
at meaningful construction boundaries. Selected frame-yield/building boundaries are allowed to publish render-only
speculative deltas for a chunk that is currently inside the visible render ring. Preview batching is
hard-bounded per chunk so visibility cannot turn into an unbounded draw-call tax. This makes long
builds perceptually incremental without inventing a second collision lifecycle.

Current runtime policy keeps the local render ring urgent, then fills the prefetch ring. A pump is
bounded by both a chunk cap and a millisecond budget. Prefetch-only chunks stay off-scene while they
build. For visible chunks, provisional pixels may appear during `BUILDING`, but the final chunk root,
physics ownership, traversal truth, and `READY` state still cross one atomic commit boundary. The
preview is discarded at commit start, on build failure, and on unload, so it can never become a
second authority owner.

## Render authority: one owner, no nesting

Infinite streamed roots carry `userData.worldChunkRoot = true` and
`userData.renderAuthority = 'WorldChunkStreamer'`. They are committed with the raw scene add
function, bypassing the authored-spawn `scene.add()` interception entirely. Both legacy static
optimizer variants also explicitly reject these roots as a defensive invariant.

For an infinite chunk, `READY` is published only after all of the following are true:

- the chunk root is attached directly to the real scene;
- world matrices have been updated after attachment;
- chunk-owned physics is registered;
- `WorldChunkStreamer` has applied the current render-ring visibility state;
- the READY verifier confirms no legacy `perf-chunk:*` group owns the root.

The streamer is therefore the sole visibility authority for infinite chunks. The legacy optimizer
remains a compatibility/performance system for authored spawn content only. Do not route streamed
roots back through it, even if a future feature uses ordinary `scene.add()` for other content.

## Non-structural network/adornment policy

Structural infinite chunks contain no `fetch`, `Image`, or GLTF dependency. Roads, ground,
buildings, walls, floors, stairs, ramps, collision, basic props, and repeatable district landmarks
are built entirely from resident geometry/materials and can reach READY offline.

All decorative model/photo loading is routed through one bounded priority queue. The queue starts
paused while spawn and the nearby structural world are being prepared. It is released only after
the current 7x7 structural prefetch neighborhood is READY, then uses a small concurrency cap and
re-evaluates spatial priority against the current camera before starting queued work. Failed assets
are marked failed after one attempt so they cannot create retry storms; structural world state is
unaffected.

Live Wikipedia poster enrichment is also deferred until the structural prefetch neighborhood is
warm. It is optional decoration, never a world-generation dependency.

## Scheduler API rule

There is one shipping chunk scheduler API: `createWorldChunkStreamer()`. The obsolete finite
`createWorldChunkScheduler()` compatibility wrapper was removed. Do not reintroduce a second
scheduler abstraction for streamed terrain; specialized producers should feed descriptors/payloads
into the streamer ownership lifecycle instead.

## Two-plane cavern invariant — Cut 16

The macro geometry is intentionally simple and must stay legible underneath procedural accumulation:

- The world is bounded by **two exact flat parallel planes**: a black lower plane and a white upper plane.
- The nominal plane separation is **136.08 m**: four times the prior 34.02 m section. Both macro planes remain exactly flat/parallel; vertical richness comes from architecture, not warped world surfaces.
- Ordinary non-warehouse fabric gets a **2x baseline floor-count compensation**, while near-span and route-driven towers can use the full expanded cavern budget (up to a 48-storey architectural safety cap, still limited by physical clearance). This preserves low/medium buildings while allowing ground-to-ceiling reaches, ceiling-to-ground reaches, midsection braids, and large central voids.
- Ground architecture grows upward. Ceiling architecture grows downward. **Growth direction is not gravity direction**: the player, camera, furniture, doors, rooms, stairs and props all remain in the one ordinary world-down gravity frame.
- The ceiling city is not a registered mirror of the ground city. It samples the **same deterministic infinite generator and world seed at one fixed far-away chunk phase** and rebases that sampled topology over the visible chunk. Neighboring ceiling chunks sample neighboring remote chunks so roads and compounds stay continuous without visibly repeating the lower topology.
- Ceiling compounds remain ordinary upright buildings internally. Their modules are top-aligned to the white macro-roof: every module roof shares the same ceiling datum, while each module keeps its own story depth and therefore terminates independently downward. No filler/root column is permitted merely to bridge a short module to the roof.
- The exposed low end of a ceiling compound receives a downward-facing roof/crown vocabulary. This is a boundary treatment, not a second inverted building engine.
- Opposing city fields reconcile **architectural claim volumes before realization**. Claims include conservative horizontal growth allowance and underside/crown reserve; a ceiling building is height-budgeted or omitted before geometry exists. Do not clip two finished buildings after collision.
- Ladders are a preferred vertical stitch through near-miss gaps. Ordinary stairs remain ordinary stairs.
- Structural color is a world-height composition: black near the lower plane, strongest color/visual density through the middle band, and white near the upper plane. This should preserve batching and must not require macro terrain deformation.
- The visual throughline is therefore: **simple computational macro geometry -> increasingly organic architectural generation -> granular authored/procedural detail**. The planes remain geometric; the mess comes from what grows off them.

## Ceiling module anchoring refinement — Cut 17

Cut 16 established the two-plane cavern but rooted a multi-module ceiling compound by translating the whole compound to the roof and filling the shorter module gaps. That produced broad gray root columns and erased the intended stalactite taper. Cut 17 replaces that approximation with **top-aligned module bands**:

- Every module in a ceiling compound owns its original story count. Its `floorBase` is `compoundMaxFloors - moduleFloors`, so every module roof lands on the same white plane while short modules terminate sooner downward.
- The fused compound is still translated once as one architectural owner; the per-module floor bases are part of the structural plan before shell realization, not a post-render mesh shift.
- Shared internal faces are evaluated in global/top-aligned floor bands. A short wing's local floor 0 therefore aligns with the corresponding upper floor of a taller neighbor instead of the taller neighbor's local floor 0.
- Ceiling compounds do **not** grow filler/root columns between a short module roof and the white plane. The white plane is the base datum itself; breadth is greatest there and the occupied mass tapers downward.
- The primary/tall module remains the Building Plan interior spine for this refinement. Side modules fuse through their overlapping structural floor bands; expanding the room allocator to multi-base modules is a separate authority change and must not weaken raster closure invariants.
- Every module's exposed low-end floor-0 slab publishes a `ceiling-building-tip` physics platform with zero support forgiveness. A rendered hanging tip may never be visual-only collision.
- Ordinary upward rooftop clutter/topper/antenna tasks stay suppressed on `ceilingRooted` entities. The only skyline treatment on the exposed end is the deliberately downward-facing low-end roof/crown vocabulary.

## Cavern circulation authority — Cut 19

Cut 19 turns cross-level circulation into an explicit hierarchy instead of treating every vertical connection as the same primitive:

- **Popular-node wall stairs** are the heavy, legible circulation trunks within each city field. Compounds are ranked from existing circulation evidence (bridge portals, scaffold landings, exterior street-layer routes, reservations, module/floor scale), and only the highest-ranked compounds receive extra trunks.
- At most two Cut-19 wall-stair trunks are added per field/chunk. The lower and ceiling fields are planned independently, so both sides of the cavern participate without saturating every facade.
- These trunks are chunky structural switchbacks: ramps, real step treads, landings, guards, support posts, semantic stair connectors, and a circulation reservation all derive from one accepted route. They hug one exterior wall and reverse direction along that facade rather than floating free in the cavern.
- Existing bridge/scaffold/circulation reservations have first refusal. A Cut-19 wall stair is rejected rather than overwriting a previously accepted route.
- **Ladders remain the cheap cross-cavern stitch.** A ladder is counted as one route, not as a number of rungs, and owns a shaft reservation plus a semantic ladder connector.
- A ladder may not visually pass through a hanging floor. Its upper mouth first carves the rendered low-end slab and the matching collision platform into a real rectangular hatch, then clears guard/rail collision at that mouth before rungs are emitted.
- The exposed hanging low-end roof treatment is edge-only trim. Full module-sized `invertedRoofRim` plates are retired; they read as detached gray slabs and have no architectural reason to exist.
- Frozen ceiling transport/scaffold authority records must be rebased into final world Y when ceiling geometry is translated. Routing metadata is invalid if it describes local-Y surfaces while collision/render geometry lives in world Y.

The resulting traversal hierarchy is: **interior stairs -> wall-hugging structural trunks -> elevated street/bridge/catwalk nodes -> carved ladder stitches -> opposite field**. Circulation geometry must continue to originate from reachable-node demand and publish reservations before later enrichment can occupy the same volume.

## Cut 21Q — Sectional circulation architecture

21Q moves sky circulation from a mostly fixed-floor local bridge feature into a sectional city system while preserving the hard physical contracts established by 21P1.

### Invariants

- **Catwalks and skybridges remain exterior geometry.** A blocked span is rejected by the existing solid-volume transport authority; 21Q does not reintroduce tunneling through unrelated buildings.
- **The canonical stair walkability kernel is unchanged.** Existing tread/riser/ramp/headroom/collision authority remains responsible for player movement. New stair/bridge architectural expression must wrap that kernel rather than replace it.
- **Bridge endpoints remain the shared facade authority.** The same endpoint records still own aperture, landing, slab endpoint and semantic-connector coordinates.
- **The world circulation graph remains proof, not intent.** 21Q introduces circulation-demand records above realization; physical semantic connectors and transport surfaces are still the reachability authority.

### Multi-band exterior circulation

`world/sectional-circulation.js` assigns bridge candidates to real elevation bands only after joint cavern height negotiation has established actual building capacities.

The vertical midpoint is a weighted attractor, not a clamp. Important/high-degree routes preferentially become wider collector or `sky-street` spans near the overlap-heavy middle of the cavern, while local/scenic routes retain upper and lower variation. This prevents both the old universal `floor = 1` behavior and a new equally-bad ceiling promenade.

Hanging towers use **depth from the ceiling** as the shared exchange authority. Modules with different occupied depths therefore use different local floor indices while resolving to the same physical world-height band. The shortest module path back to the primary circulation spine is deepened when required so an exchange door does not terminate in an isolated stalactite wing.

### Towers as transfer volumes

A compound that owns multiple exchange portals can now publish `jweb.circulation-demand.v1` records describing requested exchange → interior → exchange transfers, including vertical and facade-change requirements. These records do not fabricate reachability; they expose city-level intent that must be satisfied by the existing building circulation machinery and verified by the compiled world graph.

### Section archetypes

`world/cavern-joint-synthesis.js` v2 no longer treats every overlapping ground/hanging pair as a symmetric height-budget problem. Deterministic pair relationships now include:

- `upright-collector`
- `hanging-collector`
- `midsection-braid`
- `central-void`

Collector archetypes preferentially spend available section on one polarity; central-void relationships deliberately preserve more air. Independent near-span tower rolls also allow some upright and hanging masses to request almost the full available cavern depth, subject to the same joint safety negotiation.

### Bridge architecture is not bridge physics

`world/skybridge-architecture.js` adds large-form visual families around the canonical flat transport slab:

- simple guarded
- heavy beam
- utility frame
- covered gallery
- pony truss
- through-truss
- underslung arch

The visual family may add beams, frames, trusses, hangers, canopies and large portal frames. None of those parts become the player walking surface or replace canonical bridge collision. Wide sky streets are therefore free to become visually aggressive without destabilizing traversal.

### 21Q regression expectations

- several vertical bridge bands occur in a population;
- hanging exchanges do not collapse to the ceiling/top occupied band;
- the fattest bridge population is statistically biased toward the vertical midpoint;
- all large-form bridge families remain visual-only wrappers around canonical traversal;
- all four mixed-city section archetypes occur deterministically in a population;
- legacy endpoint, semantic-connector, cavern, hanging-floor and exterior-solid-volume safety tests continue to pass.

## Cut 21R — Transfer-serving tower authority

21R turns the circulation demands introduced in 21Q from descriptive intent into a Building Plan obligation. A tower that accepts a resolved skybridge exchange now has to make architectural room for that exchange before ordinary program territory is allowed to consume the floor.

### Exterior exchange -> public interior spine

Every resolved bridge portal is converted into a `city-exchange` Building Plan access anchor on its **global structural floor**. This is important for hanging buildings: the ceiling-local floor number remains useful to shell generation, but it is not the semantic floor address used by the shared Building Plan.

Before normal room growth, the floor planner:

1. identifies the existing persistent stair/core reservation;
2. selects the existing entry/circulation space as the public transfer spine;
3. reserves a real orthogonal/grid route from each city-exchange facade anchor back to that core;
4. makes ordinary room growth form around those claimed cells;
5. emits an explicit city-exchange threshold owned by the bound public circulation space.

This is intentionally **not** a new stair implementation. The existing stair reservation, tread/riser/ramp geometry, headroom and collision authority remain unchanged. 21R only makes the floor plan preserve a legitimate horizontal approach to that already-proven vertical kernel.

### Fail-closed transfer promises

`world/architecture/tower-transfer-authority.js` verifies the resulting Building Plan after promotion.

- Every resolved facade exchange must have an authoritative Building Plan binding, even if it is the tower's only skybridge.
- Exchange bindings may terminate only in `PUBLIC_THROUGH` entry/circulation space.
- That space must physically own the exact persistent core reservation on its floor.
- A multi-exchange demand must have a public semantic path between endpoint spaces.
- A demand marked as vertical must actually consume at least one persistent vertical-core handoff.
- Missing, private, orphaned or unrealized bindings reject the transfer instead of allowing exterior geometry to imply a route that does not exist.

This establishes the first authoritative form of:

```text
EXTERIOR SKYBRIDGE
        ->
CITY-EXCHANGE THRESHOLD
        ->
PUBLIC INTERIOR SPINE
        ->
EXISTING PERSISTENT STAIR/CORE
        ->
PUBLIC INTERIOR SPINE
        ->
CITY-EXCHANGE THRESHOLD
        ->
EXTERIOR SKYBRIDGE
```

### Endpoint binding

A resolved bridge endpoint already owns its facade aperture and Building Plan exchange binding. Bridge semantic connectors therefore consult that explicit binding **before** geometric point-containment fallback. A bridge may not silently bind to an adjacent storage/private/program room merely because its endpoint lies inside that room's raster region.

This rule also applies to a tower with only one exterior exchange: there may be no through-tower demand pair yet, but the accepted bridge still has to enter legitimate public circulation.

### 21R regression expectations

- existing Building Plan behavior is unchanged when no city exchanges exist;
- a low facade exchange and a high facade exchange compile through the existing persistent core without changing stair physics;
- hanging exchange anchors use the shared/global Building Plan floor rather than their ceiling-local floor index;
- every runtime bridge connector terminates in the exact authoritative exchange-bound semantic space at both ends;
- a multi-exchange collector compiles into one real world-circulation component through Building Plan door/core connectors and bridge connectors;
- a missing exchange binding fails closed before a promised sky route can survive;
- all 21Q sectional, endpoint, hanging-band and bridge-architecture invariants remain intact.

## Cut 21S — City route composition and hanging lateral throughput

21S moves circulation authority one level above individual bridge selection. Local exterior crossings are now composed into bounded multi-building route spines before elevation, width, and bridge architecture are chosen.

### Composed city routes

`world/city-route-composer.js` builds a site graph from bridge candidates and selects a deterministic primary spine inside each connected component. The primary route is deliberately bounded: a connected component does **not** automatically become one arterial, so local and branch circulation remain visible as a separate hierarchy.

Primary route edges share a preferred sectional band, with the overlap-rich vertical midpoint remaining an attractor rather than a clamp. Intermediate towers on the route are marked as transfer segments. Their incoming/outgoing endpoints carry the same route identity into `towerTransferDemandsForPortals()`, which gives same-route portal pairs explicit priority. 21R therefore consumes the route composer's decision as a real Building Plan obligation instead of independently choosing a different transfer pair.

The authority chain is now:

```text
CITY ROUTE COMPOSER
        ->
local exterior crossing
        ->
city-exchange portal
        ->
21R PUBLIC_THROUGH interior spine
        ->
persistent stair/core when needed
        ->
city-exchange portal
        ->
next exterior crossing
```

### Hanging arterial morphology

A major hanging route is no longer represented by simply making every point-to-point span enormous.

For hanging primary routes:

- cross-gap spans stay bridge/catwalk scale;
- the route's bulk moves to exterior facade-running galleries;
- galleries run tangent to the host building face and collect lateral movement at the exchange band;
- each gallery publishes a canonical exterior transport surface and explicit physical surface-union edges into the unified world-circulation graph;
- gallery width can reach sky-street scale while the crossing span remains narrower;
- hanging galleries visibly attach to the host structure with upper suspension braces and wall anchors.

This creates the intended distinction:

```text
BUILDING FACADE  ================= FAT LATERAL SKY STREET
                         |
                         | narrower exterior crossing
                         |
                    OTHER BUILDING
```

rather than treating a fat route as an oversized point-to-point plank.

### Structural support and bulk coupling

Large bridge architecture now receives explicit support structure. Collector and sky-street bridge families add deterministic facade braces from above or below; hanging heavy crossings prefer upper support.

Stair bulk is also coupled to actual circulation width. The shared facade-stair authority accepts a width override while retaining the proven tread/riser/run/headroom kernel. High-network-value exterior stairs may therefore widen their real walkable flights and landings together with their structural mass. If a facade cannot physically fit the widened stair, planning falls back to the proven physical-truth width rather than deleting the route.

Permanent invariant:

> **Bulk is not a cosmetic shell around a skinny path.** When a circulation family becomes materially larger, its usable path and landings grow with it, while canonical stair rise/run physics remain unchanged.

### 21S regression expectations

- the composer creates bounded primary route spines while preserving branch/local circulation;
- same-route intermediate-tower exchanges become authoritative 21R transfer demands;
- short primary routes hold coherent vertical bands rather than independently choosing elevations;
- hanging primary crossings remain below sky-street width while facade galleries carry the wider lateral route;
- facade galleries stay wholly exterior, run tangent to building faces, and publish supported canonical transport surfaces;
- every gallery participates in unified world circulation through explicit physical surface-union edges;
- bulkier stair variants widen actual flights and landings without changing canonical riser/tread geometry;
- major bridge structures expose visible above/below support members;
- 21Q sectional/bridge invariants and 21R transfer-serving tower authority remain intact.

## Cut 21T — Route-driven sectional city

21T closes the loop between route intent and sectional massing. The city no longer chooses a tower section first and merely asks the circulation system to cope with it afterward. Route composition now contributes demand before ground/hanging height budgets are reconciled, then the final physical capacities choose the actual exchange band.

### Route demand participates in massing

The 21S composer is run before cavern joint synthesis. Each site can publish route strength, route role, preferred vertical band, route span, and whether it lies directly in a desired route line.

The joint solver uses that information when overlapping upright and hanging masses compete for the cavern section:

- a strong upright route can produce an `upright-collector`;
- a strong hanging route can produce a `hanging-collector`;
- strong competing routes prefer a `midsection-braid`;
- route-neutral areas retain the broader deterministic archetype distribution, including deliberate central voids.

Route-linked towers also keep a small physical floor minimum: an endpoint keeps enough storeys to remain an elevated exchange, while a transfer tower keeps enough depth for a real interior handoff. This is a floor, not a guarantee of dominance; remaining height is still negotiated against the opposite polarity and physical clearance.

### Intervening towers become route infrastructure

`world/city-route-composer.js` now uses site geometry as well as graph topology. When the direct desire line between route endpoints runs through intermediate tower mass already represented by the candidate graph, that tower is positively scored as an absorbed transfer segment rather than treated only as an obstruction.

This does **not** weaken exterior collision authority:

```text
EXTERIOR SPAN -> BUILDING SOLID
                 |
                 +-> illegal tunnel: NO
                 |
                 +-> real facade exchange
                     -> 21R public interior transfer
                     -> another real facade exchange: YES
```

The emitted exterior bridge remains outside. The building becomes part of the logical route only through its existing portal / Building Plan / stair-core authority.

### Hanging sky streets are long thoroughfares

The wide hanging route is now planned at route/site scale rather than as one fat landing per bridge endpoint.

A strong hanging route may run most or all of a compound facade, overlap the next facade at a corner, and form a much longer exterior gallery threading several buildings. Building adjacency is strongly preferred because it supplies structure and exchange opportunities, but the gallery is allowed bounded unsupported continuation where the street needs to peel away from a facade.

The exposed gap between opposing buildings remains visibly a connector. When two wide galleries face one another across a short span, width/depth budgets prevent both galleries from consuming the entire crossing. On constrained gaps one side may carry the fat thoroughfare while the other remains a normal bridge landing.

Permanent distinction:

```text
GALLERY / SKY STREET
= long lateral public thoroughfare, usually building-supported or building-adjacent

CATWALK / BRIDGE
= exposed gap-closing exterior connector
```

### Intersection clearance owns the decoration

A public surface union now owns a junction-clearance volume. Canonical guard rails are split at that opening, and upper posts, decorative rails, braces, truss bars, and other yieldable visual structure are removed when they intrude into the traffic throat.

Under-deck girders and other non-obstructing structural mass remain. The rule is not "erase structure near intersections"; it is "visual structure may not cage a legitimate circulation junction."

### Bulk means real width and real support

The 21S width coupling remains authoritative. Route importance may increase actual deck/stair/landing width, and the surrounding structural family scales with it. Thick elevated circulation gets visible load-bearing support from the host building, from below, or from above according to the section. The canonical stair tread/riser/ramp/headroom kernel remains unchanged.

### Final-capacity band reconciliation

Landmark clearance can impose a late physical ceiling on a hanging tower. 21T therefore recomputes hanging site capacities after that clearance is known and only then commits the final sectional bridge band. A gallery is realized only for a bridge that actually emitted successfully.

This prevents an architectural false promise where a long gallery survives while its crossing has failed closed at a now-impossible height.

### 21T regression expectations

- towers in a direct route desire line are detected and exposed as transfer demands;
- strong route demand changes collector/braid section choice without erasing route-neutral section diversity;
- composed routes preserve at least an elevated endpoint/transfer floor minimum through joint massing;
- long hanging galleries can span compound faces and wrap corners while keeping bounded unsupported length;
- opposing galleries preserve a visible exposed bridge interval rather than merging into one oversized platform;
- railings and yieldable structural decoration are carved out of public junction throats;
- gallery support members remain outside the walkable connection opening;
- final hanging exchange bands respect post-landmark physical tower capacity;
- galleries fail closed against actual emitted bridge IDs;
- existing cavern wall-stair fallback, 21Q section authority, 21R transfer authority, and 21S route composition remain green.

## Cut 21U — Believable Building Plans

21U changes the normal near-city Building Plan primitive from greedy room growth toward corridor/core-first rectangular planning. The existing raster remains the physical verification substrate, but it is no longer the preferred architectural authoring method for ordinary rooms.

### Rectangle-first near-city rooms

For conventional/near-city architectural phases, ordinary spaces now attempt a complete rectangular minimum envelope before any cell-by-cell fallback. Repeated residential occupancies are packed directly against a real occupancy hallway; the hallway now applies on a qualifying base floor as well as upper floors. Weighted growth expands whole rectangle edges where possible instead of accreting arbitrary cells.

Private rooms are strict: once a legitimate rectangle exists, residual floor closure may not turn it into an articulated blob. On awkward compound footprints, disconnected leftover pockets are assigned to flexible service/support territory instead. This deliberately makes service architecture absorb irregular leftovers before bedrooms do.

The far/inverted city retains the previous freedom to loosen these invariants. Rectangle-first planning is architectural causality, not a global sterilizer.

### Traversal permissions are Building Plan truth

Each realized space now publishes a traversal permission derived conservatively from its role:

- entry / circulation / public -> `PUBLIC_THROUGH`
- shared -> `SEMI_PUBLIC_THROUGH`
- work / program -> `STAFF_THROUGH`
- service -> `SERVICE_THROUGH`
- private -> `PRIVATE_DESTINATION_ONLY`
- storage -> `NO_THROUGH`

These permissions survive Building Plan promotion so later city-route composition can distinguish a legitimate public transfer spine from a bedroom, staff workroom, service zone or destination-only private room.

### Circulation frontage instead of ground-floor frontage

A public program opportunity is no longer assumed to be valuable merely because it is on the literal ground floor. When a floor has an authoritative city-exchange/public transfer spine, rectangle placement strongly prefers usable public/shared/work frontage that touches that route and also owns exterior facade.

The resulting `circulationFrontage` record is intentionally program-neutral. It says that a real rectangular bay is structurally suited to a storefront, gallery, lobby, counter, workshop threshold or similar public-facing use. Actual program selection remains deferred to the program-architecture pass; 21U establishes the architecture that lets a shop on floor 6 be more natural than an irrelevant shop on floor 0 when floor 6 is the local street.

### Doors get architectural placement authority

Interior doors are no longer chosen by a stable hash from every topologically valid shared-wall cell. Candidate openings are scored for useful wall return and directness between space centroids, with deterministic noise only as a tie-breaker. Narrow shared walls can still force an edge condition, but ordinary walls prefer an actual architectural return rather than routinely placing doors almost in corners.

### 21U regression expectations

- near-city repeated private rooms are single rectangles with zero neck cells in the residential population fixture;
- every repeated occupancy remains directly served by its hallway;
- elevated public city-exchange floors can produce route-facing public envelopes with real exterior frontage;
- private rooms are destination-only and cannot silently become city through-routes;
- service/support territory, not bedrooms, absorbs unavoidable irregular compound leftovers;
- Building Plan authority, 21R transfer-serving towers, 21S route composition, 21T route-driven massing, cavern circulation and hanging-city unified reachability remain intact;
- far architectural inversion remains free to relax rectangle-first planning.

## Cut 21V — Program Architecture

21V separates **what a building is for** from **what broad morphology it uses**. A fire station and an auto shop may both inhabit a clear-span/service-bay morphology, but they no longer collapse into the same semantic room recipe. Program authority now supplies operational zones, traversal regimes, frontage priorities, service spines, identity fixtures and explicit flow sequences that the 21U Building Plan must physically realize.

### Generic family is not a fake tenant

Generic physical-use families no longer silently masquerade as specific programs such as `motel_room`, `library`, `electronics_repair` or `server_room`. When the district has not selected a specific operational program, the program stays generic (`generic_residential`, `generic_mercantile`, `generic_industrial`, and so on). Specific program architecture is introduced only when a specific program was actually selected.

This preserves the distinction:

```text
MORPHOLOGY = broad architectural body / spatial grammar
PROGRAM    = operational purpose / flow / permissions / service logic
```

The same morphology may therefore support multiple programs without erasing how those programs function.

### Operational flows affect real placement

`world/architecture/program-architecture.js` publishes reusable zone and flow contracts for residential, lodging, retail, food service, workshop/repair, fire response, clinic, court/police, laboratory, warehouse/server, office/archive and utility programs.

Flow sequence is not decorative metadata. Spaces that participate in an operational route receive earlier geometric claim on the corridor/frontage edges they need. A support room may not win a critical shared boundary merely because its lexical key sorts first. Non-flow rooms remain ordinary program/support territory and do not accidentally acquire maximum route priority through null-number coercion.

Examples include:

```text
fire station:
public/admin -> living/dayroom -> response spine -> apparatus bay -> apron

clinic:
waiting -> reception -> patient corridor -> exam / nurse -> clean + soiled service

warehouse:
receiving -> staging -> storage -> pick/pack -> shipping
```

Building Plan diagnostics publish direct operational transition coverage and service/frontage counts so these relationships can be population-tested rather than inferred from labels.

### Service spines are architecture

Programs can mark real service-spine zones. The planner biases those rooms toward the persistent core and deeper/interior territory while preserving their required operational adjacencies. Storage, utilities, clean/dirty support, parts, loading support and similar rooms are therefore allowed to organize the back of the building instead of being scattered as equal-priority decorative rooms.

This service logic remains subordinate to physical reachability and human-scale minimums; it does not create a second circulation system outside Building Plan authority.

### Public frontage follows the city street

21U introduced program-neutral `circulationFrontage`. 21V consumes it.

Specific public-facing programs now prefer route-served frontage on the **actual public circulation floor**, including elevated sky-street/gallery levels. A shop, dining room, customer counter, workshop frontage or lobby can therefore become architecturally primary on floor 3, 6 or 9 when that is where the city street actually runs.

The promoted Building Plan produces `jweb.program-facade-frontage.v1` directives. The fast facade layer uses those directives to create broad route-facing commercial/public frontage while preserving the real city-exchange portal as the only authoritative walk-through opening.

Adjacent storefront glazing receives a safe sill and is placed outside the protected portal interval. If the facade is too narrow for both a portal and separate glazing, the portal itself receives the public frontage treatment rather than overlapping apertures or inventing another door.

### Dwelling is an envelope, not one terminal room

Apartment programs now treat each dwelling as a rectangular unit envelope with an internal five-zone plan:

```text
common corridor
    -> unit entry band
    -> kitchen + bathroom wet/service band
    -> living/dining + bedroom deeper zone
```

The entry band spans the common-circulation side of the unit so the apartment door cannot randomly open straight into a bathroom or bedroom. The nested room graph has explicit adjacency, and Building Plan promotion emits the corresponding internal unit walls and door gaps.

The outer unit remains `PRIVATE_DESTINATION_ONLY`; its internal rooms do not become shortcuts for the city circulation graph.

### Program semantics propagate downstream

Promoted topology spaces now carry operational role, operational flow order, frontage priority, service-spine status, functional fixture and nested-unit information. Semantic frontage binding and enrichment can therefore distinguish a sales floor, apparatus bay, repair bay, customer counter or service zone without re-guessing purpose from generic room names.

This is groundwork for 21W's much richer architectural family expression; 21V establishes where and why those physical families belong.

### 21V regression expectations

- specific programs retain distinct operational flows even when they share a morphology;
- generic families remain generic when no tenant/program has actually been chosen;
- a broad specific-program population remains human-scale, reachable and mostly directly realizes defined operational transitions;
- route-served public programs create actual elevated circulation frontage rather than defaulting to floor 0;
- facade frontage never overlaps or replaces the authoritative city-exchange opening;
- apartment envelopes produce connected entry / wet-service / living-sleeping subdivisions with real internal walls and doors;
- near-city private rooms remain strict rectangles with zero neck cells;
- 21R transfer authority, 21S route composition, 21T route-driven section, 21U believable plans, cavern fallbacks and unified hanging/upright circulation remain green;
- canonical stair and catwalk traversal physics remain unchanged.

## Cut 21W — Architectural Family Explosion

21W makes the architecture visibly express the circulation, program and load-bearing decisions established by 21R–21V. It does **not** replace any proven walking kernel. Canonical stair flights/ramps/treads/headroom, canonical bridge/catwalk slabs, Building Plan circulation, and world-circulation verification remain the traversal authorities. The new families are structural/visual wrappers around those facts.

### Named stair architecture around one proven walk

`world/architectural-family-system.js` introduces six recognizable stair-expression families:

- `industrial-fire-escape`
- `residential-enclosed`
- `civic-monumental`
- `scaffold-service`
- `utility-rack`
- `brutalist-mass`

The selected family responds to 21V program authority, field polarity and the route's already-resolved width. The wrapper can add external stringers, landing support slabs, braced or suspended load paths, weather canopies and cross-bracing. These parts remain outside the canonical clear stair path. A bulkier route therefore reads as both a **wider real path** (21S/21T authority) and a correspondingly heavier structural object rather than as ordinary-width stairs hidden inside oversized decoration.

Ground-biased families generally prop/bracket from below. Hanging/utility families can suspend from above. Neither mode creates another ramp, landing or semantic connector.

### Gallery and bridge families are structural languages, not traversal types

Long hanging thoroughfares retain the 21T morphology: they spend most of their length alongside/against building mass, can wrap corners, may peel away for bounded unsupported runs, and leave actual exposed crossing intervals for bridge/catwalk authority.

Facade galleries now carry named structural families including:

- `suspended-utility-rack`
- `hanging-truss-gallery`
- `ramshackle-market-walk`
- `braced-industrial-gallery`
- `concrete-service-veranda`

Skybridge visual structure expands with `box-girder`, `suspension-hanger` and `ramshackle-brace` in addition to the existing guarded, beam, gallery, truss and arch families.

All family members consume the already-resolved route width/span. They may add deep girders, upper racks, hanger structure, underslung structure and deliberately irregular bracing, but the canonical transport slab remains the only walking surface.

Intersection clearances remain authoritative. Rails, posts, braces and other `junctionYield` structure are carved where walkable surfaces join; useful non-obstructing under-deck structure is retained. A visual family is never allowed to turn a legitimate street intersection into a cage.

### Program-scale architecture follows 21V operational truth

21V program architecture now drives large-form exterior expression rather than only room semantics. Ten reusable macro languages cover domestic access stacks, market/public frontage frames, food-service exhaust frames, workshop/service frames, industrial bay megastructure, civic and secure core frames, laboratory/utility frames, warehouse loading frames and data/utility megastructure.

Depending on program authority, buildings can gain architecture such as:

- apparatus/loading bay piers and headers;
- deep civic entry frames and buttresses;
- route-level public canopies;
- domestic service piers/weather bands;
- exhaust/service risers;
- utility pipe racks and major service stacks;
- loading canopies and broad industrial bay frames.

These systems derive from the existing Building Plan, footprint and circulation-frontage records. They never add a fake traversable floor. Generic physical-use buildings use broad compatible structural language without inventing a specific tenant.

### Public route frontage remains the urban address

The elevated frontage principle from 21U/21V survives architectural expression. When the actual public street is a sky gallery, program-scale frames/canopies reinforce that route-served facade and floor. The architecture therefore helps the city read as vertically inhabited: commercial/public frontage can become primary several floors above literal ground because that is where pedestrian throughput actually occurs.

The authoritative city-exchange portal remains the walk-through opening. Storefront/public expression stays adjacent to it and must yield to protected openings and junction clearances.

### 21W regression expectations

- all six stair-expression families preserve `canonical-stair-kernel-unchanged` traversal authority;
- bridge/gallery expression preserves `canonical-transport-slab-unchanged` traversal authority;
- generated hanging circulation receives real named stair, macro, bridge and gallery families without adding semantic shortcuts;
- gallery family decoration yields at real surface intersections;
- bulk remains coupled to the actual clear path width rather than decoration alone;
- 21U rectangle-first rooms and 21V operational/frontage behavior remain intact;
- 21T route-driven massing and long-throughfare morphology remain intact;
- unified generated egress and hanging-city parity remain single connected components with zero unreachable spaces/transport nodes;
- the older large scaffold soak may remain expensive, but its canonical route-plan/facade authority contracts and representative runtime integration must remain green.

The intended architectural hierarchy is now:

```text
proven walk / route authority
        +
route importance and real width
        +
program / operational truth
        +
named structural family
        =
recognizable large-form architecture
```

This is the point where skeleton-mode geometry should increasingly communicate the city before micro-enrichment is needed. 21X can therefore evaluate detail systems against stronger architectural silhouettes and remove decoration that is no longer carrying useful information.

## Cut 21X — Subtraction / Performance Hardening

21X treats the 21W macro architecture as the default visual carrier and removes old first-paint detail incentives that were useful when buildings were less expressive. The goal is not a low-detail city; it is a city whose structure, route hierarchy, program frontage and named architectural families remain legible before optional garnish is restored.

### Lean browser baseline

The browser `skeleton` profile keeps macro signage and spectacle but moves the following lanes out of default first paint:

- plaza clutter;
- moderate props;
- sign-density stress;
- deferred facade micro-detail such as graffiti, secondary pipes/awnings/flyers/ivy/security/service hardware;
- street fixtures, roof clutter and cosmetic cable work.

The normal baseline keeps at most one primary identity sign per building. Full mode and explicit query/profile opt-ins retain the older detail systems for comparison, and progressive exterior deepening can restore selected high-value facade detail after READY without changing traversal/collision authority.

A deterministic representative fixture drops from 87 refinement tasks to 18, from 66 signs to 11, and from 79 realized detail objects to 16 while retaining 21W program-scale architecture, named stair expression and bridge expression. In the same container run, total build time fell from roughly 11.3s to 8.4s and refinement time from roughly 98ms to 32ms. These are fixture measurements, not universal browser timing guarantees.

### Tests reward architectural identity, not raw clutter count

Authored rooftop/plaza scene regressions no longer require arbitrary minimums such as twelve parts per place or several micro-parts per identity. They now protect the things subtraction must not erase:

- deterministic place identity and variant behavior;
- route ownership and footprint containment;
- at least one visible identity payload;
- paint/emissive/physical cues where required by the scene type;
- clear route crosses, spokes, portals and junctions;
- unchanged world-circulation reachability.

This leaves room to simplify a scene when a single structural or identity element communicates more than a pile of small props.

### Progressive detail remains optional capability

Subtraction does not delete the detail system. Explicit progressive exterior enrichment still plans and publishes eligible facade detail after the baseline handoff while preserving the exact physics/circulation topology. Cosmetic candidates that cannot prove a valid placement simply fail closed instead of forcing a clutter lane back into baseline generation.

Street fixtures are no longer a required hanging-city parity invariant. High-value facade identity/detail such as signs, pipes, awnings and service hardware remains available through explicit progressive enrichment.

### Runtime terminology cleanup

Where it was only explanatory prose, live comments/diagnostics now use concrete terms such as planner input, graph data, program record, structural owner and design motif instead of `source of truth`, `semantic truth` or `design ideology`. Compatibility-sensitive module names, schemas and historical checkpoint/CODELORE material are deliberately not renamed in this cut.

### 21X regression expectations

- skeleton first paint keeps optional clutter/detail lanes off by default;
- full/explicit detail modes remain available;
- progressive exterior detail can return without changing physics or circulation counts;
- 21W macro/stair/bridge expression survives subtraction;
- 21U rectangle-first rooms and 21V operational programs/frontage remain intact;
- 21R–21T transfer/route/massing behavior remains intact;
- generated egress and hanging-city parity remain one connected component with zero unreachable spaces/transport nodes;
- authored-place tests protect identity and route clearance instead of minimum object density;
- pre-existing regex/audit debt is differential-gated rather than silently rewritten into this performance cut.

## Cut 21Z — District Arterials + Material Handwriting Integration

21Z extends the route hierarchy established in 21S/21T beyond one local building cluster. A major hanging route can now carry one deterministic **district arterial identity** across a three-chunk macrocell. Local route composition remains responsible for the actual buildings and crossings inside each chunk; the district record supplies shared intent so those local decisions can participate in one longer piece of infrastructure.

This does not create an abstract path that tunnels through mass. Catwalks and bridges remain exterior. Buildings participate only through the already-proven city-exchange / PUBLIC_THROUGH transfer system, and every exposed chunk-boundary stitch remains a short canonical exterior seam.

### Shared district route intent

`world/district-route-continuity.js` publishes a deterministic district route record with:

- one stable `districtRouteId` across the participating three-chunk run;
- an x/z route axis and shared district centerline;
- a common preferred structural band for hanging circulation;
- district entry / interior / exit roles;
- route strength and corridor width intent.

The city route composer uses that record as a preference, not an unconditional override. Candidate paths are rewarded for running along the shared centerline, spanning useful chunk territory and reaching the correct district boundaries. A local route may still branch away, and non-participating chunks retain the normal 21S/21T route logic.

Route-driven massing consumes the same district identity before final section reconciliation. Towers on the arterial can therefore become collectors or transfer-serving segments because the city needs them, instead of receiving a district label only after their massing has already been fixed.

### Long supported runs, short exposed seams

The morphology remains intentionally asymmetric:

```text
building-supported gallery / sky street
        ===========================
                                  \
                                   short exterior catwalk/seam
                                                        \
                                            ==========================
                                            next supported route run
```

Major galleries can run the length of a building compound, wrap corners and continue across multiple participating buildings. They are encouraged to spend most of their length alongside/supporting building mass. They may peel away where the route requires it, but long unsupported point-to-point slabs are not promoted into district streets.

At a loaded chunk boundary, matching district gallery mouths outrank unrelated nearby roof mouths. The boundary stitch itself remains catwalk-scale; the district route does **not** make the seam deck as wide as the long gallery. If no compatible district mouth exists, the established clear-roof seam fallback remains valid rather than deleting an otherwise legitimate cross-chunk connection.

### District participation propagates into buildings

A route-driven building now carries the district arterial id, axis and role into district/building context. This lets frontage, program and architectural-expression systems recognize that the building sits on an actual long-throughput route rather than merely having a coincidental bridge nearby.

The existing 21U/21V frontage rule remains authoritative: public-facing programs may prefer the real circulation floor, including elevated sky-street levels. 21Z does not invent storefronts or program tenants merely because a district route passes nearby.

### 21Y material handwriting is consumed, not replaced

The 21Y material-handwriting module remains the visual material policy. 21Z does not introduce a competing palette system and does not change `world/architecture/material-handwriting.js`.

Instead, route/gallery/bridge planners pass structurally meaningful context into the existing handwriting interface:

- architectural family;
- ground vs ceiling field;
- real route-width / structural bulk;
- compatible host program macro family where available.

Facade-gallery and skybridge wrapper geometry therefore receives the same restrained family palette, hanging-field shift and bulk response already used by 21Y stair and program-macro architecture. When two sides of a cross-chunk district seam agree on a material family, the short seam inherits that family so the arterial does not visually reset at the chunk boundary.

This makes district continuity readable through **structure + material character**, rather than reintroducing the sign/clutter density removed by 21X.

### 21Z regression expectations

- one deterministic three-chunk district run shares route id, axis, centerline and preferred band;
- local route composition prefers the district centerline when a useful participating path exists without turning the entire connected component into one arterial;
- route-driven massing receives district participation before bridge elevation is finalized;
- matching district facade galleries outrank an unrelated closer roof mouth at a chunk boundary;
- short cross-chunk decks remain catwalk-scale and canonical;
- clear-roof seam eligibility remains backward-compatible even before post-commit reachability flags are republished;
- facade galleries require proven reachability before they can own a cross-chunk mouth;
- gallery and bridge wrapper geometry uses the existing 21Y material-handwriting function without changing its palette policy;
- 21R transfer-serving towers, 21T long-gallery/junction rules, 21U believable plans, 21V program frontage, 21W expression families and 21X lean first paint remain intact;
- generated egress, hanging-city parity and cavern circulation remain connected with zero unreachable required spaces/transport nodes;
- canonical stair kernels, Building Plan paths, bridge/catwalk slabs and cross-chunk seam decks remain the only traversal/collision authorities.
