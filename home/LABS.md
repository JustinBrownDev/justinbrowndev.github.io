# Labs: inventory and results

The one place for what has a lab, what doesn't, and what every lab run
found. Read with `home/ISLAND.md` (the design concept) and `home/HANDOFF.md`
(the live state). Started 2026-12-07 while the office PC runs the full bake
with the favoured defaults.

**Direction (Justin, 2026-12-07):** find more trees, don't climb for higher
apples. Breadth over polish: a lab for each thing the model does or the
concept wants, then **combo labs**, where a handful of processes meet to
make one feature (the feature lives in the interplay, not in any one
process). Results are recorded here, not scattered across handoff notes.

Code: `tools/island/diag/labs.py NAME` on branch `island-construct`
(worktree `C:/Users/justi/jweb-construct`), plus `lab3d.py`, `block3d.py`,
`spreadlab.py`, `falls.py`, `ctest.py`.

## 1. Every lab: built, stubbed, new

**Generated from `tools/island/diag/catalog.py` (island-construct): edit the
catalog, then `python diag/catalog.py md` and paste here.** Every process
in the model and everything the design concept asks for (ISLAND.md vision,
the map, steps 0-10, the Flora track, the rules to retire, the check.py
measures; PHENOMENA's palette and features; HANDOFF's open defects and tech
debt) has an entry: a fast test on this machine with its setup and metric.
`python diag/labs.py list` shows them; `python diag/labs.py NAME` runs a
built lab or prints a stub's card. Status: **built** (runs), **stub** (the
process is in the model, the lab isn't written), **new** (the process is
missing too: the lab is where it gets built), **later** (only with Justin).

74 labs: 17 built, 32 stub, 24 new, 1 later.

### Construction

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `lava` | built | Do lava flows build a shield free of the grid? | reach/volume harmonics (4-, 8-fold vs noise), profile convexity, aspect | Mauna Loa, Kilauea | ISLAND step 10 (flows) | 4-fold artefact open: D-infinity direction + separate lateral spread untried |
| `spread (spreadlab.py)` | built | Is flank spreading free of the grid? | rotation residual, axis-aligned gradient share | Hilina slump | ISLAND step 10 (vertical) | north-toe bars not reproduced yet |
| `ctest (ctest.py)` | built | What outline and top does construction alone give on the real seeds? | land km2, top, coast jaggedness | the drawing (scale, form, N-S chain only) | ISLAND step 10 |  |
| `collapse` | built | Which flanks fail, and do sectors come out grid-free? | km3 and factor of safety per cone, rotation residual | Nu'uanu, El Golfo | ISLAND map: no home (flank collapse); palette: giant sea cliffs | needs >=3 km, 12 deg, pore >=0.85; sector edges straight (residual 0.16); off in bakes |
| `rifts` | stub | Do rifts open across the least stress: along an older neighbour's flank, free flank to the sea? | rift azimuth against the neighbour's direction; vent spread | Kilauea's rifts along Mauna Loa | ISLAND step 10 (rift zones by stress) |  |
| `flexure` | stub | Does the load sink the island with the right moat, bulge and lag? | moat depth and radius vs the kei solution; subsidence rate over time | Hawaiian moat; Hawai'i 2.6 mm/yr, Kohala ~0.5 Myr | ISLAND step 10 (flexure) |  |
| `farload` | stub | Does the off-map island's bulge lift the old north as much as real arches do? | lift along the azimuth; terraces left per highstand | Lana'i's lift; Barbados, Huon terraces | old-side fudge (2026-12-07) | t5: the late lift abandoned the north cliffs: balance against cliff retreat |
| `caldera` | new | Does a draining summit reservoir collapse into a caldera and pit craters, and refill? | caldera diameter/depth, ring faults, fill | Kilauea, Moku'aweoweo, Sete Cidades | ISLAND step 10 (calderas and cones); palette: caldera lakes |  |
| `cones` | stub | Do postshield vents build cinder cones at repose, and tuff/littoral cones where they meet water? | cone height/width ratio (~0.18), slope ~30 deg; tuff cone count at the shore | Mauna Kea's cones; Diamond Head; Pu'u Hou | ISLAND step 10; deferred list (tuff, littoral cones) | tuff and littoral cones are new |
| `flowfield` | new | Do flows leave a legible mosaic: pahoehoe vs 'a'a, age, kipuka, inverted relief? | share 'a'a by slope/distance; kipuka count and size; flows ponded in valleys | Mauna Loa's flow field; kipuka at Kilauea | ISLAND step 10 (each flow records age and kind); Flora 2 and 4 need it |  |
| `lavadelta` | stub | Does quenching at the shore make the slope break and lava deltas? | slope above vs below the shoreline; delta area | Kilauea's 2018 delta; Kalapana | ISLAND step 10 (flows: pillows and hyaloclastite) |  |
| `plateau` | stub | Where does flat high ground come from (shield summits, ponded flows, old caldera floors)? | area above 1000 m with slope < 5 deg; plateau edges | Alaka'i (Kaua'i), Waimea | wins list: highlands; PHENOMENA Highlands (not worked on) |  |
| `geology` | stub | Do beds, joints and dikes give the hardness contrasts the landforms need? | hardness contrast per bed; joint spacing; dike share | Ko'olau dike complex | ISLAND step 10 (the rock it leaves) |  |
| `columns (lab3d.py)` | new | Do thick cooling flows joint into columns the waves can quarry? | column width, share of faces columnar | Staffa, Svartifoss | palette: scree, columns, sea caves; deferred list |  |

