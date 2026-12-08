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

74 labs: 67 built, 0 stub, 6 new, 1 later.

### Construction

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `lava` | built | Do lava flows build a shield free of the grid? | reach/volume harmonics (4-, 8-fold vs noise), profile convexity, aspect | Mauna Loa, Kilauea | ISLAND step 10 (flows) | 4-fold artefact open: D-infinity direction + separate lateral spread untried |
| `spread (spreadlab.py)` | built | Is flank spreading free of the grid? | rotation residual, axis-aligned gradient share | Hilina slump | ISLAND step 10 (vertical) | north-toe bars not reproduced yet |
| `ctest (ctest.py)` | built | What outline and top does construction alone give on the real seeds? | land km2, top, coast jaggedness | the drawing (scale, form, N-S chain only) | ISLAND step 10 |  |
| `collapse` | built | Which flanks fail, and do sectors come out grid-free? | km3 and factor of safety per cone, rotation residual | Nu'uanu, El Golfo | ISLAND map: no home (flank collapse); palette: giant sea cliffs | needs >=3 km, 12 deg, pore >=0.85; sector edges straight (residual 0.16); off in bakes |
| `rifts` | built | Do rifts open across the least stress: along an older neighbour's flank, free flank to the sea? | rift azimuth against the neighbour's direction; vent spread | Kilauea's rifts along Mauna Loa | ISLAND step 10 (rift zones by stress) |  |
| `flexure` | built | Does the load sink the island with the right moat, bulge and lag? | moat depth and radius vs the kei solution; subsidence rate over time | Hawaiian moat; Hawai'i 2.6 mm/yr, Kohala ~0.5 Myr | ISLAND step 10 (flexure) |  |
| `farload` | built | Does the off-map island's bulge lift the old north as much as real arches do? | lift along the azimuth; terraces left per highstand | Lana'i's lift; Barbados, Huon terraces | old-side fudge (2026-12-07) | t5: the late lift abandoned the north cliffs: balance against cliff retreat |
| `caldera` | built | Does a draining summit reservoir collapse into a caldera and pit craters, and refill? | caldera diameter/depth, ring faults, fill | Kilauea, Moku'aweoweo, Sete Cidades | ISLAND step 10 (calderas and cones); palette: caldera lakes |  |
| `cones` | built | Do postshield vents build cinder cones at repose, and tuff/littoral cones where they meet water? | cone height/width ratio (~0.18), slope ~30 deg; tuff cone count at the shore | Mauna Kea's cones; Diamond Head; Pu'u Hou | ISLAND step 10; deferred list (tuff, littoral cones) | tuff and littoral cones are new |
| `flowfield` | built | Do flows leave a legible mosaic: pahoehoe vs 'a'a, age, kipuka, inverted relief? | share 'a'a by slope/distance; kipuka count and size; flows ponded in valleys | Mauna Loa's flow field; kipuka at Kilauea | ISLAND step 10 (each flow records age and kind); Flora 2 and 4 need it |  |
| `lavadelta` | built | Does quenching at the shore make the slope break and lava deltas? | slope above vs below the shoreline; delta area | Kilauea's 2018 delta; Kalapana | ISLAND step 10 (flows: pillows and hyaloclastite) |  |
| `plateau` | built | Where does flat high ground come from (shield summits, ponded flows, old caldera floors)? | area above 1000 m with slope < 5 deg; plateau edges | Alaka'i (Kaua'i), Waimea | wins list: highlands; PHENOMENA Highlands (not worked on) |  |
| `geology` | built | Do beds, joints and dikes give the hardness contrasts the landforms need? | hardness contrast per bed; joint spacing; dike share | Ko'olau dike complex | ISLAND step 10 (the rock it leaves) |  |
| `columns (lab3d.py)` | new | Do thick cooling flows joint into columns the waves can quarry? | column width, share of faces columnar | Staffa, Svartifoss | palette: scree, columns, sea caves; deferred list | 2026-12-07: sub-voxel (0.5-2 m joints vs 10 m voxels): browser skin; the joint spacing is what seacaves lacks |

### Climate

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `rain` | built | Does orographic rain give a wet windward, a cloud belt and a dry lee? | windward/lee ratio, wettest/driest, height of the wettest, rotation residual | Wai'ale'ale, Hilo, Kawaihae | ISLAND step 7 (climate split) |  |
| `fog` | built | Does the cloud belt put fog drip into the ground, not only into the plants? | fog water added in the belt (mm/yr) vs rain | Anaga, Garajonay | ISLAND map: no home (fog drip); BROWSER-HANDOFF open item | drip as water is new |
| `iceage` | built | Does the climate cool with the ice-age sea, moving belts and the snowline? | snowline and treeline through time | Mauna Kea: ice-age snowline ~3800 m | ISLAND vision (climate changing through time); settled direction |  |
| `glacial` | built | Does ice above the ice-age snowline carve cirques, leave moraines and a tarn? | cirque count, moraine volume, tarn | Mauna Kea, Lake Waiau; Kinabalu | palette: glacial summit; ISLAND map (climate and glaciers) | needs iceage |
| `periglacial` | built | Does frost shatter summit rock into scree and sorted ground? | loose coarse made by frost; patterned share | Mauna Kea's summit; Skye | ISLAND map: no home (periglacial ground) | needs iceage |
| `wind` | built | Does wind abrasion lower crests and drop the load downwind? | crest lowering, downwind deposit | - | ISLAND (wind) |  |

### Water

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `groundwater` | built | Is the water table right: basal lens, dike-held water, springs? | table p50/p90 in and out of the dike complex, springs by height, seeping share | Kona, Hilo; Ko'olau, Waiahole | ISLAND step 5 | perched water missing (see perched); rivers' baseflow not yet |
| `infiltration` | built | Does young lava drink its storms, so channels come only as weathering clogs it? | valleys crossing rings windward vs lee over time; runoff share by side | Mauna Loa, Kona, Hilo; Kohala; Kaua'i; the Oregon Cascades | ISLAND step 5; map: events (storms as a distribution) | 2026-12-07: off 48 windward valleys at 400 kyr; on 0 at 200, 4 at 400, 19 at 800; lee never runs off; cuts shallow |
| `floods` | built | Do floods over a threshold do the cutting, and does the water table give back what soaks in as springs? | valleys and cut depth; springs by height, coast vs channels; flood factor on channels | Kaua'i, Ko'olau; Kona's coastal springs | ISLAND step 5 (baseflow); map: events (floods) | 2026-12-07: permeable rock: springs 100% at the coast; tight: ~half inland at 20-300 m; floods do ~0.2 of the mean flow's work; erosionK x8 (derived) keeps old cones cut, young smooth |
| `swarms` | built | Does each step's great storm trigger landslide swarms under its footprint (dated events)? | slid by side; per-step CV and top steps' share; corr with the peak | Kaua'i April 2018; O'ahu 1988 | ISLAND map: events | 2026-12-07: supply-limited at the 2.7 kyr step: 60.9 vs 59.4 Mm3 off, corr(slid, peak) -0.01 |
| `perched` | built | Does tight ground (ash beds, hardpans) perch water above the table? | perched heads, perennial springs high in windward valleys | windward valleys' streams; K'gari's perched lakes | ISLAND step 5 (ash beds spill water at cliff bands); palette: dunes and perched lakes |  |
| `lakes` | built | Do hollows become lake, marsh or dry flat by water balance, and do lakes sit on the final ground? | lake area/depth by climate; water above the rim (must be none) | Lake Waiau; Sete Cidades | ISLAND step 5; rules to retire: settle_lakes; check.py: lake depth and slope in flat basins |  |
| `sapping` | built | Does seepage at a wall foot eat valley heads back into amphitheatres? | head width/curvature, wall height, retreat rate | Waipi'o, Na Pali | ISLAND map: no home (sapping); palette: amphitheatre valleys |  |
| `wetlands` | built | Does waterlogged ground make bog and freshwater marsh (plateau bog, behind beach ridges)? | bog/marsh area, peat | Alaka'i Swamp | palette: highland bog; ISLAND map: freshwater marsh behind beach ridges |  |

