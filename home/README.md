# Homepage world

The homepage (`/`) is an island, 60 km tip to tip, baked as one solid volume
and drawn as its surface mesh: a hand drawing grown into a landscape by simulation (uplift, erosion, soil,
water). No randomness: the same inputs always bake to the same island.
**Vision, principles and roadmap: `home/ISLAND.md` (read it first).**
(2026-12-05: the volcano is to be built, ISLAND.md step 10; the drawing
becomes only a seed. The pipeline below describes the uplift model until
construction lands.)
(The old city and its tools were removed from `main` on 2026-12-08; they
remain in the history before that commit.)

## Setup and paths

- Python 3.11+ with `pip install -r tools/island/requirements.txt`; Node 18+
  for the local server (`node tools/island/serve.mjs`, then
  http://127.0.0.1:8123/) and `diag/shoot.mjs` (headless Chrome: `$CHROME`
  if it isn't in the usual place).
- `tools/island/out/` (ignored): the bake's outputs; on a machine with a
  separate data disk it can be a link to the kept bake there.
- `$ISLAND_WORK` (default `tools/island/work/`, ignored): scratch for labs
  and experiments. The docs and the lab ledger write it as `$WORK`, and the
  kept bakes and datasets on the bake machine as `$KEEP`; neither is in
  the repository.

## Pipeline

1. `tools/island/source/island-drawing.png` — the drawing (colours = biomes).
2. `tools/island/bake-heightmap.py` (+ `erode.py`, `hydro.py`, `geology.py`; needs numpy, scipy, scikit-image,
   Pillow, numba) with `tools/island/island.json`
   (all settings) → `tools/island/out/`: height, lake water surface, three-biome
   blend, river courses, preview. Shores are shaped by a smooth distance to the
   water's edge, so coasts and lake shores are curves, not grid steps. The land
   is weathered by rain (with a rain shadow), rivers, soil creep, slumping and
   wind, over a 3D geology (`geology.py`: hard crystalline cores under the
   mountains, a volcanic pile elsewhere: formations of lava flows and ash
   lying along the old volcano's surface, single flows with rubbly tops and
   bases, dikes; irregular, segmented joint sets through all of it, all from a fixed hash, no sine waves; carried up by
   uplift so erosion exhumes deeper rock) and a loose layer over it of two
   materials, fines (soil weathered in place) and coarse (blocks and gravel
   from cliffs and river beds), moved by creep, slumping, shallow landslides
   and debris flows (fans) and rivers (gravel settles first, sand goes on to
   the sea: `sediment.npz`), over saprolite (rock rotted in place, deep on
   gentle wet ground).
   The landscape is grown: it starts low and is uplifted toward the drawing's
   broad heights while erosion works on it, coarse to fine (120/60/30 m).
   Rivers are wherever enough rain drains. Lakes are found anew every step:
   water stands in the hollows the flow fills to their spill point, drops
   its load there (deltas fill lakes) while the outlet is cut down like any
   channel; what stands at the end is the island's lakes (drawn lakes no
   longer dig bowls unless `lakesFromDrawing`). See the script headers for every
   step. `tools/island/compare-topo.py` measures slope/relief against a real
   elevation grid (a measuring tool; no longer a target). The bake also writes a moisture map:
   rain, the topographic wetness index (where runoff gathers in hollows and
   gullies), and a riparian band along rivers and lakes. The sea is ground
   too (`seafloor`): the drawn sea starts as the volcano's submarine flank
   and the evolution works it like the land; the coast is wherever the
   ground ends up above sea level (deltas build out, cliffs retreat). Waves
   (exposure from the fetch, fading below a wave base) cut cliffs and
   platforms, stir mud up to settle in quiet water, and carry sand and
   gravel ashore up to the run-up (beaches); the bed creeps downslope
   (shelves, delta fronts). Wind-blown dunes off the dry beaches
   (`shore.py`). Rivers wear back the outer banks of their bends
   (`lateral`), widening valleys into floors, and meander on gentle floodplains (`meander.py`:
   centreline migration by curvature; cut-off loops are oxbow lakes). Plants act inside
   the evolution (`vegetation`: root strength, slower creep and wash). One clock
   drives what forms at waterlines and with age (`timeline.py`, tests in `tests/`):
   the waves' work at every waterline of the run (`history.npz`), reef, the layer
   stack (limestone, lava, duricrust, beachrock, eolianite), karst, beach sand by
   source, volcanism moving south with subsidence (PHENOMENA "The timeline"). Last, the water
   table (`groundwater.py` → `groundwater.npz`: depth to it, seepage,
   recharge), from rain, evaporation and how easily each material passes
   water.