### Climate

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `rain` | built | Does orographic rain give a wet windward, a cloud belt and a dry lee? | windward/lee ratio, wettest/driest, height of the wettest, rotation residual | Wai'ale'ale, Hilo, Kawaihae | ISLAND step 7 (climate split) |  |
| `fog` | stub | Does the cloud belt put fog drip into the ground, not only into the plants? | fog water added in the belt (mm/yr) vs rain | Anaga, Garajonay | ISLAND map: no home (fog drip); BROWSER-HANDOFF open item | drip as water is new |
| `iceage` | new | Does the climate cool with the ice-age sea, moving belts and the snowline? | snowline and treeline through time | Mauna Kea: ice-age snowline ~3800 m | ISLAND vision (climate changing through time); settled direction |  |
| `glacial` | new | Does ice above the ice-age snowline carve cirques, leave moraines and a tarn? | cirque count, moraine volume, tarn | Mauna Kea, Lake Waiau; Kinabalu | palette: glacial summit; ISLAND map (climate and glaciers) | needs iceage |
| `periglacial` | new | Does frost shatter summit rock into scree and sorted ground? | loose coarse made by frost; patterned share | Mauna Kea's summit; Skye | ISLAND map: no home (periglacial ground) | needs iceage |
| `wind` | stub | Does wind abrasion lower crests and drop the load downwind? | crest lowering, downwind deposit | - | ISLAND (wind) |  |

### Water

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `groundwater` | built | Is the water table right: basal lens, dike-held water, springs? | table p50/p90 in and out of the dike complex, springs by height, seeping share | Kona, Hilo; Ko'olau, Waiahole | ISLAND step 5 | perched water missing (see perched); rivers' baseflow not yet |
| `perched` | new | Does tight ground (ash beds, hardpans) perch water above the table? | perched heads, perennial springs high in windward valleys | windward valleys' streams; K'gari's perched lakes | ISLAND step 5 (ash beds spill water at cliff bands); palette: dunes and perched lakes |  |
| `lakes` | stub | Do hollows become lake, marsh or dry flat by water balance, and do lakes sit on the final ground? | lake area/depth by climate; water above the rim (must be none) | Lake Waiau; Sete Cidades | ISLAND step 5; rules to retire: settle_lakes; check.py: lake depth and slope in flat basins |  |
| `sapping` | new | Does seepage at a wall foot eat valley heads back into amphitheatres? | head width/curvature, wall height, retreat rate | Waipi'o, Na Pali | ISLAND map: no home (sapping); palette: amphitheatre valleys |  |
| `wetlands` | new | Does waterlogged ground make bog and freshwater marsh (plateau bog, behind beach ridges)? | bog/marsh area, peat | Alaka'i Swamp | palette: highland bog; ISLAND map: freshwater marsh behind beach ridges |  |

