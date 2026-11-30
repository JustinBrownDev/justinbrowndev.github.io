# The island — vision, principles, how it's made, what's next

This is the design document for the homepage world (`/`). Read it before
changing anything under `home/`, `tools/island/` or `assets/island/`.
`home/README.md` is the short technical map; this file is the why.

## Vision

One island, the same every time, that you can walk, sprint and fly across.
It started as a phone drawing (`tools/island/source/island-drawing.png`) and
is grown into a landscape by simulation.

- **Extreme variety of scenery, but locally true to expectation.** Every
  place should look like somewhere real; the island as a whole can hold far
  more kinds of place than a real island its size would.
- **Broad structures follow real-world patterns and cause and effect**:
  uplift and erosion make the mountains, rain shadows make the dry side,
  water gathers where it would, soil collects where it would wash, rock
  shows where soil can't stay. **But facts don't get in the way of a good
  story**: when the dramatic version and the strictly typical version
  disagree, pick drama that still makes physical sense.
- **Reference: the Canary Islands** (and Madeira, Réunion): dramatic,
  steep, deeply gullied volcanic and uplifted islands; flatter lowlands and
  coastal shelves between them. (An earlier calibration against the
  Carbondale, Illinois 3DEP elevation grid was used to sanity-check slope and
  relief numbers; it is **no longer the target**. `tools/island/compare-topo.py`
  remains as a measuring tool.)
- **Scale**: currently about 820 km² of land, 60 km tip to tip, peaks about
  2.7 km (Madeira / La Palma scale). The plan is to scale up roughly 2× in
  length (Tenerife / Mallorca scale, peaks raised to ~3–3.7 km) **once the
  island is right at this size**; iterate here because bakes are 4× cheaper.

## Principles

1. **One world, no randomness.** No seeds, no random numbers. Noise, where
   used, is a fixed function of position (a hash): irregular like nature,
   never periodic (sine waves and regular spacings show up as stripes,
   waves and crosshatches). The same inputs always bake to byte-identical
   outputs (checked).
