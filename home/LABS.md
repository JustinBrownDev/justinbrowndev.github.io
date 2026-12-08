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

## 1. Has a lab

| Lab | Process(es) | Metric | Open defect |
|---|---|---|---|
| `lava` | construct._flow, one shield | 4/8-fold harmonics, rotation residual | 4-fold grid signature |
| `rain` | orographic rain, inversion | windward/lee rain, cloud belt | — |
| `collapse` | flank collapse (off in bakes) | scarp area, threshold | threshold; straight edges |
| `erosion` | rain, rivers, hillslopes, sea on a cone | valleys, relief | valley hierarchy |
| `coast` | cliffs, platforms, beaches, mud, mangal, sinking | shore rise, cliff %, bay mangrove ground | wave breaking off (needs one shoaling model) |
| `tubes` | lava tube caves | caves, length | — |
| `karst` | limestone dissolution, swallow holes, allogenic | sinks, dissolution | rivers map routes across limestone |
| `reef` | reef growth, lagoon, sinking | crest alive %, lagoon %, width/depth | mangal lever: back-reef flat aggradation |
| `makatea` | reef grown, sunk, lifted | limestone on land, thickness, rim % | rim around a lower interior (time) |
| `ecology` | plant cover, zones, treeline | treeline, forest/meadow % by side | flora is still Canary (Flora track) |
| `rivers` | channels, meanders, oxbows | density, sinuosity, oxbows | — |
| `groundwater` | water table, dikes, springs | table height, springs | perched water missing |
| `memory` | each stage's peak | GB, time, extrapolated | volume main process unmeasured |
| `lab3d` + `block3d` | the 3D volume on one chunk | overhangs, closed caves, notches, fallen rock | — |
| `spreadlab` | flank spreading | north-toe bars | not reproduced yet |
| `falls` | waterfalls in any heightmap (a measure, not a process) | falls into the sea, valley heads | — |
| `ctest` | construction only, 120 m | outline, top | — |

## 2. In the model, no lab of its own (lab-worthy)

Processes the bake runs today with no lab whose metric is about them. Each
is a target for its own lab, then for the combos below.

| Process | Code | What a lab would measure | Real reference |
|---|---|---|---|
| Landslides | erode `_slide`, `slides` | slide scars and runout by slope and rain; root cohesion's effect | Koʻolau's slide-scarred walls |
| Talus and scree, coarse material | `_talus`, `coarse`, volume `shedFall` | apron slope (~34°), coarse share under cliffs | Skye's Cuillin screes |
| Soil, saprolite, roots | soil production, `saprolite`, `vegetation` | soil depth by rain and slope; wet side deeper than dry | Kauaʻi's deep oxisols |
| Duricrust | `timeline.duricrust`, `duricrust` | crust where old, stable, seasonally wet | ferricrete caps |
| Dunes | `shore.dunes`, `dunes` | dune height and reach downwind, the foredune | Maspalomas; K'gari |
| Cement: beachrock, eolianite | `timeline.cement`, `cement` | beachrock between the tides, eolianite on old dunes | Bermuda; Māhāʻulepū |
| Beaches by exposure and source | `_sea_bed` onshore, longshore, `timeline.provenance` | sand/gravel/mud by exposure; black vs white by source; spits | Punaluʻu; reef coasts |
| Deltas and mouth bars | `_spread_mouth`, `_plume`, `subaqueous` | delta area and front at a river mouth in a bay | Rewa delta |
| Lakes by water balance | `lakeBalance`, `settle_levels` | lake vs marsh vs dry flat in closed hollows | Lake Waiau |
| Lateral erosion | `lateral` | valley floor width by discharge | — |
| Wind abrasion | `windAbrasion` | crest lowering, downwind deposit | — |
| Flexure, isostasy, farLoad | `construction.flexure`, `isostasy`, `far_load_field` | moat and bulge profile against the kei solution | Hawaiian moat; Lanaʻi's lift |
| Bedrock geology: beds, joints, dikes | `geology.py` | hardness contrasts, joint spacing, dike walls | Koʻolau dike complex |
| Tidal flats, rias, the plume | `seaLevel.tideMeters`, `_plume`, tidal creeks | flats to high water, creeks, drowned valleys refilled | Pearl Harbor (a ria) |

