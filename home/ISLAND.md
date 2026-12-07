# The island — vision, principles, how it's made, what's next

This is the design document for the homepage world (`/`). Read it before
changing anything under `home/`, `tools/island/` or `assets/island/`.
`home/README.md` is the short technical map; this file is the why.

## Vision

One island, the same every time, that you can walk, sprint and fly across.
It started as a phone drawing (`tools/island/source/island-drawing.png`) and
is grown into a landscape by simulation.

- **More kinds of place than a real island, but every place locally
  believable** (2026-12-03, the user's mic drop). The island as a whole is a
  palette; each spot on it should look like a specific real place made by
  the real process that makes it there.
- **Specific over general.** Each feature aims at named real places and the
  processes that made them (the fog of Anaga and Garajonay, the rain of
  Waiʻaleʻale, ...): the reference palette is in `home/PHENOMENA.md`, and
  every feature cites its locale and process there. Several climates,
  materials and histories on one island give the model a wider palette of
  conditions to make features from. The Canaries were the first reference
  (size, altitude, concept); the island has outgrown them as the only one.
- **The setting** (settled 2026-12-03): tropical (~18–21°: reefs,
  mangroves, trade winds, a cloud belt, a dry lee), with snow on the
  summit if it gets high enough (no longer a priority, 2026-12-04: the
  priority is **more diverse and more legible phenomena**). An
  **age gradient: old in the north, young in the south**, the way a
  hotspot chain ages (Kauaʻi's carved ridges and deep soils at one end,
  Hawaiʻi's smooth young shields at the other): volcanism moves south
  through the run while the north erodes, subsides and grows reef.
- **Anything that adds verisimilitude is allowed**: limestone and karst,
  reefs, climate changing through time, glaciation, flank collapses, ...
  People, paths and buildings are out (not part of this, and downstream of
  it anyway).
- **The model chooses.** The coast, the outline and the heights go wherever
  the processes take them: no height cap (the user will say if it gets too
  short), the coast and general shape free to change wildly. Drama is no
  longer a goal or a constraint; it comes out of the processes now.
- **A feature that emerges once is a win.** One recognisable oxbow lake from
  the model is proof the model follows the concept; features needn't be
  common where nature makes them rare.
- **Scale**: currently about 1100 km² of land, 60 km tip to tip. The plan was
  to scale up ~2× once the island is right at this size (bakes are 4×
  cheaper here).

## Principles

1. **One world, no randomness.** No seeds, no random numbers. Noise, where
   used, is a fixed function of position (a hash): irregular like nature,
   never periodic (sine waves and regular spacings show up as stripes,
   waves and crosshatches). The same inputs always bake to byte-identical
   outputs (checked).
2. **Simulate rather than place.** The drawing is a seed and a general
   idea, never a constraint (2026-12-05, Justin: "we can toss it now, and
   just use it as a general idea. I think the png is holding us back";
   "its fine for a seed, not constraints"). It seeds where the
   volcanoes start (the hotspot's track and the first summits), taken
   once; the outline, the heights, the coast and the climate are the
   model's, and nothing pulls the result back toward the drawing. The simulation
   decides the actual shape. When the output looks wrong, improve or add
   the process that should make it right; never shape the output toward
   the look we want. Wherever a feature can come from a process (rivers,
   soil, exposed rock, cliffs, talus, beaches, caves), it should come from
   the process, not from a placement rule or the drawing. Replace placed
   props with simulated results as the simulation can produce them.
3. **Ground it in real science, then make it look right.** Use the
   established models (stream power, Priority-Flood routing, soil
   production, nonlinear creep, erosion-deposition, orographic rain,
   Whittaker vegetation, …), calibrate against the specific real places each
   feature is modelled on (`home/PHENOMENA.md`).
4. **Every design choice is a setting**, not a constant: bake settings live
   in `tools/island/island.json`; runtime settings in each module's
   `*_DEFAULTS`.
5. **Everything is part of the landscape, as one ground state.** Every
   pass reads all of what the pass before it knows and hands on all it
   adds (2026-12-02). Rock, soil, water and plants
   should agree with each other (water routes around rock, plants need soil,
   rivers sit in their valleys). The long-term goal is that rocks are terrain,
   not props.
6. **The model first; the browser draws it.** The bake makes one good
   volume and one surface mesh, every polygon earning its place. The
   browser does as little as possible (no levels of detail for now);
   streaming and speed come when the world goes online for real.

## How the island is made (bake: `tools/island/`)

`python tools/island/bake-heightmap.py && python tools/island/bake-volume.py && python tools/island/build-tiles.py`
(Python with numpy, scipy, Pillow, numba, scikit-image; the 2D bake is ~11
minutes, the volume longer; bakes may take as long as they need.)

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
  variants in parallel (quick) into `S:/jweb-island/exp/NAME` (the scratch disk) and tabulates them.

*Steps 1, 3 and 4 below describe the uplift model; step 10 of the roadmap
(construction, decided 2026-12-05) replaces the drawing's heights, the
uplift field and the drawn pile with a built volcano. Kept here as the
record of what runs until it lands.*

1. **Drawing → intent.** Colours are classified into biomes (sand, sandy
   grass, jungle, forest, dense forest, sparse woods, rocky grassland, rock,
   peak); thin blue strokes are ignored (rivers go where the water goes), thick blue is lake.
   Biome tiers give a broad target height (a Laplace membrane through tier
   boundaries) and fixed noise per biome. Lakes fill to their spill point.
2. **Rain** (`erode.rainfall`): moist air on the prevailing (west) wind,
   orographic rain, rain shadow → wet west, dry east. The rain drifts
   downwind as it falls (`rainDriftMeters`: spillover onto the upper lee
   slopes) and maritime showers add a share everywhere (`rainMaritime`), so
   the lee is driest at its coast and not one flat value (2026-12-01: a hard
   floor, `rainMinimum` 0.3, had pinned 38% of the land, the whole lee, to
   one rainfall; found through the ecology stage, whose dry-side plants
   vanished on it). The ecology stage reads this same field.
3. **Geology** (`erode.hardness`, 3D, fixed in the rock): a volcanic pile
   (2026-12-01; it was dipping sandstone beds): formations of lava flows
   (hard) and ash and cinder (soft) that lie along the old volcano's surface
   (`pileShare` of the drawn broad shape), so they dip away from the peaks;
   inside them single flows (`flowMeters`), each a hard core between rubbly
   tops and bases (clinker), so walls step in ledges; dikes, hard vertical
   sheets roughly along the rift (`dikeAngle`) that stand as walls; hard
   crystalline intrusions under the drawn mountains (the old plutonic core);
   two vertical joint sets and sheeting joints; joints are weak,
   and each joint-bounded block has its own weakness (so cliffs step in and
   out by block; a grid of equal joints read as city streets cut into rock).
   Joints are confined to the lava flow they cooled in (2026-12-02): a
   block's weakness, and whether its joints are open
   (`jointFlowContinuity`), is drawn anew for every flow. Through the whole
   column, blocks eroded into a grid of block-shaped mesas and pits, and open
   joints into straight trenches through every face: city streets.
4. **Landscape evolution** (`erode.evolve`), coarse to fine (120 → 60 →
   30 m): the island starts low under a heavy soil blanket and is uplifted
   at a fixed rate set once from the drawing's broad heights (low-passed
   over `upliftSmoothMeters`, 1.5 km; times 1 + height / `upliftCoreMeters`,
   faster under the core as a volcanic island builds fastest at its centre;
   `upliftGain` sets the total), plus isostasy (`isostasy`: where erosion
   unloads the crust it rises by `share` of the lowering, spread over
   `flexMeters`); nothing pulls it back toward the drawing, the mountains
   end where uplift and erosion balance; while: rain-fed stream-power
   incision (loose material first, then rock by hardness); erosion-deposition
   (sediment settles where flow slows); climate-driven weathering (fast where
   wet and warm/low, slow in hard rock); nonlinear soil creep (steep faces go
   bare); slumping (loose material at its angle of repose, strong rock
   near-vertical); shallow landslides and debris flows; wind abrasion.
   The loose layer is two materials (decided 2026-12-01): **fines** (soil:
   what weathering makes in place) and **coarse** (blocks and gravel: what
   falls from cliffs and what rivers pluck from their beds). Coarse holds a
   different angle, creeps and is carried less easily (river beds armour),
   settles out of the flow sooner (gravel bars, fans), wears down to fines
   in transport and breaks down to fines where it lies (`coarse`). Slides
   (`slides`): a loose layer deeper than its slope can hold (infinite-slope
   stability: friction, cohesion of the fines, less friction where it
   saturates, i.e. hollows) fails and runs down the flow path as a debris
   flow, building fans where the ground eases below the runout gradient, or
   joining a river's load where it reaches one. Before this, one "soil" stood
   for everything loose: slumped rock piled up at the angle of repose with
   no way out, up to 780 m deep beside the spawn. What reaches the sea and
   lakes is recorded (`sediment.npz`): the supply for beaches.
   **Saprolite** (`saprolite`, 2026-12-01): under the loose layer a
   weathering front moves into the rock, fastest where wet and warm, slower
   in hard rock and the deeper it already is. Behind it the rock keeps its
   structure but not its strength: rivers cut it nearly like soil, it can't
   stand as a cliff, and it turns to soil faster. Erosion takes it first, so
   it lies tens of metres deep on gentle, wet, low ground and is gone from
   steep ground.
   Uplift carries the geology, so deep erosion exhumes deep
   rock. Incision must dominate creep for Canary-style barrancos: creep at
   1000 m²/step smoothed away everything under ~2 km; it is now 100.
5. **Rivers** (`erode.rivers`): wherever enough rain drains; widths from
   discharge; carved channels; drawn as smooth ribbons at runtime. A course
   is traced on the erosion grid, smoothed, then pulled into its valley floor
   (`riverSnap*`, bake-heightmap `snap_courses`): smoothing alone put
   courses partway up narrow valley sides, leaving the real floor as a dry
   trough beside the river, lower than its water (4% of cross-sections; now
   under 1%).
   Water picks its neighbour without the grid's bias (`routeRho8`: Rho8,
   Fairfield & Leymarie 1991, with a fixed hash per cell instead of random
   draws) over the surface plus a small fixed roughness (`routeRough`): with
   plain steepest-neighbour routing, an even slope sends every cell the
   same way, so channels, rills and valleys ran dead straight along the
   grid's eight directions (rivers 23x more often along them than any other
   way; parallel 45-degree rills combed every slope). The roughness also
   lets lowland rivers wander a little (and leaves some shallow ponds). Slumping shares what falls among
   every neighbour it stands too high above, worked out from one state per
   pass (it went all to the steepest one in sweep order); debris flows
   spread like water; the land carried from one evolution level to the next
   is smoothed a little and resampled cubically (`levelSmoothCells`), so
   the coarse grid's staircase doesn't come along.
