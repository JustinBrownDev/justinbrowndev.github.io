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
  2.2 km (Madeira / La Palma scale). The plan is to scale up roughly 2× in
  length (Tenerife / Mallorca scale, peaks raised to ~3–3.7 km) **once the
  island is right at this size**; iterate here because bakes are 4× cheaper.

## Principles

1. **One world, no randomness.** No seeds, no random numbers. Noise, where
   used, is a fixed function of position. The same inputs always bake to
   byte-identical outputs (checked).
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
(Python with numpy, scipy, Pillow, numba; a full bake is ~16 minutes.)

1. **Drawing → intent.** Colours are classified into biomes (sand, sandy
   grass, jungle, forest, dense forest, sparse woods, rocky grassland, rock,
   peak); thin blue strokes are (now weak) route hints, thick blue is lake.
   Biome tiers give a broad target height (a Laplace membrane through tier
   boundaries) and fixed noise per biome. Lakes fill to their spill point.
2. **Rain** (`erode.rainfall`): moist air on the prevailing (west) wind,
   orographic rain, rain shadow → wet west, dry east.
3. **Geology** (`erode.hardness`, 3D, fixed in the rock): hard crystalline
   intrusions under the drawn mountains, dipping/folded sedimentary beds
   elsewhere, two vertical joint sets and sheeting joints; joints are weak.
4. **Landscape evolution** (`erode.evolve`), coarse to fine (120 → 60 →
   30 m): the island starts low under a heavy soil blanket and is uplifted
   toward the drawing's broad (km-scale) heights while: rain-fed stream-power
   incision (soil first, then rock by hardness); erosion-deposition
   (sediment settles where flow slows); climate-driven weathering (fast where
   wet and warm/low, slow in hard rock); nonlinear soil creep (steep faces go
   bare); slumping (soil at the angle of repose, strong rock near-vertical);
   wind abrasion. Uplift carries the geology, so deep erosion exhumes deep
   rock.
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
ribbons; vegetation (temperature, moisture, soil, drawn cover), loose rocks,
outcrops (solid near the player); player with walk / sprint / jump / fly
(F), fast flight toggle (P), back to spawn (T).

## Roadmap (in order)

1. **Canary-style drama, flatter lowlands.** Raise drama in the highlands;
   make lowlands and coastal shelves flatter.
2. **Rivers fully simulated.** Drop the drawn-stroke influence; rivers are
   entirely emergent but must always appear where they should and obey
   physics: surfaces only fall downstream, every river reaches the sea or a
   lake, lakes drain through an outlet, widths follow discharge (~Q^0.5),
   every major valley carries a river. Add these as checks in the bake.
3. **Continuous east spine.** The east-side north–south spine should run
   continuously between the north and south highlands with only a few
   passes. Derive a tectonic ridge (spine axis through the drawn highlands)
   with continuous uplift, lower where the drawing has gaps; let erosion
   breach those into passes.
4. **Rockfall and talus.** Bare rock on steep faces sheds blocks (by joint
   density and weakness) that run down to where slopes ease and pile up as
   talus cones and scree aprons; they become terrain boulders (replacing the
   placed boulders).
5. **Sand.** Rivers deliver sand to their mouths in proportion to their
   sediment load; wave exposure (fetch, headland shape) and longshore drift
   decide where it rests: beaches in bays and at river mouths, none on
   exposed headlands; dunes downwind on the dry side.
6. **Volumetric rock near the player.** Rock as a 3D field (geology +
   erosion history), meshed per tile, with the soil heightfield draped over
   it: real walls, bluffs, overhangs; every rock part of the landscape.
7. **Caves.** Karst (soluble beds dissolved along joints and bedding where
   water sinks in: sinkholes on the surface, passages below) and sea caves
   (waves on jointed rock at sea level). Passages need step 6 to be walkable.
8. **Water shapes biomes.** Biomes (ground cover) follow drainage, altitude
   and climate, still grounded in the drawing.
9. **Scale up** (~2× linear, higher peaks) once happy at this size.

Not yet: features (buildings, paths, …) — terrain and water first.

## Working agreements

- Build one piece at a time; discuss architectural changes before making
  them (e.g. the volumetric rock step), then implement.
- Settings, not constants; no speculative additions.
- When a piece is done: serve with `node tools/visual-harness/serve.mjs
  --port 8123` and check http://127.0.0.1:8123/ (headless Chrome screenshots
  work: `--headless=new --use-angle=swiftshader --enable-unsafe-swiftshader`;
  a page that teleports the camera via `window.__world` is the quickest way
  to look at a specific place).
- Commit only when asked.
- The old city at `/world/` is separate; don't touch it unless asked.