2. **Simulate rather than place.** The drawing is the starting intent
   (where land is, where it's high, broad climate); the simulation decides
   the actual shape. Wherever a feature can come from a process (rivers,
   soil, exposed rock, cliffs, talus, beaches, caves), it should come from
   the process, not from a placement rule or the drawing. Replace placed
   props with simulated results as the simulation can produce them.
3. **Ground it in real science, then make it look right.** Use the
   established models (stream power, Priority-Flood routing, soil
   production, nonlinear creep, erosion-deposition, orographic rain,
   Whittaker vegetation, …), calibrate by eye against real places, and tune
   for the story.
4. **Every design choice is a setting**, not a constant: bake settings live
   in `tools/island/island.json`; runtime settings in each module's
   `*_DEFAULTS`.
5. **Everything is part of the landscape.** Rock, soil, water and plants
   should agree with each other (water routes around rock, plants need soil,
   rivers sit in their valleys). The long-term goal is that rocks are terrain,
   not props.
6. **Progressive loading.** The island streams as a tile pyramid; nothing
   requires loading the whole island at full detail.

## How the island is made (bake: `tools/island/`)

`python tools/island/bake-heightmap.py && python tools/island/build-tiles.py`
(Python with numpy, scipy, Pillow, numba, scikit-image; the bake is ~11 minutes, tiles a few more.)

**Measuring and tuning** (run these, don't judge only by eye):
- `python tools/island/check.py` (seconds): metrics (relief, slope and local
  relief by height band, each drawn biome's height vs its top, lowland
  flatness, spine saddles between `checks.spine` landmarks, rivers and lakes),
  invariants (river surfaces never rise, widths never shrink, rivers end in
  sea / lake / river, a river-fed lake has an outlet river, same inputs give
  byte-identical outputs), and `out/relief.png` (hillshade, contours, rivers).
- `bake-heightmap.py --quick` skips the finest evolution level (~5 min, close
  to the full bake's numbers) and writes to `out/quick`; `--set key=json`
  overrides a setting for one bake.
- `python tools/island/experiment.py NAME "key=json ..." NAME "..."` bakes
  variants in parallel (quick) into `out/exp/NAME` and tabulates them.

1. **Drawing → intent.** Colours are classified into biomes (sand, sandy
   grass, jungle, forest, dense forest, sparse woods, rocky grassland, rock,
   peak); thin blue strokes are ignored (rivers go where the water goes), thick blue is lake.
   Biome tiers give a broad target height (a Laplace membrane through tier
   boundaries) and fixed noise per biome. Lakes fill to their spill point.
2. **Rain** (`erode.rainfall`): moist air on the prevailing (west) wind,
   orographic rain, rain shadow → wet west, dry east.
3. **Geology** (`erode.hardness`, 3D, fixed in the rock): hard crystalline
   intrusions under the drawn mountains, dipping/folded sedimentary beds
   elsewhere, two vertical joint sets and sheeting joints; joints are weak.
4. **Landscape evolution** (`erode.evolve`), coarse to fine (120 → 60 →
   30 m): the island starts low under a heavy soil blanket and is uplifted
   toward the drawing's broad heights (features wider than
   `erosionAnchorMeters`, 1.5 km; at 4 km narrow ranges like the north ridge
   never rose) while: rain-fed stream-power
   incision (soil first, then rock by hardness); erosion-deposition
   (sediment settles where flow slows); climate-driven weathering (fast where
   wet and warm/low, slow in hard rock); nonlinear soil creep (steep faces go
   bare); slumping (soil at the angle of repose, strong rock near-vertical);
   wind abrasion. Uplift carries the geology, so deep erosion exhumes deep
   rock. Incision must dominate creep for Canary-style barrancos: creep at
   1000 m²/step smoothed away everything under ~2 km; it is now 100.
5. **Rivers** (`erode.rivers`): wherever enough rain drains; widths from
   discharge; carved channels; drawn as smooth ribbons at runtime.
6. **Shores**: coasts and lake shores shaped by smooth signed distance (no
   grid steps). **Moisture** map: rain, topographic wetness index, riparian.
   **Soil** depth map. **Outcrops**: bedrock blocks breaking through thin
   soil (stamped into drainage), to be replaced by simulated rockfall and
   volumetric rock.
7. **Tiles** (`build-tiles.py`): gzipped quadtree pyramid, each coarser level
   filtered from the one below; level-0 tiles carry outcrop lists; manifest
   carries a content `build` id (tiles are fetched with `?b=<build>`).

## Runtime (`home/`)

See `home/README.md`. Terrain streaming with crack-free stitching; ground
colour from soil / rock bands / snow; lakes from the water layer; rivers as
ribbons; near the player the skin (each material its own polygons);
vegetation (temperature, moisture, soil, drawn cover); player with walk / sprint / jump / fly
(F), fast flight toggle (P), back to spawn (T).

## Roadmap (in order)

Grouped into phases; each step is judged by `check.py` numbers as well as
by eye.

**A. Measure first** — done: `check.py`, `--quick`, `--set`, `experiment.py`.

**B. Landform.**
1. **Canary-style drama + continuous east spine** (one step: both are the
   uplift field). Done: incision dominates creep (barrancos); uplift reaches
   ranges ~1.5 km wide (north ridge, central range); a tectonic spine
   (`spine_ridge`: cheapest path through the drawn highlands between the
   `spine` landmarks, crest never below `floorMeters`, hard basement core)
   makes the east side one range, passes ~650–950 m. Peaks now ~2.7 km.
   Open: lowlands and coastal shelves could be flatter (`lowland` in
   check.py: ~43% flatter than 5%); the spine's dry east face is a smooth
   wall (few gullies in the rain shadow).
2. **Rivers and lakes fully simulated.** Lakes done, no dams: they don't
   hold the land during evolution; afterwards (`settle_lakes`) each drawn
   lake digs a smooth bowl on the best gentle, low valley floor near where
   it is drawn (water must gather there: `lakeSiteMinDrainageKm2`), and
   every closed hollow (the bowls, and any the evolution left) fills to its
   spill point, its shoreline the contour where the land rises out of it. A
   lake drawn on a mountainside is no lake: its valley carries a river. The
   evolved land is almost fully drained (as on real young volcanic islands,
   where lakes are rare), so lakes are few, small and low (six, 0.1–0.9 km², all at ~200 m or below).
   Rivers are entirely emergent (the drawn
   strokes are ignored; they had little effect once incision dominated) and
   checked in `check.py`: surfaces only fall downstream, every river reaches
   the sea, a lake or another river, a river-fed lake has an outlet river,
   widths never shrink downstream (~Q^0.5 by construction). Still open:
   check that every major valley carries a river.

**C. Material first, the surface a skin** (decided 2026-11-29; replaces
the earlier "rockfall" and "volumetric" steps, and comes before biomes and
sand). The island is made of material before anything is simulated: rock
(beds, intrusions, joints, and so the blocks between them), and soil on
top. The simulation moves and transforms that material; the surface you see
is a skin over it, built in the browser near the player, each material
with its own kind of polygons (not one smooth surface with props on it).
Boulders, talus and outcrops are blocks of that rock, not placed props.
3. **The rock model** (`geology.py` / `home/geology.js`, one function of
   position in both, checked equal): beds of irregular thickness and
   hardness, irregular folds, joints at jittered spacings broken into
   segments, undulating sheeting joints. No sine waves or regular spacings
   (they read as zebra stripes, waves and crosshatches). Done.
4. **The skin** (`home/skin.js`), first slice done: near the player the
   ground is rebuilt from its material, each with its own polygon character
   (rock: flat-faced blocks meeting in steps, hard beds forward; soil: soft
   lumps; sand: smooth with ripples; snow: drifts). The placed outcrops and
   loose rocks are gone. Next (agreed 2026-11-30): **make this detail
   visible at a distance**: beyond the skin's 300 m the ground falls back to
   the smooth tiles, so the materials' character vanishes. Then: blocks sized
   and bounded by the actual joints and beds, and real 3D rock (walls,
   ledges, overhangs) where it is steep.
5. **Three layers in the simulation, and rockfall.** Bedrock, loose blocks,
   soil. Undercut rock sheds blocks along its joints and bedding; they run
   down to where the slope eases (talus cones, scree aprons) and weather to
   soil; the skin shows them as a jumble of small blocks. Removes the bake's
   placed outcrops.
6. **Caves.** Karst (soluble beds dissolved along joints and bedding where
   water sinks in) and sea caves (waves on jointed rock at sea level), in
   the material model, walkable through the skin.

**D. Surface processes** (any order once C is done).
7. **Water shapes biomes.** Biomes (ground cover) follow drainage, altitude
   and climate, still grounded in the drawing (also removes the drawn
   contour look).
8. **Sand.** Rivers deliver sand to their mouths in proportion to their
   sediment load; wave exposure (fetch, headland shape) and longshore drift
   decide where it rests: beaches in bays and at river mouths, none on
   exposed headlands; dunes downwind on the dry side.

**E. Scale up** (~2× linear, higher peaks) once happy at this size; bakes
get ~4× slower, so bake speed becomes a task here.

Not yet: features (buildings, paths, …) — terrain and water first.

## Working agreements

- Build one piece at a time; discuss architectural changes before making
  them (e.g. the skin), then implement.
- Settings, not constants; no speculative additions.
- When a piece is done: serve with `node tools/visual-harness/serve.mjs
  --port 8123` and check http://127.0.0.1:8123/ (headless Chrome screenshots
  work: `--headless=new --use-angle=swiftshader --enable-unsafe-swiftshader`;
  a page that teleports the camera via `window.__world` is the quickest way
  to look at a specific place).
- Commit only when asked.
- The old city at `/world/` is separate; don't touch it unless asked.