### Hillslopes and soil

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `erosion` | built | Do rain, rivers, hillslopes and the sea carve a cone into a valley hierarchy? | valley depth, spacing, peak sharpness, wind/lee incision, harmonics | Kaua'i, Kohala | wins: mountains | weak valley hierarchy (deepest over median 2.0) |
| `slides` | built | Do landslides scar steep wet slopes, and do roots hold them? | scar density and depth by slope and rain; runout; with/without roots | Ko'olau's slide-scarred walls | ISLAND step 6 |  |
| `talus` | built | Does rock shed from steep faces into talus aprons at repose? | apron slope (~34 deg), coarse share at cliff feet | Skye's Cuillin | PHENOMENA Scree | talus caves between blocks (ISLAND step 8) not yet |
| `soil` | built | Does soil depth follow rain, slope and age (the wet side deeper)? | soil and saprolite depth by rain tercile and slope | Kaua'i's deep oxisols | ISLAND step 6; audit (wet third held less soil) |  |
| `duricrust` | built | Does a crust form on old, stable, seasonally wet ground? | crust area and thickness by rain and stability | ferricrete caps | old-side materials |  |
| `provenance` | built | Does loose material keep its kind (soil, colluvium, alluvium, slide debris, lake fill) into the volume? | kinds by place; what reaches the volume | - | ISLAND step 0's remainder (boulder beaches, fans, storm ridges need it) |  |

### Rivers

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `rivers` | built | Do rivers and creeks reach the right density, and meander into oxbows on a plain? | channels, drainage density, sinuosity, oxbows | Kinabatangan | wins: rivers; PHENOMENA Oxbow lakes |  |
| `channels` | built | Do channel heads start by slope and area, and do courses sit in their valleys without fixed profiles? | head area by slope; course off the valley floor; every major valley carries a river | - | ISLAND step 4; rules to retire: fixed profile, snap_courses; check.py: every major valley has a river |  |
| `lateral` | built | Does lateral erosion widen valley floors by discharge? | floor width by drainage area | - | ISLAND step 7 (meanders and lateral erosion) |  |
| `lips` | built | Do falls on the 2D grid hold their drop and retreat by their plunge pools, cutting amphitheatre heads? | falls, heights, head retreat, pools | Waipi'o, Waimanu (Kohala), Hi'ilawe | ISLAND map: no home (waterfalls, plunge pools) | 2026-12-08: off: no falls, the 200 m scarp stays straight; on: 32 falls (max 99 m), heads 3.8-4.9 km back (15 mm/yr), the head widening; pools <= 5 m |
| `waterfalls` | built | Do knickpoints form at a hard cap over soft rock, retreat, and leave hanging valleys? | falls count, step height, retreat, hanging valleys | Hi'ilawe, Waimea Canyon; Moloka'i north shore | ISLAND map: no home (waterfalls, knickpoints, hanging valleys) | 2026-12-07: falls as objects (lip, height, plunge pool, blocks): the base-level fall stays a fall, retreats 15 mm/yr at kp 1e-9 (Waipio-like), grows 200->273 m; no falls at hard cores |
| `falls (falls.py)` | built | Where are the waterfalls in a heightmap (into the sea, valley heads, on streams)? | counts and heights by kind | Moloka'i | measure |  |
| `deltas` | built | Do river mouths build deltas into a bay: lobes, fronts, avulsion? | delta area, front slope, lobes | Rewa delta | PHENOMENA Deltas |  |

### Coast and sea

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `coast` | built | Cliffs, platforms, beaches and mud: an open coast and a sheltered bay | shore rise, cliff share, tidal flat, mangrove ground, carbonate on land | Hamakua, Kohala | wins: sea cliff; PHENOMENA Sea cliffs | wave breaking needs one shoaling model |
| `reef` | built | Does a fringing reef on a sinking cone become a barrier with a lagoon? | crest alive, lagoon share/width/depth, limestone, mangrove ground | Bora Bora, Moorea | palette: reefs, lagoons | mangal drowned by the record: back-reef flat aggradation |
| `makatea` | built | Reef grown while sinking, then lifted: raised limestone | limestone on land, thickness, rim share, terraces | Mangaia, Niue | palette: karst | rim around a lower interior needs time |
| `mangal` | built | Does mangal build its ground to the tides in calm warm water, and keep up with the sea? | peat by height band, area at today's level | Pohnpei, Belize, Rewa | wins: mangroves (#2) | lever: back-reef flats aggrading (measure/mgmeas.py) |
| `beaches` | built | Are beaches sorted by exposure and made of their source (black, green, white)? | sand/gravel/mud by exposure; colour by source; spits | Punalu'u, Papakolea, reef coasts | wins: beaches; PHENOMENA Beaches |  |
| `shoaling` | built | One shoaling model: do waves break on shallow platforms without killing the cliffs? | cliff share with breaking on, shore calm behind the reef | - | HANDOFF open (wave breaking) |  |
| `tidal` | built | Do tidal flats build to high water, with creeks and drowned valleys refilled? | flat area to high water, creeks, mud on flats | Pearl Harbor (a ria), Rewa | ISLAND step 7; PHENOMENA Swamps |  |
| `dunes` | built | Does the wind build dunes and foredunes downwind of dry beaches? | dune height/reach, foredune, ridges vs blanket | Maspalomas, K'gari; South Manitou's perched dunes | ISLAND step 7 (dunes) | still a blanket, not ridges |
| `cement` | built | Does carbonate sand cement into beachrock between tides and eolianite on old dunes? | beachrock and eolianite area/thickness | Bermuda, Maha'ulepu | old-side materials |  |
| `ridges` | built | Do storm waves on the event clock throw boulder ridges onto low exposed shores, blocks at cliff feet? | blocks within 500 m of the shore: area, crest, reach; exposed vs sheltered | Pacific ridges +3-6 m; Aran Islands | ISLAND map: events (storm ridges) | 2026-12-08: blocks > 0.5 m 1.43 -> 2.12 km2 on the cone's shore, crests p50/p90 1.8/8.8 m, 85 m inland; waves capped at 19 m |
| `storms` | built | Do rare storms throw boulder ridges and breach barriers (events, not averaged rates)? | boulder ridge height, breaches | - | ISLAND map: no home (events) |  |
| `parrotfish` | built | Does the reef make white sand (bioerosion) as the carbonate source? | carbonate sand yield vs reef area | reef coasts | ISLAND map: no home (biogenic reef sand) |  |

### Carbonate and karst

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `karst` | built | Do streams off a cone sink into a ring of raised limestone? | valleys crossing the limestone, incision, limestone left | Mangaia, Barbados | palette: karst, caves, cenotes | rivers map routes across limestone; cenotes (roof collapse into a conduit) not yet |
| `conduits` | built | Do stream caves form where streams sink into soluble rock? | conduit length, depth, closed caves | Harrison's Cave | PHENOMENA Caves | 2D: conduits.conduits on a cone with a limestone ring; in 3D: block3d --stands, bake-volume, lab3d |