### Hillslopes and soil

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `erosion` | built | Do rain, rivers, hillslopes and the sea carve a cone into a valley hierarchy? | valley depth, spacing, peak sharpness, wind/lee incision, harmonics | Kaua'i, Kohala | wins: mountains | weak valley hierarchy (deepest over median 2.0) |
| `slides` | stub | Do landslides scar steep wet slopes, and do roots hold them? | scar density and depth by slope and rain; runout; with/without roots | Ko'olau's slide-scarred walls | ISLAND step 6 |  |
| `talus` | stub | Does rock shed from steep faces into talus aprons at repose? | apron slope (~34 deg), coarse share at cliff feet | Skye's Cuillin | PHENOMENA Scree | talus caves between blocks (ISLAND step 8) not yet |
| `soil` | stub | Does soil depth follow rain, slope and age (the wet side deeper)? | soil and saprolite depth by rain tercile and slope | Kaua'i's deep oxisols | ISLAND step 6; audit (wet third held less soil) |  |
| `duricrust` | stub | Does a crust form on old, stable, seasonally wet ground? | crust area and thickness by rain and stability | ferricrete caps | old-side materials |  |
| `provenance` | stub | Does loose material keep its kind (soil, colluvium, alluvium, slide debris, lake fill) into the volume? | kinds by place; what reaches the volume | - | ISLAND step 0's remainder (boulder beaches, fans, storm ridges need it) |  |

### Rivers

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `rivers` | built | Do rivers and creeks reach the right density, and meander into oxbows on a plain? | channels, drainage density, sinuosity, oxbows | Kinabatangan | wins: rivers; PHENOMENA Oxbow lakes |  |
| `channels` | stub | Do channel heads start by slope and area, and do courses sit in their valleys without fixed profiles? | head area by slope; course off the valley floor; every major valley carries a river | - | ISLAND step 4; rules to retire: fixed profile, snap_courses; check.py: every major valley has a river |  |
| `lateral` | stub | Does lateral erosion widen valley floors by discharge? | floor width by drainage area | - | ISLAND step 7 (meanders and lateral erosion) |  |
| `waterfalls` | new | Do knickpoints form at a hard cap over soft rock, retreat, and leave hanging valleys? | falls count, step height, retreat, hanging valleys | Hi'ilawe, Waimea Canyon; Moloka'i north shore | ISLAND map: no home (waterfalls, knickpoints, hanging valleys) |  |
| `falls (falls.py)` | built | Where are the waterfalls in a heightmap (into the sea, valley heads, on streams)? | counts and heights by kind | Moloka'i | measure |  |
| `deltas` | stub | Do river mouths build deltas into a bay: lobes, fronts, avulsion? | delta area, front slope, lobes | Rewa delta | PHENOMENA Deltas |  |

