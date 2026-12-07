# Island handoff: state of things and how to keep going

For the next agent on the island (`/`). Read `home/ISLAND.md` (vision,
principles, roadmap, working agreements) and `home/PHENOMENA.md` (how each
feature forms in nature, what the model gives it, what it produced) first,
then `home/README.md` (technical map). This file is the live state; update
it as you go and leave it current for whoever follows you.

## How to work (agreed with Justin, 2026-12-03)

- **Keep going.** The roadmap is a slow grind of one piece at a time: bake,
  look, diagnose, improve the process, bake again. Don't stop at the end
  of a piece to ask what next: choose the next one from the map (ISLAND.md
  "The map: no order"; there is no queue). Stop only when you
  genuinely need Justin to fix or decide something you can't (a broken
  tool or machine, an access you lack, a question of taste or scope only
  Justin can answer, a limit you've hit that changes the plan).
- **Commit freely.** Commit at good checkpoints (a piece working, docs
  current) without asking; clear messages; `master` locally. Pushing `main`
  goes through the pushzip tooling (AGENTS.md) only when asked.
- **Alignment, not permission.** Architectural calls are yours. What
  you and Justin must agree on is the model's **limits, blockers, shortcuts
  and scope**: when a feature can't emerge without a shortcut (a placed
  rule, a threshold tuned to a look, a skipped process), when the grid or
  the compute can't hold something, when a process is out of scope, say
  so plainly, in the report and in PHENOMENA.md, and don't paper over it.
- **Talk science.** Justin is curious about the processes for their own
  sake: when reporting, explain the real process and the real places behind
  a feature, use the code as a window into it, and leave room for their
  questions.
- **Specific references.** Each feature is modelled on named real places
  and their processes (the palette in PHENOMENA.md, being settled with
  Justin); cite them. Anything that adds verisimilitude is in scope
  (karst, reefs, climate through time, glaciers); people and buildings are
  out. One emergent oxbow lake is a win.
- **For each feature: A, B, C.** (A) how it forms in real life, (B) the
  component processes it emerges from, implemented, and what the model
  produced, (C) whether a wrong result is wrong behaviour in the model or
  missing conditions (inputs, time, a prerequisite process) — then adjust
  the right one. Write it up per feature in PHENOMENA.md.
- **Never shape the output.** If it looks wrong, find the process. The
  drawing seeds, never steers.
- **The browser carries the latest full bake**, even if worse; no rollback.
  Tuning is fine. Show failures.
- **Machine:** bakes run at below-normal priority by themselves; keep the
  machine busy with parallel variants within the RAM budget (one full 2D
  bake + two quick, or three quick alone). Never bake a result you already
  know is bad. Claude Code's memory reaper can kill background shells,
  including the server on 8123: restart it when you need it
  (`node tools/visual-harness/serve.mjs --port 8123`).

## Commands

```
cd tools/island
python bake-heightmap.py --quick --out S:/jweb-island/exp/NAME [--set key=json ...]   # 2D, ~70 min, 60 m last level (experiments live on S:)
python bake-heightmap.py --out S:/jweb-island/exp/NAME                    # 2D full, 30 m last level
python bake-volume.py && python bake-ecology.py && python build-tiles.py && python check.py
                                                                          # (on out/: see each script's --help for --out)
python diag/seamap.py S:/jweb-island/exp/NAME map.png                                # shaded map of a 2D bake
python diag/cavecount.py out                                              # caves in the volume cache
node diag/shoot.mjs views.json shots/                                     # browser screenshots (server on 8123)
```

Each 2D bake also writes `evolution.npz`: the evolution's own grid as it
left it (height, soil, sand, coarse, uplift, ...), so the model can be
judged apart from the full-resolution steps after it. Promote a full
chain by copying `out/next` over `out/` (keep the previous as a backup)
before `build-tiles.py`, which writes `assets/island/`.

## NOW (2026-12-07 evening): the real ice-age sea, in the labs

**Committed on `island-construct` this session** (4985e2b, 7363282):
- **Groundwater held by dikes** (`groundwater.transmissivity`, `conductivity.dikeShare` 0.5, `dike` 4 m/yr; `construct.core` saved as `dikes` in volume.npz): flows and dikes in series (harmonic mean), so a few per cent of dikes walls the flows in. Groundwater lab: the table in the rift complex p50/p90 502/956 m above the sea (Kilauea's summit ~600 m, Ko'olau), flanks 0.6 m at 1-3 km. Springs only where valleys cut deep into it: none at 300 m (the 300-step cone's valleys are too shallow), up to ~530 m on the complex's margin for a 900 m valley (scratch `gwvalley.py`: Waiahole). A 2D stand-in: isotropic, through the aquifer's depth.
- **Willow on the hillsides was a HAND bug** (ecology `drainage`): any smooth slope longer than ~3.3 km passed `channelKm2` (a cell's area is its width times the slope's length) and read as streambank. A channel now also needs `water.channelWidthMeters` 250 of catchment width along its flow path. Ecology lab: willow <= 0.05 on every band.
- **The lee's evaporation** (`ecology.potential_evaporation`, used by ecology, surface and groundwater; `climate.clearSky` gain 0.8 below 500 mm, none above 2500 mm: Hilo ~1300, Kawaihae ~2300 mm, Giambelluca's atlas): the lee's water index 0.9-1.0 -> 0.43-0.56, laurel -> dry pine woodland. The lee's rain was fine (2.4-4.3 m windward, ~560 mm lee). What's left is the flora (Canary pine closes at 0.55; Hawai'i's lee is open mamane-naio): the Flora track.
- **Makatea is right with today's reef defaults** (makatea lab, radial section): a raised reef rim ~1.5 km wide at +70..100 m, limestone 45-67 m thick (p90) at its front (Mangaia 20-60 m), 52.6 km2 on land, up to 149 m. The rim around a lower interior (14% of rays) needs Mangaia's ~18 Myr: a missing condition (time).
- **Memory**: the volume worker peaks 0.95/1.34/1.71 GB on cliff/tubes/headwall chunks (`labs.py memory` with LAB_STAGES=volume; the 3D lab's prep at `labs/v3d/bake` got `stk_s*` from its old `stk_f*`): 8 workers ~14 GB, so ~12 GB of full10's 26 GB peak is the main process (prepare/merge), unmeasured. **bake-ecology on full10's ground reached 11 GB** (killed at Justin's request, memory) while the lab measures ~2.8 GB for `ecology.simulate`: the surface pass (per vertex) is the rest. Measure it before the integration bake; don't run it beside other big jobs.
- Labs: `LAB_EVCACHE=path.npz` (any `_cone` lab) and `LAB_CACHE` (ecology) keep a run's arrays so measures iterate in seconds.

**The real ice-age sea (Justin: "keep going on the sea level ice age work").** `seaLevel.record` (off by default): Bintanja & van de Wal 2008, global sea level 0-3 Myr (`tools/island/data/sealevel-bintanja2008.json`, 1-kyr means; full record `T:/jweb-island/datasets/sealevel/`), the run spanning its last 2400 kyr (~2.67 kyr a step). Over the last 800 kyr the sea stood within 10 m of today 6% of the time (mean -62 m); in the bake's last 100 steps (the 30 m level) 7 steps, the glacial maximum (-121 m) 8 steps before the end. Why: the one slow cycle can't keep cliffs active (a steady sea stalls behind its platform) or lagoons open; real coasts are recut at every interglacial highstand. Labs: `LAB_KYR_PER_STEP` (a lab's run on the bake's clock), `LAB_TREND` (subsidence, which labs lack).
- **Every coastal rate becomes a real rate.** The per-step rates were tuned with no clock and a 135-step stillstand; now today's coast gets the Holocene (~5 steps) plus what earlier highstands left. Inland rates shape the land over the whole run either way and stay.
- Coast lab, 400 steps: old one-cycle sinking: windward rise 84/120 m, cliff 65%, bay mangrove ground 5.8 km2. Record + 150 m sinking, first: cliff 0%, rise 32/55 m, a shelf at -50..-130 m, mangrove 0.5 km2 (standing: cliff 0% too). Two causes found and fixed (b81d96e):
  - **the waves' exposure was stale**: worked out every 10 steps, so at a deglaciation (~30 m a step) the new shore kept the exposure of a coast 100 m down, found when it was dry land. Now also whenever the sea has moved `seafloor.exposureSeaMeters` (2 m). Cliff 0 -> 13% (retreat 20), 50% (60).
  - **the retreat was capped at half a cell a step** (`f = min(0.5, ...)`): 60 and 150 were both 30 m on 60 m cells, and on the bake's 30 m grid even 20 is 15 m (~5.6 mm/yr). Now substeps (`_cliff_pass`, `_retreat_at`; one pass byte-identical, checked). Real jointed basalt under big swell: ~1-10 cm/yr (Sunamura), 30-270 m a step. Retreat 60/100/150: cliff 57/54/48%, rise 61/88, 68/93, 73/100 m, slope p90 39 deg: an ~80 m face, a narrow platform at -1..-8 m, the low stands' shelf at -50..-130 m (Hawai'i's shelves). **100 (3.7 cm/yr) is the candidate default with the record.**
