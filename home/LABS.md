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
| Dune and perched lake | dunes + cement + groundwater + hardpan | dunes, eolianite, perched water | K'gari, Bermuda |
| Cloud-forest bog | inversion + fog drip + groundwater + tight saprolite + plateau | bog area at 1000-1600 m | Alakaʻi |
| Slide-scarred pali | rain + landslides + roots + talus | scar density, talus aprons | Koʻolau |
| Glacial summit | sea record's cold + snowline + frost + scree | cirques, moraine, tarn | Mauna Kea |
| Black/white beach | provenance + reef sand + longshore + exposure | beach colour by source | Punaluʻu vs reef coasts |

## 5. Results ledger

Every lab run is recorded here (date, commit, lab, overrides, metrics,
verdict). From the next change on, `labs.py` appends each run to a
machine-readable ledger as well; this section keeps the readable summary.
Results before 2026-12-07 evening are in HANDOFF's dated sections.