### Coast and sea

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `coast` | built | Cliffs, platforms, beaches and mud: an open coast and a sheltered bay | shore rise, cliff share, tidal flat, mangrove ground, carbonate on land | Hamakua, Kohala | wins: sea cliff; PHENOMENA Sea cliffs | wave breaking needs one shoaling model |
| `reef` | built | Does a fringing reef on a sinking cone become a barrier with a lagoon? | crest alive, lagoon share/width/depth, limestone, mangrove ground | Bora Bora, Moorea | palette: reefs, lagoons | mangal drowned by the record: back-reef flat aggradation |
| `makatea` | built | Reef grown while sinking, then lifted: raised limestone | limestone on land, thickness, rim share, terraces | Mangaia, Niue | palette: karst | rim around a lower interior needs time |
| `mangal` | stub | Does mangal build its ground to the tides in calm warm water, and keep up with the sea? | peat by height band, area at today's level | Pohnpei, Belize, Rewa | wins: mangroves (#2) | lever: back-reef flats aggrading (measure/mgmeas.py) |
| `beaches` | stub | Are beaches sorted by exposure and made of their source (black, green, white)? | sand/gravel/mud by exposure; colour by source; spits | Punalu'u, Papakolea, reef coasts | wins: beaches; PHENOMENA Beaches |  |
| `shoaling` | stub | One shoaling model: do waves break on shallow platforms without killing the cliffs? | cliff share with breaking on, shore calm behind the reef | - | HANDOFF open (wave breaking) |  |
| `tidal` | stub | Do tidal flats build to high water, with creeks and drowned valleys refilled? | flat area to high water, creeks, mud on flats | Pearl Harbor (a ria), Rewa | ISLAND step 7; PHENOMENA Swamps |  |
| `dunes` | stub | Does the wind build dunes and foredunes downwind of dry beaches? | dune height/reach, foredune, ridges vs blanket | Maspalomas, K'gari; South Manitou's perched dunes | ISLAND step 7 (dunes) | still a blanket, not ridges |
| `cement` | stub | Does carbonate sand cement into beachrock between tides and eolianite on old dunes? | beachrock and eolianite area/thickness | Bermuda, Maha'ulepu | old-side materials |  |
| `storms` | new | Do rare storms throw boulder ridges and breach barriers (events, not averaged rates)? | boulder ridge height, breaches | - | ISLAND map: no home (events) |  |
| `parrotfish` | new | Does the reef make white sand (bioerosion) as the carbonate source? | carbonate sand yield vs reef area | reef coasts | ISLAND map: no home (biogenic reef sand) |  |

### Carbonate and karst

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `karst` | built | Do streams off a cone sink into a ring of raised limestone? | valleys crossing the limestone, incision, limestone left | Mangaia, Barbados | palette: karst, caves, cenotes | rivers map routes across limestone; cenotes (roof collapse into a conduit) not yet |
| `conduits (block3d.py + lab3d.py)` | stub | Do stream caves form where streams sink into soluble rock? | conduit length, depth, closed caves | Harrison's Cave | PHENOMENA Caves |  |

### Caves and the 3D volume

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `lab3d (lab3d.py)` | built | The volume pass in 3D on one chunk: overhangs, caves, notches, fallen rock | overhang volume/reach, closed caves, notches, fallen volume | - | ISLAND step 2 and 8 |  |
| `tubes` | built | Lava tube caves under a gullied shield | caves, length, sinuosity, roof depth, grid-aligned share | Kazumura, Cueva del Viento | ISLAND step 8 | tubes follow guessed paths; with flowfield they come from each flow |
| `seacaves (lab3d.py)` | new | Do waves quarry caves along open joints at the waterline? | cave depth and count at sea level | Fingal's Cave | ISLAND step 8; palette |  |
| `arches (lab3d.py)` | new | Do headlands notched from both sides become arches and stacks? | arches, stacks | - | ISLAND map: no home (arches and stacks) |  |
| `fluting (lab3d.py)` | new | Does rain sheeting down near-vertical faces flute them? | flute spacing and depth | Ko'olau pali | ISLAND map: no home (fluted cliffs) |  |
| `volwater (lab3d.py)` | new | Does water run through the volume: rivers on the lowest open floor (under slabs, through arches), seeps on faces, gullies at 4 m? | water on the open floor under slabs; seep lines on faces; 4 m gullies | - | ISLAND step 8 (water through the volume) | waterfalls physically live here too (water over an overhang, a plunge pool) |
| `seams (lab3d.py)` | stub | Is the volume the same across chunk edges, and does it hold its invariants? | seam difference; settle mass; watertight surface; frame round trip | - | HANDOFF tech debt 6 and 'tests missing (volume)' | chunk margin ignores speedFactor; _notch heap drops pushes; STACK_K 3 vs 6 |