## 3. In the design concept, not in the handoff

From ISLAND.md (vision, the map, steps 0-10, Flora track, the rules to
retire, the measures for `check.py`) and PHENOMENA's palette. None of
these appears in HANDOFF's live state or queue. Marked **missing** (no code
at all) or **partial**.

**Landforms with no process (missing):**
- Glacial summit and periglacial ground: ice-age snowline, cirques,
  moraines, a tarn, frost-shattered scree, sorted stripes (Mauna Kea, Lake
  Waiau). No code; needs the summit's height and the ice-age cold (the
  record is in now, which gives the clock).
- Amphitheatre valley heads by groundwater sapping (Waipiʻo, Nā Pali).
  No code. Groundwater now exists to drive it.
- Waterfalls as a process: knickpoints, hard cap over soft rock, plunge
  pools, retreat, hanging valleys. `falls.py` only counts them.
- Fluted cliffs (the Koʻolau pali): rain sheeting down near-vertical faces.
- Calderas, pit craters, caldera and crater lakes (Kīlauea, Sete Cidades).
- Tuff and littoral cones (cinder cones are in construction; these are not).
- Flow kinds and their mosaic: pāhoehoe vs ʻaʻā, kīpuka, inverted relief
  (flows filling valleys), lava deltas. The concept's step 10 has each
  flow record its age and kind.
- Events on the timeline: storms (boulder ridges, breached barriers),
  floods, as rare large events rather than averaged rates.
- Arches and stacks: headlands notched from both sides.
- Columnar jointing; olivine (green) sand.
- Biogenic reef sand (parrotfish) as the carbonate source.
- Freshwater marsh behind beach ridges; perched lakes on hardpans (K'gari).
- Highland bog on the plateau (Alakaʻi) and fog drip as water into the
  ground (Anaga, Garajonay): fog is in the ecology, not in the water.

**Partial (code exists, not tracked):**
- Flank collapse: written and labbed, but off in bakes; the giant scarps
  (Nuʻuanu, El Golfo) are a palette item.
- Sea caves: `timeline` names them and `lab3d` measures notches, but no
  quarrying along joints.
- Step 0's remainder: loose material by kind (provenance) across 2D →
  volume (boulder beaches, storm ridges, fans need it).
- Riparian wetness from groundwater (step 5): ecology still uses HAND and
  `riparianMeters`.

**Flora track (steps 2-7), not started:** surface age and substrate from
the flows (the Hawaiian chronosequence); 20-25 new plant types replacing
the 17 Canary/Madeira ones (laurel, pine, cistus, broom ...); stands from
the corpus communities, Hawaiian vs Mascarene by fit; roots per type;
plants in the browser; marine stands (seagrass). Primary succession on
dated ground. A dry lee's own flora (Socotra, Lanzarote's dragon trees).
Browser: seasonal colour.

**Shaping rules still to retire:** the spine and intrusions under drawn
biomes; `settle_lakes` (hollows refilled after the evolution);
`riparianMeters` and HAND for riverside wetness; river channels cut to a
fixed profile and `snap_courses`; the SDF coast in the `else` branch.

**`check.py` measures never added:** 3D bare share by slope band vs the
2D ecology's; mesh minus 2D height by soil depth; near-planar 1 km windows
on steep ground; valleys crossed per contour band; lake depth and slope in
flat basins; coarse share on shores by side; every major valley carries a
river.

**Deliberately later:** scale-up (only with Justin).

## 4. Combo labs (planned)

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

## 5. Results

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