6. **Shores**: coasts and lake shores shaped by smooth signed distance (no
   grid steps; a shaping rule, to be replaced by shore processes: roadmap
   step 7). **Moisture** map: rain, topographic wetness index, riparian.
   **Soil** depth map.
7. **The volume** (`bake-volume.py`, kernels in `volume.py`): the island as
   one solid. The 2D evolution gives the broad shape and the soil; the rock
   is 3D and so is its shape: from where it started, a weathering front
   moves into the rock at a speed set by its hardness at every point in 3D
   (soft beds cut back under hard ones, joints followed in as slots, hard
   rock standing proud), so cliffs, ledges, overhangs and outcrops come
   from the rock itself. It weathers everywhere (under soil too: rotted
   saprolite is weak rock); rock that can't span its overhang falls; its
   mean top is moved onto the 2D bedrock surface (the 2D bake decides how
   much rock is gone, the volume its form). The 2D soil, the weathered rock
   where the ground is gentle enough to hold it, and the fallen rock settle
   on it at their angle of repose. The surface is extracted (surface nets on 4 m voxels, in
   chunks) and simplified so every triangle counts (quadric edge collapse:
   flat ground becomes big triangles, cliff edges keep theirs), chunk by
   chunk and then merged up to one mesh (the 2D fields are sampled cubically
   but never past the samples around them: unclamped, the soil apron's drop
   at the shore rang into a row of spikes along every coast); coloured per vertex from the
   volume's own ground at the vertex (soil by wetness, scree, rock by its 3D
   hardness where the loose layer is too thin, snow by height), the same
   ground the ecology reads (`ground-state.npz`).
8. **Package** (`build-tiles.py`): `ground.bin.gz` (the mesh, lakes, river
   ribbons) and full-resolution data tiles of the 2D maps (for what grows);
   manifest carries a content `build` id (files are fetched with `?b=<build>`).

## Runtime (`home/`)

See `home/README.md`. The browser is a viewer: it loads the baked mesh
once and draws it (no levels of detail for the ground, no ground built in
the browser; making it fast to stream is for when the world goes online
for real); plants from the ecology (below), in levels of detail; player
with walk / sprint / jump / fly (F), fast flight toggle (P), back to spawn
(T).