### Ecology and flora

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `ecology` | built | Plant cover on a tall cone: zones, treeline, forest, meadows | treeline by side, forest and meadow shares, cover by band | Mauna Kea, Haleakala | wins: forest, meadows | still the Canary flora |
| `substrate` | new | Does each cell's substrate follow flow age and kind (the Hawaiian chronosequence)? | substrate by age; bare lava to andisol to oxisol | the Hawaiian chronosequence | Flora 2 | needs flowfield |
| `pfts` | new | Do 20-25 tropical types from the corpus replace the Canary 16 and zone right? | zonation vs Mauna Kea's (treeline 2800-3000 m), cloud forest, dry lee | Mauna Kea; Kaua'i; Socotra (dry lee) | Flora 3 | blockers first: browser arrays capped at 16 types; ecology.json climate is still the Canaries' (lat 28.3, summer drought) |
| `stands` | new | Do communities fill stands, Hawaiian vs Mascarene by fit, mixed on borders? | community per cell, patch lengths, border mixing | Hawaii, Reunion | Flora 4 |  |
| `roots` | new | Does per-type root cohesion and litter replace the one rootCohesionMeters? | slide threshold by stand | - | Flora 5; ISLAND step 6 |  |
| `succession` | new | Does vegetation take dated ground through primary succession? | cover and type by age | the Hawaiian chronosequence | ISLAND map: no home (primary succession) |  |
| `riparian` | stub | Does riverside wetness come from groundwater, not a fixed band? | wet band width by water table | - | ISLAND step 5; rules to retire: riparianMeters, HAND |  |
| `seagrass` | new | Do seagrass beds grow in lagoons by light at the bottom? | seagrass area by depth | Moorea lagoon | Flora 7 (marine stands) |  |

### Browser

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `plants (browser)` | new | Corpus meshes at LOD 2-3 as fixed prototypes, chosen by hash | triangles per km2, frame time, legibility from afar | - | Flora 6 |  |
| `canopy (browser)` | stub | Is the island blanketed in trees from afar, with few polygons? | forest coverage read from far views | - | memory: forest impression |  |
| `seasonal (browser)` | new | Seasonal colour | colour change by type and season | - | ISLAND browser track |  |
| `ground (browser)` | stub | Ground palette (sRGB-correct) and normal seams | palette checked; seams | - | BROWSER-HANDOFF open items |  |

### Integration

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `memory` | built | Each stage's peak memory and time, extrapolated to the full map | GB and s per stage | - | ISLAND: resources up front | volume main process unmeasured; bake-ecology's surface pass |
| `checks (check.py)` | stub | The audit's measures for check.py | 3D bare share by slope vs 2D; mesh minus 2D by soil depth; near-planar 1 km windows; valleys per contour band; lake depth/slope in flat basins; coarse on shores by side; every valley a river | - | ISLAND 'Measures to add to check.py' |  |
| `budget` | stub | Is mass conserved by every process, and where does it leak (coasts, map edge, the level hand-off)? | mass in, out, stored per process per step (leak = 0) | - | HANDOFF tech debt 3 (mass leaks at coasts, budget log) |  |
| `sweeps` | stub | Are the raster-order sweeps free of directional bias? | rotation residual and 4/8-fold harmonics of each sweep | - | HANDOFF tech debt 7; principle 1 (no grid artefacts) |  |
| `scaleup` | later | The island ~2x linear | - | Tenerife, Mallorca | ISLAND step 9: only with Justin |  |


## 2. Combo labs (later: after the stubs are built)

A feature that only appears where several processes meet. Each gets a
setup that holds just those processes, and a metric for the feature.