### Caves and the 3D volume

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `lab3d (lab3d.py)` | built | The volume pass in 3D on one chunk: overhangs, caves, notches, fallen rock | overhang volume/reach, closed caves, notches, fallen volume | - | ISLAND step 2 and 8 |  |
| `tubes` | built | Lava tube caves under a gullied shield | caves, length, sinuosity, roof depth, grid-aligned share | Kazumura, Cueva del Viento | ISLAND step 8 | tubes follow guessed paths; with flowfield they come from each flow |
| `seacaves (lab3d.py)` | new | Do waves quarry caves along open joints at the waterline? | cave depth and count at sea level | Fingal's Cave | ISLAND step 8; palette | 2026-12-07: no notch in basalt even at 128 units (eolianite: 27 caves); the 3D notch is effectively off at the defaults; quarryContrast 3-8 only slows it: joints ~200 m apart, too sparse |
| `arches (lab3d.py)` | new | Do headlands notched from both sides become arches and stacks? | arches, stacks | - | ISLAND map: no home (arches and stacks) | 2026-12-07: full10 has few narrow headlands, none over 26 m: no precondition; waits on seacaves |
| `fluting (lab3d.py)` | new | Does rain sheeting down near-vertical faces flute them? | flute spacing and depth | Ko'olau pali | ISLAND map: no home (fluted cliffs) | 2026-12-07: cm-dm rain flutes are skin; the Koolau-scale grooves (tens of m) wait on waterfall lips and seeps |
| `banks (measure/banks.py OFF ON CX CZ)` | built | Do floods undercut the rock of stream banks at their stage, deepest on outer bends and soft beds? | air under rock at the flood stage in bank columns; reach behind the lip | Wailuku River, Waimea Canyon | ISLAND step 8 (openings: undercut banks) | 2026-12-08: works (cuts rock at the stage), but on full10 no rock-walled bank gets a voxel-scale cut: deep floods run on alluvium or overtop low banks; walled banks carry floods of cm-dm |
| `fallsvol (block3d.py --heights + lab3d.py)` | built | Do falls' pools hollow the rock behind their faces? | overhang behind each fall (on vs off) | Rainbow Falls (Wailuku), Hi'ilawe | ISLAND map: no home (plunge pools, alcoves) | 2026-12-08: wired; nothing carved: half a block's cut on a face the 2D link leaves as a 17-58 deg slope; needs the face as a wall and spray sapping on a stalled lip |
| `volwater (volwater.py BAKE)` | built | Does water run through the volume: rivers on the lowest open floor (under slabs, through arches), seeps on faces, gullies at 4 m? | water on the open floor under slabs; seep lines on faces; 4 m gullies | - | ISLAND step 8 (water through the volume) | 2026-12-07: routes over every air gap (Priority-Flood + Rho8); found the ground pass filling voids under the drainage base level (tubes 15% kept): volume.baseLevelVoids keep. full10: no channel under rock anywhere (nothing puts a void on a watercourse); falls at 4 m on scarps and joint slots; gully heads 4 m 31-48/km2 vs 15 m 23-38 |
| `seams (lab3d.py BAKE --seams auto|cx,cz)` | built | Is the volume the same across chunk edges, and does it hold its invariants? | seam difference; settle mass; watertight surface; frame round trip | - | HANDOFF tech debt 6 and 'tests missing (volume)' | chunk margin ignores speedFactor; _notch heap drops pushes; STACK_K 3 vs 6 |

### Ecology and flora

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `ecology` | built | Plant cover on a tall cone: zones, treeline, forest, meadows | treeline by side, forest and meadow shares, cover by band | Mauna Kea, Haleakala | wins: forest, meadows | still the Canary flora |
| `substrate` | built | Does each cell's substrate follow flow age and kind (the Hawaiian chronosequence)? | substrate by age; bare lava to andisol to oxisol | the Hawaiian chronosequence | Flora 2 | needs flowfield |
| `pfts` | built | Do 20-25 tropical types from the corpus replace the Canary 16 and zone right? | zonation vs Mauna Kea's (treeline 2800-3000 m), cloud forest, dry lee | Mauna Kea; Kaua'i; Socotra (dry lee) | Flora 3 | blockers first: browser arrays capped at 16 types; ecology.json climate is still the Canaries' (lat 28.3, summer drought) |
| `stands` | built | Do communities fill stands, Hawaiian vs Mascarene by fit, mixed on borders? | community per cell, patch lengths, border mixing | Hawaii, Reunion | Flora 4 |  |
| `roots` | built | Does per-type root cohesion and litter replace the one rootCohesionMeters? | slide threshold by stand | - | Flora 5; ISLAND step 6 |  |
| `succession` | built | Does vegetation take dated ground through primary succession? | cover and type by age | the Hawaiian chronosequence | ISLAND map: no home (primary succession) |  |
| `riparian` | built | Does riverside wetness come from groundwater, not a fixed band? | wet band width by water table | - | ISLAND step 5; rules to retire: riparianMeters, HAND |  |
| `seagrass` | built | Do seagrass beds grow in lagoons by light at the bottom? | seagrass area by depth | Moorea lagoon | Flora 7 (marine stands) |  |

### Browser

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `plants (browser)` | new | Corpus meshes at LOD 2-3 as fixed prototypes, chosen by hash | triangles per km2, frame time, legibility from afar | - | Flora 6 |  |
| `canopy` | built | Is the island blanketed in trees from afar, with few polygons? | forest coverage read from far views | - | memory: forest impression | server on 8123 (the master worktree); LAB_META: the shown bake island.meta.json |
| `seasonal (browser)` | new | Seasonal colour | colour change by type and season | - | ISLAND browser track |  |
| `ground` | built | Ground palette (sRGB-correct) and normal seams | normal angle and light step at points shared by pieces; palette lightness rock vs soil | - | BROWSER-HANDOFF open items | palette taste is Justin |

### Integration

| Lab | Status | Asks | Metric | Model on | From the design | Notes |
|---|---|---|---|---|---|---|
| `memory` | built | Each stage's peak memory and time, extrapolated to the full map | GB and s per stage | - | ISLAND: resources up front | volume main process unmeasured; bake-ecology's surface pass |
| `checks` | built | The audit's measures for check.py | 3D bare share by slope vs 2D; mesh minus 2D by soil depth; near-planar 1 km windows; valleys per contour band; lake depth/slope in flat basins; coarse on shores by side; every valley a river | - | ISLAND 'Measures to add to check.py' | on a bake (LAB_BAKE); the two 3D measures need the mesh |
| `budget` | built | Is mass conserved by every process, and where does it leak (coasts, map edge, the level hand-off)? | mass in, out, stored per process per step (leak = 0) | - | HANDOFF tech debt 3 (mass leaks at coasts, budget log) |  |
| `sweeps` | built | Are the raster-order sweeps free of directional bias? | rotation residual and 4/8-fold harmonics of each sweep | - | HANDOFF tech debt 7; principle 1 (no grid artefacts) |  |
| `scaleup` | later | The island ~2x linear | - | Tenerife, Mallorca | ISLAND step 9: only with Justin |  |

## 2. Combo labs (next after the new labs)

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

### The stub sweep (2026-12-07 night): every stub built and run once

Each lab's first run is in the ledger (`python diag/ledger.py --lab NAME`).
One line per lab: what it found, with the real reference. **Defect** marks
a model result that disagrees with the real world; it is a lever to pull,
not yet a fix.