3. `tools/island/bake-volume.py` (+ `volume.py`) → `out/ground.bin` and
   `out/ground-state.npz`: the island as one solid. The rock weathers back
   everywhere (under soil too; rotted saprolite as weak rock) at a speed set
   by its 3D hardness (soft beds cut back under hard ones, joints
   followed in, hard rock proud: cliffs, ledges, overhangs, outcrops), never
   below the base level (the surface of the channel or water its ground
   drains into, its water spreading to every lower neighbour: no rock fins carrying rivers, no chasms beside lakes);
   rock that can't span its overhang falls; the rock's mean top is moved
   onto the 2D bedrock surface (the 2D bake decides how much rock is gone,
   the volume its form);
   lava tubes (`tubes.py`: along the old lava flows' paths, kept near
   where erosion opened them) are voids in the rock before it weathers;
   then the loose material (the 2D bake's soil and blocks, the weathered
   rock where the ground is gentle enough to hold it, what steep ground
   sheds (scree), and the fallen rock) is poured on the weathered rock and
   settles at its angle of repose: into hollows and fissures, off cliffs,
   carried away where it reaches water (the rock is cached, so
   `--loose-only` redoes just this); the surface is extracted (surface
   nets, 4 m voxels, in chunks, in parallel) and simplified so every
   triangle counts (quadric edge collapse, merged up to one mesh), coloured
   per vertex; plus lakes and river ribbons. `ground-state.npz` is the
   ground at every mesh vertex (loose depth, coarse depth, bare rock), the
   one answer the colours and the ecology both read.
4. `tools/island/bake-ecology.py` (+ `ecology.py`, settings
   `tools/island/ecology.json`) → `out/ecology/`: what grows where,
   simulated from the landform's outputs in minutes (`--cell 30` for a
   quicker coarse run). Climate (temperature, rain, a trade-wind cloud belt
   with fog drip, sun on slopes, evaporation, salt spray, wind), water
   (drainage, wetness, height above the nearest stream, the soil's water
   store, yearly water balance, summer drought, flooding), ground (bare
   rock, coarse share, slope, slides), then 16 plant types (laurel forest,
   tree heath, Canary pine, warm woodland, palm, willow; spurge, salt scrub,
   rockrose, broom; grass, herbs, ferns, reeds, moss, lichen) competing in
   three layers for light. Then in 3D, on the volume's surface mesh
   (`surface.py`): sky and sun seen from every vertex (a horizon march over
   the top surface: sky-view, terrain shadow at the bake's sun, sun through
   the year), and the plant rules run again per vertex with that light, the
   vertex's own height and slope and its ground (`ground-state.npz`), so cliffs, overhangs and shaded
   gullies get their own plants (`surface.bin`, `light.npz`; settings
   `lighting`, `surface` in `ecology.json`). Previews: `view.png`,
   `fields.png`, `covers.png`, `zonation.png`, `metrics.json`.