## Ecology and what grows (browser side, 2026-12-01)

Goal: the island blanketed in plants as the model implies, readable from
any distance, every polygon earning its place: the impression of forest,
not a count of trees.

- **The ecology is simulated, not drawn** (`tools/island/ecology.py`): it
  reads only the landform's outputs, and the drawn biomes play no part.
  Climate, water, ground and 16 Canary / Madeira plant types competing in
  three layers for light (see `home/README.md` and the module's header).
  The cloud belt (a trade-wind deck between ~600 and 1500 m, carried in on
  the wind, dripping where slopes rise into it, blocked by higher ridges)
  is what puts the laurel forest where it is.
- **Climate is a choice**: `climate.rainBaseMm` / `rainOrographicMm` in
  `ecology.json`. A dry Canary climate leaves the lowlands grass and scrub
  (~110 km² closed forest); the chosen middle (wet windward, drier lee)
  gives ~300 km² closed forest in a mosaic; a Madeira climate is almost
  all laurel and loses the dry types.
- **From afar, colour does the work** at no polygon cost: the plants seen
  from above colour the ground (leaf litter under closed stands). On top,
  everything is placed on the GPU (`home/forest.js`, 2026-12-02): crown
  cards on rings of spots out to the island's edge, each ring twice the
  spacing of the one inside; within ~150–230 m each crown is a branched tree
  (trunk = first branch, forking low or high; limbs and branches as two
  crossed triangles; leaf tufts as single triangles in clumps at the tips,
  several drawn leaf styles mixed); shrubs the same make within ~100 m.
  Crown shadows fall on the ground from the same placement function.
- **The ecology is 3D and lit**: after the 2D fields, `surface.py` looks
  out from every vertex of the volume's surface (horizon march: sky-view,
  terrain shadow, sun through the year) and runs the plant rules again per
  vertex with that light and the vertex's own slope and height, so cliffs,
  overhangs and shaded gullies get their own plants. One sun for bake and
  browser (`lighting` in `ecology.json`: south-west afternoon, 35°): terrain
  shadows are baked into the ground and the plants standing in them.
- Open: a drier lee for the dry types (spurge is nearly gone); seasonal
  colour; the second-most-common type in a stand (tiles carry only the
  dominant).

## Roadmap (reset 2026-12-02)

The old roadmap had become a pile; it is condensed under *Design history*
below. This one comes from the 2026-12-02 audit: the user's annotated
screenshots (fences, too uniform, should be swamp not lake, east face
wants rocky gravel and sand beaches, perfect circle and rectangles), shots
and measurements of the bake, and a read of the code.

### What the audit found

- **The passes don't share one ground.** 2D evolution → geometric edits →
  3D volume → 2D ecology → 3D plants: each pass has its own idea of where
  the ground, the soil and the water are, and information only flows
  forward. The volume never reads saprolite, rain or the sediment record;
  what the loose layer *is* (soil formed in place, slope wash, slide
  debris, gravel, lake fill) is never saved; the ecology never reads the
  volume's settled loose layer; "bare rock" is defined three times
  (ecology, 3D plants, ground colour) and they disagree.
- **Fences and bare mountains.** The 3D plants call a vertex bare rock
  when it lies 0.75–3 m from the *2D* height (`surface.py`
  `offSoilMeters`). The volume moves thin-soil ground a median 5–8 m, so on
  slopes over 25° the 3D surface is 74–98% bare where the 2D ecology has
  ~55% tree cover. Trees survive only on ledge tops and fixed-width river
  bands: lines across bare slopes.
- **Circles, mesas, rectangles.** The volume weathers only where the 2D
  soil is under 0.3–3 m (`bake-volume.py` exposure gate). Thick-soil
  patches keep their height while the ground around them drops 20–40 m:
  flat-topped mesas with rim cliffs, outlined by the soil patch. On gentle
  ground the joint blocks weather one by one: square pits, and the plants
  flip green / bare block by block.
- **Too uniform.** 30% of 1 km windows on steep ground are close to one
  tilted plane. Channels start only at 0.5 km² draining
  (`channelMinAreaKm2`), so upper faces never gully (valleys crossing the
  north ridge's west flank: 17 at 400 m, 14 at 800 m, 2 at 1200 m). Slopes
  are clamped to one maximum angle, and the uplift keeps pulling every
  shape broader than 1.5 km back to the drawing's Laplace membrane, the
  smoothest surface through the tier edges.
- **Lake, not swamp.** Every hollow at least 2 m deep fills to its spill
  point, and sediment fills lakes flat to their surface; no water balance,
  no groundwater, no wetland. The lowland lake: 4.5 km², 7.5 m median
  depth, on 1.9° ground. Its straight edges run along the grid where two
  lake levels meet (`lakeStepMeters`).
- **Shores.** One smooth distance-function ramp everywhere and a sea floor
  at a fixed shelf slope (−8 m 300 m out). The east coast's gravel is in
  the model (coarse over 0.5 m on half its shore band) but nothing shows
  it.
- **Plants never act on the soil.** Root strength, litter and canopy play
  no part in the evolution: slopes forest would hold are stripped.

### How we work from here

- **The drawing seeds, it doesn't steer.** Since 2026-12-05 it is only a
  general idea: it seeds the hotspot's track and the first summits, once.
  Where land ends up, how high, and the climate come from the built
  volcano and the processes on it. Nothing pulls the result back toward
  it.
- **Improve the process, never shape the output.** When something looks
  wrong, find the process that should make the right thing and improve or
  add it. Geometric edits, placement rules and thresholds tuned to hit a
  look are debt (table below).
- **One ground state, carried through.** Every pass reads all of what the
  pass before it knows and hands on all of what it adds.
- **The 3D volume has earned its place**: the rock's realism came from
  moving work into it. Problems at the hand-off are fixed by giving it
  better inputs and more process, not by cutting it back.

### The map: no order (2026-12-04)

The roadmap has **no ordering**. Every agent reads this map, the live
state in `home/HANDOFF.md` and the results in `home/PHENOMENA.md`, and
chooses the piece that is best given the state: what the last bake
showed, what is blocked, what a piece would build on, what the machine is
free to run. The test for a choice: it adds **diverse, legible phenomena**
(features a visitor can read from the ground and from afar), or it is a
foundation they need, and it doesn't build on ground the map marks at
risk. Say why you chose it in the report and the handoff. The numbered
steps below are names and history, not a queue. Scale-up is the one fixed
rule: never without Justin.

The map lays every phenomenon the island is missing (from a process view)
over the roadmap, so nothing gets built on the wrong foundation.

**Decided (Justin, 2026-12-05): the volcano is built** (step 10,
Construction). A real high island is constructional: shields of lava
flows from vents along rift zones around summit calderas, sinking under
their own load, then carved (Mauna Loa built, Kauaʻi carved). The uplift
rate field (step 3) and the timeline's sheet-lava band (`volcanism`) are
replaced, not tuned. The drawing only seeds the hotspot's track and the
first summits; it constrains nothing (principle 2).

**Foundations that stand under construction:**
- The tech-debt fixes (HANDOFF "Tech debt"): the volume's frame, rain
  following the island, mass at the coast, quick bakes on the full clock,
  metres not cells, `check.py` as a gate.
- Step 0's remainder: loose material by kind across 2D → volume (boulder
  beaches, storm ridges, fans and debris-flow deposits need it).