| Combo | Processes | Feature metric | Reference |
|---|---|---|---|
| Mangrove delta | rivers + plume + tide + mangal + reef shelter + sea record | mangrove ground and delta front in a bay | Rewa delta |
| Raised cliff coast | farLoad lift + cliff retreat + sea record + makatea | live vs abandoned cliffs, terraces | Barbados, Niue |
| Amphitheatre head | groundwater + dikes + sapping + rain | valley-head width/curvature, wall height | Waipiʻo, Nā Pali |
| Waterfall valley | hard cap + soft rock + knickpoint retreat + rain | falls count, step height, hanging valleys | Waimea, Hiʻilawe |
| Dune and perched lake | dunes + cement + groundwater + hardpan | dunes, eolianite, perched water; perched dunes on a bluff | K'gari, Bermuda; South Manitou's perched dunes (Justin's island) |
| Cloud-forest bog | inversion + fog drip + groundwater + tight saprolite + plateau | bog area at 1000-1600 m | Alakaʻi |
| Slide-scarred pali | rain + landslides + roots + talus | scar density, talus aprons | Koʻolau |
| Glacial summit | sea record's cold + snowline + frost + scree | cirques, moraine, tarn | Mauna Kea |
| Black/white beach | provenance + reef sand + longshore + exposure | beach colour by source | Punaluʻu vs reef coasts |

## 3. Results

**How runs are recorded (from 2026-12-07 evening).** Every run of
`labs.py`, `lab3d.py`, `spreadlab.py`, `falls.py` and `ctest.py` writes one
record to `tools/island/diag/ledger/runs/` on `island-construct`: when,
which machine, the commit and any uncommitted diff, hashes of island.json
and ecology.json, the overrides and LAB_* environment, why (`LAB_NOTE`),
time, peak memory, how it ended, the headline metrics and everything it
printed. Its pictures are copied to `diag/ledger/png/` (local). Records are
committed with the code, one file a run, so the home and office machines
never conflict. Read them with `python diag/ledger.py [--lab NAME]`, `show
ID`, `diff ID`, `note ID "verdict"`, `md` (a table for this page).

**Rules.** Run a lab with `LAB_NOTE="what this run asks"`. When a run
settles something, `ledger.py note ID "..."` and update the lab's entry
below (standing result, settled settings, open). HANDOFF carries the plan
and the state, and points here for numbers.

### Per lab: standing result, what it settled, what's open

Consolidated from HANDOFF's dated sections (2026-12-06 to 2026-12-07
evening); the record from here on is the ledger.