Construction (volume defaults to the config's 6000 km3 on 700 cells; at
800-1500 km3 the shields never reached the sea, and those runs are noted
as superseded):
- **rifts**: the young volcano's rift runs along the old one's contours (0.2 deg off) and reads as buttressed; the old one's runs along the track. Kīlauea's rifts against Mauna Loa: right.
- **flexure**: summit sank 175 m, 75 m at 45 km; rate at the end 0.06 mm/yr (Hawaiʻi ~2.6); no bulge. **Defect**: ~10x too weak (the Hawaiian moat is km deep; share 0.3 low-passed over 30 km with nothing beyond the map). The farload lab carries the far bulge.
- **cones**: 88 on land (5443 counting the sea floor's flow lobes), height p50/max 52/77 m, sides p90 19 deg. **Defect**: Mauna Kea ~300 cones, 100-300 m, ~30 deg. The postshield erupts as flows; nothing piles scoria at its angle of repose. A missing process (pyroclastic cones), not a setting.
- **lavadelta**: slope 4.1 deg above the sea, 7.4 below: break ratio 1.8 (real ~3). Lever: `flows.seaFactor` (4).
- **plateau**: above 1000 m 357 km2, of it flat 5%; rim > 25 deg 173 km2. Construction alone makes no Alakaʻi: caldera fill and time.
- **farload** (real map size): north +142 m, centre +103 m, south -206 m, far corner -716 m; tilt 3.5 m/km. HANDOFF had ~60 m of sinking in the south.

Hillslopes and soil:
- **slides**: 2.9 Mm3 failed against 10,735 Mm3 incised (0.03%); scars on 0.2% of the land, mostly lee 20-30 deg. Effectively inactive.
- **talus**: moved 1423 Mm3; apron slope p50/p90 26/38 deg; coarse share at the foot 0.09 against the plain's 0.28. **Defect**: backwards (an apron is the coarsest ground there is). Wall retreat -9 m.
- **soil**: gentle ground wet/dry loose 0.33 (**defect**: the dry side keeps its 15 m initial blanket), saprolite 1.9; steep: loose 1.76, saprolite 3.89 (right way).
- **wind**: moved 319 Mm3 (creep 1018); crests lowered p50 3.2 m. Strong for a wet island.
- **duricrust**: crust on 73% of the land, thickness 1.32/1.36 m (at a cap), more on wet (78%) than dry (66%). **Defect**: crust is seasonal-climate and old-flat-surface; here it is a uniform skin.
- **provenance**: loose kinds kept: coarse, sand, alluvium, other fines; missing colluvium, slide debris, lake fill, fan gravel. Slopes 90% "other fines"; valley floors 34% coarse; coast 14% sand.

Rivers and water:
- **channels**: 161 channel heads; contributing area p50 0.31-0.36 km2 at every slope band. **Defect**: a pure area threshold; real heads follow A ~ S^-θ (Montgomery and Dietrich 1988), smaller on steeper ground. Every valley > 30 m deep carries a river (30/30).
- **lateral**: floor width with and without lateral erosion identical (346 vs 349 m for 20+ km2). **Defect**: inert.
- **riparian**: HAND and the water table agree on 97%; HAND marks 4.8% of the land wet > 1 km from streams (the table 0.4%). The table's strips (p50 201 m) are the physical answer.
- **lakes**: default 4 lakes of 5 hollows (3.8 km2); dry x0.2: 3 small lakes and a marsh.
- **fog**: windward belt 593-1394 m (Anaga 600-1500 m), drip 348 mm (8% of rain); lee 580-1063 m.
- **conduits**: 74, length p50 391 m, sinuosity 1.02, 38% grid-aligned (isotropic 22%). **Defect**: too straight, grid-biased.

Coast:
- **beaches**: sandy shore 13%; mud p50 1.3-1.7 m on every exposure, exposed shores too. **Defects**: waves don't winnow mud; the exposure index saturates (p50 1.00 for moderate and exposed).
- **deltas**: 9.0 km2 of land built into a 4 km bay; front slope p50/p90 0.7/13.8 deg (Gilbert foresets 10-25: the steep part right); bay-floor fines p50 0.10 m (thin).
- **tidal**: a 60 m rise drowns 24 km2; intertidal 25 km2, mud > 0.5 m on 2.6 km2. **Defect**: rias don't fill as estuaries.
- **mangal** (steady sea): peat > 0.5 m on 5.5 km2, max 13.3 m; on 2% of the intertidal band (-0.75..0.75 m), 53% at +0.75..1.75, 15% at -3..-10 m. **Defects**: the zone sits ~1 m high; thick peat and drowned peat without a rising sea.
- **cement**: beachrock 0.27 km2 (p90 0.7 m), eolianite 0.42 km2 (p90 7 m, max 15 m); shore sand p50 0 m on this cone.
- **dunes**: max 1.8 m (one pass after the evolution, not accumulated); dry-side foredunes 77%; none windward; nothing perched on the bluff.
- **shoaling** (150 steps, steady sea): breaking off/at 2 m: windward cliff 0/0%, rise p50/p90 34/55 -> 26/47 m, bay shore calm 0 -> 73%. Breaking calms the bay and blunts the windward rise. The setup can't test the cliffs: they need a sinking island (coast lab). Next run: LAB_TREND, or on the record. (The first run died silently in its second case; the rerun alone finished.)

Integration:
- **budget** (Mm3, 100 steps): incise -9534, deposit +1985, mouth +4185, plume +4074, sea bed -3551, creep +30 (**defect**: creep creates ~3% of what it moves), saprolite +400 (bulking: real saprolite is isovolumetric), uplift +4365.
- **sweeps**: work by azimuth over noise: history and plume 4-fold 12.6x (**defect**: the plume follows the grid's axes), uplift 6.2x (tiny), everything else at noise.
- **geology**: hardness p10/p50/p90 0.10/0.17/0.32; flows ~7 m; joints p50 199 m, strongest repeat 0.13 (irregular); dikes 0.6%.
- **seams** (lab3d --seams): a cliff chunk differs from its east neighbour on 0.10% of rock voxels; karst 0%.
- **checks** (full10): 35 major valleys, 71% with a river; valleys crossed per band peak at 300-600 m; shore coarse 0.02-0.03 (no boulder beaches); 545 lakes, depth p50 11.8 m; 22% of steep 1 km windows near-planar.

Browser:
- **ground** (full10): 90,667 vertices shared between ground pieces; normal angle p50/p90 2.5/15.4 deg; a seen light step (> 0.05, soft-shaded) at 16% of them. **Defect**: terrain.js computes normals per piece; summing across pieces fixes it. Palette: rock lightness p50 0.41 (#87786f), soil 0.54 (#9b9282); taste is Justin's.
- **canopy** (full10, 3000 m, 5 km past the map edge): canopy 0-3% of the land in view. **Defects**: the island reads grey-olive in the haze, not dark green (Hawaiʻi's windward side from offshore); far tree billboards float as pale specks over the sea (not fogged).

### The new labs (2026-12-07 night): prototypes of missing processes

Each prototypes its process inside the lab (nothing in the model yet), on
a bake's own fields or a lab fixture, and measures it against a real place.
The model change, if any, comes after.

- **iceage** (full10's hypsometry, the real sea record): in the Canary climate (19.5 C, 6.5 C/km) the 4876 m summit holds a 221 km2 ice cap today, 542 km2 at the glacial maximum, treeline 2000 m. In Hawaiʻi's (24.5 C, 6 C/km): snowline 4417 m today (Mauna Kea, 4205 m, has none: consistent), **94 km2 of ice today** above it (Puncak Jaya, 4884 m, tropical, glaciated), 3583 m at the maximum with today's 5 C cooling (Mauna Kea's LGM ELA ~3780 m), treeline 3000 m (Mauna Kea 2800-3000). **Decision for Justin**: the summit's height makes a glaciated summit the physical answer in a tropical climate; the ecology's climate is still the Canaries' (the Flora track's blocker).
- **periglacial** (same clock; frost-cracking window -8..-3 C, 10 C day, 4 C year; slowing under its own scree): frost window from 3600 m today, 2800 m at the maximum; freeze-thaw ground (> 100 days) from 3100 m today (244 km2), 2200 m at the maximum (618 km2); 2-3 m of frost scree above 3000 m over 800 kyr. Mauna Kea: sorted stripes and circles, blocky summit scree, permafrost under Puʻu Wēkiu.
- **glacial** (full10's summit on the iceage clock, Hawaiʻi climate; the ELA from an accumulation-area ratio of 0.6, perfectly plastic ice at 100 kPa yield, erosion 0.3 mm/yr under ice, a moraine of 0.3 of it on a 150 m band at the snout; an explicit shallow-ice first try was too slow and too fast-eroding: 15 m in 2 kyr): **today 156 km2 of ice down to 3883 m**, p90 186 m thick; at the maximum (634 kyr ago) 316 km2 down to 2911 m (Mauna Kea's LGM cap ~70 km2 down to ~3200 m: ours is a bigger, higher mountain). Under ice more than half the time: 243 km2. Over 800 kyr: 57.8 km3 eroded (deepest 240 m: cirques and troughs), 17.3 km3 of moraine (> 2 m on 177 km2, thickest 264 m). Same decision as iceage: in a tropical climate a 4.9 km summit is a glaciated summit.
- **sapping** (a plateau; the head eaten back by seepage vs runoff): seepage alone gives a valley widening down-valley and tapering to its head (head/mid 0.43), runoff one straight canyon (0.84): **neither makes an amphitheatre**. What's missing: carrying the wall's debris off (Howard) or the plunge pool (Lamb et al. 2006). Row-wise striping is an artefact of the eating rule.
- **wetlands** (full10's water table, climate, slope): only **21 km2 of 2145 km2 is flat** (< ~2 deg); bog 0.2 km2, marsh 0.9 km2. The wet windward band (rain p50 2.7-3.7 m below 300 m) is all slope; the flattest ground is the dry 2000-3000 m saddle (Pōhakuloa-like). No Alakaʻi without an old flat summit.
- **parrotfish** (the beaches lab's lobed cone): 26% of the reef is at its ceiling (the flat), making no sand in the model (sand is a share of growth); of the reef's carbonate sand, **99% lies in deeper water, 1% on the shore**: no white reef-sand beaches. Grazing at 0.5 mm/yr over the living reef would add ~10 Mm3 a kyr.
- **flowfield** (one shield at the config volume, every flow recorded): 24,051 flows; kipuka 2789, p50 0.12 km2, max 25 km2 (Mauna Loa 0.01-10). 'a'a by a strain-rate proxy: at 4 deg 94% (the shield's 5-10 deg flanks all pass); **at 8 deg 50/50, 24% 'a'a within 5 km of the summit, 62% beyond, 6% on 2-5 deg** (the real pattern: pahoehoe near vents and on gentle ground). Candidate: 8 deg.
- **storms** (a Holocene of annual-maximum waves, Gumbel mode 6 m, by a fixed sequence; blocks to the run-up limit on coast lab results): largest wave 20 m; boulder ridges on 51-85% of rays, crest +6-8 m, 30-60 m inland (Pacific ridges +3-6); 78-89% of rays have a cliff above the largest run-up (blocks at the foot). The averaged coast has none (checks: shore coarse 0.02).
- **perched** (the groundwater lab's cone with a buried ash bed 30 m down at 600-1800 m, 20% leaking): **springs at 586-754 m** where valleys cut the bed (40 cells, 0.37 Mm3/yr on this cone's 46 mm/yr recharge); the one-aquifer model's springs are all at sea level.
- **seagrass** (the kept reef run): meadows 4.9 km2 to 18 m (the clear-water light limit), limited by calm (exposure), not by light or bed; every shallow cell has > 0.2 m of loose cover (no bare reef rock shows).
- **succession** (full10's surface age, ~2.7 kyr a step, a fixed hash within a step): 14% of the land younger than 1 kyr, 52% than 10 kyr. Pioneering in 150 yr at 2500 mm, slower as it dries: 30% of the land should still be bare lava (nearly all dry, where the model's trees are 0% for climate anyway); in the wet ~50-170 yr, so little bare. **The ecology reads no surface age**: young wet ground carries the same forest as old.
- **substrate** (same ages and rain; Vitousek's chronosequence): andisol 80%, aridisol 11%, fresh lava 4%, ultisol 4%, oxisol 0% (oldest ground 1.1 Myr): Hawaiʻi Island's mix.
- **caldera** (a summit reservoir drained every 10 steps, a piston on a 2 km ring): draining 5% of the lava drops the summit up to 2 km (far too much); 0.5%: drops 53-204 m a cycle (Kīlauea-like), the pit 26-77 m deep in the shield's prime and filled over late (Mauna Kea has none): the right sequence, shallower than Kīlauea's 100-500 m because a step (~27 kyr) refills it.
- **waterfalls** (a 1D profile in a pile of hard cores over soft bases after a 200 m base-level drop): plain stream power keeps the drop as one fall (112-179 m, a hanging valley) retreating ~1 mm/yr, no falls at the hard cores; the grid undercut rule smooths the step into a 15 deg reach. **A fall needs to be an object** (a lip with a height, its face retreating by plunge-pool erosion: Lamb et al. 2007), not a grid rule. Earlier, falls.py on the kept coast runs: falls into the sea (hanging valleys, Molokaʻi) only where the cliff outruns the streams: sinking + retreat 100-150 (3 falls, 60-68 m) or breaking (5); none on the record with sinking. Every fall drains < 0.5 km2.

- **pfts** (the flora corpus's 151 land species grouped by layer, zone and moisture into 27 types, each type's niche its members' median: elevation read as temperature, rain as the run's own water index; on a 4200 m eroded cone in Hawaiʻi's climate, 24.5 C, 6 C/km, lat 19.7, rain 250 + 2000 x orographic, summer rain share 0.3): **Mauna Kea zone match 63%** (the dominant visible type's belt right for its band and side; the Canary 16 in the same climate 48%), zone and moisture 40% (37%); treeline 3250 m (Mauna Kea ~2900-3000; Canary 16: 3500). Windward: wet lowland forest to 500 m, montane wet forest 750-1500 m, subalpine woodland 2000-3000 m, alpine grass above 3500 m: the right sequence. Wrong: the rain falls off at 1750 m (the model's inversion at 1500 m; Hawaiʻi's ~2000 m), so the cloud forest's top is short; the leeward coast is wooded (rain 784 mm; Kona's coast 250-500 mm, shrub and grass); grouping by the middle of a species' range misfiles wide-range ones (māmane, 400-3100 m, lands in montane-dry, leaving the subalpine to one mesic type). Types in lab-pfts.json; the browser's 16-type cap untouched.
- **waterfalls, lips** (the 1D profile with falls as objects: a lip, its height, a plunge pool scoured by the jet's work q x h, the collapsed blocks lying in the pool until worn away, the face falling a 5 m block when the pool is a block deep; a soft lip strips to the hard core beneath): the 200 m base-level fall **stays a fall** and retreats steadily: 1.6 mm/yr at pool scour 1e-10, **15 mm/yr at 1e-9** (3 km in 200 kyr, growing 200 -> 273 m as it climbs the 4 deg profile; Waipiʻo's ~8 km head in Kohala's ~250 kyr is ~30 mm/yr). Rate ~ linear in the scour constant; steady as the drainage falls (20 -> 12 km2) because the height grows. **No new falls at the hard cores** (stream power at 4 deg never makes a 4 m step): Hawaiʻi's stepped profiles need the fall to split where a thick hard flow holds its own lip. Next: the split rule, then lips on the 2D grid (falls.py's places).
- **seacaves** (first look; the process stays new): a basalt cliff block (block3d) through the volume pass makes no notch or cave even at 128 units of wave work (full10 p99); eolianite at the same work: 52k m3 of overhang reaching 293 m in, 27 caves. In the 3D lab bake (lab3d, the cliff site): **the waves' 3D notch is effectively off at the defaults** (the work at a cell ~2 x 0.1 m, under half a voxel: identical output with waves disabled); at `volume.waves.metersPerWork` 5 an even notch band and a large cliff collapse, no caves. A new setting `volume.waves.quarryContrast` (1 = today, output unchanged) sharpens the joint/soft contrast; at 3-8 it only slows the notch: the volume's joints are ~200 m apart, far too sparse for caves (real: 1-10 m columnar joints, dikes, clinker beds). Basalt sea caves (Nā Pali, Waiʻānapanapa) need joint-spaced weakness at voxel scale: missing. **Decision for Justin**: whether the notch's work scale should be raised (it is off in practice).
- **arches** (full10's coast): an arch needs a narrow headland the sea cuts through from both sides; full10 has few narrow headlands, none over 26 m high, so the precondition is absent, before any cave rule. Stays new until seacaves works and the coast makes headlands.
- **columns, fluting** (judged, not run): columnar joints (0.5-2 m) are sub-voxel at the volume's 10 m: browser skin (a surface shader keyed to rock type), plus the joint spacing seacaves needs. Fluting comes at two scales: cm-dm rain flutes (skin), and the Koʻolau pali's vertical grooves, tens of m apart and up to ~100 m deep, which are voxel-scale; those form where seeps and falls line a retreating wall (the waterfalls lip and sapping's missing debris carriage), so they wait on the lips. Both stay new.
- **stands** (the flora corpus's communities scored on full10's own climate and soil fields, 60 m; a centrality tie-break so file order doesn't decide): māmane-naio dry subalpine 16%, upper shrubland 14%, wiliwili dry lowland 11%, wet lowland 7.7%, then a long tail; unfitted 13% (mostly above the corpus's 4000 m ceiling), border (two communities within 10%) 51%; Mascarene stands 8.5%. **Cloud forest ~0**: the 1200-2200 m band is dry in the model's rain (the Canaries climate). Stands need the Hawaiian climate first (the iceage decision).
- **roots** (the model's root cohesion vs the corpus): `rootCohesionMeters` 1.5 x cover = **26.5 kPa, a critical slope of 90 deg** (no forested slope can slide); the corpus's root traits give 0-2.7 kPa (p50 0.8), critical slopes 17-27 deg; real forest soils ~2-20 kPa. **Likely why the landslides lab finds slides inert.** Candidate: rootCohesion ~0.15 (10x lower), checked on the landslides lab.

- **volwater** (`diag/volwater.py BAKE`, 2026-12-07 late; fixtures in `tests/test_volwater.py`: a valley under a natural bridge, a lip over a lower floor, a hollow under the table): water routed through the real 3D ground of 3x3-chunk blocks (1.9 km, 4 m columns): every air gap standing on solid ground is a floor; water moves between gaps that share an open passage (under a slab, through an arch, off a lip onto a floor far below); rain on sky floors only, rivers from outside at the block's edge (the 2D routing), Priority-Flood then Rho8 on the levels. **First finding, a defect in the bake**: the ground pass (`ground_field`, was `surface_chunk`) set everything below the drainage base level solid, and the base sits ~3 m under the surface nearly everywhere (on steep ground every cell counts as a channel): **only 15% of the lava tubes' void and 34% of the overhangs reached the mesh** (cavecount.py counts the cache, before this). New setting `volume.baseLevelVoids` (`fill` = the old output, identical; `keep`, the default now): the base level holds the open ground only, voids under rock stay: tubes 117%, overhangs 86% of the cache's (closed voids 245%: loose fill seals some mouths, a cave behind valley fill; these cost polygons nobody sees). With the voids kept, on full10 (slab/tubes (23,82), valley (69,116), wall (67,51), cliff (93,71)): **no channel runs under rock anywhere; the 3D course never leaves the top-only course (0%)**. The volume's overhangs are ledge lips along stepped edges and tube interiors no stream reaches (no skylight in a channel). Falls at 4 m: 86 on the wall block (p50 19 m, max 34: curved scarps and the walls of the straight joint slots), 6 on the cliff block, 0 elsewhere; none past an overhang. Hidden seeps (a floor under rock below the water table): 32 gaps in a tube at 503 m, none elsewhere. Gully heads (>= 0.01 km2): the 4 m ground 31-48/km2 against the 15 m grid's 23-38. **Why nothing runs under rock: missing conditions, not routing**: no process puts a void on a watercourse (banks undercut by the current, plunge pools behind a fall's lip, a stream captured by a tube skylight, sinks into limestone). Those are the next levers (with the waterfall lips and sapping labs); the joint slots run dead straight for km (geology's 25/112 deg sets).

### Iterations (2026-12-07 late): defects re-read, levers tried

- **slides: the lee bias is the lab's start, not the physics.** By side on the real-cohesion run: at 20-30 deg the lee held 3.85 m of saprolite (windward 0.45) and failed 54% (windward 13%). The cone lab (construction off) starts under `soilInitialMeters` 15 m of loose blanket; the wet side's rivers and creep strip it early, the dry lee keeps it (the soil lab's "dry side keeps its 15 m initial blanket") and it fails there. With `soilInitialMeters=0`: **windward 5.1% vs lee 1.4% at 20-30 deg, windward 22% above 30 deg** (the real pattern: densest on the wettest steep slopes); 44.5 Mm3 failed, scars 2.8% of the land. Bakes build their land from flows on a submarine floor (no blanket), so the bias was the lab's. The slides lab now starts bare (`LAB_BLANKET=1`: the config's blanket). Open: windward saprolite is thin (p50 0.4 m; Kaua'i's tens of m).
- **talus: "backwards" was the measure**, its foot window lay on the wall's face. Re-measured (wall = ground between 1/4 and 9/10 of the mesa's height; the apron's head third vs toe third): the apron grades fine to coarse downslope (baseline head 0.29, toe 0.31): fall sorting, right. The wall itself decays from 63 deg to p50/p90 37/41 deg under 1.8 m of soil: with nothing clearing its foot, its talus buries it and it declines to a rock core under scree (Fisher-Lehmann slope replacement): real for a cliff no river or sea undercuts; Skye's walls stand because ice cut them recently. Two rules made faces look loose: any soil over 5 cm (`soilThinMeters`) put a cell on the loose repose, and rock's standing angle went with hardness squared (0.17, the model's typical basalt: ~40 deg; Selby's rock-mass classes: weak rock 35-45, moderate 45-60). New settings (defaults reproduce the old output: an 84-field identity check): `talusTwoPhase` (the loose layer slides off at its repose over the rock, then the rock fails only past its own angle), `rockMinSlope` and `rockSlopeExponent` (the rock's angle floor and curve). Two-phase: **fall sorting head 0.13 -> toe 0.37**, rock fall 2347 -> 1155 Mm3, wall p50/p90 40/45; plus a 45 deg floor, linear: wall p90 53 deg, head 0.07 toe 0.26. **Candidate default**: `talusTwoPhase` true (and a floor ~1.0) once erosion and ctest show no side effects; the combo where a foot is cleared (Slide-scarred pali, the coast) is the real test of a standing wall.
- **ground (browser): normal seams welded.** `home/terrain.js` `weldNormals` (setting `weldNormals`, on): one normal per point shared by ground pieces, the area-weighted sum of every piece's faces there (points matched by their float bits: positions are exact). On the shipped mesh: 91,211 shared copies, angle between copies p50/p90 2.5/15.9 deg -> 0/0.02 deg (over 1 deg: 64,896 -> 151); 1.2 s at load.
- **lateral: weak, and mostly below the lab's resolution.** At 10x the rate (0.5, maxShare 0.5) floors widen 346 -> 385 m at 20+ km2, 7 -> 11 m at 5-20 km2. The lab's 60 m cells can't show a floor narrower than a cell (the 1-20 km2 "floors" of 4-11 m are the channel cell alone); the big rivers' 350-385 m floors are already in Waimea's and Hanalei's range near the mouth. Not a fix yet: measure it on a 30 m bake's valleys (checks) before raising the rate. On Rho8 grids a turn is a 45 deg step (1 - cos 0.29), so the bank sees ~1.5% of its height a step against incision every step.
- **ledger**: runs started in the same second shared an id and overwrote each other (three talus variants: one record); ids are now claimed exclusively (`-2`, `-3`). The variants were re-recorded from their caches.

- **infiltration: young lava drinks its storms** (new process and lab, 2026-12-07 late; `erode.overland_share`, `infiltration` in island.json, **off by default**: outputs identical). Why: in the evolution every drop of rain ran off and cut (only limestone swallowed water: karst), so a fresh flow shed its rain like clay. Real young basalt drinks nearly any rain (clinker, joints, tubes): Mauna Loa and Kona carry almost no streams; channels come as weathering clogs the pores with clay (Lohse & Dietrich 2005 on the Hawaiian chronosequence; the Oregon Cascades, Jefferson et al.: young lava spring-fed, the older range densely cut). Infiltration and storms are one equation: ground that drinks 50 mm an hour never runs off under the mean rain, only under the storm tail, so rain comes in as a distribution: wet-day depths a Weibull of shape 0.5 (Hilo's ~690 mm record day at a ~180-yr return on 3200 mm over 270 wet days), and the share above a capacity is exactly the regularised incomplete gamma Q(1/k, (C/s)^k) (no random numbers). Capacity falls from 1500 mm a day (fresh) to 30 (clogged) over `clogKyr` of the weathering clock (erode's weathering climate x kyr since lava last covered the ground). Sanity: clogged ground runs off Kona 6%, Hilo 42%, Wai'ale'ale 68% of its rain. **The cone (2500 m, fresh bare rock, 60 m)**: off, 48 windward valleys across the 0.55/0.8 R rings at ~400 kyr (cut p90 60 m); on, **none at 200 kyr, 4 at 400, 19 at 800** (cut p90 14 m), the runoff share windward p50 0.01 at 160 kyr, 0.12 at 320, 0.34 from ~500 kyr; `clogKyr` 40: 18 valleys at 400 kyr. The dry summit above the inversion and the whole lee never run off (p50 0): smooth. **The pattern is right; three limits**: (1) `erosionK` was tuned with all the rain running off, so on old ground (a third runs off) cutting is ~3x slower: turning infiltration on needs K re-measured against real incision (Kaua'i, Ferrier et al. 2013), not the old look; (2) the water that soaks in leaves the channels: real old valleys cut below the water table get it back as springs and baseflow (Kaua'i's perennial streams, dike-held water): next lever, springs into channels from the groundwater solve; (3) the onset: real windward surfaces cut within ~100-250 kyr (Hāmākua on Mauna Kea, partly its ash) vs ~250-300 kyr here at `clogKyr` 100; ash beds clog faster (perched). Openings in the volume (tube roofs falling onto streams, plunge pools, undercut banks) come after this: first where the water runs. Floods as a distribution (stream power with variable discharge and a threshold: Lague et al. 2005, DiBiase & Whipple 2011) is the same storm law's next use; dated events (storm ridges, breaches, dam bursts) are the event clock's, a separate piece.

- **floods and springs** (new processes and lab `floods`, 2026-12-07 latest; `erode.flood_factor`, `water_table_springs`; `floods`, `baseflow` in island.json, **off by default**: outputs identical). **Floods**: the year as days of the storm law (24 fixed exceedance bins down to a ~500-year day; their mean matches the exact law within ~2%), the same storm over a whole basin; each day's excess gathered down the drainage plus the springs' baseflow; a day cuts as Q^m (1 - omega_c/omega)+ (unit stream power rho g Q S / w, w from the mean flow; `rockOmega` 100 W/m2, a boulder bed after Williams 1983; `looseOmega` 10); a factor on the incision coefficient against the mean flow. **Springs**: every 10 steps a steady water table (groundwater.solve at 120 m) from what soaks in (Budyko's surplus less the storms' runoff), held by the sea, the ground its seepage face; what comes out joins the rivers (a first try held every channel at its bed: channels above the table became sources, 1e4x the rain; a bed gains only where the table reaches it). **The cone (old ground 1 Myr, 400 kyr)**: permeable basalt (the bake's conductivities) sends **100% of the springs to the coast** (Kona's shore springs; the basal lens); tight altered rock (rock 300/100 m a year) brings **~half out inland at 20-300 m** in the windward valleys (Kaua'i's perennial streams; none above 300 m without dike compartments: the lab has none). Baseflow barely changes the cutting (under the threshold: Lague et al. 2005's point). Floods with the threshold do **~0.2 of the mean flow's work** on channels (p50; Jensen on Q^0.5 plus the threshold). **erosionK**: the old 0.03 was set for the mean flow doing the work; floods (~x5) and the runoff share (0.34^0.5: ~x1.7) give **x8.5 by conversion**: at 0.24 the old cone cuts as the old model did (31 valleys, max 193 m vs 48 and 178 m) while the **young cone stays near smooth** (8 shallow valleys, only after ~250 kyr of clogging; max 111 m). Both cut slower than Kohala's ~1-2 mm/yr (Waipi'o 400-600 m): the lab cone's rain (p50 windward ~1.5 m) is far under Kohala's ~4 m: a climate question, not K. **Cost**: the lab runs 1.5-2.5x longer (24 accumulations a step, the table every 10 steps): estimate before a bake (memory and time at the bake's size). **Candidate defaults**: `infiltration`, `floods`, `baseflow` on with `erosionK` 0.24, after ctest on construction (flows reset the clock: the young south should stay uncut) and the cost estimate. Open: springs high in valleys need the dike compartments (construct's core: in, untested here) and perched beds; floods on karst ignore the ponors (the floods' accumulation has no sinks).

- **events: the event clock, and what it can't do at this step** (new, 2026-12-07 latest; `erode.storm_event`, `events` in island.json, **off by default**: outputs identical; lab `swarms`). Each step's great storm is a fixed function of the step (hashes): a land-cell centre, the block maximum of the step's ~500,000 wet days of the local storm law over a 15 km footprint, an ordinary year's largest day elsewhere; slides saturate under that day's rain (SHALSTAB's q; `slides.wetAreaMeters` 400 m read as ~65 m2/day of soil transmissivity over a 160 mm design day, `designStormMm`). **Result: slides are supply-limited at the 2.7 kyr step**: 60.9 Mm3 with the clock vs 59.4 off; windward/lee ~180 either way; a step's slid volume doesn't follow its storm (corr -0.01; CV 0.84 from the soil's regrowth, not the storms). Within a step every slope sees many storms past its trigger (even an ordinary year's largest day, ~280 mm on the wet flank, beats the design 160), so what has regrown fails whenever the next comes (Wentworth's O'ahu soil avalanches recur as the soil rebuilds). Storms set *when* within a millennium, not *whether*. Also found: the storm law's tail extrapolated to a step's block maximum reached **4842 mm** in a day (the world's 24-h record: 1825 mm, Foc-Foc 1966): capped at the probable maximum precipitation (`events.pmpMm` 1800). **What dated events are for here**: geometry set by the single largest event, not rates: storm boulder ridges (crest at the largest wave's run-up; the `storms` lab), flood boulder bars, dam-burst floods; and the last great storm's fresh scars (decades old: bare in the browser), which the 2.7 kyr steps can't hold (a recent event after the run).

- **ridges: storm waves on the event clock** (new, 2026-12-08; `erode.storm_ridges`, `stormWaves` in island.json, **off by default**: outputs identical; lab `ridges`). The `storms` lab's process in the run: each step's annual-maximum waves as 10 Gumbel bins (mode 6 m, scale 1.5: Hawai'i's winter swell) plus the step's own largest (a hash), smallest first; at the shore's exposure a wave above 8 m plucks blocks (Nott 2003; loose blocks first, then the platform's rock) and throws them landward along the waves' direction to the farthest ground under its run-up; a shore standing above the run-up keeps them at its foot. **The cone (400 kyr)**: blocks > 0.5 m deep within 500 m of the shore **1.43 -> 2.12 km2** on the exposed shore (the off run's are talus and the averaged coast's), crests p50/p90 **1.8/8.8 m** above the sea (real Pacific ridges +3-6 m), 85 m inland; 70 Mm3 thrown, 29 Mm3 plucked from rock, 7.7 Mm3 left at cliff feet. Limits: the round cone is exposed all round (no sheltered bay: the coast lab's bay is the test); the Gumbel law's step maximum reached **27 m** (capped at 19 m, `maxWaveMeters`: the largest significant waves measured); mode and scale are not yet checked against Hawai'i's buoy extremes (Waimea 51201). The averaged coast reworks the ridges between storms (onshore transport, creep): whether they survive to today is the bake's question.
- **Recent storm scars (decided with Justin: a dated recent event is acceptable)**: not built yet, and maybe not needed: slides are supply-limited, so a storm run on the final ground finds little to fail (the run's last step has just shed it); the last step's failures are themselves the youngest scars and are in the output. Check in a bake whether the ecology reads them bare before adding an event after the run.

- **openings: streams fall into the tubes under them** (new, 2026-12-08; `tubes.capture` mode `carve`, **off by default**; measure `diag/measure/tube_channels.py`; lab: full10's prep copied to S:/jweb-island/exp/labs/capture, one 3x3 block re-run with and without, then volwater). **Why nothing ran under rock**: full10's tubes and streams follow the same downhill paths (18 of 34 tubes run under channels, 1947 points, **70% within 30 deg of the channel**, 5% across), but 5.2 m (p50) of loose fill lay over the roofs: the stream ran on fill above a tube metres below. Real: a thin roof under running water cracks and falls, the fill goes in and is flushed, the stream runs on the tube floor and drops into the cave where the roof holds (young Hawaiian flows' first streams follow collapsed tubes). Rule: a tube point under a channel with a rock roof thinner than 3 m (`roofMeters`): 413 points, 73 cells (15 m) on full10. **First try (cut the 2D surface to the tube floor) failed**: the volume refilled the slot 12 m of 13: three rules each refill a narrow opening: the base level from the 2D channels (no column below the channel it drains to: the model didn't know the stream now drains into the tube), the loose surface from the 2D height, and jammed fissures. **Carve mode**: the tube's own spheres up through the roof in 3D, and captured columns exempt from all three (base level to the tube floor, no loose, no jam). **Block (28,87): channel under rock 0 -> 204 m (a stream of 5.19 km2), 144 m off the top-only course (1.5%); sumps (water over a roof) 644 -> 232, pools under rock halved.** The first water under rock in the model. Open: one block (the other captured cluster, (24,86), unrun); no falls into the tubes (the drop from the trench to the floor is ~13 m, under volwater's 12 m column test only in places); the river ribbons (rivers.json) don't know the trench (they'd float over a captured stretch: the browser's ribbons need the volume's floor there); the same three refill rules will meet every other narrow opening (plunge pools, undercut banks): an opening needs its process to say what keeps it open.
- **falls on the 2D grid: lips** (new, 2026-12-08; `erode.lips_find`, `lips_step`, `lips` in island.json, **off by default**: outputs identical; lab `lips`: a plateau tilted 4 deg broken 3 km inland by a 200 m scarp, 6 x 12 km at 30 m, 120 steps of 2.67 kyr, uniform rain). The waterfalls lab's lips carried onto the grid: a channel link (>= 0.1 km2) dropping > 10 m steeper than 35 deg onto land is a fall; stream power leaves its lip alone; the jet's work q h (the floods' Williams width) wears the pool's blocks, then scours the pool (poolScour x the rock's erodibility); a pool 5 m deep undermines the face, which steps 5 m back (rubble into the pool, the rest as blocks); a cell's worth and the lip cell drops to the pool's floor and the lip moves up the main stream. **Off: no fall survives; the scarp stays a straight wall (back 90-300 m). On: 32 falls on the grid at the end (p50 31, max 99 m), the heads 2.9 (p50) / 3.8-4.9 km (max) behind the scarp = 15 mm/yr (Waipi'o's ~8 km in Kohala's ~250 kyr is ~30), the valley 2 km wide at the old scarp, 480 m at 5.5 km, widening again to 750 m at its 6 km head.** Three fixes on the way, each a rule that wore a fall down: (1) the face's rock went into the load as gravel and buried the flat floor below (now: it is the pool's blocks, ground by the jet, leaving as fines); (2) slumping: bare rock stands at most at slope 2.5, so on 30 m cells no link holds more than 75 m and every taller face was knocked into its own pool each step (now: a lip's rock is exempt: its face goes back by its pool); (3) a lower fall climbing into the pool of the one above was dropped, its drop left as a bare step (now: the pool's cell drops too and the two are one fall). Heights over the run: p50 30-55 m, max 112-191 m. **Open**: the profile is a staircase (10-69 m steps over the head's 600 m), not one 200 m fall: new falls are born on links the gorge steepens above a lip (Hawai'i's streams are stepped, but Hi'ilawe's 440 m single drop doesn't come); pools stay <= blockMeters (5 m: one voxel), so the volume gains little from carving them; the heads are the visible gain and reach the volume through the 2D surface; the lip moves along the main donor (8 directions: one run cut a looping bowl): a rotated-scarp check is owed; the rate is linear in poolScour (2e-9 for Waipi'o's 30 mm/yr).
- **openings: undercut banks** (new, 2026-12-08; `volume.banks`, `bake-volume.bank_field` + `volume._notch`'s BK, **off by default**: outputs identical; measure `diag/measure/banks.py OFF ON CX CZ`; full10 copies at S:/jweb-island/exp/labs/banks/full10b (on) and capture/full10o (off)). The river's notch: a stream cuts down and sideways at once, so under steady incision its water stands at a height for as long as the bed takes to cut one flood's depth, and the notch it leaves there is (lateral / vertical rate, `lateralRatio` 2) x the flood's depth, most on the outer side of a bend (1 - cos of the turn over 90 m up and down; Langston & Tucker 2018), cut sideways from the channel's open air at the flood stage by the waves' front (soft beds under hard ones go further). The flood: 100x the mean flow (rain-weighted) in the channel the mean flow keeps (the run's floods' width, 4 sqrt(Q)), depth by Manning (n 0.05). First try spread the flood over its own width (a sheet over a plain): 0.12 m p50; now flood depths p50/p90/max 0.26/1.2/23.6 m on 185k channel cells. **Result: on full10 no rock-walled bank gets a voxel-scale cut.** Of 2933 cells cut >= 2 m the median carries 27.6 m of loose ground (the big rivers run on valley-fill alluvium: Waipi'o's, Hanalei's drowned and refilled floors); where rock stands above the stage, the floods overtop it (block (57,64), the coast at 0-24 m: the rock pass cut 100 voxels, every one a column's top voxel, no rock above); the 60.5k bank cells with a rock wall a voxel above the flood carry floods p50/p90 0.09/0.31 m and cuts p90 0.07 m, max 1.06 (the walled gorges are high and dry: rain p50 0.09 m/yr there). Real basalt stream undercuts are 1-3 m: sub-voxel at 4 m, as here; alluvial cutbanks overhang too (roots), but the loose layer is a height field. **What does put water under rock at voxel scale**: tube roofs (capture) and the hollow behind a fall's face (Rainbow Falls' cave on the Wailuku: a plunge pool undercutting its lip): the lips' pool and face, carried into the volume, is the next opening. Not tuned to a look: lateralRatio would need ~20-30x to cut a voxel in the walled gorges.
- **openings: the hollow behind a fall** (new, 2026-12-08; `volume.falls`, `bake-volume.fall_field` merged into the banks' notch field, **off by default**; the 2D bake now saves lips' standing falls as `falls.npy` (`erode.falls_records`); lab: `LAB_SAVE=lips.npz diag/labs.py lips`, then `diag/block3d.py OUT --rock basalt --heights lips.npz --at 3300,2700 --size 2400 --cell 10 --set volume.falls.enabled=true`, then `diag/lab3d.py OUT --sites ...`, with and without `volume-prep/banks.npy`; runs in S:/jweb-island/exp/labs/fallsvol). Each fall's pool undercuts its face from the pool's floor up through the splash zone (max(P, 0.1 x the drop)) by poolCut x P (a bowl as wide as deep). **At the end of the lips run every one of the 35 standing pools is 0 m deep**: the cycle (pool deepens to a 5 m block, the face falls in, rubble refills it) is caught just after a fall; P is taken as the cycle's mean, half a block. **Result: nothing carved** (49 m and 35 m falls; on and off identical): a 2.5 m cut moves ~2.2 m into the block's basalt, under one 4 m voxel. A wiring check at 10x (25 m) carves 0.6k m3 of overhang reaching 4 m at the 49 m fall, some of it falling by the cantilever rule. **The limit is the face, not the cut**: a fall on the 2D grid is one 30 m link (15 m in a bake), so in the volume its face is a 17-58 deg slope, and a sideways cut into a slope takes a wedge, not a hollow under a lip. Real alcoves behind falls (Rainbow Falls' cave on the Wailuku; Hi'ilawe's recesses) are sapped from a soft bed under a hard lip by the spray while the lip stands; lips' falls retreat 15 mm/yr, so each face is only centuries old (a 5 m block every ~330 yr): no time for an alcove. Needed for the real thing: (1) the fall's face as a wall in the volume (the lip's rock standing to the face, not a slope over the 2D link: the volume should know a fall is vertical); (2) a spray-zone weathering rate x the face's exposure age, gated by a hard lip over a soft bed (a fall that stalls). Neither is tuned here.

### Decided (Justin, 2026-12-07: lean on reality)

- **Cohesion**: real values adopted (construct, island.json): `slides.cohesionMeters` 0.8 -> 0.3 and `vegetation.rootCohesionMeters` 1.5 -> 0.3 (1 m = ~17.7 kPa: ~5 kPa each, inside real forest soils' 2-20 kPa and the corpus's roots). Slides lab: 2.9 -> 73.5 Mm3 failed, scars 0.2% -> 5.5% of the land: 20-30 deg 13% windward / 54% lee, > 30 deg 29% / 94%. **Open defect**: the lee fails more than the windward (real: slides densest on the wettest steep slopes); the wetness already reads rain (the discharge is rain-weighted), so the likely cause is the lee's deeper loose cover (failed depth p90 7.5 m lee vs 1.9 m windward at 20-30 deg) with fewer roots: real wet windward soils are deep (saprolite) and the dry lee's thin. Next: loose depth and saprolite by side in the slides lab.
- **Glaciated summit**: in a tropical climate a 4.9 km summit carries ice (iceage, glacial labs: ~156 km2 today). Model work: Hawaiʻi's climate for the ecology (with the corpus types, pfts lab) and glacial erosion and moraine in the bake (the glacial lab's AAR + plastic ice).
- **Waves' 3D notch**: kept as is. It works where real notches form fast (eolianite, limestone: 27 caves in the lab) and is near-inert in basalt, as real basalt coasts are; basalt sea caves need joint-spaced weakness (seacaves).
- **'a'a / pahoehoe**: the 8 deg strain-rate threshold (flowfield lab) is the setting when the flow field enters the model.

### Candidate defaults waiting on labs

With the ice-age record (`seaLevel.record.enabled` true):
`seafloor.cliffRetreatMeters` 100, `reef.growthMeters` 20,
`seafloor.breakDepthMeters` 2. Before switching: makatea, karst, rivers and
ecology on the record; the mangal lever; the volume's fill
(`volume.seaFloorMeters` -90 against the -125 m low stands; memory first).
(Whether the office bake's "favoured defaults" include these: check its
settings.json when it comes back.)