- Flora 3 (types and their windows), 5 (roots), 6 (plants in the browser):
  climate and water windows don't care how the ground was made.
- Riparian wetness from groundwater (step 5); seasonal colour.

**Downstream of construction** (build these on the flows, not around the
old band or the uplift):
- *The sheet-lava band and the uplift field* (`timeline.Volcanism`,
  `timeline.lava`, `upliftGain` & co.): retired by construction, not
  tuned. Their consumers stay (layer stack, subsidence, `surfaceAge`),
  fed by the flows. Every setting tuned against uplift will move.
- *Flora 2* (substrate and age): bare ʻaʻā, pāhoehoe, cinder and ash come
  from the flows and cones; age changes at a flow edge. Read the flows'
  age and substrate fields.
- *Flora 4* (stands): the strongest real mosaic on a volcanic island is
  flow edges and kīpuka, not noise; noise mustn't stand in for it.
- *Step 5, channels by process*: a better graded profile still can't make
  a waterfall. It needs knickpoints: a hard cap over soft rock, a plunge
  pool, the step retreating; hanging valleys where cliffs outrun streams.
- *Step 5, groundwater*: solved once after the evolution, as wetness.
  Amphitheatre valley heads (Waipiʻo, Nā Pali) need seepage eroding the
  foot of the wall during the run.
- *Step 5, lakes by water balance*: right as a process, but crater lakes
  need craters, Lake Waiau a cone and frozen ground, bogs tight soil and
  fog water.
- *Step 8 / lava tubes*: tubes now follow 44 guessed flow paths; with
  real flows they'd come from each flow. Waterfalls physically live in the
  volume (water over an overhang, a plunge pool).
- *Climate and glaciers*: need the summit's form settled first (a cone
  field, a plateau); periglacial ground and fog drip are missing from it.
- *Deferred list* (tuff and littoral cones, columnar jointing, olivine
  sand): each belongs to individual flows; done apart, each is a placed
  rule.
- *Scale-up*: "right at this size" means something else for a built
  volcano.

**Phenomena construction brings home** (step 10): rift zones, flows
filling valleys (inverted relief), kīpuka, cinder cones, calderas and pit
craters, ʻaʻā vs pāhoehoe, the slope break at sea level, lava deltas.

**Phenomena with no home yet** (a piece may adopt one):
- Waterfalls, knickpoint retreat, hanging valleys.
- Groundwater sapping as erosion.
- Fluted cliffs (the Koʻolau pali): rain sheeting down near-vertical
  faces, in the volume's weathering.
- Flank collapse (`flankCollapse`, written, off): the giant scarps of the
  palette (Nuʻuanu, El Golfo).
- Events on the timeline: storms (boulder ridges, breached barriers),
  floods, collapses, as rare large events instead of averaged rates.
- Fog drip as water into the ground (cloud forest).
- Periglacial ground near the summit: frost-shattered rock, sorted stripes.
- Primary succession on dated ground (the Hawaiian chronosequence) as a
  process.
- Arches and stacks: headlands notched from both sides.
- Biogenic reef sand (parrotfish) as the carbonate source.
- Freshwater marsh behind beach ridges.

On construction: Flora 2 and 4, tubes, cones, crater lakes, columnar
jointing, olivine and littoral cones, the summit's form (glaciers,
periglacial), scale-up. Beside it: waterfalls, sapping, fluting, events,
flank collapse, the fixes.

### Steps (numbered for reference; not an order)

0. **The hand-off contract.** Write down the state that crosses each
   hand-off, and make each pass use all of it.
   - 2D → volume: the full column (rock with its frame, saprolite, each
     loose material with its kind: residual soil, colluvium, alluvium,
     slide debris, lake fill), rain, discharge, where water cut and where
     it deposited, the evolution's final water.
   - Volume → ecology and colour: the volume's own layers at every mesh
     vertex (loose depth and makeup, soil mantle, exposed rock and its
     hardness; later the water table). One answer to "what is the ground
     here", used by plants and colour alike.
   - Keep the evolution's process fields for the later steps (springs,
     wetlands, beaches).
   *Done (2026-12-02): volume → ecology and colour (`ground-state.npz`:
   loose depth, coarse depth, bare rock per vertex). Still to do: loose
   material by kind (provenance) across 2D → volume.*
1. **3D plants and colour read the volume's ground.** Retire the
   off-the-2D-height bare rule and the separate colour rule. Expect: the
   fences gone, wooded steep slopes where the soil holds.
   *Done (2026-12-02): bare share on 25–35° / 35–45° / 45–60° from 74 / 86
   / 92% to 18 / 55 / 88%; drawn-biome ground colours gone.*
2. **The volume continues the column.** Weathering everywhere, at a rate
   from the soil depth and water above each point and the rock's hardness
   (saprolite is rock that weathered under soil); the exposure gate goes.
   Debris kept (mass conserved), settled and carried by water. Collapse on:
   rock that can't span falls along its joints and beds (talus, scree).
   Then look again at the joint-block rectangles before touching any joint
   setting.
   *Done (2026-12-02), as: weathering everywhere with rotted saprolite as
   weak rock; the rock's mean top moved onto the 2D bedrock surface over
   `biasSmoothMeters` (measured where the front ran free; never lifting
   rock above it); weathered rock kept by slope (`loose.keepSlope`,
   filling each cell up to the 2D bedrock), fissures jammed before the loose
   material settles; collapse on (little falls at 3–12 m reach). Mesh minus
   2D height on thin soil: median −7.3 → +0.3 m, p10 −34 → −10 m; the mesas
   and circles are gone. Rock pass ~29 min (was ~10). Joint scars still
   show faintly on bare ground: revisit with the rectangles later.*