- Reef lab (record + 150 m sinking): growthMeters 2 (0.75 mm/yr) drowns (crest -98 m, 0% living); 8: 45%; 20 (7.5 mm/yr, Holocene Acropora): 88% living, lagoon 8%; with the exposure fix 100% living, lagoon 15% of rays (900 m wide, 15 m deep), limestone p90 30 m. **20 is the candidate default with the record.** karst.rateMeters 0.2 or 0.5 changed nothing (uniform dissolution lowers rim and interior alike): `karst.allogenicShare` 1 (b81d96e) lets the streams' swallowed water dissolve at the contact (Mangaia's swamp ring; drowned, Purdy's karst lagoon): reef lab lagoon 10/7% (rate 0.01/0.2): not the lagoon's lever on this cone (its streams barely reach the platform); test in the makatea and karst labs.
- **Wave breaking can come on with the record**: `breakDepthMeters` 2 keeps the windward cliffs (coast lab 58%; on the old curve 0%) and calms the shore behind the reef (reef lab 47 -> 76%).
- **Mangroves (win #2) are the weak point under the record.** Mangal grows (reef lab: 12.2 km2 of peat > 0.5 m), but most is drowned by later rises (real: Belize's drowned mangrove peat); at today's level ~1.2 km2, the intertidal area's limit (3.9 km2); bay 0.2-0.5 km2. `mangal.floorShare` 0.5 (down to low water) changed nothing. The lever: the back-reef sand flat at -1..-3 m (18.6 km2), which on Pohnpei became mangal once sediment built it to the tides over the Holocene: how fast back-reef flats aggrade (storm washover, onshore sand, peat). Measure with `diag/labs.py reef` + LAB_EVCACHE and scratch `mgmeas.py` (peat by height band).
- **Candidate defaults with the record, all labs so far agreeing**: `seaLevel.record.enabled` true, `seafloor.cliffRetreatMeters` 100, `reef.growthMeters` 20, `seafloor.breakDepthMeters` 2. Not switched yet: first the makatea, karst, rivers (deltas, oxbows need time at base level) and ecology labs on the record, the mangal lever, and the volume's fill (`volume.seaFloorMeters` -90 above the -125 m low stands: deeper coastal columns, measure memory first).
- Still to check with the record: the volume's solid fill at -90 m (`volume.seaFloorMeters`) is above the record's -125 m low stands; mangal and mud supply rates; cement and dunes (the low stands' dunes are what eolianite is: Bermuda); the makatea and karst labs; the old side's lift (farLoad) against the real cycles (each highstand on a rising coast leaves a terrace: Barbados, Huon).

## Earlier (2026-12-07, ~13:30): LABS, NO BAKES

**Rules (Justin, 2026-12-07; ISLAND.md "Working agreements").** No feature bakes until every feature and open problem has a lab with its own metric. What goes into a bake must already be coherent: a bake that finds a lab-reproducible bug is wasted. Bakes only for what needs one: the whole island's timing on the real map, and full-size effects (seams, the 3D offset across the map, memory, the look from afar). Estimate each stage's memory and time up front (measure small, extrapolate); never run a bake to see where memory explodes.

**Where the code is.** Worktree `C:/Users/justi/jweb-construct`, branch `island-construct` (code, island.json); docs on master here. erode.py, island.json, labs.py, lab3d.py, hydro.py, volume.py, ecology.py are CRLF: edit with the Edit tool or a bytes replace that keeps CRLF (a text-mode Python write flips them to LF). island.json `seafloor` already has `surfMeters` (longshore surf depth, 3 m): a duplicate key silently overrides.

**Labs** (`tools/island/diag/labs.py NAME [key.path=json ...]`, env LAB_*; run in a scratch dir under `S:/jweb-island/exp/labs/`, they write lab-NAME.png; each ~1-2 GB, 3-12 min):
- Tested and in use: `lava`, `rain`, `collapse`, `erosion`, `coast` (sinking: `'seaLevel.fallShare=[0,0.001]' 'seaLevel.riseShare=[0.001,1]' seaLevel.lowMeters=-150 farLoad.enabled=false`, LAB_STEPS=400), `tubes`, `karst`, `reef`, `makatea`, `ecology`, `rivers`, `groundwater`, `memory` (the last five first run 2026-12-07 evening: results below). Labs run at below-normal priority by themselves. Also `diag/lab3d.py` (3D volume on a chunk) with `diag/block3d.py` (synthetic coastal blocks: --rock, --stands, --core, --valley; then `bake-volume.py --out BLOCK --workers 3`, which fails harmlessly at colours), `diag/spreadlab.py`, `diag/falls.py`.
- **First runs of the five new labs (2026-12-07 evening; runs in `S:/jweb-island/exp/labs/NAME`):**
  - `rivers`: works. 37 channels, 9 oxbow lakes on the 3 km plain, plain sinuosity p50/max 1.54/3.02; drainage density 0.47 km/km2 (channels above the river threshold only).
  - `ecology`: works. Treeline 2500 m both sides, forest on 56% of the land, meadows 7%. Defects: the lee is barely drier than the windward (lowland trees 0.52 vs 0.66; Kona/Waimea are grass and dry forest); willow (a riparian type, HAND < 1-3 m) dominant on whole bands of hillside (check what HAND the cone gives); still the Canary flora (Flora blockers).
  - `makatea`: works. Limestone on land 13.6 km2, p50/p90 5.9/28 m, up to 113 m; a rim on 8% of rays, 5 terraces. Too thin (Mangaia 20-60 m) and no rim around a lower interior (Mangaia's interior basin: the basalt weathers down, the limestone stands).
  - `groundwater`: found and fixed (69279f1): rivers were fixed heads at the ground (the table pinned to the streambeds) and the rock ~4 orders too tight. Now 0.4 m above the sea 1-3 km in, 1.5 m at 6-12 km (Kona, Hilo 1-3 m). **No inland seeps now**: high-level (dike-held) and perched water are a missing process (windward valleys' perennial streams).
  - `memory`: fixed (the grid was stuck at 533 cells; numba's compile timed). Full map: evolution ~6.9 GB, ~2 min a 30 m step; ecology ~2.8 GB, ~9 min (full10: 8 min). Still to add: the volume chunk.
- **t5 measured** (`diag/profile.py`, `falls.py`, shore rise by thirds): land 1313 km2 (t4 1221), north top 1238 m (1096); waterfalls into the sea 62 -> 13; north-third shore rise within 150 m p50/p90 101/145 -> 32/83 m, >60 m 72 -> 26%: **farLoad's late lift raised the north's platforms out of the surf and abandoned its cliffs** (real: Barbados', Niue's raised cliffs inland). Limestone on land only 0.2 -> 1.5 km2. The old side's lift and the cliffs' sinking pull against each other: balance them in the coast/makatea labs before t6.

**Settled in labs today (committed):** cliffRetreatMeters 8 -> 20 (sinking coast lab: windward rise 51/95 -> 88/122 m, cliff 44 -> 67%); reef growth 0.6 -> 2 m a step and fastest at its ocean-flushed margin (marginMeters 300, interiorShare 0.15): reef lab crest alive on 96% of rays, a lagoon on 35% (780 m wide, 14 m deep); coast lab with all defaults coherent (cliffs 81/119 m, lee bay mangrove ground 3.0 km2). Earlier today: flank-margin cave tiers, stream caves (conduits.py), streams sinking into limestone (karst.swallowKm2PerKm 3), mangal needs calm water (ecology 'wave'), the 3D front's air-time bound, no soluble speed factor. The "drowned reef" was a bad metric (median of all reef cells): the crest keeps up; on the young side drowning is right (Kohala's drowned reefs).

**Mangal and the surf zone (a24670c, 2026-12-07 evening).** The surf-zone work found two mangal bugs, both fixed: its peat was loose alluvium the sea's mud spread carried onto the reef margin (with the waves sheltered the coral smothered: crest 96 -> 57%), now `peat` is a stack material that stays where it grew; and its calm, (1 - energy)^2, let it grow on open platforms (36% at 0.4), now `mangal.calmEnergy` [0.05, 0.2] (near-still water only). Defaults now: reef lab crest 97%, lagoon 33%; sinking coast lab windward rise 84/120 m, cliff 65%, lee bay mangrove ground 5.8 km2 (was 3.0). Wave breaking (`erode.broken_exposure`, `seafloor.breakDepthMeters`) is written but **off**: at 2 m the reef keeps its crest, but the coast lab's windward cliffs go 65 -> 0% (the surf-zone fade and `_sea_bed`'s foot-depth rule both spend the waves on a shallow platform; sand fills the foot). It needs one shoaling model first. With breaking on, mangroves fill the flat behind the reef (55 km2, lagoon 13%): under steady slow sinking (0.2 mm/yr) mangrove ground keeps up; real lagoons stay open beside mangroves because the ice-age rises (~10 mm/yr) drowned them and the low stands dissolved the lagoon floors. Our timeline has one slow cycle: a missing condition, not a knob.

**Then the queue:** fix the new labs' defects (ecology's lee and willow, makatea's thickness and rim, groundwater's high-level water, memory's volume chunk); balance farLoad's lift against the cliffs (t5); a shoaling model for wave breaking; then the existing labs on open defects: lava 4-fold, collapse threshold and straight edges, spreading's north-toe bars (reproduce), valley hierarchy (erosion lab), the lee coast, the rivers map vs karst (rivers output routes across limestone). Then, only when all are covered, ask Justin for an integration bake.

**t5** (t4 + farLoad, mangal, carbonate fudges; quick bake, `S:/jweb-island/exp/t5`) finished 13:04, not measured; a reference only (it predates the caves, karst, reef, cliff and surf work). Measure as t4 was (diag/profile.py, falls.py, seamap.py; limestone on the north).

## Earlier (2026-12-07, afternoon)

**The old side's fudge (Justin, 2026-12-07):** "sacrifice earth reality to allow for more types of thing". The young volcano's side stays volcanically accurate; the old side may carry old-island features: raised reef limestone, karst and its caves, eolianite (sandstone cut). Each fudge is a setting and says so in its `_doc`:
- `farLoad`: a heavy island ~190 km SSW (off the map) bends the plate; its flexural bulge (kei profile, alpha 44 km, `bulgeMeters` 150: real arches lift tens of m) lifts the old north ~150 m late in the run and sinks the far south up to ~60 m.
- reef `smotherMeters` 2, `growthMeters` 0.6; `cement.eolianiteRate` 0.05 (10x); `dunes.rain` [0.6, 1.2]. Coast lab: limestone on land 0.13 -> 8.6 km2 (up to 177 m, thin: ~2 m), eolianite 0.03 -> 4.1 km2 (to 18 m: Maha'ulepu, Bermuda).
- `mangal`: mangroves build their ground toward high water (2 m a step, calm warm water): the lab's mangrove ground 0.75 -> 2.4 km2.

**Caves in the 3D lab (`diag/block3d.py` -> `bake-volume.py` -> `diag/lab3d.py`, a minute a block; see PHENOMENA, Karst).** Fixed on the way: the weathering front's air time is bounded (a sheer drop in S, e.g. the map's open edge, ran the front ~800 m in from the side; full10 chunks unchanged); soluble rock keeps its strength (no speed factor); lab3d's fallen volume was 4x too big. New: flank-margin caves at the lens margin of each stand (tiers), stream caves (`conduits.py`), streams sinking into limestone in 2D (`karst.swallowKm2PerKm`, `diag/labs.py karst`).

**t4** (relaxSteps 180, flexure lag ~0.5 Myr): windward cliffs appear. Rise within 150 m of the shore p50/p90 3/26 -> 8/62 m, shore with >60 m rise 0 -> 11% (north 17%); waterfalls into the sea 2 -> 62; land 1332 -> 1221 km2 (low coast drowned). Still no 150 m cliffs (Hamakua 100-200 m). **t5** (in flight, `S:/jweb-island/exp/t5`) = t4 + farLoad, mangal, the carbonate fudges; it predates the cave and karst work, which wait for t6.

## Earlier (2026-12-07, ~01:30)

**Labs first (ISLAND.md working agreement).** On `island-construct`, `diag/labs.py` (lava, rain, collapse, erosion, coast, tubes; minutes each, env knobs LAB_*), `diag/spreadlab.py`, `diag/falls.py` (waterfalls in any heightmap: into the sea / valley heads / on streams) and now **`diag/lab3d.py`: the volume pass in 3D on one 640 m chunk per site** (cliff, tubes, karst, wall picked from the bake, or x,z), 11-40 s a chunk, from a prepared bake's `volume-prep` (read only; a copy of full10's with the new tube paths is at `S:/jweb-island/exp/labs/v3d/bake`). It measures overhang volume and reach from open air, closed caves, sea-level notches and the collapse's fallen rock, with a section png.

**Wins (Justin, 2026-12-06), in order:** big dramatic mountains, a healthy mangrove swamp, rivers and creeks, a rocky sea cliff, sand beaches, forest, meadows, highlands. The drawing gives scale, form and the N-S chain only; IoU is not a quality measure.

**Sea cliffs need a sinking island (coast lab, 2026-12-07).** Steady sea: the waves cut a ~480 m platform and stall behind it, then creep rounds the face to ~10 deg (windward rise within 150 m p50 6 m, cliff 0%); faster retreat (cliffRetreatMeters 30) stalls at the same place, rockMaxSlope 8 changes nothing. A steady relative rise of 60-150 m over the run (seaLevel.fallShare [0,0.001], riseShare [0.001,1], lowMeters -60/-150: the same as subsidence) keeps the platform drowned and the cliff active: rise p50 48-54 m, cliff 38-51% of the windward coast, slope p90 39 deg, a ~100 m face in two cells (Hamakua, Kohala: active cliffs on a subsiding island). In the bakes the flexure's lag (relaxSteps 60, ~160 kyr at ~2.7 kyr a step) is spent by step ~600, before the sea is back at 0 (0.85 of the run): today's coast is cut on a standing island. **t4** (in flight, `S:/jweb-island/exp/t4`) = t3 + `construction.flexure.relaxSteps=180` (~0.5 Myr, Hawai'i still sinks 2.6 mm/yr with Kohala ~0.5 Myr old) and the new defaults (cloud base, amphitheatres, cliffs, streamline tubes).
**In 3D the cliff is the 2D's**: the waves' recorded work at full10's tallest coast is <=15 units a waterline, mostly on lowstand lines (-36..0 m); even a 6x deeper notch removes <=16 m a column. The 3D sharpens a step the 2D makes; it can't make one.
**Tubes in 3D**: the streamline paths curve (old ones ruler-straight); carved only near erosion's openings, their roofs mostly fall (~120k m3 a chunk): skylights and trenches. Karst and headwall chunks: no overhangs (headwall 71 deg, no undercut).

**t3** (quick: vertical motion on: core 0.15 at 6 km, underplate 1, swell 1200 m; flank collapse riftPore 0.8; old rain/coast/tubes): top 4025 m, land 1332 km2, four separate summits, no postshield mesa, slopes p50/p90 16/31 deg; 561 waterfalls (2 into the sea, 508 at valley heads, 51 on streams), p50/p90/max 43/167/805 m. Into-the-sea falls need active sea cliffs (hanging valleys: Moloka'i north shore): t4's question too.

**Open, by lab:** lava 4-fold artefact (D-infinity direction + a separate lateral spread, untried); collapse needs >=3 km, 12 deg, pore >=0.85, and its sector edges are straight (rotation residual 0.16); spreading's bars at the north toe (reproduce in spreadlab); mangrove tidal flats stay <0.2 km2 in the coast lab; weak valley hierarchy (erosion lab 2.0).

## Earlier (2026-12-05, ~15:30)

**full9 is promoted (2026-12-05 14:15)**, the browser carries it. The
machine slept at 02:29 and killed both night jobs; the volume was re-run
by hand (it did not resume from volume-cache: the pre-pass and every chunk
ran again; 7203 s in all, rock 6555 s of it with the pre-pass 1900 s).
bake-ecology's last log line crashed on a bake on S: (relpath across
drives) after writing everything: fixed (77e4c95). check: no failures;
surface age north 605 vs south 229; land 744 km² (−16 vs full8), top
4371 m (−100), 85 rivers, 0 lakes. Shots: the old north rust-red
(duricrust) with wide shelves and drowned stacks, the young south cone;
from beyond the fog's far end (45 km) small grey dashes stay visible over
a fully fogged island (not trees: the probe found only the ground's 357
Lambert meshes and 2 water shaders at load; unexplained, cosmetic, only
past 45 km).
**On the fix list once the built volcano lands (Justin, 2026-12-05):**
the parallel "fences" of ground: spiky, palisade-like walls running
north-south in straight lines, a persistent artefact never solved. Not
yet: it may go away by itself in the rebuild; check for it on every
construction bake. (A lead, untested: north-south is the grid's y axis,
and the raster-order sweeps in the 2D carried material along the sweep.
The parallel sweeps (2026-12-05) removed that carry from the sea bed and
the mud spread; other raster sweeps remain: bed diffusion elsewhere,
cliff retreat, debt item 7.)

**Keep the machine awake during night bakes** (Windows sleep killed full9's
volume and c1).

**Shape toward the drawing (2026-12-06, Justin: "more of the shape of the drawing, more jagged, less round from above, terrain variations; smaller component tests").** The drawn land is 703 km2, narrow and crooked (coast 2.5x the perimeter of an equal-area circle; full10 1.1, and 3x the area). Bench: `diag/ctest.py` (island-construct), construction only on the 120 m lava grid, ~5-8 min a variant, reproduces full10's outline (2131 vs 2151 km2, top 4734 vs 4876 m), so **the outline is the construction's, not erosion's**. Results (`S:/jweb-island/exp/ct/*.log`, pictures in the session scratchpad):
- **Erosion time makes jagged coasts**: full10's north (lava last 173 steps before the end) has coast sinuosity 2.23 (30 m outline over the 1 km-smoothed one; the drawing 1.5), the young middle and south 1.1 (still erupting at the last step). Lever: construction ending early, a long erosion period after (Molokai, Tahiti's drowned valleys).
- **Rift-dominated vents** (summitShare 0.1, lengthMeters 25000, decay 0.7): arms along the track, land 2131 -> 1734 km2, IoU 0.38 -> 0.42, coast/circle 1.12 -> 1.38. The best single outline lever (La Palma, El Hierro).
- **Flank collapse** (written for the uplift model, off) now fires on built cones (7 collapses, up to 78 km3) but later lava refills the scars: it needs to come after construction (ties to the first lever).
- **Without the 25% postshield cake every shield is a plain under 1000 m** (2 deg slopes): the shield lava, one yield everywhere, spreads to the sea; and much of it was deleted at the map's edge (the held ocean), which hid the volume budget. **Cooling** (flows.coolMeters, new, off) conserves the lava but builds plateaus with walls (thick fronts all at one distance); a **spread of eruption sizes** (flows.sizeRange, new, off) did not make them convex. Lava-physics knobs alone don't give a convex shield; vents concentrated at the summit did (base).
- In flight: quick bake `t1` (rifts + all volcanoes born by 0.3, lifeShare 0.25, postshield 0.9, flank collapse on) to test the erosion-time lever with the rifts.

**full10 promoted (2026-12-06 10:40), the first full bake of the built volcano** (`island-construct` 9b2690c, e2's settings: 6000 km3 volcanoes on a 4000 m floor, postshield from 0.75 of supply). Chain 7.4 h: 2D 4.0 h (the 20 km sea margin doubles the grid: 2561x3311 at 30 m), volume 3.2 h (8 workers), ecology 8 min, films 5 min. Memory: the bake's python peaked at 26 GB with 4.5 GB free (the volume pass on the bigger map): use fewer workers or skip open sea before anything else runs beside it. Profile (`S:/jweb-island/exp/full10/profile.png`, `diag/profile.py`): land 2151 km2 (52x68 km; the drawing ~1400), top 4876 m, above 3 km 266 km2, slopes p50/p90 12/27 deg. **The height is not realistic**: the shields alone reach ~2700-3000 m (the hypsometry's knee at 3 km, Reunion's range); above that sits a flat-topped cake of postshield lava ~2 km thick and ~10 km across with ~30 deg sides on the middle volcano (and a smaller one south). Real late stages are ~1-2% of a Hawaiian volcano's volume and a few hundred metres thick (Mauna Kea's cap, Haleakala); 25% of 6000 km3 of 50 kPa lava capped at 40 m flows piles a mesa. Volcanoes also read as overlapping discs with sharp rims. Next: postshield back to a real share (~0.95-0.98) and let the shields carry the height (~3000 m realistic); 4000 m+ on this footprint is a stylistic embellishment (Justin, 2026-12-05: say so and leave it for when those are folded in).

**The built volcano (branch `island-construct`, worktree `C:/Users/justi/jweb-construct`; quick bakes on S:, logs `S:/jweb-island/exp/NAME-run.log`), 2026-12-05 evening:**
- c1: the first shield ran into the map's east edge (the drawing's own sea was narrower than the margin; the edge holds the ocean and deletes lava). Fixed: open ocean padded around the drawing (ab04aaa). c2 (12 km margin) showed a phantom shore on the grid's last row (`nd.zoom` default zero past the edge; pre-existing) that seeded a 5th volcano at the south edge, and track seeds off the land: fixed (403baec: `mode='nearest'`, track seeds on the drawn land's midline). Master merged in (speedups).
- c3 (15 km margin): 4 volcanoes on the drawn land, land >= 4.4 km from every edge, top 1562 m, 1542 km2. The clean baseline.
- c4: + postshield (past 90% of supply: 50 kPa yield, 0.01 km3 eruptions from cones about the summit) + hotspot.fluxGrowth 3 (younger volcanoes larger, same mean): tops N/mid/S thirds 593/1589/1719 m (c3: 1167/1562/966), land >1000 m 318 km2 (152), slope p50/p90 7.3/16 deg (6.2/11.7): old dissected north, young high south, Hawaiian. The even 7 km vent disk built a flat mesa with a rim cliff; c5 runs with a Gaussian vent field (c15880e).
- **Open: straight coasts** on the young south shield (an N-S east coast, an E-W south coast) in c3 and c4, not the drawing's, not erosion (the lava stopped there): grid-aligned, likely the fences' family. On the fix list with the fences (Justin).
- **Height (Justin: really high mountains, as realistic as we can; say so if it needs stylistic embellishment):** height goes as volume^(1/3); our ~1000 km3 volcanoes on a 1500 m deep floor give ~1700 m. A 4000 m Hawaiian shield needs 10-20 thousand km3 and a Big Island footprint (100+ km). Islands of the drawing's size that reach 3000-3700 m (Reunion 3070, Tenerife 3715, Fogo 2829) do it with a long stiffer late stage. Experiments: e1 (floor 4000 m, 6000 km3 a volcano, eruptions 0.25 km3, margin 20 km) and e2 (e1 + postshield from 75% of supply, Reunion-like).

**Speed audit (2026-12-05, measured on full9; details in the "Speed" list
below):** the chain is ~3.7 h: 2D 5900 s (120 m 820, 60 m 1163, 30 m
3925 s, of which "sea bed" 52% and "spread under water" 11%: explicit
diffusion, 173 and 250 full-grid sweeps a step at 30 m), volume ~7200 s,
ecology ~190 s. The 2D runs on one core (no prange in erode/hydro).
Each volume chunk: weather() ~80%, of it the heap fast-marching ~90% (the
speed field's noise ~0.33 µs a voxel, heap and scattered memory the rest);
notch, karst and collapse < 5%. Done: the tubes' depths once per worker,
not a float64 copy of the whole bedrock grid per tube per chunk (~0.9 s of
every chunk, half of each pre-pass chunk; outputs byte-identical, 4 chunks
checked against full9's cache; b8627f9). **Tried and rejected:**
chunkCells 160 → 320 (margin columns 3.08× → 1.9×): voxels 100% identical
(59.9 M compared) and 27% fewer solved, but slower (region 2.56 km, 4
workers each: rock 62 s vs 72 s): ~60% more per voxel, the chunk's arrays
(~1.3 GB a worker) out of cache and a deeper heap. The volume is bound by
memory access, not by the margin's columns: smaller working sets (float32
T, a tighter `lo`, a blocked layout) are the levers there. Next: the 2D
diffusion sweeps in parallel (in progress), later the GPU (a GTX 1060,
Pascal: a CUDA 12 stack). The RAM runs at 2133
though the sticks are 3200 (XMP off: Justin's call). A C rewrite of the
numba kernels buys little; parallelism and fewer passes are the levers.

**Older (2026-12-05 00:25):** full9 was mid-chain in the
background. Its 2D is done (00:10); the volume pass started 00:11 (6901
chunks, 10 workers; full8's took 9100 s), so expect the volume ~02:45 and
ecology plus both films by ~03:00-03:15. If the chain process died with
the session, re-run only the missing steps from `tools/island`:
`python bake-volume.py --out S:/jweb-island/exp/full9 --workers 10` (it
resumes from volume-cache), then `python bake-ecology.py --src
S:/jweb-island/exp/full9 --out S:/jweb-island/exp/full9`, then
`python diag/animate.py S:/jweb-island/exp/full9 S:/jweb-island/exp/full9/run.gif`
and the same with `run-change.gif --mode change`. Check
`S:/jweb-island/exp/full9/chain-run.log` and `anim.log` first.

**full9's 2D, first read (against full8):** 85 rivers (84), **0 lakes
again**, and now **0 oxbows** (full8: 6, all tidal): gentle course 30.9 km
(40.0), on a floodplain 21.1 (32.6), gentle floodplain reaches 15.5 km
(28.2), sinuosity p10/50/90 1.43/1.49/1.78 (1.05/1.61/2.23). Stack:
limestone 2.105 km³ (2.212), lava 3.165 (2.870), duricrust 0.018
(0.015), beachrock 0.077 (0.069), eolianite 0.016 (0.012). Lava tubes:
43 entrances (60), 40 caves 20.5 km (45, 29.3 km). Fewer meanders with
more lava is consistent with the suspect for 0 lakes (lava filling the
southern valleys and the floodplains); trace that with the frames
(`frames.npz`, `--mode change`, window on the south) before tuning.
Tidal-plain oxbows don't count as lakes (they stay creeks).


**Roadmap: no order** (ISLAND.md "The map: no order"). **Decided
2026-12-05: the volcano is built** (ISLAND.md step 10, Construction), and
the drawing is only a seed and a general idea, never a constraint (Justin:
"we can toss it now, and just use it as a general idea. I think the png is
holding us back"; "its fine for a seed, not constraints"). The uplift
field, the drawn starting heights, the spine, the drawn intrusions and
pile, and the sheet-lava band are replaced, not tuned.

**The branch `island-debt` is merged into master (74404e7)**, verified:
- tq2 (master) vs tq2d (cf012b0): every array identical (`diag/same.py`).
  The cleanup changed nothing.
- **Volume frame fix, with a second bug found under it** (PHENOMENA "Sea
  notches", the frame): the front starts at `S = E + thr vref sec` with
  vref the *intact pile rock's* speed at E, but `_speed` weathers
  everything above E as the stack's top layer (reef limestone, factor 3)
  and rotted saprolite. So the front crossed the ~80 m above E up to 3x
  too fast and spent the rest of its time below E: the offset. And
  because that soft zone is defined relative to E, the frame shift moved
  it down with the frame: the offset fed on itself (coastal region:
  pre-pass −26/−8/+0.7, leftover −20.7/−2.1/+1.0 m). Now vref is the speed
  `_speed` gives the top of the column (layer, rot): leftover −8.1/−1.0/+5.1
  m (coast, `out/exp/fbc2`), −6.1/−1.3/+3.3 m (mountain, `fbn2`). Coastal
  overhang area the same (0.29 km²) but moved: at today's waterline 4,400
  → 600 m², −20..−5 m 35,000 → 6,300 m², the low stand −60..−40 m 45,000
  → 61,000 m² (master `fbcm` vs `fbc2`; scratch `overhang.py`).
- Old wave band removed: region ground.bin byte-identical (`fbc3`).
- Memory: 1.14 GB peak per worker on deep coastal chunks (unchanged).

**full8 is promoted (2026-12-04 ~22:30)**, in the browser: results in
PHENOMENA "The timeline … First results". Its volume ran on the merged code
(offset left −5.4/−0.2/+6.6 m). Open from it: **0 lakes** (6 oxbows, all
on the tidal delta plain; no other basin held water: trace it); the
**mud viewpoints are stale** (`out/views-mud.json` now looks at open
water: the coast moved; pick new ones from this bake's flats); the very
far shots (over the whole island, 70 km up) draw only tree sprites:
beyond the browser's far clip and fog, so frame the island from nearer.
Shots in `S:/jweb-island/shots/full8/` (sw-coast is the good one).
Promote now with the scratch `promote.sh` in
`C:/Users/justi/AppData/Local/Temp/claude/s/172234909267/scratchpad/`
(no backup: no rollback), or by hand: copy the bake's files (and
volume-cache, volume-prep) into `out/`, the ecology outputs into
`out/ecology/`, then `build-tiles.py`, `check.py`.

**In flight: full9** (`S:/jweb-island/exp/full9`, started ~22:45 on
ad83f84: every merged fix in the 2D too, frames recorded). The chain:
2D (~2.5 h), volume (~2.5 h), ecology, then the films `run.gif` and
`run-change.gif` (diag/animate.py). Expect ~03:30–04:00. Then promote it,
judge it against full8 (the 2D changes: rain following the island, creep
and wind landing on the bed, talus passes by metres, Rho8 by position),
and look at the films. (Every 2D bake writes `frames.npz`: the run every 6 steps at 200 m; `python diag/animate.py <bake> <out>.gif [--mode change] [--window ...]`. Justin asked for these, 2026-12-04. The 3D weathering film, `diag/volume_film.py`, exists but Justin said leave it be.)

**Disk (2026-12-04 19:42):** C: filled up (931 GB, 0 free) and killed full8's volume pass mid-run (and maybe Justin's `sim/economy.py`). `out/` is 141 GB (264 dirs in `out/exp`, 1-3 GB each); a region test copies 2.8 GB. Check `df -h /c` before copying bake dirs and before a full chain; keep several GB free. Clearing old experiments is Justin's call.
**Disks (Justin, 2026-12-05; replaces the 2026-12-04 rule):**
- **S: is the sacrificial disk:** heavy reads and writes, anything that can be lost. Bakes, quick bakes, region tests, volume caches, smoke runs and scratch: `S:/jweb-island/exp/NAME` (`--out S:/jweb-island/exp/NAME`). Delete your own test dirs when done.
- **T: (7 TB) holds large data and what is kept:** the promoted bake at `T:/jweb-island/current` (`tools/island/out` is a junction to it, so every tool's default `out/` reads it), earlier promotions in `T:/jweb-island/promoted/NAME` (full8 is there; each promotion moves the outgoing bake there), general datasets in `T:/jweb-island/datasets/`, and shots or films worth keeping.
- **C: is the system drive:** the repo and the browser's `assets/island/` only. No bake data. `df -h /c /s /t` before a full chain.
- Promote with `bash tools/island/promote.sh S:/jweb-island/exp/NAME` (in the repo: copies the bake to T:, keeps the old one, carries check's history, builds tiles, checks).
(Before: 2026-12-04, Justin: bakes to S:, only the promoted bake on C:.) All old experiments were deleted (Justin, 2026-12-04 ~20:00: "keep only what you must"): `out/exp` holds only full8; `out/prev`, `out/next`, the `pre-*` snapshots and the ecology trials are gone. Experiment dirs named in this file (tq1-3, fb*, fbc2, fbn2, full2-7w) no longer exist; their numbers are recorded here and in PHENOMENA.

**Gotchas from this session:** the Python edits that read a file in text
mode and write it with `newline=''` turned CRLF files into LF (the docs,
erode.py, forest.js): use the scratch helper
`C:/Users/justi/AppData/Local/Temp/claude/s/332982554293/scratchpad/ed.py`
(keeps endings) or check `git diff --stat` after every scripted edit;
`sed -i` in Git Bash also strips CR. A Bash command with an inner `&` under
`run_in_background` left duplicate bakes running: never nest `&`.

**When a full bake lands:**

1. Promote (the browser carries the latest bake; the outgoing one is kept
   on T:): `bash promote.sh S:/jweb-island/exp/NAME` from `tools/island`
   (see "Disks": the bake goes to `T:/jweb-island/current`, which `out/`
   links to; it builds tiles and runs check). `df -h /t` first is enough
   (a bake is ~3.5 GB with its cache). Read `out/check.log`: the
   `timeline` block (layers km³/km² per material, surface age north vs
   south, which **fails** if the north isn't older, beach carbonate share,
   history work by height today).
2. Shoot (`node diag/shoot.mjs <views.json> <outdir>`, server on port
   8123): `out/views-mud.json` (Justin wants the mud views every bake),
   the reefs (east and south-west coasts), white versus black beaches,
   the old north (duricrust: rust red) versus the young south (lava: near
   black), drowned notches, and whether a lagoon opened behind the reef.
   Find notches with an overhang scan of `out/ground.bin` (triangles with
   normal y < −0.2, by height); choose the camera's seaward side from the
   sea around the site, not the roof normal.
3. Judge, then write up in PHENOMENA "The timeline … First results" and
   in the dated log below. The browser carries the latest bake even if
   it's worse (no rollback).

**What full8 carries, new since full7 (all committed):**

- **The timeline** (`tools/island/timeline.py`, PHENOMENA "The
  timeline"). One clock: the ice-age sea (âˆ’60 m low stand) plus climate
  cooling (`timeline.coolingAtLowStand` 5 Â°C). Pieces, each its own
  `enabled` block in island.json:
  - `history`: the waves' work on bare rock at every waterline,
    recorded in the rock frame (`history.npz`).
  - `reef`: coral grows in light, warmth and clear water, up to low
    water. Mud leaves gaps at the river mouths.
  - `karst`: dissolution, plus a share of the rain sinking into
    limestone.
  - `duricrust`: laterite on old, stable ground with deep saprolite.
  - `cement`: beach sand by source, a provenance mix of the reef's
    carbonate and the rivers' basalt. It cements into beachrock and
    eolianite.
  - `volcanism`: building moves north to south, giving the same total
    per column, timed. Subsidence follows, fresh lava covers the
    ground, and it writes `surfaceAge`.
- **Layer stack** (`timeline.Stack`, `materials` in island.json):
  limestone, lava, duricrust, beachrock and eolianite as layers on the
  rock. Each material has its own hardness, solubility and colour; add a
  stone type by adding a material. The 2D erosion reads the top layer.
  The volume reads the top 3 (`STACK_K`) in the weathering speed.
  `bake-volume.colours` paints bare rock by layer and beach sand by
  carbonate share (`ground.sandBasaltColor`/`sandCarbonateColor`).
- **Volume**:
  - `volume.waves.fromHistory`: notches at every waterline of the run
    (`volume._notch`).
  - `volume.karstCaves`: flank-margin caves in soluble rock
    (`_karst_caves`).
  - Solid fill at âˆ’90 m (was âˆ’30), so the low stand has room.
  - Pass 1 runs twice: first without waves to get the offset to the 2D
    bedrock, then again on coastal chunks only.
  - The waves only travel through open air above the 2D ground (fix
    a4e3f0e: they had run through phantom air below the base level and
    left sealed tunnels in full7w).
- **Tests**: `python tests/test_timeline.py` (19) and `python
  tests/test_volume_timeline.py` (7), from `tools/island`, without
  `python -I` (that hides numpy). Run them after touching timeline.py or
  the volume kernels.

**Quick bake tq1 (before the last two fixes):**
- Age runs north 529 â†’ middle 361 â†’ south 200 steps; saprolite north
  8.7 m against south 5.8 m.
- Reef limestone: 1.3 kmÂ³ over 86 kmÂ², nearly all under the sea. The
  fringe is missing at the muddy western bays.
- Beach carbonate share: median 0.66.
- Lava spread over 1,100 kmÂ² of sea floor. Fixed: land only now.
- Duricrust: only 4 kmÂ². `sapMeters` lowered 15 â†’ 8.
- Region volume on the NE coast: drowned notches at âˆ’20 to âˆ’120 m (a
  submerged step with reef on top, a lagoon behind it and a notch at its
  foot), about none at today's waterline.

**Watch in full8 / likely next tuning (one piece at a time):**
- Surface age is a pure latitude band; real flows come from vents.
  Superseded: construction (ISLAND.md step 10) dates every flow.
- Carbonate share may run high.
- Beachrock and eolianite are only a few kmÂ².
- Lava fill rate.
- Whether flank-margin caves show at all (count V == 2 voids in soluble
  rock).
- The rock pass time: coastal chunks are deeper now.

**Memory (Justin: "real memory, not allocation"):**
- Before any full run of changed per-chunk code, measure one chunk's peak
  in-process (psutil `peak_pagefile`; a probe script like
  `C:\Users\justi\AppData\Local\Temp\claude\s\892779213205\scratchpad/memprobe.py`) Ã— workers. Keep it well under 32 GB.
- Now: about 1.1â€“1.3 GB per volume worker.
- Kill runaway jobs by their own PID and their workers'
  `parent_pid=<pid>`, never by a broad match; Justin's Python jobs share
  the machine.

**Deferred (noted in PHENOMENA):** tuff and littoral cones, columnar
jointing, olivine sand, a real sediment tracer, glaciers on the same
clock. Then roadmap item 5 (lakes by water balance, river channels by
process, riparian wetness from groundwater; water through the volume) and
the Flora track (step 2 needs the surface age, which now exists).
**Scale-up: never without Justin.**

## Tech debt (audit 2026-12-04, during full8)

Three read-only audits (2D evolution; volume + timeline; ecology, tiles,
browser, check). Headline claims verified in the code. **Rule while a
chain is in flight:** the chain imports bake-volume/volume/bake-ecology/
build-tiles when it reaches them, so edit pipeline code in a git worktree
(or after the chain has loaded it), never under a running chain.

**Model correctness (change outputs; one bake each to accept):**
1. **Done (74404e7): frame fix + the front's start calibrated (NOW).** **Volume frame mismatch** (biggest). Pass 1 weathers in a frame ~24 m
   (p50 on land) below the final one, then `shift_columns` moves it onto
   the 2D bedrock. `volume._speed` reads stack layers and saprolite by
   depth `E - y` with pass-1 `y` against final-frame `E`: thin layers (lava,
   reef, duricrust) are mostly read as the pile where the surface ends up,
   while `colours` paints them. Also behind the double coast pass, the
   `room` clamp, LG's bias, the second base clamp, colours' `+bias`, and
   the −90 m fill drifting up near coasts. Fix: estimate the bias first
   (coarse 8 m pre-pass or a 2D model of the side attack), run one fine pass
   in the final frame, report the leftover offset as a check metric.
   2–3 days. full8's volume carries the bug: judge its layers with that in
   mind.
2. **Done (3748873, `rainEverySteps`).** **Rain is fixed from the drawn target** (`bake-heightmap.py:586`) for
   the whole evolution; only the post-run rain sees the real land (and its
   comment claims otherwise). Recompute from the evolving ground every N
   steps. Drawing-derived forcing: a shaping rule.
3. **Creep and wind done (a7d71c0); the level hand-off and the budget log still open.** **Mass leaks at coasts:** `_creep` drops flux into `fixed` (the sea)
   (`erode.py:450`); wind drops onto water and off the map edge; the level
   hand-off smooth + resize + clip. Route into the bed/plume and log a budget.
4. **Done (8d1f137).** **`--quick` is a shorter run, not a coarser one** (drops the last
   level: 800 steps, compressed uplift/sea/volcanic clocks). Give its steps
   to the 60 m level so quick predicts full.
5. **Done (96bf097; `levelSmoothCells` stays in cells on purpose; `riverSnapIterations` is a convergence count).** **Cell counts that should be metres:** `talusIterations`,
   `levelSmoothCells`, stub `len(path) < 3`, `waterUnderBankCells`,
   iteration counts in bake-heightmap; `rho8_field` hashes cell index, not
   position.
6. Volume: chunk margin ignores `speedFactor` (soluble/rotted layers can
   outrun 240 m: seam risk); collapse recovers hardness from speed (limestone
   counts as softest); `_notch` heap silently drops pushes when full;
   `STACK_K` 3 vs stack K 6 (colours paint 6).
7. Raster-order (Gauss-Seidel) sweeps in `_spread_kernel`, bed diffusion
   and cliff retreat: deterministic but directionally biased.

**Speed (identical outputs unless noted; C++ not worth it, every hot loop is
already numba, a rewrite buys ~1.5×; the wins are algorithmic):**
- Per-stage timers in the 2D log (`ERODE_TIMING`): none exist; do first.
- Explicit diffusion passes grow as 1/cell²: per 30 m step ~250 spread +
  ~173 bed passes + ~12 creep (~435 grid sweeps). Visit only active cells
  (identical); implicit/multigrid later (changes outputs). The scale-up
  blocker on the 2D side.
- Volume rock pass is 90% of the chain (full7w 5506 s; notches took it
  from 1958 s). Chunk lower bound `lo` reaches the fill for nearly every
  chunk (real bound: min(S) − vs·(t+meters)); margin overhead 3.08× columns
  per kept column (C=320 → 1.9×); T float64 → float32 (not identical).
- numpy `erode.hardness` every step (190 ms at 120 m) → numba;
  `shore.exposure` 8 × 167 numpy passes → numba scan; prange on Jacobi
  kernels (`_creep`, `_talus`) stays deterministic.
- Groundwater direct `spsolve` ×9: CG/AMG before any scale-up.

**Dead code to delete (identical outputs):**
- 2D: the SDF-coast `else` branch (`bake-heightmap.py` ~709–729) and the
  non-dyn `evolve` path, `shore.beaches` + the `shore` block,
  `lakesFromDrawing` bowl loop and its 9 keys plus the routing that feeds
  it every bake, the lake-bed branch, `smoothMeters`. Keep `flankCollapse`
  (a phenomenon under test).
- Volume: legacy wave band (`volume._waves`, `wave` field + 49 MB
  wave.npy + its per-chunk sampling), `Hs`, the constant `thr` field (49 MB),
  `waterline`/`shoreHoldMeters`, `karstCaves.bandMeters`, unused args,
  stale docstrings.
- Browser: `vegetation.js` scatter (layers `{}`) and `scatter.js`;
  `terrain.groundAt` tile fetch for it; 7 drawn-era tile channels (23 MB).
- `sediment.npz`/`toSeaKm3` measure a residue since the plume.

**Shaping rules not yet in ISLAND.md's table:** drawn lakes held at spill
in the starting solve (`bake-heightmap.py` 531–545); `spine_ridge`;
intrusion roof `*5000`; river surface accumulate + Gaussian and the bench;
`lakeNatural*` thresholds; HAND beside the water table in the ecology
(flood, palm/willow/reed, fixed `channelKm2` 0.3); tide `reachMeters`,
salt-spray distance term; ecology constants not in settings.

**Flora blockers (do before Flora step 3):** browser arrays capped at 16
types (`forest.js:193,513,736,891`; index ≥ 16 silently becomes laurel or
vanishes); tree type in eco-trees alpha (alpha≈0 fragile under
premultiplication); `build-tiles` clips trees at 32 m; `bake-ecology`
doesn't read `surfaceAge`, `stackMat`, sand/alluvium or carbonate;
`ecology.json` climate is still the Canaries (latitude 28.3, sea-level
19.5 °C, Mediterranean summer drought) and duplicates `seaLevelTemp`,
lapse and inversion with island.json; corpus code is JS (port or Node
step with parity test); 8 corpus strata vs 3 layers.

**check.py is not a gate downstream:** determinism hash skips
ecology.json, flora/, ground-state, groundwater, volume and every asset;
no ecology metrics; `heightBands` stop at 4000 (summit 4590);
drawn-intent metric from the palette; 2D `h>0` as land, not the sea mask.
Missing: valleys per contour band, every major valley has a river, a
zonation measure (treeline, cloud band).

**Scale-up blockers (for the talk with Justin, not before):** 2D
diffusion passes (above); volume memory (2× height → ~2.1 GB/worker, ~25 GB
at 12); rock pass ~6.8 h at 4× area; ground.bin ~100 MB gz as one file
(indices > half of it); forest top-view target past 4096 px; ground draw
calls ~1,300.

**Tests missing (volume):** `weather` end to end, seam invariance across
chunks, frame round trip, `settle` mass, watertight `surface`, `decimate`
locks, pack/read round trip.

## Where things stand (2026-12-03 evening)

Done this session (see PHENOMENA.md for the per-feature write-ups):

- **The sea floor is ground** (`seafloor`, erode.py `_sea_bed`,
  `_land_at_mouth`): the drawn sea starts as the volcano's flank; the coast
  is emergent; waves (fetch exposure, wave base) cut cliffs and platforms,
  sort mud from sand, carry sand ashore to the run-up; the bed creeps
  downslope; river load lands at the mouth (deltas build out). Sand is
  tracked as its own class.
- **Tidal flats get their mud**: the sea's plume now crosses onto the
  drowned ground beside it by how much mud is in the water, not by bed
  slope (it never could climb onto a flat before). Tidal creeks on
  (`tidalPrism` 0.5).
- **Isostasy under water** (`isostasy.underWaterShare` 0.43): a filling bay
  sinks less than it fills (was 0.8: bays sank 300–500 m as they filled).
- **Dunes**: fixed a 16× mass error (old bug); the wind takes only the dry
  surface of the active beach (`activeMeters`, `beachMeters`).
- **Longer stillstand** at today's sea level (`seaLevel.riseShare` [0.72,
  0.85]): flats, deltas and beaches all need time at a stable level.
- **Lateral erosion** (`lateral`, erode.py `_lateral`): the outer bank of a
  turning channel is worn back; valleys widen into floors. Under test.
- **Meanders and oxbows** (`meander.py`): centreline migration on gentle
  floodplain reaches, cutoffs as lakes. So far 0 oxbows: too few wide
  floors (that's what lateral erosion is for).
- **Lava tubes** (`tubes.py`, volume): along old flow paths, kept near where
  erosion opened them; 20 caves, ~11 km. **Scree** (`volume.loose.shedFall`).
- **Browser sea**: see-through shallow water with a water-column tint on
  the ground below 0 m (terrain.js), Fresnel surface (main.js), deep plane.

In flight when this was written:

- Quick bakes `out/exp/s8` (lateral 0.02), `s9` (0.05), `s10` (off), all
  with the fixes above, came in: gentle floodplain reaches 23.6 / 25.3 /
  29.9 km (off / 0.02 / 0.05), sinuosity p50 1.13, **still 0 oxbows**;
  land ~1120 km²; dunes sane (max 8–13 m); flats below 2.5 m ~32 km² but
  **almost none of it mud** (0.5–1.6 km²), while **~15 km³ of mud stays in
  the water** and grows through the stillstand. `lateral.rate` set to 0.05.
- **2026-12-04 late afternoon:** full7w (full7's volume, notches on at
  40) **promoted**, ~14:35. Land, rivers and lakes are the same as full7.
  It had **no notch at any waterline**: its new overhang was a sealed
  tunnel at 33–48 m, ~150 m inland, made by a wave front that ran through
  phantom air (the weathering front's arrival times below the base level).
  Fixed (a4e3f0e, PHENOMENA "Sea notches", third version): the water is
  only the air above the 2D ground surface below the waterline. The notch
  is cut in the final frame: the rock pass runs again on the coast's
  chunks, after the offset is known. Cliff region: 0.018 M m³ cut, at the
  waterline. Little, because beaches shield almost every cliff. **full7n**
  (full7's volume plus ecology with the fix) started 14:57, cut at 15:30: it only removed invisible tunnels, and the timeline pass (PHENOMENA "The timeline") replaces its volume; the browser keeps full7w.
  Rule from Justin: speedups only if the outputs are identical; slow is
  fine when it buys a better result.
- **2026-12-04 afternoon:** full5 **promoted** (10 oxbow lakes carved,
  20 lakes, 112 rivers, 0 fed without outlet; river course over the sea
  1.5 km, 0 crossings). Its lagoon shots still had the sawtooth edge:
  **the loose surface over deep rock sat 100+ m down** (bake-volume
  `settle_loose`: the soil below the −30 m fill was dropped as hidden,
  but what was left was still stacked on the true rock top far below the
  fill, e.g. 2D −3.5 m, loose surface −164 m; those chunks had been
  skipped before the chunk-skip fix, so this only showed once they were
  meshed). The loose layer now lies on max(rock, fill top). Lagoon: land
  without mesh 8% → 0, nothing more than 10 m under the 2D surface.
  **The old mud0 "tidal flat" was this artefact**: the 2D ground there is
  dry land, now forest. Browser: lake tint and the sea's edge use
  bilinear coverage of their maps instead of any-of-four (blue 30 m
  squares beside an oxbow; 15 m steps round islets in the lagoon). (One
  `check.py` determinism FAIL after this is spurious: a promote with a
  wrong path ran check on the old files with the new code's hash.)
  **Full bake `out/exp/full6`** (with longshore drift) running, chained
  as before; then promote, re-shoot mud and lakes. Later the same day:
  **sea caves** need cliffs and the island has none (wave band reworked
  as time of its own at the waterline, off; PHENOMENA, Caves). **Sea
  cliffs** (PHENOMENA): the coast is buried in sediment; adopted
  `seafloor.flankSlope` 0.25 and `bedDiffusion` [1000, 30000] (quick
  fsbd: cliffed coast 4.4 → 17.8%, land 1059 → 877 km², southern tip an
  islet). full6 predates both and the steady cliff face; its 2D finished,
  it ran out of RAM twice beside other jobs (the 2D once, the volume
  once; the volume now rerunning alone: **run a full volume pass with nothing beside it**). full6
  **promoted** (31 lakes, 115 rivers, land −24 km², check clean; shots
  scratch `shots18`). **full7 promoted** (cliff settings, steady face):
  cliffed coast 6.1 → 24.0% (20 m within 60 m), land 984 → 824 km², 7
  lakes, 88 rivers, mangrove 21 → 6 km², southern tip an islet (shots
  scratch `shots19`). The longer stillstand (ss35) gave fewer cliffs: not
  adopted. **Flank collapse** written (`flankCollapse`, off; PHENOMENA Sea
  cliffs): on full6's final ground it takes the summit's east flank,
  40 km³. Quick `fc1` (on) and `fc2` (poreRatio 0.4) test it inside the
  evolution. **Scale-up (roadmap 9) waits for Justin.**
- **2026-12-04 midday:** full4 **promoted** (in the browser: 19 lakes,
  112 rivers, 15 cutoffs → 1 oxbow lake; phantom islands 0.04 km²; check:
  1 river ends on dry land). Its shots showed rivers running out over the
  sea and crossing each other: **meander.py's bank check looked at the
  wrong bank** (inner, not the one the bend moves into) since it was
  written, and reaches migrated blind to every other channel. Rewritten
  (PHENOMENA, Oxbow lakes): whole-course migration, no bank to cut in the
  sea, cutoffs anywhere on the course, capture by larger rivers, confluences
  follow the river they join. And **lakes stood above their own rims**
  (levels from the evolution grid, never revisited after the coast,
  beaches and channels changed the ground): now `hydro.settle_levels`
  re-levels them on the final ground. Bake-heightmap can dump the meander
  stage's inputs (`MEANDER_DUMP=1` → `meander-in.pkl`) for offline work.
  **Full bake `out/exp/full5`** (both fixes) running, chained as full4;
  quick `out/exp/mq2` checks the code paths. When through: promote, check
  (`rivers end on dry land` should clear), re-shoot mud views and the
  largest lakes (views from the manifest's lakes: scratch `lakes2.json`
  is the pattern), then the roadmap. Also since: **holes in the land**
  (bake-volume `rock_chunk` skipped a chunk as open sea when its *rock*
  lay below the sea floor, though a delta over a deep bay stood on it as
  land: 254 chunks, 21 km² of land and 34 km² of shallow floor never
  meshed, showing as deep water in the browser: the straight sawtooth
  "sand margins" were these chunk edges, not the ground data); lakes below
  sea level (−89 m, −7.8 m) now held at sea level at least (the sea seeps
  through the ground); the deep water past the mesh drawn at the sea
  floor's true depth (`sea-depth.png`): no seam at −30 m. Longshore drift
  written (erode `_sea_bed` step 4; quick bake `out/exp/mq3` vs `mq2`
  to judge it; not committed until judged). Still seen: sea-bed sand/rock
  patches with blocky edges (vertex colours from voxel-quantised loose
  depth); subtle, under water.
- **2026-12-04 morning:** quick bake `hi1` (creep fix, 7 kyr meanders,
  emergent lake beds): **3 oxbow lakes** (20 cutoffs; 17 on tidal delta
  plain), sinuosity p50 1.69; summit 4,602 m; 42 lakes, 127 rivers. High
  rock grid noise traced by stage (`ERODE_ROUGH=500,4800`): slides,
  incision and deposition roughen about equally, creep smooths; mostly
  one-cell gullies and scars at 60 m, no faulty stage: judge by eye.
  **Full bake `out/exp/full4`** with everything (log
  `out/exp/full4/bake-run.log`, then volume + ecology chained into
  `chain-run.log`): when through, promote (scratch `promote.sh`), re-shoot
  `out/views-mud.json` and lakes, check oxbows in the browser.
- **2026-12-04 early:** **phantom islands** found and fixed (bake-volume
  `settle_loose`): below `seaFloorMeters` (−30 m) the volume is solid fill
  with the rock top held there, but the 2D bake's whole loose layer was
  poured on it, so deep basins full of sediment stood as land (a basin at
  −48 m, 80 m of sediment over bedrock at −129 m: +50 m). In every bake:
  full2 15 km², full3 12 km² of straight-edged land in the sea, mesh
  typically 25–30 m up, forested by the ecology. Now 0.14 km² (shore
  jitter). Mesh 47.2 → 40.7 MB raw. **The "ruled shores" were these, not
  the simplifier**: the shore hold (`shoreHoldMeters`) made no visible
  difference (same views, +6% triangles once the phantoms were gone), so it
  is off (null). full3 with the fix, no hold, is **promoted** (3.34 M ground
  triangles). A sawtooth sand margin in mud2 is in the ground data itself. The old mud2 view's "forest coast" was
  phantom: now a sand bar, mud flats behind, the river crossing.
  Quick bake `out/exp/hi1` (creep fix + 7 kyr meanders + lake beds;
  `ERODE_ROUGH=500,4800`) running: grid noise on high bare rock, oxbows.
- **2026-12-03 small hours, browser water:** the "pale sheet on the sea"
  was not a lake: the bed tint ran after the output encoding, so the bed
  faded to a much darker blue than the deep-water plane at −31 m and the
  meshed floor's edge (−30 m) showed. Now in linear light (shallows clearer,
  as the real per-metre absorption should look). Lakes draw as the sea does
  (kind 1 in ground.bin; rivers kind 2), the ground under them tinted by
  depth from a top-down lake map. The sea draws only where the bake's sea
  mask says so (`sea.png`): 22 km² below 0 m behind rims (lakes down to
  −48 m, dry hollows, channels) was drawn as sea. Shots of lakes: scratch
  `shots8` (new) / `shots8old`. Seen there, pre-existing: shores across
  tidal flats ran in straight ruled lines (the simplifier flattened flats
  of a few tenths of a metre relief into planes, and 0 m across a plane is
  a line); vertices on edges crossing 0 m are now held
  (bake-volume `waterline`). full3 is re-meshing with it
  (`--loose-only`, log `out/exp/full3/wl-run.log`) → ecology → promote.
  Left: at −30 m the bed has faded to ~80% of the deep colour, a faint
  seam where the meshed floor ends; lake meshes have staircase outlines
  (whole cells with all four corners wet).
- **2026-12-03 small hours:** **full3 promoted** (slump + swash + mouth
  bar + cliff apron; previous in `out/prev`). vs full2: cells >1 m off
  their neighbours at the waterline (−5..3 m) 15.1% → 11.2%, coast land
  (3..50 m) 6.1% → 4.5%, −30..−5 m flat (8.1 → 8.5%); intertidal 37 →
  60 km², mud on it 25 → 46 km²; gentle floodplain reaches 31 → 59 km
  (the mouth bars build delta plain); land +29 km², rivers 129, lakes 29,
  spikes >20 m 7 (0 >100 m); top 4,423 m. Still 0 oxbows. Shots
  (`out/views-mud.json`, scratch shots6): the fixed view points now frame
  forest coast (the coast moved under them); a mud band along a river
  mouth's beach; again a flat hard-edged pale-blue sheet on the sea at
  the top left (lake drawn over sea: see lagoons below). The
  `ERODE_ROUGH=1` tally (indented `rough step` lines in
  `out/exp/full3/bake-run.log`, 30 m level) per 50 steps: deposit −115k,
  lift/edge −41k, slide −29k smooth; **creep +98k**, talus +45k,
  seabed +28k, incision +16k roughen. Creep is diffusion and should only
  smooth: traced to the pass split (PHENOMENA "Beaches"); fixed; paired
  quick bakes `out/exp/crp0` (HEAD before the fix, run from a scratch
  worktree) vs `crp1` (fix) running with the tally on.
- **2026-12-03 late night:** **full2 promoted** (slump + swash + mud colour):
  shallow roughness (cells >1 m off neighbours) −30..−5 m 31% → 8%,
  −5..3 m 36% → 15%; intertidal 25.5 → 37 km², mud on it 14 → 25 km²;
  spikes 0. Shots (`out/views-mud.json`): shallows now smooth gradients,
  mud flats grey-brown beside pale sand spits. New oddities: a flat blue
  triangle by the sea: traced, a **coastal lagoon** (ground at −0.3 m cut
  off from the sea behind a new sand spit; 12 of 48 lakes are lagoons with
  a surface under 2 m, 2 km²). Real; but lakes draw as flat opaque water
  and the sea as see-through, so a lagoon reads as a dark hard-edged sheet
  beside the sea: draw lagoons (lakes at ~sea level) like the sea. full3 (adds mouth bar + cliff apron) running.
- **2026-12-03 night:** the slump fix verified (`out/exp/talus`, spikes
  >100 m 914 → 0); the stair-stepped shallows traced to the swash
  (PHENOMENA "Beaches") and fixed (`seafloor.onshoreProfileMeters`), quick
  bake confirms. Full bake with both fixes: `out/exp/full2` (log
  `out/exp/full2/bake-run.log`). When it finishes: volume → ecology
  (`--src/--out out/exp/full2`), back up `out/` to `out/prev`, copy in
  (ecology outputs into `out/ecology/`), tiles, check, re-shoot
  `out/views-mud.json`. Meanwhile `out/exp/talus` (slump fix only) **is
  promoted** (spikes 0; previous in `out/prev`). Also in since full2
  started: the mud colour (`ground.mudColor`, applies at bake-volume, so
  full2 gets it) and the mouth bar spread (`seafloor.mouthSpreadMeters`,
  2D, quick bake `out/exp/mouth` verifying; the deposit stage was the
  largest remaining source of shallow roughness, `ERODE_ROUGH=1` tally).
  Mouth verified (mud flats +5 km², deposit stage now smooths). Cliff falls now spread along the foot too. **Full bake `out/exp/full3`** carries all four fixes (slump, swash, mouth bar, cliff apron; log `out/exp/full3/bake-run.log`, with `ERODE_SPIKES=30 ERODE_ROUGH=1` tallies). Both promoted since, in turn.
- **2026-12-03 evening:** the plume full bake is **promoted** (`out/`,
  previous in `out/prev`; ecology outputs belong in `out/ecology/`, which
  is what `build-tiles` reads), tiles built, check clean. Land 1,062 →
  927 km², lakes 92 → 19 (65 had no rivers: stranded plume had built
  false ground and dammed hollows). Its 914 spikes were traced to
  **slumping** (PHENOMENA "Scree"), fixed in `erode._talus`; full bake
  `out/exp/talus` (with `ERODE_SPIKES=30`, log `out/exp/talus-run.log`)
  verifying. If spikes are ~0 and nothing else regressed: volume →
  ecology (`--src/--out out/exp/talus`), copy into `out/` + `out/ecology/`,
  tiles, check. Mud shots re-taken on the plume bake (views
  `out/views-mud.json`, the three largest flats): the flats are 45%
  mangrove, median 1.4 m, 59% below high tide; still sand-coloured where
  bare, and shallows still stair-stepped.
- **2026-12-03 late (next agent picked up):** the full 2D bake into
  `out/next` finished cleanly (groundwater written 15:28); `bake-volume` +
  `bake-ecology` on it running (log `out/next/chain-run.log`), then tiles,
  promote, shots. But that bake carries **1,653 single-cell spikes >100 m**
  from the old plume (see PHENOMENA "Swamps", traced): fixed by
  `erode._plume` (`seafloor.plumeMeters`), quick bakes `out/exp/p1` (3 km)
  and `p2` (1 km) running. If they're good, the next full bake replaces
  `out/next` as the one to promote.
- **(earlier) The full 2D bake into `out/next`** (log `out/next/bake-run.log`,
  started 14:47, ~2–3 h). When it finishes: volume → ecology → tiles on
  it, promote, screenshots. **Justin asked for shots of the sea mud from steeper angles**
  (looking 45–80° down over shallow muddy water and tidal flats). Find the
  mud from `volume.npz` (`alluvium` near the coast, height −5..+2 m) and
  send Justin the images.

Known problems and open questions (diagnose with A/B/C before tuning):

- **From the steep mud shots (2026-12-03, old-plume bake now in `out/`):**
  (1) ~~trees under the sea~~: traced, not so. Browser, 2D and mesh
  heights agree and no tree cover lies in the sea; the "underwater" strip
  is the salt-spray zone (saltscrub `9ca37c` under fern, 2–30 m up,
  salt 0.3–0.75) on dry slopes, reading teal under the blue sky light so
  it looks like water. Open: a colour/lighting question, not a model one
  (diag: `shoot.mjs` views now take `pre`/`post` JS to hide layers);
  (2) stair-stepped blocky shallows (120 m exposure grid, or tile
  resolution? Not the 2D grid: no 4- or 8-cell periodicity in shallow
  height jumps; mesh edges under the sea are uncapped by `maxEdgeMeters`
  — next suspect); (3) ~~a hard-edged tan rectangle through the water~~:
  traced, the world's **east edge**. The drawn land comes within 2.2 km of
  the east border, so the held open-ocean ring there (flank slope 0.1 from
  the drawn coast) is only 10–55 m deep (−9.31 m at the last column;
  elsewhere −300) and the mesh stops at it, with only the −31 m deep
  plane beyond. A framing question: give the drawing frame a wider ocean
  margin on the east (a world-size change), not a model fix; (4) ~~mud has no look of its own~~: fixed, `ground.mudColor` drapes laid-down mud below high water. Views: `out/views-mud.json` (re-shoot on each bake).

- **Top height ~4030 m, ~330 km² of drawn sea built out**: settled with
  Justin (2026-12-03): heights and coast go where the model takes them; no
  caps. Still worth understanding *why* (the low stand plus isostasy; the
  flank's slope and the sediment supply) as science, not to rein it in.
- **Mud doesn't settle on the flats** (top of the list): ~15 km³ of plume
  in the water at the end, ~1 km² of mud flat. Trace a parcel: is the
  flood-tide transfer (erode.py `_spread_kernel`, sea → drowned ground)
  limited by `room` (only ground below high water joined to the sea), by
  the creeks (`tidalPrism` zeroes room where the ebb runs; s5 without
  creeks had 88 km² of flats), or is `settle` × (1 − energy)² too small
  where the plume sits? Then decide: wrong behaviour or missing condition.
- **Coastal sand 40–170 m thick** within 100 m of the shore: bay fill made
  of sand. Compare with real deltas and strand plains.
- No **longshore drift** in the evolution yet (no spits, barriers); no **sea
  caves** (the volume's wave band is off); dunes are a blanket, not ridges.
- `check.py` metrics still assume the old coast; re-baseline.
- Shaping rule still to retire: the old SDF coast path (`else` branch in
  bake-heightmap.py) once the sea floor is trusted; `settle_lakes`, fixed
  river channel profile, riparian bands (step 5 rows in ISLAND.md).

## Settled direction (2026-12-03): what it adds to the roadmap

Tropical latitude, snow on the summit (**demoted 2026-12-04**: Justin's
top priority now is *more diverse and more legible phenomena*: features a
visitor can read from the ground and from afar), and an
age gradient, old north to young south. Big pieces this implies (no
order: see the map in ISLAND.md):

- **Volcanism moving south through the run** (hotspot age progression):
  eruptions build lava flows and shields in the south over time (real
  volcanic construction: flows filling valleys, fresh unweathered lava,
  tubes in the young flows) while the north only erodes. Age drives
  subsidence (old ground sinks: drowned valleys, barrier reefs), soil
  depth, valley depth (Nā Pali in the north, smooth slopes in the south).
- **Climate through time**: temperature falling with the ice-age sea level
  and recovering; a snowline from temperature and lapse rate; snow and
  ice accumulating and melting; glaciers carving (cirques, moraines,
  tarns, frost-shattered scree) where the summit was above the ice-age
  snowline; today's snow cap where it's above today's.
- **Tropical ecology**: the 16 Canary types give way to a tropical set
  (Hawaiian / Réunion: ʻōhiʻa and koa forest, cloud forest, mangroves,
  dry forest and shrubland in the lee, alpine desert near the top).
- **Reefs and karst**: reef growth keeping up with sea level on warm
  coasts; raised reef limestone (makatea) where the crust flexes up;
  dissolution caves and sinkholes.

Justin's only island visit was South Manitou (Lake Michigan): its perched
dunes (sand blown up onto 100 m glacial bluffs) are a feature our dune
model could make, and a personal reference.

## Roadmap: a map, not a queue (2026-12-04)

There is no ordering. Read ISLAND.md "The map: no order" (what stands,
what sits on construction, what has no home; the volcano is built since
2026-12-05), choose the best piece for the state you find, and
say why. Done so far from the old list: oxbows (10 in full5), mud flats
and swamps measured, longshore drift (full6), sea cliffs (full7), notches
and flank-margin caves as the timeline (full8). Snow on the summit is not
a priority. **Scale-up: never without Justin.**
