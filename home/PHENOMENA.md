# How the island's features form, and what the model gives them

A working review, 2026-12-03. For each feature: how it forms in the real
world, what it needs to form, and what our pipeline has: the simulation
(2D bake), the solid (volume), the plants (ecology) and the browser. The
last part lists the gaps and the order they're worked in. Results and
diagnoses are added under each feature as the work lands (**Result**,
**Diagnosis**).

The pipeline's stages, for reference: `bake-heightmap.py` (the landscape
evolution in `erode.py`, then shores, rivers, groundwater) →
`bake-volume.py` (the solid: weathering in 3D, loose material, mesh) →
`bake-ecology.py` (plants) → `build-tiles.py` → the browser (`home/`).

---

## Reference palette (2026-12-03)

Each feature is modelled on named real places and the process that made
them there. Once settled, every feature below cites its locale(s) and
process, and the model is judged against them.

**Settled with Justin (2026-12-03):** tropical latitude (reefs, mangroves),
and an age gradient: **older in the north, younger in the south**. Snow on
the summit was first wanted above all; since 2026-12-04 it is not a
priority (the priority is more diverse, more legible phenomena). At 20° that's
not a trade-off but a matter of height: Mauna Kea (4207 m, 20°N) is
snow-capped most winters, and the ice-age snowline came down to about
3800 m there; ice that lasts the year needs ~4.7–5 km at these latitudes
(Puncak Jaya, 4884 m at 4°S, still has glaciers; Kilimanjaro, Rwenzori).
With no height cap the model decides if the summit gets there; a climate
cooling through the ice age gives glacial forms below today's snowline.

**The island's setting this implies.** Tropical latitude (~18–21°, like
Hawaiʻi or Réunion), so reefs and mangroves can grow and the trade winds
make a wet windward side, a cloud belt and a dry lee. Old enough that one
end is a deeply eroded volcano and another a young shield. High enough
that the summit was glaciated in the last ice age. A climate that changes
through the run (glacial cold and low sea, then today).