3. **Uplift as a rate field.** The drawing (and the spine) set where and
   how fast the crust rises, once; the anchor pull goes. The mountains end
   where uplift and erosion balance. Expect the island to drift from today's
   shapes; re-baseline `check.py`.
   *In (2026-12-02): rate field plus isostasy plus faster uplift under the
   core. Even uplift (rate ∝ drawn height) gave gentle hills (slope p50 0.3
   at 800–1500 m vs 0.8 anchored) and lowlands at twice their height; the
   anchor had been acting as rebound at a 1.5 km scale. Quick-bake sweep:
   core 500 m, gain ~0.65 gives slope p50 ~0.67, lowland flats 40% (44%
   anchored), tops ~3 km. Still missing: the anchored island's steepest
   tail (p90 1.7 near the tops).*
   *Superseded 2026-12-05 by step 10 (the volcano is built): the uplift
   field from the drawn heights goes.*
4. **Channels start by slope and area**, not one area threshold: steep
   ground channels from a much smaller drainage area. The 2D side of the
   flat faces.
   *In (2026-12-02): a channel where the area passes `channelMinAreaKm2`,
   or area × slope^`channelSlopeExponent` passes the same at
   `channelHeadSlope` (0 = off); the volume's base level and sinks use the
   same rule.*
5. **Groundwater and the water balance.** A water table (recharge = rain
   − runoff − evaporation; flow by each material's permeability from the
   geology: clinker and joints drain, ash beds hold and spill water at
   cliff bands; fines hold water, coarse and cinder drain). It decides lake,
   marsh or dry flat, makes springs and seep lines, gives rivers baseflow
   and the plants real wetness. Rivers traced from the final evolved flow;
   lakes reading the final surface.
   *Started (2026-12-02): `groundwater.py`, run at the end of the 2D bake
   (`groundwater.npz`): recharge from rain minus Budyko evaporation (the
   ecology's climate), transmissivity from the materials (fines, coarse,
   saprolite, rock by hardness over `aquiferMeters`), a steady Dupuit solve
   at 60 m held by the sea, rivers and lakes, seepage where it meets the
   ground. The ecology reads the depth to it (`groundwaterMeters`) and the
   seeps as wet ground (`seepWet`). First result: shallow along valley
   floors and coasts, ~90 m median under the land, 0.6% seeping. With the
   new uplift the evolution leaves no closed hollows: no lakes at all. Still
   to do: deposited fines (alluvium, clay) as their own, tighter material,
   so lowland flats can hold a marsh; lakes by water balance; rivers'
   baseflow.*