5. `tools/island/build-tiles.py` → `assets/island/`: `ground.bin.gz`,
   manifest, `rivers.json`, `sea.png` (where the sea is), `sea-depth.png` (the sea floor's depth, 60 m), full-resolution data tiles of the 2D maps
   (biomes, moisture, soil, water, and the ecology's plant layers: type,
   cover, height per layer) for what grows near the player, and
   island-wide plant images at 30 m (`eco-color.png` the plants from above,
   `eco-cover.png` cover and stand height, `eco-trees.png` the tree layer's
   colour and dominant type, `eco-shrubs.png` the shrub layer's cover,
   height and type, `eco-ground.png` the same for the ground layer) for the forest, shrubs and ground plants drawn on the GPU; `surface.bin.gz` (plants, tree cover, sky and sun
   per ground-mesh vertex) and the sun's direction (`manifest.lighting`).
   Channels are named in the manifest.

```
python tools/island/bake-heightmap.py && python tools/island/bake-volume.py && python tools/island/check.py && python tools/island/bake-ecology.py && python tools/island/build-tiles.py
```

- `tools/island/check.py` — metrics, invariants and `out/relief.png` for a bake
  (settings: `checks` in `island.json`).
- Every bake script runs itself at below-normal priority with line-buffered
  logs (`procutil.background()`; `ISLAND_PRIORITY=normal` to skip), so it
  can use every core (`bake-volume` defaults to all of them) without
  hanging the terminal, and `out/*.log` shows progress while it runs.
- `bake-heightmap.py --quick` (skip the finest level, → `out/quick`),
  `--set key=json` (one-bake override); `tools/island/experiment.py` bakes
  variants in parallel into `out/exp/` and tabulates their metrics.

## Runtime

- `main.js` — renderer, sky, the sea (a nearly clear surface reflecting
  the sky at grazing angles, drawn only where the bake's sea mask says sea,
  `sea.png`; the ground under it is drawn through its water by terrain.js,
  in linear light: `seaAbsorb`, `seaScatter`; lakes take the same surface,
  their bed's depth read from a top-down map of the lake meshes; past the meshed ground, which stops
  at -30 m, the sea floor at its true depth from `sea-depth.png`, through the same water), spawn (lookout by the lake with an
  island), frame loop. `window.__world` exposes the pieces for debugging.
- `terrain.js` — draws the baked island: loads `ground.bin.gz` once (the
  volume's surface in ~2 km pieces, lakes, rivers) and draws it as baked
  (vertex colours, decoded from sRGB; bare rock flat-faced). Collision for
  the pieces near the player; the height under a point from the mesh (the
  top of any overhang); data tiles near the player for what grows
  (`groundAt`, with the ecology's plant layers); the island-wide plant
  images (`ecoAt`); the 3D surface's plants and baked light per vertex
  (`surfaceAt`; terrain shadows dim the sun, what hides the sky dims the
  sky's light). The plants seen from above colour the ground wherever
  they grow (not on bare rock), with crown-sized light and shade under tree
  cover that fades to its mean with distance: the forest reads from any
  distance at no polygon cost. Tunables in `TERRAIN_DEFAULTS`; the ground's
  own colours are bake settings (`ground` in `island.json`).
- `forest.js` — trees and shrubs, all placed and drawn on the GPU (no CPU
  work per frame). At load the baked ground is drawn once from straight
  above into a height and a tree-cover/light texture (the top view; its
  alpha marks dry land, water meshes also drawn as lines so rivers narrower
  than a texel count: no plant stands in water). Crowns stand on rings of
  candidate spots around the viewer (spacing doubling per ring, out to the
  island's edge), present by tree cover, sized by stand height and type.
  Level of detail falls off per plant, not per ring: within `nearMeters` a
  crown is a tree (the trunk is the first branch, forking low or high into
  limbs and branches, two crossed triangles each; leaf tufts, one triangle
  each in three drawn styles, at the branch tips) whose tufts drop to fewer
  and larger ones as it shrinks on screen (`lod`: 'drop' or 'merge',
  `lodPx`); then one triangle per tree (a card drawing its limb clumps);
  then one per group of four (each ring's card draws its four members of
  the ring inside). A group and its members swap at one hashed distance
  per group (never both, never neither). Past `groundRings` a card stands
  for a patch of forest down to the ground. Leaf detail is drawn only once
  it is `leafPx` wide on screen (finer would dither). Shrubs (the ecology's
  shrub layer) are the same make near the viewer, then one tuft each out
  to `shrubs.farMeters`. The crowns' shadows fall on the ground where the
  ray from the crown meets it (terrain.js `addGroundShading`, the same
  `crownAt()` as the crowns). Tunables in `FOREST_DEFAULTS`; the shared
  uniforms are on `__world.forest.uniforms` for tuning from the console.
- `vegetation.js` + `scatter.js` — CPU-placed plant layers in chunks (none
  configured now; kept for layers the GPU path doesn't cover). The ground
  layer (grass, ferns, moss, ...) shows only in the ground's colour.
- `player.js` — box body: mouse-look, WASD, Shift sprint, jump, F to fly.
- `collision.js` — generic box-vs-triangle collision over any mesh.

## Keys

click = capture mouse · WASD = walk · Shift = sprint · Space = jump ·
F = fly (Space up, Shift down, P = fast flight on/off) · T = back to spawn


## The browser's base layer and its budget (2026-12-18)

The page is drawn in layers of cost. The **base** is always on and bounded; everything else is
added only while frames are to spare (`home/budget.js`).

- **Ground in levels of detail** (`home/ground.js`, built by `tools/island/build-lod.py` from the
  packaged ground, settings `tools/island/lod.json`, output `assets/island/lod/`). Level 0 is the
  baked mesh unchanged; levels 1-3 are it simplified again with the bake's own simplifier
  (1, 2, 4 m); levels 4-6 (8, 16, 32 m) start from the ground seen from straight above, because
  the baked mesh has ~126 km of open seams (spliced caves and contacts) whose points the
  simplifier must hold: it cannot go below ~0.45 M triangles. Each level is cut on planes into
  square cells (1024 m x 2^level) with skirts. A frame draws, per cell, the coarsest level whose
  tolerance is under `pixelError` pixels, and never more than `maxTriangles` (300 k) of ground.
  Only what is near is downloaded at full detail (first picture ~3 s; it was the whole 210 MB).
  `ground.bin.gz` parts, `surface.bin.gz`, `paint.bin.gz` are now the builder's input only: the
  page no longer reads them. Run `python build-lod.py` after `build-tiles.py`.
- **No frame waits**: files unpack off the main thread, a cell's arrays are views on the file,
  buffers reach the GPU a little per frame before first use, programs compile in the background,
  collision takes the ground in 64 m squares (the 600 ms hitch on entering a 4 km piece is gone).
- **Quality levels** (`budget.js`, `?quality=0..4`, `?stats`): base (ground + canopy skin from
  120 m, light shading) -> full picture -> crowns (2 rings) -> trees and shrubs -> crown shadows.
  The governor steps down on slow frames and tries up again after a quiet while.
- **Pixel size** (key X, `?pixel=N`): the picture in N x N screen pixels, sharp-edged.
- **Measuring**: `node tools/island/diag/perf.mjs [--soft] [--query "?quality=0"] [--still]`
  (frame time per view, per part, turning, flying; `--soft` is software rendering).

Limits to know: the forest's top view is drawn from level 2 (tree cover there is a mean over
wider triangles: a few crowns stray onto bare ground beside woods); far levels carry colour per
point, so fine rock banding beyond ~3 km is softer than the full mesh showed; the canopy skin's
stand-edge walls are only as fine as the far level's triangles; under software rendering the
base is ~15 fps at 960 x 540 near the ground (shading, not triangles): pixel size is the lever.

## Rivers in the page (2026-12-19)

A river is a ribbon of water along its course (`rivers.json`: x, z, surface, half width), in
`lod/water.bin.gz`, drawn by `terrain.js`. Two things were wrong and are mended:

- **The water lay under the ground in places.** The bake lays the ribbon on the 2D height map's
  carved channel; the page draws the volume's mesh, which stood above the water across the whole
  channel on 80 of full-g3's 530 km (mostly at steep steps; measure: `diag/rivercheck.py`).
  `tools/island/riverdrape.py` (run by `build-lod.py`; alone it writes `water.bin.gz` again) lays
  the water on the packaged ground: the course's surface, or 0.3 m over the lowest ground across
  the channel where that is higher, and never lower than the water downstream (it stands behind a
  sill). The ribbon is flat across: banks and bars show through it. Where the bed is more than
  4 m over the course's surface (20 km: the two bakes disagree by more than a sill) the water is
  left under the ground and counted. Settings: `lod.json` `rivers`. **This is a mend in the
  packaging; the cause is the bake's** (the volume's ground and the 2D channel should agree).
- **Far off the ground swallowed it.** Simplified ground (tolerance up to `pixelError` pixels)
  stood over water lying 1-3 m above its bed. The ribbon is drawn higher by 1.5 times the
  tolerance the ground may have at its distance (`terrain.js` `riverFarLift`; nothing near).

- **Trees stood in the rivers.** The forest's top view marked water only where it showed above the
  level-2 ground, which covered it. The water is now marked wherever a water mesh is (`forest.js`
  `renderTopView`).

- **The water was one flat blue with a hard edge.** The ribbon now reaches out to its banks (where
  the ground first stands above the water's level) and carries the ground under each of its
  points (`water.bin` kind 3), so the page knows the depth. `terrain.js` draws the bed through it
  as the sea's bed is drawn (`riverAbsorb`, `riverScatter`), the sky reflected at grazing angles;
  the shallows are clear and the edge is the ground's own. In the middle the depth is no less
  than 0.04 x the course's width (`lod.json` `rivers.depthPerWidth`): the mesh cannot hold a bed
  under the sills it draws, and without it the water vanished over them from the air.

- **Lakes lay under the ground too** (a third of their area; the bake's level stood from 10 m under
  to 3 m over the lip of the basin the drawn ground has there). `riverdrape.lakes`: each basin of
  the packaged ground that one of the bake's lakes touches is a lake at its spill level (18 lakes
  -> 23 basins, 269 ha). A river's ribbon has no depth inside a lake (it is the lake's water).

- **Lakes far off were dry beds** (a bug older than this work): the ground's far and light variants
  were compiled before the lake map was drawn and never got it, so past ~2.6 km, and at the light
  quality, a lake's bed had no water over it. The map's values are now set in place (`terrain.js`).
- **River edges with no bank** (31 km: a low side, a flat) thin out to nothing instead of ending
  in a hard line.
- **Falls.** The bake's 518 falls (`assets/island-hydro/falls2.json`, from the office: lip and
  foot on the 30 m grid) are found on the packaged ground by `riverdrape.falls`: the steepest
  stretch of the notch near the lip-to-foot line. 381 are drawn (66 share a face with a larger
  one; 71 have no face on this ground that drops 0.4 of the model's drop), drops p50 48 m.
  `water.bin` kinds 4 and 5 carry the paths; `terrain.js` draws each as a ribbon of white water
  facing the eye, as wide as the lips model's stream (1 m for most: 0.4 km2 of drainage), never
  under 1.2 pixels (it fades instead), its streaks falling as water does. Limits: the found
  stretch is often longer than the model's drop (the whole cliff, p50 1.08 x, p90 2.8 x); no
  stream is drawn above or below a fall unless a river is there (25 of 518 are on a river); no
  pool, no spray cloud, no sound; falls are not marked wet in the forest's top view.

Hydrology of full-g3, from the office (2026-12-19; data on branch `island-hydro-data`,
`assets/island-hydro/`: `falls.json`, `watertable.png`, `seeps.png`): the rivers are surface
runoff over a deep water table, not fed by it. Depth to the table over land p50 346 m; it seeps
out on 0.08 % of the land; it lies more than 2 m under the river on 95 % of the rivers' length;
2 of 174 river heads are within 150 m of a seep. Perched water (what feeds real island streams
above the basal lens) is off in the bake (`groundwater.perched`). The 20 km of river left under
the ground are rock of the volume standing where the 2D model cut the channel (three of four
points looked at are in the densest dikes), nothing to do with the water table. 518 falls are in
the bake (`falls.npy`: drops p50 40 m, max 352 m), none drawn yet.

Not done: white water on steep river reaches; from under the surface the water is only its underside; the
river's colour is drawn by one opacity over an assumed bed colour (`riverBed`), not the bed's own;
the ribbon
is 140 k triangles (was 70 k), not measured on the base (no graphics card) level.