| Feature | Model on | The process there |
|---|---|---|
| Cloud forest, fog drip | Anaga and Garajonay (Canaries) | Trade-wind inversion traps a sea of cloud at 600–1500 m; trees comb water out of it |
| Extreme rain, and its desert | Waiʻaleʻale and the Alakaʻi Swamp (Kauaʻi); Polihale in its lee | Orographic lift against a high plateau: ~10 m/yr on top, under 0.5 m 20 km away |
| Highland bog | Alakaʻi Swamp (Kauaʻi) | Constant rain on a flat summit plateau over tight weathered basalt: a bog at 1200 m |
| Amphitheatre valleys, cirques | Nā Pali and Waimea Canyon (Kauaʻi); the cirques of Réunion | Groundwater sapping and heavy rain cutting into jointed basalt; old caldera floors |
| Giant sea cliffs | North Molokaʻi; El Golfo (El Hierro) | A flank collapse leaves a scarp; waves keep it vertical |
| Lava tubes | Kazumura (Hawaiʻi); Cueva del Viento (Tenerife) | Crusted lava rivers draining; skylights by roof fall |
| Karst, limestone caves, cenotes | Makatea of Mangaia and Niue; Barbados (Harrison's Cave); the Yucatán cenotes | Reef limestone raised by uplift (or by flexure from a neighbour volcano), dissolved by rain made acid by soil CO₂ |
| Reefs, lagoons | Bora Bora, Moorea | Fringing reef grows as the volcano sinks: barrier reef and lagoon (Darwin's subsidence sequence) |
| Mangrove delta, tidal flats | Rewa delta (Viti Levu, Fiji) | A volcanic island's river building a mud delta into a sheltered, tidal bay |
| Beaches by source | Punaluʻu (black basalt), Papakōlea (green olivine), reef coasts (white coral sand from parrotfish) | The beach is made of whatever the local rock or reef breaks into |
| Dunes and perched lakes | K'gari (Fraser Island); Maspalomas | Wind-blown sand; organic hardpans perch lakes above the water table |
| Oxbow lakes | Kinabatangan (Borneo) | A sandy lowland river migrating on a wide floodplain |
| Glacial summit | Mauna Kea (ice-age ice cap, moraines, Lake Waiau); Kinabalu (glacier-carved granite) | Ice-age snowline below the summit: cirques, moraines, a tarn, frost-shattered scree |
| Scree, columns, sea caves | Skye's Cuillin; Staffa (Fingal's Cave); Svartifoss | Frost on hard rock; cooling joints making columns; waves quarrying the columns |
| Dry lee, dragon trees | Socotra; Lanzarote | Rain shadow plus thin soils on young lava |
| Caldera lakes | Sete Cidades (Azores) | Collapse calderas filled by rain |

## The thread through all of it: a world that ends at the waterline

Most of what reads wrong on the coast comes from one architectural fact.
Until now **the sea was not part of the world**:

- In the evolution the drawn sea was a fixed boundary held at sea level, a
  flat plate with no floor. Rivers ran to it and their load went into a
  stock. Nothing could happen under water, and the coastline could never
  move: a delta couldn't build out, and a cliff couldn't retreat.
- After the evolution, the coast was reshaped by rules about distance to
  the drawn shoreline (a cap on how steep the coast may rise, a fixed shelf
  slope down to 80 m), and beaches were laid along that line as a strip.
- The volume made everything below −30 m solid ("the opaque sea hides it").
- The browser drew the sea as an opaque blue plane at 0 m.

So low ground near the sea was built by the tide, but it sat beside a
coast that was drawn, behind a beach that was painted on, with nothing
under the water at all. From the air that reads as brown pools behind a
fence, which is what it was. The changes below put the sea floor into the
simulation and carry it all the way to the screen.

---

## Mountains

**How they form.** A mountain range is a contest between rock going up
and rock coming down. Uplift (plates colliding, or on a volcanic island
the volcano itself building up and the crust bowing under its load) raises
rock. Rain, rivers, landslides and frost tear it down. Rivers cut down to
their outlet; hillslopes can't get steeper than the rock can stand, so
they fail and feed the rivers. Peaks are where uplift is fastest and the
rock is hardest. As erosion unloads the crust it floats back up
(isostasy), so the peaks can rise even as the valleys deepen. On real
volcanic islands like the Canaries and Madeira, the mountains are
**built** as well as uplifted: lava piles up into shields and cones,
calderas collapse, and whole flanks slide into the sea in giant
landslides. The great amphitheatre valleys of Tenerife (Orotava, Güímar)
are the scars of those slides.

**What it needs.** Uplift; stream incision; hillslope limits; strong and
weak rock in 3D; isostasy. For a volcanic look: construction and flank
collapse.

**What we have.** Uplift from the drawing's broad heights, stream power,
creep, slumping, landslides, isostasy, a 3D geology (crystalline cores,
lava and ash beds, dikes, joints), and weathering in 3D in the volume.
This works, and it's what the island does best.

**Gap.** No volcanic construction (cones, flows filling valleys,
calderas) and no giant flank collapses. **Decided 2026-12-05: the volcano
is built** (ISLAND.md roadmap step 10): the uplift from the drawing's
heights is replaced by shields of flows from vents and rifts, sinking
under their load, carved as they grow.

## Highlands (plateaus)

**How they form.** Flat high ground survives where a tough, flat-lying
layer caps the land (a stack of lava flows, as on Madeira's Paul da
Serra), and where the rivers are still too small to have reached it.
Erosion eats the plateau from its edges inwards: rivers cut back headward
in steep gorges (barrancos), and the plateau shrinks between them. The
interior stays flat because water there is spread thin.

**What it needs.** Flat-lying resistant beds; uplift that is broad rather
than peaked; enough time for the edges, not the middle.

**What we have.** The lava and ash beds lie along the old volcano's
surface, uplift comes from the drawing's broad shape, and barrancos cut
back into it. Present and working.

## Swamps: mangrove delta and salt marsh

**How they form.** A coastal swamp is low, flat ground the tide floods.
It builds where a river brings mud into sheltered water: waves are too
weak to stir the mud back up, so it settles. Each flood tide carries mud
onto the flat and leaves it there as the water stills at high tide. The
flat rises until only the highest tides reach it, so marsh and mangrove
platforms sit just about at high-water level. Plants then lock it in:
mangrove roots and marsh grass slow the water so more mud drops, and
their peat adds height. The ebb tide drains the flat through a branching
network of **tidal creeks** that the water itself cuts. Mangroves need
warmth (sea above about 20 °C, no frost); where it's cooler the same
platform is salt marsh.

**What it needs.** Mud supply; shelter from waves; a tide; ground just
below high water; drainage creeks; warmth for mangroves; waterlogged soil.

**What we have.** Rivers bring the mud. Since this morning the tide builds
flats to high water, and the mud spreads under standing water. The
groundwater model makes the flats waterlogged, and the ecology grows
mangal (35 km²) and salt scrub on them.

**Gap.** Shelter has no cause in the model: there are no waves, so mud
settles on exposed open coasts too, the opposite of real life. There are
no tidal creeks, so the flats are bowls that the 0 m sea plane pokes
through as blotches. The sea floor in front of them is missing, so the
mud can only fill land that drowned inside the drawn coast. In the
browser the flats read as brown water: the sea plane at mid-tide cuts
across the flat, and there is nothing under the water to see.

## Beaches

**How they form.** A beach is the top of a slope of sand and gravel that
runs from the dunes down under the water, out to the depth where waves
stop touching the bottom (5–15 m). Waves do three things there:

- They **sort**: mud stays in suspension and goes offshore or into
  sheltered bays, while sand and gravel stay.
- They **push** sand shoreward in fair weather (the swash is stronger
  than the backwash) and pull it offshore in storms.
- They **drive it along the coast** when they arrive at an angle
  (longshore drift), building spits and barriers across bays.

The sand comes from rivers and from the waves grinding the coast itself.
On a volcanic island beaches are often black basalt sand or boulders, and
there are few of them, because the coasts are cliffs and the shelf is
narrow. The berm (the beach's flat top) sits at the height the waves run
up to. Dunes form behind it when dry sand blows off the beach.

**What it needs.** Sand supply (rivers, cliffs); wave energy that
depends on exposure; a sea floor for the shoreface; sorting of mud from
sand; onshore transport up to the run-up height; longshore drift; wind
for dunes.

**What we have.** `shore.py`, run after the evolution: the rivers' sea
sediment, drifted along the drawn coast, kept where the coast is exposed,
laid down as a strip up to a 2.5 m berm. Then dunes.

**Gap.** Everything happens after the landscape is finished and along a
drawn line. There is no shoreface underneath, no sorting (so mud fronts
the coast), and no sand from cliffs. In the browser the beach is a raised
strip with flats behind and an opaque plane in front: the "fence".

## Deltas

**How they form.** Where a river meets still water its jet slows and
drops its load: gravel and sand first, at the mouth, then the mud further
out. The deposit grows as a wedge with three parts:

- a flat top just at water level (the delta plain, with the river's
  channels on it);
- a steep front (the foreset) where sand avalanches down into deeper
  water;
- a thin, far-reaching bottom of mud.

A sandbar at the mouth splits the river in two (bifurcation). Over time
the channel builds its own bed up above the plain beside it, until a
flood breaks through to a lower, shorter route (avulsion). That's why
deltas fan out. The basin decides the shape: river-dominated deltas are
bird's feet (the Mississippi), wave-dominated ones are smooth arcs lined
with beach ridges (the Nile, the São Francisco), and tide-dominated ones
are funnels of channels and flats (the Ganges).

**What it needs.** Sediment; a water body deep enough to build into (a
sea floor); deposition where the flow slows; a foreset; avulsion (channels
re-found as the ground rises); waves and tide reworking the front.

**What we have.** Rivers carry sediment and drop it where water stands,
and channels are re-found every step, so avulsion can happen.

**Gap.** There's no sea floor, so the delta can't build out. It can only
fill drowned valleys inside the drawn coast. There's no foreset and no
reworking by waves.

## Scree

**How it forms.** Cliffs shed rock. Frost wedges water-filled joints
open (strongest where it freezes and thaws often, high on the island);
heat, salt and roots do the same lower down. The blocks fall and roll,
and pile up at the cliff's foot at their angle of repose (about 32–38°).
Gullies in the cliff funnel the falls, so scree builds as cones below
each gully that merge into an apron. Fresh scree is bare, grey and loose;
old scree gets lichen, then soil, then plants.

**What it needs.** Cliffs; a weathering rate on the face; the fallen
blocks to land at the foot; repose; vegetation that colonises slowly.

**What we have.** In 2D, rock steeper than it can stand falls as blocks,
and blocks have their own repose. In the volume, rock that can't span its
overhang falls and is poured at the foot. The colour is stony where the
loose ground is mostly blocks.

**Gap.** In the volume, the rock weathered back off a steep face was
thrown away: only the overhang collapses were poured as blocks. Most of
what a cliff sheds never reached its foot, so screes are thin.

**Traced (2026-12-03): slumping heaped single cells.** The 2D slump works
every move out from the same state and applies them together (so no
direction is favoured). A hollow below several over-steep neighbours took
half of each one's excess at once and ended far above all of them: a
500 m pit beside 500 m walls became a ~1,900 m single cell in one pass.
With `ERODE_SPIKES=30` the instrumented full bake showed ~400–660 cells a
step born between `pre-talus` and `pre-windb`, every step of the 30 m
level, knocked down by the next step's slides and rebuilt by its slump;
the bake ends just after a slump, so ~900 baked in (the "coarse piles"
of the plume bake). Falling material fills a hollow up to its rim, it
does not heap above its source. Fix: a cell takes in at most half its
smallest gap to the cells feeding it, and each feeder sheds only what its
receivers take (same pit: fills to ~385 m against walls easing to ~460 m).
Full bake `out/exp/talus`: spikes over 100 m 914 → 0, over 20 m 1,766 → 11, loose max 718 → 376 m. (The top moved 1.6 km and rose 4,194 → 4,416 m with the same slope spread above 2,500 m: a different history once the summit area stopped cycling spikes; watch it.)

## Oxbow lakes

**How they form.** On a gentle floodplain a river doesn't run straight.
At every bend the water flows fastest round the outside, and a spiral
flow sweeps the bed toward the inside. So the outer bank erodes and the
inner bank grows a sandbar (point bar), and the bend migrates outward and
downstream. Bends grow into loops until two meet across the narrow neck;
in a flood the river cuts through, and the abandoned loop is sealed off
by silt at both ends and becomes an oxbow lake. It slowly fills to a
marsh. The loops' past positions leave curved scroll bars across the
floodplain. Meanders need a low slope, a bed of sand and silt, and banks
held together by roots or clay. Steep, gravelly rivers braid instead.

**What it needs.** Low-gradient alluvial valleys; a channel that can move
sideways (outer-bank erosion, point-bar growth, driven by curvature);
cutoff; abandoned channels kept as lakes.

**What we have.** Nothing that moves a channel sideways. On a 30 m grid
the rivers follow the steepest drop from cell to cell, so they wander but
can't meander.

**Gap.** A meander model: rivers as centrelines that migrate by their
curvature (Ikeda–Parker–Sawai / Howard–Knutson), with neck cutoffs left
as lakes, run on the reaches the evolution leaves gentle and alluvial.
Whether there's room on this island is part of the question: volcanic
islands are steep, and few of their rivers meander.

## Caves

**How they form.** On a volcanic island, caves are mostly lava tubes and
sea caves.

- **Lava tubes.** A runny lava flow crusts over on top while its interior
  keeps flowing, insulated. When the eruption stops, the molten core
  drains out and leaves a tunnel, often kilometres long, just under the
  surface, following the old flow downhill. Cueva del Viento on Tenerife
  is 17 km of them. Where the roof falls in you get skylights and
  roofless trenches (the *jameos* of Lanzarote).
- **Sea caves.** Waves hammer the cliff at the waterline and quarry out
  weak beds, joints and dikes. The notch deepens into a cave, caves on
  both sides of a headland meet as an arch, and the arch falls, leaving a
  stack.
- **Limestone caves.** These (the classic dissolution caves) need
  limestone, which this island doesn't have.

**What it needs.** Tubes: the lava formations, their flow paths down the
paleo-surface, and roof collapse. Sea caves: wave attack at the waterline,
weak beds and joints, and the coast's own retreat.

**What we have.** The volume can carry voids and overhangs. The geology
has lava formations. The wave band (`volume.waves`): near the coast, by
its exposure, the weathering front runs on for `meters` more (m of
travel at speed 1) in a band around sea level, at the rock's own speed,
so soft rock and open joints are cut deepest. It was a speed-up (`boost`)
until 2026-12-04, and that could never cut anything: the rock pass
starts each column's front above the 2D bedrock and runs it just long
enough to reach it, so the front gets to the waterline as its time runs
out, and a faster speed times no time is nothing (boost 2: 0.06 M m³
over 6 km² of coast, sub-voxel). Set to 0 (off) for now: tried at the
southern tip (8: 0.05 M m³; 40: 0.3 M m³), it only shaves a 4–8 m sheet
off the foot of a gentle slope, because **the island has no sea cliffs
to cut into**: within 60 m of the sea the ground stands at most 14 m
(99.9th percentile), within 120 m 35 m. Real volcanic islands of this
age (Madeira, the Azores, Nā Pali) are ringed by cliffs hundreds of
metres high, cut by the waves faster than the slopes above can lay back.

**Gap.** Lava tubes are carved (`tubes.py`, along old flow paths, kept
near where erosion opened them: 23 caves, ~14 km in full5). Sea caves
needed sea cliffs first: the evolution's coast came out low and
depositional everywhere (see Sea cliffs, below).

**Sea notches, second version (2026-12-04, on at `meters` 40).** With
full7's cliffs (24% of the coast), tried on its 45–55 m cliffs facing the
southern islet. The extra time per column cut 4–8 m slots 100–300 m long
through low benches, under roofs with no way in for the water. That is
impossible, so it was replaced. Now `volume._waves` runs a front per
layer of the band around sea level. It starts from the open water (air
over ground below the level, carrying that water's exposure) and goes
sideways into the rock at the rock's own speed, so it follows soft beds
and open joints. The collapse rule then drops roofs that reach further
than the rock can hold: notch, fall, retreat. At 20 almost nothing is
roofed (0.008 M m³ over ~5 km² of coast). At 40, 0.9 M m³ is cut and
0.1 M m³ of it is under ≥ 8 m of roof; 11% of the triangles overhang (from
1%); notches reach ~50 m into soft rock. At 80 they run 100–250 m in and
roofs fall over 3 M m³, too deep for notches (real ones: metres; sea
caves tens of metres). Full run of full7's volume at 40 (full7w) to judge
in the browser.

**What full7w showed, and the third version (2026-12-04).** No notch at
any waterline. The 17,400 m² of new overhang on the islet cliffs was one
sealed tunnel, ~12 m high at 33–48 m, running ~1 km along the coast
~150 m inland under ~20 m of ground, with no way out. The front had
passed freely through every "air" sample of the weathering front's
arrival times, including rock below the base level that the field later
turns back to solid, and the space the loose material fills. So it ran
inland 60 m under the hill. The collapse rule stoped up from it, and the
base clamp refilled the bottom. The "cut" measured before (0.7–0.9 M m³)
was almost all of this. The rock pass also tripled (92 min), all of it
in that phantom flooding. Now the water is only the air above the 2D
ground surface where that lies below the waterline, so a beach or talus
apron shields the rock behind it. The notch is cut in the final frame:
the rock pass runs first without waves (for the offset to the 2D
bedrock), then again on the coast's chunks with the waterline and ground
moved into the pass's frame. Inland chunks have no water to start from,
so they come out the same. On the same cliffs: 0.018 M m³ cut, all at
−4–0 m. Little, because the sea meets bare rock almost nowhere: the
evolution's coast is 76% sand, and its cliffs stand behind beaches and
talus. Real notches need the waves on the rock, so this waits on the
cliffs (see Sea cliffs: the coast's sediment).

**The frame, third pass (2026-12-04 evening; merged 74404e7).** The
volume gives the 2D bedrock its 3D form. A weathering front starts at a
surface S above the 2D bedrock E and runs a fixed time. S is set so that
the front, at the rock's own speed, arrives at E as the time runs out.
Where it ends off E, the "offset" is taken out of the whole column
afterwards. Two changes:

- *One frame.* A coarse pre-pass (8 m voxels) measures the offset first,
  so the main pass reads E, the layers, the saprolite, the base level and
  the waterlines in its own frame. Before, those were read ~24 m off,
  which mattered most for thin layers (lava, reef, duricrust).
- *(C: wrong behaviour, found under the first.)* S used the speed of the
  *intact pile rock* at E. But `_speed` weathers everything above E as
  the stack's top layer, with reef limestone dissolving at 3× and rotted
  saprolite at a fraction of fresh rock's strength. So on a reef coast
  the front crossed the ~80 m above E up to 3× too fast and spent the
  rest of its time digging below E. That was most of the offset, and
  because the soft zone is defined relative to E, moving the frame down
  moved the soft zone down with it: the offset fed on itself. On the
  south coast, the pre-pass found −26/−8/+0.7 m (p10/50/90), and the main
  pass found −20.7/−2.1/+1.0 m again. Now S uses the speed `_speed`
  actually gives the column's top (layer, rot), and what is left is
  −8.1/−1.0/+5.1 m: the shape the volume is meant to add (the side
  attack, harder and softer rock side by side).

What the fix produced on that coast (same 2D bake, master vs fixed):
about the same overhang area (0.29 km²), but in different places. At
today's waterline it fell from ~4,400 to ~600 m², and at −20..−5 m from
~35,000 to ~6,300 m². Those were mostly the front's overshoot under the
2D ground, not the waves. The band at the long ice-age low stand
(−60..−40 m) grew from ~45,000 to ~61,000 m². That is what the sea's
record predicts: the run's waves worked longest at the low stand, and
today's coast here is beach. The submerged terraces on Hawaiʻi's flanks,
tens of metres down, are the same story: features cut at a stillstand,
then drowned by the post-glacial rise.

---

## The timeline: one clock, and what forms on it (2026-12-04)

**The idea.** Everything formed at a waterline, a water table or a
climate line has to move with them. The evolution already runs one
ice-age cycle (the sea falls to −60 m, stays low, rises back), but only
the 2D cliff retreat read it; the volume cut today's waterline only.
Now one clock (`timeline.py`) drives five pieces, each its own block in
island.json (`enabled`), tested alone on synthetic grids
(`tests/test_timeline.py`, `tests/test_volume_timeline.py`) and measured
in `check.py` (`timeline`):

- **History** (`history`). Each step the evolution records where the
  waves worked on bare rock: land cells beside the sea whose rock reaches
  the waterline, by the exposure of the water beside them, times how bare
  the rock is (`exp(−loose / bareMeters)`: a beach shields it). Kept at
  the level in the rock's own frame (sea level − the cell's uplift so
  far), so later uplift or subsidence carries it: in the volume each
  record stands at that level + the column's final uplift.
- **Notches and sea caves at every waterline** (`volume.waves.fromHistory`,
  `volume._notch`). Per 4 m layer a front from the open air (above the 2D
  ground: never through the loose layer's place) into the rock at the
  rock's own speed, as deep as `metersPerWork` × the work recorded at that
  height (at most `meters`). Drowned notches at the low stand, raised ones
  where the land rose, smeared ones along the rise. The volume's solid
  fill moved from −30 to −90 m so the low stand has room.
- **Reef** (`reef`). Coral grows on rock under little loose cover, in
  light (full to 10 m, none below 40), warm water (sea 25 °C minus the
  ice-age cooling, `timeline.coolingAtLowStand`), clear water
  (`exp(−mud in the water / mudMeters)`: the rivers' plume leaves gaps at
  the mouths, as Tahiti's reef passes face its valleys), up to low water;
  it keeps up with the rise and drowns if it can't. A share breaks down
  to carbonate sand.
- **The layer stack** (`materials`, `timeline.Stack`). What the run lays
  on the rock is kept per column as up to six layers, top first: erosion
  takes from the top, uplift carries them. Limestone (reef), lava (fresh
  flows), duricrust (laterite), beachrock and eolianite. Each has its own
  hardness (the 2D erosion reads the top layer's) and solubility; the
  volume reads the top three (their hardness, and whether they dissolve).
- **Karst** (`karst`, `volume.karstCaves`, `conduits`). Limestone above
  the sea dissolves in the rain and swallows part of it; a stream running
  onto it from the volcanic rock loses up to `swallowKm2PerKm` of its
  water per km down the ponors (karst lab, 2026-12-07: without it the
  streams sawed straight across a 60 m limestone ring, as across basalt;
  with 3, blind valleys a third of the way in and a plateau, Mangaia's
  makatea). In the volume (3D lab on synthetic blocks, `diag/block3d.py`):
  **flank-margin caves** (Mylroie & Carew; Bahamas, Bermuda, Isla de
  Mona) where the freshwater lens met the sea at each old stand: the
  waves' work there (how long the sea stood) summed and faded inland over
  `marginMeters` (30), hollowed up to `maxShare` (0.4) through the rock's
  uneven porosity (rotated two-octave noise, `cellMeters` 14): chambers
  tens of metres across, in tiers at the stands (a limestone coast with
  stands every 15 m: voids peak at -12, 0, 12-16, 28-32, 44, 60 m).
  Until 2026-12-07 the work was spread flat over 300 m and half the rock
  hollowed: every soluble coast collapsed. **Stream caves** (`conduits.py`):
  the stream sinks at the contact, a vadose canyon takes it down to the
  water table (sea level at the spring, gently rising inland) and a
  conduit 4-8 m across (a voxel at least; real ones 2-10 m) runs under its
  old way on to a spring at the coast (Mangaia, Barbados's Harrison's
  Cave). Soluble rock weathers at its hardness's speed: the old 3x
  speed factor made it the weakest rock in the collapse rule (no roof over
  3 m) and buried karst in loose material.
- **Duricrust** (`duricrust`). The top of deep saprolite on old, stable,
  seasonally wet ground hardens into laterite: caps on old plateaus.
- **Beach sand by source** (`cement`). The reef's sand and the rivers'
  are summed at the coast (recent sources count) and mixed along the
  coast over `mixMeters`: the carbonate share of the beach sand (a
  provenance model, not a tracer: white coral beaches beside black basalt
  ones). Carbonate sand cements to beachrock between the tides and to
  eolianite in dunes above the sea's reach.
- **Volcanism moving south** (`volcanism`; to be replaced by
  construction, ISLAND.md step 10, decided 2026-12-05). The front of volcanic
  building passes from the north edge to the south through the run; each
  column gets the same total construction as before, timed by the front
  (old north, young south). After it passes, the ground subsides (the
  plate bending under the load: drowned valleys, room for a barrier reef
  and lagoon). Active ground gets fresh lava: the loose layer buried,
  saprolite and older layers made fresh rock, valleys filled. Writes the
  surface age (the flora track's step 2).

**Not yet** (noted, later): tuff and littoral cones where lava or a vent
meets the sea; columnar jointing (Staffa); olivine sand; a real sediment
tracer through every transport kernel (the provenance model stands in);
the browser's colours for the new materials and the white sand;
glaciers on the same clock.

**First results (full8, promoted 2026-12-04 ~22:30; its 2D on the code
before the debt merge, its volume on the merged code).**

- **Age runs north to south, as a hotspot island's does:** mean surface
  age 603 steps in the north against 230 in the south (`check.py` timeline
  block; it fails if the north isn't older). Like Kauaʻi's old,
  deeply cut north next to the Big Island's fresh flows, on one island.
- **Lava:** 2.9 km³ of fresh flows over 163 km² of land and 355 km² of
  sea floor. The sea-floor share is flows laid while the sea stood low,
  now drowned.
- **Reef:** 2.2 km³ of limestone over 161 km² of sea floor and only 2.5
  km² on land. The reef grew at the waterlines of the run and was drowned
  by the rise, a drowned reef rather than a fringing one at today's level.
  There's no raised makatea, because nothing lifts it.
- **Duricrust:** 6.7 km² of land, on the old north. Still small, but it
  formed.
- **Beaches:** 31% of the shore is white carbonate sand (median carbonate
  share 0.07, p90 0.96). Most beaches are black basalt sand, with a white
  minority beside the reefs, as on Hawaiʻi's young coasts.
- **The waves' record:** 69% of the waves' work on bare rock is now more
  than 20 m below the sea. The run spent most of its time with the sea
  low, so the notches and caves belong to drowned waterlines.
- **Volume:** the offset left after the pre-pass is −5.4 / −0.2 / +6.6 m
  (p10/50/90; full7 was −38 / −24 / 0). Overhangs cover 16 km², 14% of
  the ground's triangles.
- **Lakes: 0.** The meander stage cut off 6 oxbows, but all lie on the
  tidal delta plain (surface under 0.3 m), so they stay tidal creeks. No
  other basin held water. Not yet traced; candidate: the lava filling
  valleys in the south. (C: to find out.)
- **Land** 761 km² (full7 −60), top 4,471 m, 84 rivers.

## The real ice-age sea (2026-12-07, labs)

**(A) In nature.** For the last ~2.7 Myr the sea has risen and fallen with the ice sheets: 41-kyr cycles of ~50-70 m until ~1 Ma, then 100-kyr cycles down to -120 m (the Mid-Pleistocene Transition). Over the last 800 kyr the sea stood within 10 m of today's level only ~6% of the time, mean -62 m; it reached today's level ~7 kyr ago. So every high island's coast is a palimpsest: shelves cut at the low stands (Hawai'i's at -60 to -120 m), drowned reefs and terraces (Kohala's, the Huon staircase where the land rises), and today's cliffs, beaches and mangal cut or built since the last rise, often on what the earlier highstands left (MIS 5e at ~125 ka, +6 m). Active cliffs need the sea to come back to them; lagoons are kept open by the rises outpacing the interior's coral and by the low stands' karst (Purdy).

**(B) The model.** `seaLevel.record` (off by default; `erode.sea_level`): Bintanja & van de Wal (2008), global sea level 0-3 Myr from the LR04 benthic d18O stack through an ice-sheet model (`tools/island/data/sealevel-bintanja2008.json`, 1-kyr means), the run spanning its last 2400 kyr (~2.67 kyr a step); the climate's cooling scales to the glacial maximum. It made the model's clock explicit, and the coastal rates tuned without one became wrong:
- *Exposure was stale* (fixed): the waves' exposure was found every 10 steps; at a deglaciation (~30 m a step) the new shore kept a lowstand coast's exposure. Now also whenever the sea moves 2 m.
- *Cliff retreat was capped at half a cell a step* (fixed: substeps). Real jointed basalt under big swell: ~1-10 cm/yr (Sunamura). Coast lab (record, 150 m of sinking), retreat 100 m a step (3.7 cm/yr): cliff on 54% of the windward coast, rise within 150 m 68/93 m, an ~80 m face over a narrow platform and the lowstand shelf at -50..-130 m (old one-cycle sinking: 65%, 84/120 m).
- *Reef growth*: 2 m a step (0.75 mm/yr) drowns at the last rise (~10 mm/yr); 20 m (7.5 mm/yr, Holocene Acropora in Tahiti and Barbados) keeps the crest on 100% of rays, lagoon 15% (with the exposure fix).
- *Wave breaking* on the reef crest no longer costs the windward cliffs under the record (58% with `breakDepthMeters` 2; 0% on the old curve): calm shore behind the reef 47 -> 76%.
- *Mangal*: 12 km2 of peat in the reef lab, most of it drowned by later rises (Belize's drowned mangrove peat); at today's level ~1.2 km2, the intertidal area's limit. The back-reef flat at -1..-3 m (18.6 km2) is Pohnpei's mangal ground once sediment builds it to the tides: next.

**(C)** The single slow cycle was a missing condition (the handoff's lagoons, t5's lost cliffs); the stale exposure and the half-cell cap were wrong behaviour that only a moving sea showed. Not yet: the makatea and karst labs on the record, the volume's fill (-90 m) above the record's low stands (-125 m), the farLoad lift against the cycles (terraces on a rising coast), dunes and eolianite of the low stands (Bermuda).

## Sea cliffs

**How they form.** Waves undercut the coast at the waterline and the
face above falls; the cliff retreats, leaving a platform below it. A
cliff stands where the retreat outruns the slope's laying back, and its
height is about the retreat times the slope of the land being cut into.
Sand at the foot shields it: a beach breaks the waves before they reach
the rock. Steep volcanic islands with narrow shelves (Madeira's north
coast, the Azores, Nā Pali) are ringed by cliffs of hundreds of metres;
beaches there are a minority of the coast (Kaua'i ~40%, less on Madeira
and Hawai'i Island).

**What the model gives it.** erode `_sea_bed` step 1: the land cell at
the sea is lowered as the face is carried back `cliffRetreatMeters` a
step at full energy (by exposure, energy at the foot, hardness). Until
2026-12-04 it sank by a share of its own remaining height (ever slower:
a ramp); now it loses the face's height times retreat/cell (the face
being the highest land at the edge), a steady retreat.

**What it produced (quick bakes, 2026-12-04; cliffs.py in the scratch:
share of the coast with ground 20 m up within 60 m).** Baseline mq4 4.4%,
with 76% of the coast under more than 0.5 m of sand and the sea bed
under 26 m of loose material on average. Retreat ×5 (cl10): 3.9%, the
coast only more ragged. The steady face (cf2): 4.3%. Neither rate nor
geometry is the limit: **the coast is buried**. Where it is bare rock
(5% of it) it stands 28 m within 150 m at the median, against 8–9 m on
sand. The rising, eroding island floods its shelf with sediment and
nothing takes it to deep water (real steep flanks shed it by slope
failure and canyons). Steeper submarine flank 0.25 instead of 0.1
(fs25): 8.6%; bed diffusion ×10 (bd10): 9.3%, sand 62%; **both
(fsbd): 17.8%, sand 54%**, coast relief p99 within 300 m 75 → 128 m.
Adopted. Its cost: land 1059 → 877 km² (quick bake); the aprons that
built the coast out over the shallows are gone, the southern tip is an
islet across a strait, the south-west bay deeper.

A longer stillstand at today's level (`riseShare` [0.55, 0.65], quick
ss35, with the adopted settings) gives *fewer* cliffs: 17.8 → 10.7%. With
more time at one level, the rivers and the surf build beaches and deltas
over the coast faster than the waves cut it. The supply wins, so the sea
level history is not the lever; kept as it was.

**Gap.** Still far from a cliff-ringed island. The giant cliffs this
palette cites (North Molokaʻi, El Golfo on El Hierro) are not wave-cut
from a gentle flank. They are the scarps of **flank collapses**: a
sector of the volcano slides into the sea in one event (Nuʻuanu,
Wailau, El Golfo: tens to hundreds of km³), and the waves then keep the
headwall steep. The model has no flank collapse. It is the next process
for cliffs, a deep-seated slide of the volcanic pile, distinct from the
surface slides the evolution already has. Also still open: the slope
laying the face back at the evolution's 60 and 30 m cells.

**Flank collapse, first version (2026-12-04, `flankCollapse`, off).**
erode.flank_collapse: a deep slab on the plane from each point down to
the sea (the ground smoothed over 3 km), FS from friction, pore pressure
and rock-mass cohesion, the slab no deeper than a quarter of the relief
(else every coastal hill fails). One flank at a time (an area across a
ridge fell to both coasts). Open to the sea, and a rest period
(`recurrenceSteps`) after each. Without the rest period it ran away, one
sector retrogressing at every check: fc1, four collapses of ~90 km³, a
bay into the summit, but the coast with 50 m within 150 m went 16 →
24%. With it (fc3–fc5) there is one collapse at step 650 (17–33 km³,
the east flank). It takes mostly the lowland's loose apron, and the
rivers and waves refill the scar within 150 steps: cliffed coast
17.8 → 18–19%, no amphitheatre left. The summit face, the real driving
relief, never fails: the slope measured to the sea is gentle up there.
Next version: drive it by the face's own relief and steepness (the
headwall to come), not the mean slope to the coast. Left off.
full7's coast settings alone give 24% cliffed coast, enough to test sea
caves on.

---

## What was built for the coast (2026-12-03)

1. **The sea floor as a landform** (in the evolution). The submarine
   flank of the island is ground like any other. The sea is wherever the
   ground lies below sea level, joined to the open ocean, re-found every
   step as sea level falls and rises, so the coastline is emergent. Under
   the water:
   - **waves**: an exposure from fetch and wind; energy fading with depth
     below a wave base;
   - **wave erosion** of rock at the waterline: cliffs retreat, a
     platform is cut, and the waves make sand and gravel;
   - **sorting**: waves stir mud into suspension; it settles only in
     quiet water (deep water or sheltered bays);
   - **onshore transport** of sand and gravel in the surf zone up to the
     run-up height: beaches and berms;
   - **downslope transport** of the bed, weaker with depth: shelves,
     delta foresets;
   - the open ocean at the map's edge as the final sink.

   The rivers' load builds into the sea where it arrives, so deltas build
   out. This replaces the drawn-coast rules after the evolution and the
   strip beaches.
2. **The browser's sea**: see-through where it's shallow (sand, rock and
   mud visible under the water), the seabed tinted by its depth, a fresnel
   sky reflection at grazing angles, the sea floor meshed by the volume.
3. **Scree**: rock weathered off steep faces falls and is poured at the
   foot, instead of being thrown away.
4. **Meanders and oxbow lakes**: a centreline migration model on the
   gentle alluvial reaches.
5. **Lava tubes**: in the geology, along the old flows' paths, then left
   to the volume's collapse rule (skylights).
6. **Tidal creeks**: the ebb's drainage cut into the flats. These may
   partly emerge from step 1 (the flats drain through the lowest paths);
   otherwise, a process of their own.

---

## Where each stands (2026-12-03 evening)

Results are from the quick bakes `out/exp/s5`–`s10` (60 m last level).
The sections above describe the gaps as they were in the morning; this is
what was built since, what came out, and the diagnosis (wrong behaviour
in the model, or missing conditions).

**Mountains.** Not worked on today. The top rose from ~3.3 to ~4.0 km once
the sea floor became ground. **Diagnosis (likely conditions, unconfirmed):**
the ice-age low stand now drops the rivers' base level to −60 m, valleys
cut deeper, and isostasy lifts the peaks as the valleys unload the crust
(a real effect). Still missing: volcanic construction (cones, flows
filling valleys); the steepest tail near the tops.

**Highlands.** Not worked on today.

**Swamps (mud flats, marsh, mangal).** Built: the sea floor, waves and
exposure, the plume, the tide (1.5 m), the flood tide carrying the sea's
mud onto the ground beside it (it never could before: the transfer went
by bed slope, and the sea bed always lies below the flat), tidal creeks,
a longer stillstand. **Result:** ~32 km² of ground below 2.5 m, nearly all
sand; ~1 km² of mud flat; ~15 km³ of mud still suspended at the end and
rising. **Diagnosis so far:** the old flats (75 km²) were mostly made by
the drawn-coast rules. With those gone, the conditions are mostly there
(mud, shelter, tide, time), but mud isn't reaching or staying on the
flats. That points at the model (the transfer limited by `room`, the
creeks taking room away, or settling too weak), not at missing
conditions.

**Traced (2026-12-03 late): wrong behaviour, in how the plume is held.**
The plume was a stock of mud per cell carried from step to step (each
step is centuries). A river mouth put a whole river's mud into one cell
each step, and it spread only ~300 m a step, so mouth cells held
kilometres of "suspended" mud (max 26 km in the full bake). Settling took
up to 30% of that a step onto the cell, **with no limit from the water
over it**. (I first blamed it for the full bake's 1,653 single-cell spikes
over 100 m, because every spike carried plume; but stranded plume sat on
826k land cells, so that proved nothing. The fixed bake still has 914:
they are ~400 m piles of coarse loose material on ~190 m valley fills,
another process: traced with `ERODE_SPIKES` to slumping, see Scree.) And a
cell that built up out of the sea kept its plume forever: 11.5 of the
22 km³ "in the water" sat on dry land. Real suspended mud doesn't wait:
within days a plume spreads kilometres (Waiapu and Eel River flood plumes
reach 10–30 km; on Molokaʻi's south shore the mud stays on the reef flat
within a couple of km), the flood tide carries it up the creeks over the
flats, and it settles where the water is quiet or leaves for the open
ocean. **Fix:** `erode._plume`, a steady state of spreading and settling
solved within each step (reach `plumeMeters`, settling by quiet water
times the tide's share, never above high water, creeks carry but keep
none, the rest to the ocean). Mass checked to the cubic metre on the full
bake's state. **Result:** quick bake (3 km reach) mud flats 7 → 20 km²;
full bake: intertidal ground 15 → 27 km², mud >0.5 m on it 9 → 16 km²,
no mud left in the water. Still small next to the Rewa's flats, and
most coastal ground is still sand: next, why the sand wins there.

**Beaches.** Built: wave sorting, onshore swash to the run-up, sand as its
own class, sand from the waves' own cliff cutting. **Result:** sand on
~90% of the coast, ~600 km² of land sand over 0.5 m, coastal sand 40–170 m
thick, ~330 km² of drawn sea built out into sandy plains. **Diagnosis:**
the beaches themselves behave; the amount is the question, a matter of
conditions: supply (sediment yield) against accommodation (the flank's
slope near shore; real volcanic islands have narrow shelves). Missing:
longshore drift (spits, barriers), storms moving sand offshore, black
basalt and boulder beaches by source rock.
**Traced (2026-12-03): the swash climbed every bump.** The shallows
were a checkerboard: a third of the cells from −30 to −1 m stood more
than 1 m off their neighbours' mean (land: 4%). Shoreward was "whichever
neighbour stands higher", so a one-cell bump took sand from both sides,
and the swash held every bump that cliff falls and river mouths drop
into single cells against the bed's diffusion (synthetic shoreface:
5 cm noise held for 400 steps with swash, gone in 100 without). Real
swash runs up the beach profile. Now shoreward is up the bed smoothed
over `onshoreProfileMeters` (300 m): the same test smooths and still
banks the sand at the shore. Quick bakes, same code otherwise: cells >1 m off their neighbours −30..−5 m 19.5% → 8.0%, −5..3 m 12.7% → 8.2% (land above 3 m unchanged), median 0.12 → 0.03 m; intertidal ground 37 → 47 km², mud on it 30 → 34 km². The largest source left was the river mouths (`ERODE_ROUGH=1` tally: the deposit stage): all of a river's sand and gravel dropped in the mouth's one cell and was pushed cell by cell to the deepest neighbour, building a one-cell finger at sea level out into deep water every step. Now it lays a mouth bar, spread over `mouthSpreadMeters` (150 m) of the water around the mouth, each cell filling to sea level (quick bake `out/exp/mouth`: the deposit stage turns from roughening to smoothing; mud on the flats 34 → 38.5 km²; roughness 60–400 m offshore unchanged). What remains is at the waterline itself (40% of sea cells within 60 m of land, part of it real beach-face curvature: berm and step) and below cliffs (80%, a few hundred cells: falls still land in the one deepest cell at the foot).

**Full bake with cliff aprons too (`full3`, promoted 2026-12-03):** waterline (−5..3 m) cells >1 m off their neighbours 15.1% → 11.2% against full2, coast land 6.1% → 4.5%; intertidal 37 → 60 km², mud on it 25 → 46 km²; gentle floodplain reaches 31 → 59 km (mouth bars build delta plain the rivers then cross). **Traced next: creep overshot on steep ground.** The roughness tally put creep, a diffusion that can only smooth, as the roughest stage at 30 m. Its flux is nonlinear (Roering): up to 1/(1−0.95²) ≈ 10× the linear rate near the critical slope; each step was split into passes by the linear rate only, so at 30 m cells (kd ≈ 0.12 per pass) a steep cell could hand a neighbour ~1.25× the drop per neighbour in one pass, overshoot, and swap places with it: a checkerboard on every beach face and cliff foot (>1% of cells sit at the cap, on land as well as the shore). At 120 m cells it stayed stable, so the fault grew with resolution. Now the split counts the nonlinear rate (~13 passes at 30 m instead of 2, ~1 s a step). Paired quick bakes `out/exp/crp0` (before) / `crp1` (fix): cells >1 m off their neighbours −30..−5 m 9.8 → 7.3%, −5..3 m 9.2 → 7.2%, 3..50 m 5.0 → 3.3%; grid-scale noise (four-neighbour curvature off half the diagonal one by >0.5 m) down in every band below 500 m. Above 500 m it doubled (3.0 → 6.2%): with the flux now delivered in full, steep high slopes shed their soil (bare rock above 500 m 1 → 6%, the noisy cells steep, slope 0.63, 17% bare) and the summit rose 4,283 → 4,602 m (bare rock wears slower). That is Roering's steep-face shedding, which the overshoot had been holding back by sloshing soil to and fro; the noise is on the exposed rock, another stage's. Traced next with the tally on the high band (`ERODE_ROUGH=500,4800`, quick bake `out/exp/hi1`).

**Dunes.** Two errors fixed. The sand was rescaled 16× too much (an old
bug, hidden while beaches were thin). The wind also took 60% of the whole
sand column; it now takes only the dry surface of the active beach (a
missing condition). **Result:** dunes max ~10 m, ~3 km² over 1 m (was a
5 km "peak"). Still a blanket, not ridges.

**Deltas.** Built: river load lands at the mouth and fills to sea level
(blocks and sand there, mud into the plume), the bed creeps (foresets),
under-water isostasy at the right density. **Result:** deltas and bay
fills build out. The bays had sunk 300–500 m as they filled while
isostasy used the on-land share (0.8, now 0.43): wrong behaviour, fixed.
To look at in the full bake: lobe shapes, avulsion, front slopes.

**Scree.** Built: steep ground sheds a share of its weathered rock as
blocks onto the slope below (`shedFall` 0.6). To judge in the browser.

**Oxbow lakes.** Built: meander migration (`meander.py`), lateral erosion
(`lateral`). **Result:** floodplain reaches 2.6 → 30 km, sinuosity p50
1.05 → 1.13, p90 up to 1.4; **0 oxbows**. **Diagnosis:** missing conditions
(there were almost no valley floors wide enough), now partly supplied by
lateral erosion. Next: are the reaches long and wide enough for loops to
grow to cutoff in the iterations given, or does the wall rule stop them?
The honest limit: a steep volcanic island has few meandering rivers, so
a handful of oxbows is the most to expect.

**Traced (2026-12-03): the meanders ran ~300 years.** Offline on full3's
courses: per step a bank moved 0.01–0.04 m (rate 0.02 widths a year at
measured migration rates: a bend of radius 2.5 widths moves ~1% of its
width a year, Hickin & Nanson 1984), so 300 steps moved it 3–10 m, under
half a channel width; the valley-wall rule never bit (0% of points), nor
the step cap. Loops need tens of widths. Now the pass runs for `years`
(7,000: the time at today's base level since the post-glacial rise slowed)
in steps of `yearsPerStep`. A second fault showed when the time step was
varied: the line was re-spaced by linear interpolation every step, which
shaves bends, so a finer step grew fewer loops (median sinuosity 1.95 at
5 years, 1.62 at 1). Re-spaced only once spacing drifts, the result
converges: sinuosity p50 2.05 at 5 / 2.5 / 1-year steps, **5–7 oxbows**
(loops 450–1,130 m) on the 15 km of floodplain reaches the offline test
finds on the final carved ground (the bake finds ~60 km). **In the
pipeline** (quick bake `out/exp/hi1`): 54 km of floodplain reaches,
sinuosity p10/50/90 1.35 / 1.69 / 2.34, **20 cutoffs, 3 oxbow lakes**: the
other 17 loops lie on delta plain below ~0.8 m, flooded at every high tide
(tide 1.5 m), kept as tidal creeks, not lakes. Full bake `out/exp/full4`
carries it.

**full4 in the browser (2026-12-04): rivers over the sea and across each
other.** Measured on its rivers.json against the bake's sea: 12.4 km of
course over the sea (2.7 the bake before), 11 crossings between courses
(1), 5 courses crossing themselves (0). Three faults, all in the process:
(1) **the bank check looked at the wrong bank**: points move by
`n * move`, so the bank a bend cuts into is at `+sign(move) n w`; the
code took `-`, the inner bank. The valley-wall rule has never looked at
the wall the bend was moving into, and the loops ran free: across the sea
(no ground there to slow them) and, curling on themselves, into the tight
spirals most of the "oxbows" were. (2) Each reach migrated alone: it saw
neither the rest of its own course nor any other river, so a bend swept
across a neighbour, and (3) a tributary's confluence stayed where the
main river used to be. Now (`meander.py`): all of a course's reaches
migrate together on the whole course; a bank needs ground to cut (where
the bank ahead is the sea the bend doesn't move: a mouth builds out as a
delta, much more slowly, not modelled); a neck anywhere on the course is a
cutoff; courses go largest first, and a bend reaching a larger river is
captured (it flows in there; its lower channel is abandoned); before it
migrates a course joins the larger rivers as they now lie (it ends at its
first contact with one: a bend swept over its lower course). Offline on a
quick bake's meander inputs: over the sea 0.9 km (0.9 before meandering,
7.9 with the old code), crossings 0 (12), self-crossings 2 (both from the
valley-floor snap, there before meandering), sinuosity p50 1.69, 12
courses joined earlier (11.6 km of lower course: the main river's belt
swept over it), 5 captures, **4 cutoffs, 1 on land** (the old code's 20
were mostly spirals and loops over the sea). Honest: a handful of oxbows
is what this island's few floodplains give. Full bake `out/exp/full5`.

**Lakes stood above their rims (2026-12-04).** In full4 most lakes'
water stood higher than the lowest point of the ground around them (a
64 ha lake at 7.3 m with its rim at 4.3 m; one at 13.6 m with its rim at
10.0) and about half of each lake's floor was above its water. The
cause: each lake's extent and level were taken from the ground right
after the evolution (level from the 120 m grid); after that the coast was
shaped, beaches laid and river channels cut through the rims, and the
lakes were never looked at again. Now the lakes settle on the ground as
it finally lies (`hydro.settle_levels`): over the ground (raised to the
river's water surface where a channel runs; the sea's surface is 0 m)
each lake falls to the spill level of the hollow at its deepest point
(never rises: one held below its rim by evaporation stays) and covers the
ground below that level connected to it; no hollow, no lake. On full4's
ground: lake water 4.8 → 1.6 km² (most of the loss was ground that was
never under water: the browser already showed water only where the
ground was lower), 52 → 21 lakes (31 were sub-hectare fragments); the
largest keep their levels and lose their dry halves (87 → 33 ha, 67 →
38 ha), two fall 1.1–1.3 m to their outlets.

**Longshore drift (2026-12-04).** Built (erode `_sea_bed` step 4): the
waves come from where the open water is (the fetches summed as vectors,
weighted toward the wind); in the surf zone (shallower than `surfMeters`,
and the swash) they carry sand and gravel along the shore at
`longshore` × energy × sin 2θ (the CERC form), down-drift; a headland
above the run-up stops it; past a coast's turn it runs on into deeper
water and builds it up. Quick bakes, no drift (mq2) vs drift: the 5 km
north-west estuary fills (a bar across its mouth, then the river's delta
plain behind it), coastline 294 → 283 km (smoother), land +11 km². A
first version pocked delta interiors with grid-scale pits: every surf
cell sent sand down-drift, and a lone surf cell (a pond, a channel bank)
had nothing coming in. A longshore current builds along a stretch of
surf zone from nothing at its up-drift end, so now a cell carries drift
only where the surf zone goes on up-drift of it: the pits are gone
(cut-off lagoons 104 → 88, as without drift). Not yet in a full bake
(full5 predates it).

**Caves.** Built: lava tubes along the old flows' paths, kept where erosion
opened them: 20 caves, ~11 km, 512+ enclosed voxels per chunk where they
run. Sea caves not yet (needs the evolution's wave energy at the coast
handed to the volume's wave band).