6. **Plants act on the soil.** A cheap vegetation state inside the
   evolution (cover from climate and the soil's water) adds root strength
   to slides, slows creep and wash, adds organic soil. Bounded, with a
   metric, so it can't run away. Needs 5.
   *Started (2026-12-03): `vegetation` in island.json, erode.py `_level`:
   cover = rain × warmth (lapse from height) × soil to root in, 0..1, found
   anew each step; roots add `rootCohesionMeters` to the slides' cohesion,
   cover cuts creep (`creepReduction`) and the wash of loose material
   (`washReduction`), litter adds `organicMeters` a step. Baseline before it:
   the wet third of the land held less soil than the dry third (p50 1.0 vs
   3.0 m), all rain-wash.*
7. **Shores by process.** Sand and gravel supply from the rivers (the
   sediment record exists), wave exposure (fetch, headlands), longshore
   drift: beaches in bays and at river mouths, boulder and gravel beaches
   under cliffs, none on exposed headlands, dunes downwind on the dry side;
   the sea floor from the same processes.
   *Started (2026-12-02):*
   - *Sea level through the run (`seaLevel`, erode.py): a −100 m low stand
     for most of it (the coast's base level falls; valleys cut down toward
     it), then the rise: land it floods is standing water, where the load
     settles up to sea level. Drowned valley mouths fill: coastal flats 0–5 m
     1.5 → 24 km², alluvium ×5, water table within 2 m on half the lowland.*
   - *Deposited fines tracked as alluvium (tight to groundwater).*
   - *`shore.py`: beaches from the rivers' sea sediment, spread by drift
     (`driftMeters`), sorted by wave exposure (fetch in 8 directions,
     weighted to the wind): sand where moderately exposed, gravel where
     exposed, mud where still; laid as a berm on low gentle shore. The SDF
     coast rule still shapes the profile under it.*
   - *Climate split: a trade-wind inversion caps the rain (`inversion`):
     wet windward slopes, dry summits and lee; base rain 400 → 200 mm.*
   - *Mangroves on warm tidal mud (ecology `tide` field, `mangrove` type).*
   - *Lakes by water balance (`lakeBalance`): in this wet climate most
     still fill to spill; marsh where too shallow.*
   - *Sea low stand −120 m and drift 3000 m / beach width 150 m from the
     2026-12-03 sweep (more alluvium; sand on 46% of the shore, from 38%).*
   - *Dunes (`dunes`, shore.dunes): the onshore wind lifts dry beach sand
     (`blowShare` where rain is too low for plants to hold it) and carries
     it inland, dropping it where plants, ground rising into the wind
     (`climbSettle`) or plain friction (`settle`) slow it; sand blown onto
     water is lost. Mass-conserving. A blanket, not yet ridges.*
   - *Low waterlogged flats (`dunes.wetMeters`) count as vegetated: they
     trap blown sand at their edge (foredune) instead of being buried.*
   - *Beach size from absolute supply (`shore.retainShare`: the shore keeps
     4% of the sand that reaches it, up to a full berm), replacing a
     percentile normaliser that made `sandShare` a no-op.*
   - *The SDF coast floor (`coastMinSlope`) was lifting 20–30% of the land
     within 600 m of the sea: no ground below ~2.5 m more than 125 m
     inland, so no tidal deltas. 0.02 → 0.002: tidal mud 7 → 56 km²
     filling embayments and drowned valley mouths; water table within 2 m
     on 63% of the lowland. Next: retire it (0 tested).*
   - *What the floor hid (2026-12-03 night): with it at 0, ~96 km² of the
     coastal band came out below the sea, 0.3–1.7 km wide, median 28 m
     deep. Not a smoothing artefact and not the rivers grading to the drawn
     sea bed (`seaLevel.gradeToSurface`, now on, changed nothing): it is
     the low stand's coastal plain, cut down to the low sea and drowned by
     the rise, with too short a high stand to refill. No low stand: 0.7 km².
     Processes added so it can refill: drowned ground open to the sea is sea
     (`rias` in the bake: the coast follows the drowned valleys); the tide
     builds flats to high water (`seaLevel.tideMeters`); under water the mud
     spreads (`subaqueous`: diffusion between cells under standing water)
     and the sea gives back part of what the rivers delivered
     (`subaqueous.fromSea`: the stock spreads along the sea floor and into
     drowned ground beside it). At −120 m: drowned 96 → 81 km², tidal flats
     8 → 20 km². At −60 m: drowned 37 km², tidal flats 31 km², land 780 km²
     (the drawn 817). Full bake running with −60 m and the floor retired.*
   - *2026-12-03 morning (calls 1–5 confirmed): the spread is set as a
     distance per step (`subaqueous.spreadMeters` 300; passes follow from
     the grid, so quick and full bakes agree; a fixed pass count spread
     half as far on the full bake's 30 m grid and left 47 km² drowned).
     Quick bake at −60 m: drowned 3.5 km², tidal flats 63 km² (57 mud),
     land 813 km²; sandy shore down to 12 km² as mud fronts more coast.
     Kernel compiled (numba): 182 → 5 s a 30 m step.*
   - *2026-12-03 afternoon: **the sea floor is ground** (`seafloor`;
     erode.py `_sea_bed`, `_land_at_mouth`). The drawn sea starts as the
     volcano's flank and the evolution works it like the land; the coast is
     wherever the ground ends above sea level, found each step. Waves
     (fetch exposure, wave base) cut cliffs and platforms, sort mud from
     sand, swash sand ashore to the run-up; the bed creeps; river load
     lands at the mouth. Sand is its own class. Replaces the SDF coast and
     strip beaches (kept in an `else` branch). Fixed on the way: the dune
     mass was 16× (old bug); bays sank as they filled (isostasy under water
     now `underWaterShare` 0.43); the sea's mud could never climb onto a
     flat (now carried by the flood tide). Longer stillstand (`riseShare`
     [0.72, 0.85]), tidal creeks on. Result (quick): sand on 90% of the
     coast, ~1120 km² of land (≈330 km² of drawn sea built out), dunes max
     ~10 m, top ~4 km (see HANDOFF), mud flats ~1 km² with 15 km³ of mud
     left in the water: next to diagnose. Meanders (`meander.py`) and
     lateral erosion (`lateral`) in; 0 oxbows so far.*
8. **Water through the volume, then caves.** Rivers and lakes on the
   lowest open floor (under slabs, through arches); seeps where the water
   table meets a face; at 4 m, the start of gullies the 30 m grid can't
   hold. Caves: lava tubes laid down with each flow (roofs that can't span
   fall in as skylights), sea caves along open joints, talus caves between
   blocks; solution caves only if a soluble bed (raised reef limestone) is
   added.
   *Started (2026-12-03): lava tubes (`tubes.py`) along the old flows'
   paths, carved in the volume before it weathers, kept within 400 m of
   where erosion opened them: 20 caves, ~11 km; skylights from the collapse
   rule. Scree: rock weathered off steep faces is shed as blocks
   (`volume.loose.shedFall`). Sea caves not yet.*
9. **Scale up** (~2× linear, peaks 3–3.7 km, Tenerife / Mallorca scale)
   once the island is right at this size; bake speed becomes a task.
   **Last, and only with Justin** (2026-12-04): not started until we both
   agree the island is ready. Everything before it stays on the autogrind.
10. **Construction: the volcano is built** (decided 2026-12-05). The
    island grows from the sea floor as shields of lava flows, carved while
    it grows. Pieces, each a setting (`construction` in island.json,
    `construct.py`):
    - *Hotspot and volcanoes.* The plate carries the ground over a fixed
      plume, so volcanoes are born along a track, each living through
      shield and post-shield stages (supply rising, peaking, waning), the
      next one starting before the last dies (Kohala, Mauna Kea, Mauna
      Loa, Kīlauea). The drawing seeds the track and the first summits,
      once.
    - *Rift zones by stress.* Dikes open across the least compressive
      stress: a new volcano's rifts run along its older neighbour's flank
      (it is buttressed there: Kīlauea's rifts along Mauna Loa) and its
      free flank spreads to the sea. Vents along rifts and at the summit,
      chosen by a position hash per eruption (no random numbers).
    - *Flows.* Each eruption's volume runs downhill from its vent and
      stops where it has spent itself; a cell keeps the lava's yield
      thickness for its slope (thicker on the flat), so flows fill valleys
      and pond in craters. Under the sea lava quenches: pillow mounds and
      hyaloclastite pile steeper, so the slope break at the shoreline
      emerges. Each flow records its age and kind (pāhoehoe near the vent
      and on gentle ground, ʻaʻā where fast and steep).
    - *Calderas and cones.* The summit collapses as its reservoir drains
      and refills with flows; post-shield and rejuvenated vents build
      cinder cones at their angle of repose, tuff cones where they meet
      water.
    - *Flexure.* The load bends the plate: the ground sinks under the
      construction, spread over the plate's flexural length, so old
      shields sink while young ones build (drowned valleys, reefs that
      keep up).
    - *The rock it leaves.* The layer stack and the 3D geology from the
      flows themselves (each flow a hard core between clinker, ash from
      explosive phases, a dense core of dikes and gabbro under each
      summit), replacing the pile laid along the drawn shape.
    Limits stated up front: a shield's slopes are gentle (5-10° above the
    sea), so on today's 43 × 65 km map the summits will likely come out
    lower than the uplifted 4.4 km (Haleakalā: 3 km on a ~25 km radius);
    that is the model's answer, not a cap. The sea floor starts at a
    platform depth (`baseDepthMeters`), not the abyssal 4.5 km: a full
    edifice from the abyss would spread past the map.

Flora track, alongside (added 2026-12-04; doesn't wait on the model
except where noted): **the tropical high-island flora corpus** (Justin's
`island-flora-corpus-v2.zip`, v0.2). It holds 170 species-inspired
records (Hawaiian 110, Mascarene 44, Indo-Pacific tidal and marine 16),
each with:
- niche windows: elevation, rain, substrate, light, salinity,
  waterlogging, pH and rootable depth;
- root architecture and strength priors, and litter class;
- a deterministic stylised mesh generator at four LODs.

Beside the records: 40 stand types (communities) with strata,
member weights and density, and patch lengths; 17 substrates;
contextual rules; succession pathways; and 32 sources. Its tests pass.
Why it fits: since 2026-12-03 the island is tropical (~20°, Hawaiʻi /
Réunion) with a 4+ km summit, mangroves and a cloud belt. The ecology
still runs the 16 Canary / Madeira types chosen when the island was
Canarian (laurel, Canary pine, cistus, broom). The corpus covers this
setting end to end: lagoon and seagrass, three mangrove zones, strand,
dry lowland, mesic, wet and cloud forest, bog (Alakaʻi), subalpine
māmane–naio, alpine cinder and summit cryptogams, which are the very
places PHENOMENA cites.
How it comes in. The corpus supplies parameters and plants, never
placement: its communities have elevation windows for its own 4000 m
reference island, and placing by them would be drawing by elevation.
1. **Vendor the data** (the JSON and `geometry-core.mjs`, not the
   preview) under `tools/island/flora/`; the bake reads it. *Done
   2026-12-04 (tests pass in place).*
2. **Surface age and substrate.** A surface-age field from the
   built flows (step 10: each flow records its age and kind; older north,
   younger south comes from the hotspot track), and each cell's substrate from the volume's
   ground state plus that age. Bare lava and cinder on young flows;
   andisol aging to leached oldsoil (the Hawaiian chronosequence's
   N → P limitation); colluvium, alluvial, sand, tidal sand, mud, fresh
   muck and bog from the ground and the water; coral rubble once reefs
   exist.
3. **New plant types for the ecology.** About 20–25 functional types
   drawn from the corpus's community dominants replace the Canary 16, in
   the same competition model (`ecology.json` pfts: trapezoid windows,
   three layers, light). The windows are converted, not copied:
   - elevation becomes temperature through the ecology's own lapse rate,
     so the ice-age climate shifts the belts;
   - rain is used as is;
   - substrate is read from step 2;
   - salt, flood and light come from the fields we already have.
   Judged against the real zonation: Mauna Kea's treeline ~2800–3000 m
   and alpine cinder above, the cloud forest band, Kauaʻi's
   bog-on-plateau.
4. **Stands.** Each cell's dominant type picks the corpus community
   that fits it best, and the community gives each stratum's species
   mix, density and patch length. Its patch mosaics come from hash noise
   (principle 1), not white noise. This closes "the second-most-common
   type in a stand".
5. **Roots into the soil (roadmap 6).** Per-type root cohesion from the
   corpus's bounded mixture (`mixedRootCohesionKPa`, root depth against
   rootable depth) replaces the one `rootCohesionMeters`. Litter class
   sets `organicMeters`, and ground cover sets the wash reduction.
6. **Plants in the browser.** The corpus meshes at LOD 2–3 (28–296 /
   8–22 triangles) as fixed prototypes: a few per taxon, chosen by a
   position hash, deterministic. LOD 0–1 only within tens of metres
   (LOD 0 reaches 44k triangles). Far views stay colour plus
   `forest.js` crowns, sized and coloured from the communities'
   `landscapeLOD` height, cover and colour. This replaces the
   Canary-species foliage plan.
7. **Marine stands** (seagrass in lagoons by light at the bottom: the sea
   depth and the bed optics are in place), after reefs.
Limits, stated by the corpus and kept in view:
- Every number is an uncalibrated design prior, so it is a starting
  point and never a target to tune toward. Nutrient indices (N/P/K) stay
  out until something measures them.
- The species mesh generator takes a fixed seed. That is deterministic,
  but prototypes are baked once and chosen by hash, not generated with
  seeds at runtime.
- Its Three.js adapter was never run, and its meshes are stylised, not
  botanical.
- **Hawaiian and Mascarene stands (settled with Justin, 2026-12-04): each
  keeps to its own areas, blending and mixing on the borders by the
  model's data.** No drawn regions. In each place the two analogs' best
  community fits (climate, substrate, age, water) are compared. The
  comparison is smoothed over a regional scale (a setting, a few km), so
  each analog holds coherent ground. Where the fits come out close, the
  border's stands mix the two in proportion to their fit (step 4).

Browser track, alongside: seasonal colour; a drier lee for the dry types.

Not yet: features (buildings, paths, …).

### Shaping rules to retire

| Rule | Where | Retired by |
|---|---|---|
| ~~Uplift pulled toward the drawn target~~ | `erode.py` (`erosionAnchorPull`) | 3 (retired) |
| Uplift rate field and starting heights from the drawn biomes; the spine; intrusions under drawn biomes; the pile along the drawn shape | `erode.py`, `bake-heightmap.py` | 10 |
| Sheet lava in a band sweeping south | `timeline.Volcanism`, `timeline.lava` | 10 |
| ~~Volume weathers only where the 2D soil is thin~~ | `bake-volume.py` (`exposedSoil`) | 2 (retired) |
| ~~90% of the weathered rock deleted~~ | `bake-volume.py` (`debrisShare`) | 2 (retired) |
| ~~Bare = mesh 0.75–3 m off the 2D height; separate colour rule~~ | `surface.py` (`offSoilMeters`), `bake-volume.py` colours | 1 (retired) |
| ~~One area threshold for channels~~ | `channelMinAreaKm2` | 4 (retired) |
| Hollows refilled as lakes after the evolution | `settle_lakes` | 5 |
| Riverside wetness as a fixed band; groundwater as height above stream | `riparianMeters`, ecology HAND | 5 |
| ~~Lake beds at a set depth and shore slope~~ | `bake-heightmap.py` (`lakeDepth`, `lakeShoreSlope`): only with `lakesFromDrawing` now; emergent lakes keep the evolution's ground | 5 (retired 2026-12-03) |
| River channels cut to a fixed profile; courses snapped to the floor | `bake-heightmap.py`, `snap_courses` | 5 |
| ~~Coast floor: land lifted to a minimum slope from the shore~~ | `coastMinSlope` → 0 | 7 (retired) |
| ~~Coast steepest slope and the sea floor from a distance function~~ | `bake-heightmap.py` (`coastMaxSlope`, `seaShelfSlope`); still in the `else` branch | 7 (`seafloor`) |

### Measures to add to `check.py`

From the audit, so each step is judged by numbers as well as by eye:
3D bare share by slope band vs the 2D ecology's; mesh minus 2D height by
soil depth; share of near-planar 1 km windows on steep ground; valleys
crossed per contour band; depth and ground slope of lakes in flat basins;
coarse share on shores by side; and, from the old list, that every major
valley carries a river.

## Design history

What was built and decided before the reset, in order. Details are in the
git history, `home/AUDIT-2026-12-02.md` (the earlier screenshot rounds and
their fixes) and `home/BROWSER-HANDOFF.md` (data contracts that still
hold).

- **Measuring** (done): `check.py`, `--quick`, `--set`, `experiment.py`.
- **Canary-style drama + continuous east spine**: incision dominates creep
  (creep 1000 → 100 m²/step) for barrancos; uplift reaching ranges ~1.5 km
  wide (at 4 km the north ridge never rose); the tectonic spine (cheapest
  path through the drawn highlands, crest floor, hard basement core),
  passes ~650–950 m; peaks ~2.7 km.
- **Lakes and rivers**: lakes found in every evolution step (water stands in
  hollows, drops its load, outlets cut down); drawn lakes no longer dig
  bowls (`lakesFromDrawing` false; their radial bowls had cut a perfect
  circle into a gorge); rivers entirely emergent (drawn strokes ignored),
  Rho8 routing with a fixed roughness (plain steepest-descent ran channels
  along the grid's eight directions); courses snapped into their valley
  floors; checks: surfaces only fall, every river ends in sea / lake /
  river, a fed lake has an outlet, widths never shrink.
- **Material first, one volume** (decided 2026-11-29 / 11-30): the island is
  rock and loose material before anything is simulated, baked as one solid
  and one mesh, replacing the browser skin, the heightfield rock relief and
  the tile pyramid (a heightfield can't hold an overhang, a slab with water
  under it, an arch or a cave).
- **The rock model**: beds of irregular thickness and hardness, folds,
  jittered and segmented joints, block weakness, sheeting joints; then
  (2026-12-01) a volcanic pile of lava flows with clinker, ash formations,
  dikes, crystalline cores; joints confined to their flow (2026-12-02;
  through the whole column they read as city streets). Faults exist but are
  off (they read only as straight clefts). No sine waves or regular
  spacings anywhere.
- **Loose material in 2D** (2026-12-01): fines and coarse, shallow
  landslides and debris flows (fans), saprolite. `rockMaxSlope` 2.5 → 1.5
  removed the 2D bake's comb of spires and diagonal streaks.
- **The volume**: 3D weathering front by hardness; base level 'drainage'
  replaced the water mask (rock fins carrying rivers, chasms beside lakes);
  `weatherMeters` 110 → 50 (crests were being weathered twice); the loose
  layer poured on the weathered rock and settled at repose (replacing a
  soil height rule that stood 1 m of soil up as 20 m pillars); shared
  quantisation grid for mesh pieces; lake cells need one level at all four
  corners.
- **Ecology** (2026-12-01): simulated from the landform only, 16 Canary /
  Madeira plant types in three layers, cloud belt with fog drip, then
  re-run per mesh vertex with 3D light. "Bare rock for plants = mesh off
  the soil surface" was kept at the merge; the audit reverses it (step 1).
- **Browser**: GPU forest with continuous level of detail, plants kept out
  of water, crown shadows on slopes, a cheap far shrub level, NaN pixels
  fixed.

## Working agreements

- One session owns both sides again (2026-12-02): the model (landform,
  materials) and the browser (ecology, what grows, how it looks). The
  split of 2026-12-01 and the interface it defined are recorded in
  `home/BROWSER-HANDOFF.md` (the data contracts there still hold); its
  open items are listed at its top.

- **Talk science, not just code** (2026-12-03): the user is genuinely
  curious about the processes behind the features. When discussing the
  model, ground it in the real process and the real places, use the code
  as a window into the science, and leave room for questions. Explaining a
  phenomenon for its own sake is part of the work.
- **Keep going** (2026-12-03): the roadmap is a slow grind, one piece at
  a time. Don't stop at the end of a piece to ask what's next; choose the
  next one from the map (unordered since 2026-12-04: "The map: no order"). Stop only when you genuinely need the user to fix or decide
  something you can't (a broken tool, an access you lack, a question of
  taste or scope only they can answer).
- **Architectural calls are yours; alignment is on limits** (2026-12-03):
  do what is right for the vision (an accurate-ish island where real
  natural phenomena emerge from the modelling). What you and the user must
  be on the same page about is the model's limits, blockers, shortcuts and
  scope: say plainly when a feature needs a shortcut (a placed rule, a
  threshold tuned to a look), when the grid or the compute can't hold
  something, when a process is out of scope. Record it in
  `home/PHENOMENA.md` and the report; never paper over it.
- **For each feature, A / B / C**: how it forms in nature; the component
  processes, implemented, and what the model produced; whether a wrong
  result is wrong behaviour or missing conditions. Written up per feature
  in `home/PHENOMENA.md`.
- Settings, not constants; no speculative additions.
- **Lab test before a diagnostic bake** (2026-12-06): when a process
  misbehaves or is new, first isolate it in a quick lab (seconds to a few
  minutes: the process alone on a synthetic setup, like
  `tools/island/diag/spreadlab.py` for flank spreading) with a metric that
  measures the defect itself, not a proxy. For grid artefacts, run it again
  rotated and diff, and check the axis-aligned gradient share. Iterate there
  until it is right, then go up a level (`diag/ctest.py`, construction
  only), and only then to a quick or full bake. Overlap with the drawing is
  not a quality measure: the drawing gives scale, form and the
  north-south chain only.
- **No feature bakes until every feature has a lab** (Justin, 2026-12-07:
  a standing ban). First give every open problem and every feature on the
  wins list a lab with its own metric; bakes wait until that list is
  covered. A process that can't be labbed is raised with Justin, not baked
  around. What goes into a bake must already be coherent: a bake that finds
  a bug or a result a lab could have shown is wasted. Bakes are spent only
  on what needs one: the whole island's timing (how the processes meet over
  the run, on the real map) and what only shows at full size (seams, the
  3D pass's offset across the map, memory, the look from afar).
- **Resources up front** (2026-12-07): before a bake, each stage's memory
  and time are estimated (measured at small sizes and extrapolated, the
  peak named); never run a whole bake to see where the memory explodes.
- When a piece is done: serve with `node tools/visual-harness/serve.mjs
  --port 8123` and check http://127.0.0.1:8123/ (`tools/island/diag/shoot.mjs`
  takes headless screenshots from given viewpoints).
- **Commit freely** at good checkpoints (2026-12-03): no need to ask.
  Pushing `main` is the pushzip tooling's job, only when asked.
- The live state and the next steps are in `home/HANDOFF.md`; keep it
  current for whoever follows.
- The old city at `/world/` is separate; don't touch it unless asked.