**coast** (cliffs, platforms, beaches, mud flats, mangal; open coast and a lee bay)
- Standing (old one-cycle sea, sinking 150 m, 400 steps): windward rise within 150 m p50/p90 84/120 m, cliff 65%, lee bay mangrove ground 5.8 km2.
- With the ice-age record + 150 m sinking: first cliff 0% (two causes fixed: stale wave exposure, and retreat capped at half a cell a step). Retreat 60/100/150: cliff 57/54/48%, rise 61-73/88-100 m, an ~80 m face, platform at -1..-8 m, low-stand shelf at -50..-130 m (Hawaiʻi's shelves).
- Settled: cliffs need a sinking island (a steady sea cuts a ~480 m platform and stalls: cliff 0%). cliffRetreatMeters 8 -> 20 (committed); 100 is the candidate with the record. Wave breaking at 2 m keeps the windward cliffs only with the record (58%; on the old curve 0%).
- Carbonate on land (farLoad on): limestone 0.13 -> 8.6 km2 (thin, ~2 m), eolianite 0.03 -> 4.1 km2.
- In 3D the cliff is the 2D's: the 3D sharpens a step, it can't make one.
- Open: one shoaling model for wave breaking.

**reef** (fringing reef on a sinking cone: barrier and lagoon?)
- Standing (old sea): crest alive 97%, lagoon on 33% of rays (780 m wide, 14 m deep).
- With the record + 150 m sinking: growthMeters 2 drowns (crest -98 m, 0% living); 8: 45%; 20 (7.5 mm/yr, Holocene Acropora): 88% living, with the exposure fix 100%, lagoon 15% (900 m, 15 m), limestone p90 30 m. Breaking at 2 m: shore calm behind the reef 47 -> 76%.
- Settled: growth 0.6 -> 2, fastest at the ocean-flushed margin (marginMeters 300, interiorShare 0.15); 20 is the candidate with the record. Mangal peat is a stack material (it was smothering the reef as loose mud). The "drowned reef" was a bad metric.
- karst.rateMeters 0.2/0.5 changed nothing (uniform dissolution); allogenicShare 1: lagoon 10/7%, not this cone's lever.
- Open: mangroves under the record: 12.2 km2 of peat grows, most drowned by later rises; at today's level ~1.2 km2 (intertidal limit 3.9). Lever: back-reef flat aggradation (-1..-3 m, 18.6 km2; Pohnpei). Measure: `measure/mgmeas.py` on LAB_EVCACHE.

**makatea** (reef grown while sinking, then lifted: Mangaia)
- First run: limestone on land 13.6 km2, p50/p90 5.9/28 m, to 113 m; rim on 8% of rays, 5 terraces.
- With today's reef defaults: a raised rim ~1.5 km wide at +70..100 m, limestone p90 45-67 m at its front (Mangaia 20-60 m), 52.6 km2, up to 149 m.
- Open: the rim around a lower interior (14% of rays) needs Mangaia's ~18 Myr: a missing condition (time). Not yet run on the record.

**karst** (streams off a cone across raised limestone)
- Settled: streams sink into limestone (swallowKm2PerKm 3); allogenic dissolution at the contact (allogenicShare 1).
- Open: the rivers map (rivers.json) routes across limestone; not yet run on the record.

**ecology** (plant cover on a tall cone)
- First run: treeline 2500 m both sides, forest 56%, meadows 7%.
- Fixed: willow on hillsides was a HAND bug (channels now need 250 m of catchment width): willow <= 0.05 on every band. The lee's evaporation (clearSky): lee water index 0.9-1.0 -> 0.43-0.56, laurel -> dry pine woodland.
- Open: the flora is still Canary (Flora track); not yet run on the record.

**rivers** (cone with a coastal plain)
- First run: 37 channels, 9 oxbow lakes on a 3 km plain, plain sinuosity p50/max 1.54/3.02, drainage density 0.47 km/km2.
- Open: not yet run on the record (deltas and oxbows need time at base level).

**groundwater** (water table under a cone)
- Fixed: rivers were fixed heads (the table pinned to the streambeds) and the rock ~4 orders too tight: now 0.4 m above the sea 1-3 km in, 1.5 m at 6-12 km (Kona, Hilo 1-3 m).
- Dikes (dikeShare 0.5, 4 m/yr, in series): rift complex table p50/p90 502/956 m (Kīlauea ~600 m, Koʻolau); flanks 0.6 m. Springs only where valleys cut deep: none at 300 m, up to ~530 m for a 900 m valley (`measure/gwvalley.py`, Waiāhole).
- Open: perched water (windward valleys' perennial streams).

**memory** (each stage's peak, extrapolated)
- Full map: evolution ~6.9 GB, ~2 min a 30 m step; ecology ~2.8 GB, ~9 min. Volume worker 0.95/1.34/1.71 GB on cliff/tubes/headwall chunks (8 workers ~14 GB).
- Open: the volume's main process (~12 GB of full10's 26 GB peak, unmeasured); bake-ecology's surface pass (11 GB on full10's ground vs the lab's 2.8 GB).

**lava** / **collapse** / **erosion** / **rain** / **tubes** / **spread**
- lava: 4-fold artefact open (try D-infinity direction plus a separate lateral spread).
- collapse: needs >= 3 km, 12 deg, pore >= 0.85; sector edges straight (rotation residual 0.16).
- erosion: weak valley hierarchy (deepest over median 2.0).
- rain: windward/lee 5.1, wet/dry 58, wettest at ~1040 m, rotation residual 0.027 (ledger smoke test, 2026-12-07).
- tubes in 3D: streamline paths curve; roofs mostly fall (~120k m3 a chunk): skylights and trenches.
- spread: the north-toe bars not reproduced yet.

### Candidate defaults waiting on labs

With the ice-age record (`seaLevel.record.enabled` true):
`seafloor.cliffRetreatMeters` 100, `reef.growthMeters` 20,
`seafloor.breakDepthMeters` 2. Before switching: makatea, karst, rivers and
ecology on the record; the mangal lever; the volume's fill
(`volume.seaFloorMeters` -90 against the -125 m low stands; memory first).
(Whether the office bake's "favoured defaults" include these: check its
settings.json when it comes back.)
