# Island handoff: state of things and how to keep going

> **Flora: direction changed, three visual bugs fixed (2026-12-19, eighth pass).** Justin: stop taking the flora more realistic ("a good exercise, but not the goal"); fix what looks like bugs first. Fixed, not pushed: (1) pure black pixels between trees: the ground's shades under trees (`crownGap` + the canopy's pattern) summed past 1 and the colour went negative; now `terrain.js` `shadeFloor` 0.1. (2) the dark band of foliage from eye level up: a piece's leaves flipped to their unlit face the moment the eye was below them; now a leaf lets light through (`flora.js` `LEAF_THROUGH` 0.6, `faceLight`) and a piece turns over `PIECE_TURN`. `ladder.html`'s truth (its blades) does not have the leaf rule yet: its measures are not re-run. (3) the line at eye level over everything: the sea planes' far edge shaded past the horizon under antialiasing (`main.js` `BEHIND_EYE_GLSL`). How they were found: `shoot.mjs` at the spawn with `SHOOT_GPU=1 SHOOT_WAIT=40 SHOOT_PNG=1` (new: wait for the trees, exact pixels), counting (0,0,0) pixels; the band by one slope from four eye heights.

> **Flora, the near trees (2026-12-19, latest):** a close tree fades in over 0.6 s (`stand.js` `close.fade`), the 16 nearest are full trees (`?close=N`), and the coarser levels' pieces are fitted to hide what the full tree's leaves do (`flora.js` `reference()`, `?fit=0`). `home/FLORA.md` "Near trees": the tables and what the fit did not do (no less popping in the page; unproven there). Next: the canopy skin's colour by the plants' own method (`terrain.js` `plantLook`), shrubs' full form near the eye, the fit's load time. Not pushed.

> **Flora, colours, blending, popping (2026-12-19):** plants between two levels are drawn as both, each on its share of the pixels (`woods.js` `band`, `stand.js`); the ground takes a layer's colour from the plants themselves (`terrain.js` `plantLook`: a kind's whole plant as one piece, lit by the woods' own lines, on the share of the ground its plants hide, as they end); `tools/island/diag/pop-sweep.mjs` measures the steps with the view held still. `home/FLORA.md` "Colours, blending, popping: the first pass": the table and what is wrong. Closing a finer level's pieces onto their parents was tried and taken out (worse by the measure). Next: the near ladder (large crowns dissolving between 4,800 and 1,500), the close tree's swap, the canopy skin's colour by the same method. Not pushed.

> **Flora, the layers in the island (2026-12-19, latest):** shrubs and ground plants are drawn in the page by `woods.js` (each layer its own sheet; `forest.js` `layers`), and the ground's colour comes in by the same numbers that step the plants down (`terrain.js` `lodGround`; the canopy skin too). `home/FLORA.md` "The layers in the island, and the ground's colour by level": the table, timings, what is wrong. New asset `eco-ground.png` (`tools/island/build-ground-layer.py`). Next: popping as one thing (one colour source for plant and ground, the leaves' steps keeping a tuft's area, blends). Not pushed.

> **Flora, shrubs and ground plants (2026-12-19, later still):** `flora.js` now builds the bake's four shrub types and six ground types too (sandbox only: `suite.html?layer=shrub|ground`); `home/FLORA.md` "Shrubs and the ground layer" has the table and what is not done. Next: draw them in the island, then back to popping (the leaves' steps).

> **Flora, popping (2026-12-19, later):** a tree is now the same tree at every level (stems keep path and thickness, limbs go largest last, the close tree is the spot's own individual): `home/FLORA.md` "One tree down the ladder"; measure with `tools/island/diag/flora-steps.mjs`. Next there: the leaves' steps and a blend between levels. Not pushed.

> **Flora (2026-12-19):** the page draws the tree suite's trees at every distance to about 5 km (`home/flora.js` through `home/stand.js` and `home/woods.js`), then the canopy skin; on the live site. State, measures and what is next: `home/FLORA.md`, first section.

> **2026-12-19, browser foliage:** the foliage work restarted from literal trees. Read `home/FLORA.md` first
> (the tree suite: `home/flora.js`, the sandbox `/suite.html`, measures, what is wrong, what comes next). The
> island still draws the older forest (`forest.js`, `stand.js`); the suite is not wired in.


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
  current) without asking; clear messages; `master` locally. Push `main`
  (GitHub, the live site) only when asked.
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
  (`node tools/island/serve.mjs --port 8123`).

## Commands

```
cd tools/island
python bake-heightmap.py --quick --out $WORK/exp/NAME [--set key=json ...]   # 2D, ~70 min, 60 m last level (experiments live on S:)
python bake-heightmap.py --out $WORK/exp/NAME                    # 2D full, 30 m last level
python bake-volume.py && python bake-ecology.py && python build-tiles.py && python check.py
                                                                          # (on out/: see each script's --help for --out)
python diag/seamap.py $WORK/exp/NAME map.png                                # shaded map of a 2D bake
python diag/cavecount.py out                                              # caves in the volume cache
node diag/shoot.mjs views.json shots/                                     # browser screenshots (server on 8123)
LAB_NOTE="why" python diag/labs.py NAME [key.path=json ...]               # a lab (run in a scratch dir); recorded in the ledger
python diag/ledger.py [--lab NAME]                                        # the recorded runs; show/diff/note ID; md
```

Each 2D bake also writes `evolution.npz`: the evolution's own grid as it
left it (height, soil, sand, coarse, uplift, ...), so the model can be
judged apart from the full-resolution steps after it. Promote a full
chain by copying `out/next` over `out/` (keep the previous as a backup)
before `build-tiles.py`, which writes `assets/island/`.

## When the quick bakes land (2026-12-08, launched ~13:35; ETA q-base ~16:15-16:45, q-hydro and q-lips ~17:00-18:00)

Three quick bakes on construct 3aa1fff's code, logs at `$WORK/exp/NAME-run.log`, outputs in `$WORK/exp/NAME`:
`q-base` (defaults), `q-hydro` (`infiltration`, `floods`, `baseflow` on, `erosionK` 0.24: the candidate defaults), `q-lips` (q-hydro + `lips`).
They are the first bakes with floods and lips on a whole island: no timing to compare.

1. **Did they finish?** Each log ends with the groundwater summary; a crash is a traceback near the end. (A crash in a flood or lips path is a bake-only bug like the `fl_` one: fix, note it, rerun that one alone.)
2. **Cost.** Wall time from the log file's start to its end (they ran together, so compare them with each other, not with a lone ~70 min quick bake). If q-hydro is more than ~2.5x q-base, profile the floods' 24 accumulations before any full bake (`erode` timers, `tm('floods')`). Peak memory: watch it if one is re-run alone.
3. **Pictures.** `python diag/seamap.py $WORK/exp/NAME NAME.png` for each, side by side.
4. **The hydro check (the candidate defaults' gate):**
   - the **young south** (the last summits' fresh lava) should stay near uncut in q-hydro: infiltration drinks the storms until weathering clogs it (the `infiltration` lab: no valleys for ~200 kyr). If the south is gullied like q-base, the clock isn't reset by flows in the bake (the `last` field: surface age), and that's the bug to chase;
   - the **old windward** should cut about as q-base does (erosionK 0.24 was converted to do the old 0.03's work): `python diag/measure/agecut.py $WORK/exp/q-base $WORK/exp/q-hydro` (valley depth by surface age and side: the young bands should read near 0 in q-hydro, the old ones as in q-base); `diag/measure/thirds.py` and `mkcliff.py` for the cliffs;
   - **springs**: water coming out inland in the windward valleys on tight old rock, at the coast on permeable young rock (log lines from the water-table solve; the `floods` lab's pattern).
   If all three hold, propose to Justin turning the trio on (it is a default change: align first).
5. **The lips check (q-lips vs q-hydro)** (q-lips runs the lips code from *before* the 2026-12-08 evening fixes: soil-covered lips slumped into their pools, pools filled from their walls; read it as the old rule's result and follow with a quick bake on the fixed lips + `breach` + `lipLooseMeters` 5, LABS 'breach'): the log prints `falls: N standing` and the bake writes `falls.npy` (9 columns: lip x z, foot x z, drop, pool, blocks, retreat r, face age). Look for amphitheatre heads at the old sea cliffs and pali (Waipi'o-like heads behind falls), falls' heights (p50/max), faces' ages (old faces = stalled falls on hard rock: where spray would hollow them). If lips makes nothing on the island, compare its places with `diag/falls.py` on q-hydro (where the 2D grid has steep channel links).
6. **Into the volume (optional, heavy):** the volume prepare on a full grid is ~7.4 GB; run it alone, on q-lips with `--set volume.falls.enabled=true --set volume.falls.wall=true`, then `diag/lab3d.py` at a few falls' chunks (it now prints each fall's wall and hollow). Only if step 5 shows falls worth seeing.
7. Write up in LABS.md ("Iterations") and here; commit; ledger is automatic only for labs, so put the bake's settings and timings in the write-up.

## Work left, by how fast it iterates

**Seconds to minutes (labs: iterate freely, several in parallel, each in its own folder):**
- **The gorge below a fall clears its walls** (a new lab, minutes): the staircase was diagnosed (LABS 'the single tall fall', 2026-12-08 evening): a soil-covered lip slumped into its pool (bug, fixed), pools filled from their walls (now `poolKeepsOpen`: the tallest standing 502 m Kohala-like), lips on rubble (`lipLooseMeters`); what's left is the gorge: every head sits on a ponded rubble fill 40-250 m deep, its own walls' rockfall in a one-cell gorge the stream can't clear. The lab is built (`gorge`, LABS 'gorge: a slot gorge can't clear its walls'): the walls are not the defect (a real rockfall rate, `rockfallMetersPerKyr`, still fills it); evacuation is: the stream can't cut ponded rubble dams. (a) built: `breach` (loose dams fail within the step): the gorge opens; with lips on the Kohala-like scarp a 277 m single head fall, the tallest 434 m, 26.8 mm/yr (LABS 'breach'). Next: the gorge floor's rock steps (lakes behind old lips' feet), (b) floods carrying coarse load, and `rockfallMetersPerKyr` in the coast/talus labs before it goes island-wide.
- **A soft bed under a hard lip for the spray** (block3d + lab3d, ~1 min a block, ~10 s a site): the block is uniform basalt, so the spray cuts at basalt's speed. Give block3d's stack a hard cap over a soft bed (`--rock`/`--thick` set layer 0 only today: extend to two layers) and see whether alcoves come at the falls whose foot reaches the soft bed. Also the splash band's height (0.1 x drop: the hollows are a voxel or two high).
- **A spray rate** to align with Justin (no real number for basalt; the setting stays 0 until one is chosen).
- **Undercut banks again** (`diag/measure/banks.py` on a block, minutes): the base-level fix (band cuts kept below the base level) may change 'no voxel-scale cut on full10'; re-check on a lab block before a full10 volume run.
- **The stray overhang at the block's edge** (146k m3 at z ~2260 in chunk (1,3) of the fallsvol blocks, with everything off): probably the block's border (mode 'nearest'); confirm it is the lab's, not the volume's.
- The other open lab defects in LABS.md section 3 (flexure too weak, no pyroclastic cones, muddy beaches, the mangal zone's height, channel heads by area alone, the plume's grid bias, lateral erosion inert): each a lab, each minutes.

**About an hour or more (quick bakes; ~3 at once in RAM):**
- The three above landing (steps 1-5).
- Then, if the trio holds: a quick bake with the trio + lips + `stormWaves` + `events`, the "everything built so far" check, before any full bake.
- The ice-age candidate defaults (`seaLevel.record`, `cliffRetreatMeters` 100, `reef.growthMeters` 20, `breakDepthMeters` 2: LABS "Candidate defaults") still wait on their own quick-bake checks.

**Many hours (full chain: 2D full + volume + ecology + tiles; run alone or nearly):**
- A full bake with whatever defaults are agreed, then the volume (with falls and wall on if step 6 earns it), the browser view, and the screenshot pass. This is the slowest loop: do it only once the quick bakes say the model is worth looking at.

## NOW (2026-12-07, latest+): floods and springs built; next dated events, then openings

Justin's order (2026-12-07): floods and the water table, then single dated events, then openings. **Floods and springs built** (construct a658681, off by default): floods as days of the storm law over a stream-power threshold; the water table solved inside the run, springs into the rivers. Lab `floods`: springs at the coast on permeable rock, inland in valleys on tight rock; erosionK x8 by conversion keeps old ground cut and young smooth. Candidate defaults and their checks in LABS.md "Iterations". **Event clock built** (construct 97d6a09, off): lab `swarms` shows slides are supply-limited at the 2.7 kyr step (storms set when, not whether); rain capped at the PMP. Dated events matter for geometry set by the largest event: next storm boulder ridges in the run (the `storms` lab's process on the clock), and the last great storm's fresh scars as an event after the run (asked Justin: a dated recent event is a shortcut to align on); then **openings** (tube roofs onto streams, plunge pools, undercut banks). **2026-12-08**: storm boulder ridges built (`stormWaves`, construct d7cda03); recent-storm scars not needed yet (the last step's slides are the youngest scars: check in a bake); **tube capture built** (`tubes.capture` carve, construct, off): the first channel under rock (204 m on a full10 block). Lesson for every opening: the volume's base level, loose surface and fissure jam refill narrow openings; each opening's process must exempt what it keeps open. Memory: volume prepare ~7.4 GB at full10 size: one at a time. **Falls on the 2D grid built** (`lips`, off by default; LABS: 'falls on the 2D grid'): a 200 m scarp's streams cut heads 4-5 km back at 15 mm/yr behind falls up to 99 m; off, the scarp stays straight. Open: staircase not single tall falls; pools <= 5 m (sub-voxel: the heads carry the change into the volume); a rotated-scarp check. **Undercut banks built** (`volume.banks`, construct 3b7acbe/d3b042b, off; LABS: 'openings: undercut banks'): the floods' notch at their stage works, but on full10 no rock-walled bank gets a voxel-scale cut (deep floods run on alluvium or overtop low banks; walled gorges carry floods of cm-dm): real basalt undercuts are 1-3 m, sub-voxel. Water under rock at voxel scale comes from tube roofs and the hollow behind a fall's face (Rainbow Falls' cave). **Falls into the volume wired** (construct 6d3b6f1, `volume.falls`, off; the 2D bake saves `falls.npy`): nothing carved: the pools are a half block at most and a 2D fall's face reaches the volume as a 17-58 deg slope, not a wall (LABS: 'the hollow behind a fall'). The openings so far agree: **the volume's faces come from the 2D grid's slopes, and every opening that needs a wall (an undercut, an alcove) is sub-voxel or a wedge on a slope**; only the tubes (voids already inside the rock) give water under rock. Next candidates: the fall's face as a wall in the volume (the lip's rock standing to the face), then spray sapping on stalled lips; or leave openings and take the rotated-scarp check and poolScour against Waipi'o. **2026-12-08 later: all of those done** (construct 3aa1fff; LABS: 'the fall's face: a wall, and the spray on it', 'the scarp tests'). **The face as a wall** (`volume.falls.wall`, off): the volume reads its fields through a warp near each fall, so 22-49 m falls stand as 76-86 deg walls. **Spray** (`sprayMetersPerKyr`, off): the faces' ages come from the 2D lips (p50 200 yr, max 3.7 kyr); after fixing three bugs that kept every band cut out of the volume (one of them, the base level refilling a band's cut, also held back the undercut banks: their full10 result may change), the oldest faces get hollows of 1-3k m3 reaching 14 m at 3-10 m/kyr; the rate is not chosen (no real number for basalt under spray). **Scarp tests**: no grid bias (transposed exactly: 15.2 vs 13.7 mm/yr); the spread over turns (7.8-17.4 mm/yr) is the plateau's noise. Kohala-like, poolScour 4e-9 gives 27.5 mm/yr (Waipi'o ~30) but the rate is sublinear in poolScour: the staircase (more, shorter falls) is the real limit, so the single tall fall is the next 2D lever. **Bug fixed**: floods + farLoad crashed every bake (`fl_` reused). **Running** ($WORK/exp): quick bakes q-base (defaults), q-hydro (infiltration + floods + baseflow, erosionK 0.24: the candidate defaults' bake check, young south should stay uncut) and q-lips (the same + lips: falls.npy for a real-island falls check); slow beside each other (q-base ~3x a lone quick bake). Lab lesson: run parallel labs each in its own folder (their pictures collide). Next: read the three quick bakes (valleys, young south, cost); soft beds under lips in the block (block3d `--rock` layers) for the spray; the single tall fall in lips.

## Earlier (2026-12-07, latest): infiltration (young lava drinks its storms); next springs into channels, then K

With Justin: "water follows voids" is right at the real scale (cracks, clinker, tubes), and the evolution had none of it for basalt: every drop ran off. **New process `infiltration`** (construct 2b766f0, off by default, outputs identical): rain as a storm distribution (Weibull 0.5), the ground drinking up to a capacity that clogs with weathering since the last lava; only the excess cuts. Lab `infiltration`: young cone uncut for ~200 kyr, windward valleys from ~300 kyr, dry summit and lee never. Storms and floods scoped (with Justin): the storm distribution belongs here (one equation with infiltration); floods as a discharge distribution in stream power next; dated events (storm ridges, breaches, dam bursts) a separate piece on an event clock; voids in the volume (tube skylights on streams, plunge pools, undercut banks) after. **Before it can go on**: springs and baseflow back into valleys cut below the water table (groundwater solve), and erosionK re-measured (tuned with all rain running off). Details: LABS.md "Iterations".

## Earlier (2026-12-07, late night): volwater built; defects re-read; next combo labs

**volwater** (`diag/volwater.py BAKE`: water routed over every air gap of the real volume) found a bake defect: the ground pass filled every void below the drainage base level, which sits ~3 m under the surface nearly everywhere, so **only 15% of the lava tubes' void and a third of the overhangs reached the mesh**. Fixed as `volume.baseLevelVoids` `keep` (default; `fill` = the old ground): **the next full bake changes** (tubes and overhangs show; more closed voids, ~2.4x the cache's, cost polygons nobody sees: watch the triangle count). With the voids kept, no channel on full10 runs under rock: nothing in the model puts a void on a watercourse. Re-reading the sweep's defects: the slides lab's lee bias was its 15 m starting blanket (bare start: windward 5.1% vs lee 1.4%, the real pattern); talus "backwards" was its measure (aprons grade fine to coarse, right); a standing wall decays to ~40 deg without its foot cleared (Fisher-Lehmann, real); new settings `talusTwoPhase` (candidate: fall sorting 0.13 -> 0.37 head to toe), `rockMinSlope`, `rockSlopeExponent` (defaults identical). Browser: ground normals welded across pieces (`weldNormals`). Ledger ids are unique for parallel runs. All in `home/LABS.md` section 3, "Iterations". Next: combo labs (Slide-scarred pali first: two-phase talus with a foot cleared), then the remaining levers.

## Earlier (2026-12-07, night): every stub built; next the new labs

**All 49 existing-process labs are built and have run once** (catalog: 49 built, 0 stubs, 24 new, 1 later). Their findings are in `home/LABS.md` section 3, "The stub sweep", one line each with the real reference; the strongest defects: flexure ~10x too weak, no pyroclastic cones (88 low cones, 19 deg), beaches muddy on every exposure (exposure index saturates), the mangal zone ~1 m high, channel heads a pure area threshold, the sediment plume grid-biased (12.6x), lateral erosion inert, creep creating ~3%, and in the browser, normal seams between ground pieces (16% of shared vertices) and a grey canopy from offshore. Next: the 24 **new** labs (the missing processes), cheapest and broadest first; then combo labs (LABS.md section 2). Not yet: fixing the defects (each is a lever, noted in LABS.md). Commits on island-construct are local until pushed: the office PC needs them.

## Earlier (2026-12-07, late): cleaning and tracking

**Every lab is catalogued** (`tools/island/diag/catalog.py`: 74 labs, 17 built, 32 stubs where the process exists, 24 new where it doesn't, scale-up later; `python diag/labs.py list`, `python diag/labs.py NAME` prints a stub's card). Next: build the stubs, single-process, no combos yet (Justin, 2026-12-07). **Lab results live in `home/LABS.md`** (inventory of what has a lab, what
runs unlabbed, what the design concept has that this file never tracked,
planned combo labs, and each lab's standing result). Every lab run is now
recorded automatically (`tools/island/diag/ledger.py`, committed records in
`diag/ledger/runs/` on island-construct; run labs with `LAB_NOTE="why"`).
One-off measures this file cites are in `diag/measure/`. Justin's direction
(2026-12-07): breadth, more trees not higher apples; then combo labs. The
office PC is running the full bake with the favoured defaults: measure it
when it comes back. Older sections: `home/HANDOFF-HISTORY.md`.

## Earlier (2026-12-07 evening): the real ice-age sea, in the labs

**Committed on `island-construct` this session** (4985e2b, 7363282):
- **Groundwater held by dikes** (`groundwater.transmissivity`, `conductivity.dikeShare` 0.5, `dike` 4 m/yr; `construct.core` saved as `dikes` in volume.npz): flows and dikes in series (harmonic mean), so a few per cent of dikes walls the flows in. Groundwater lab: the table in the rift complex p50/p90 502/956 m above the sea (Kilauea's summit ~600 m, Ko'olau), flanks 0.6 m at 1-3 km. Springs only where valleys cut deep into it: none at 300 m (the 300-step cone's valleys are too shallow), up to ~530 m on the complex's margin for a 900 m valley (scratch `gwvalley.py`: Waiahole). A 2D stand-in: isotropic, through the aquifer's depth.
- **Willow on the hillsides was a HAND bug** (ecology `drainage`): any smooth slope longer than ~3.3 km passed `channelKm2` (a cell's area is its width times the slope's length) and read as streambank. A channel now also needs `water.channelWidthMeters` 250 of catchment width along its flow path. Ecology lab: willow <= 0.05 on every band.
- **The lee's evaporation** (`ecology.potential_evaporation`, used by ecology, surface and groundwater; `climate.clearSky` gain 0.8 below 500 mm, none above 2500 mm: Hilo ~1300, Kawaihae ~2300 mm, Giambelluca's atlas): the lee's water index 0.9-1.0 -> 0.43-0.56, laurel -> dry pine woodland. The lee's rain was fine (2.4-4.3 m windward, ~560 mm lee). What's left is the flora (Canary pine closes at 0.55; Hawai'i's lee is open mamane-naio): the Flora track.
- **Makatea is right with today's reef defaults** (makatea lab, radial section): a raised reef rim ~1.5 km wide at +70..100 m, limestone 45-67 m thick (p90) at its front (Mangaia 20-60 m), 52.6 km2 on land, up to 149 m. The rim around a lower interior (14% of rays) needs Mangaia's ~18 Myr: a missing condition (time).
- **Memory**: the volume worker peaks 0.95/1.34/1.71 GB on cliff/tubes/headwall chunks (`labs.py memory` with LAB_STAGES=volume; the 3D lab's prep at `labs/v3d/bake` got `stk_s*` from its old `stk_f*`): 8 workers ~14 GB, so ~12 GB of full10's 26 GB peak is the main process (prepare/merge), unmeasured. **bake-ecology on full10's ground reached 11 GB** (killed at Justin's request, memory) while the lab measures ~2.8 GB for `ecology.simulate`: the surface pass (per vertex) is the rest. Measure it before the integration bake; don't run it beside other big jobs.
- Labs: `LAB_EVCACHE=path.npz` (any `_cone` lab) and `LAB_CACHE` (ecology) keep a run's arrays so measures iterate in seconds.

**The real ice-age sea (Justin: "keep going on the sea level ice age work").** `seaLevel.record` (off by default): Bintanja & van de Wal 2008, global sea level 0-3 Myr (`tools/island/data/sealevel-bintanja2008.json`, 1-kyr means; full record `$KEEP/datasets/sealevel/`), the run spanning its last 2400 kyr (~2.67 kyr a step). Over the last 800 kyr the sea stood within 10 m of today 6% of the time (mean -62 m); in the bake's last 100 steps (the 30 m level) 7 steps, the glacial maximum (-121 m) 8 steps before the end. Why: the one slow cycle can't keep cliffs active (a steady sea stalls behind its platform) or lagoons open; real coasts are recut at every interglacial highstand. Labs: `LAB_KYR_PER_STEP` (a lab's run on the bake's clock), `LAB_TREND` (subsidence, which labs lack).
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

**Where the code is.** Worktree `.`, branch `island-construct` (code, island.json); docs on master here. erode.py, island.json, labs.py, lab3d.py, hydro.py, volume.py, ecology.py are CRLF: edit with the Edit tool or a bytes replace that keeps CRLF (a text-mode Python write flips them to LF). island.json `seafloor` already has `surfMeters` (longshore surf depth, 3 m): a duplicate key silently overrides.

**Labs** (`tools/island/diag/labs.py NAME [key.path=json ...]`, env LAB_*; run in a scratch dir under `$WORK/labs/`, they write lab-NAME.png; each ~1-2 GB, 3-12 min):
- Tested and in use: `lava`, `rain`, `collapse`, `erosion`, `coast` (sinking: `'seaLevel.fallShare=[0,0.001]' 'seaLevel.riseShare=[0.001,1]' seaLevel.lowMeters=-150 farLoad.enabled=false`, LAB_STEPS=400), `tubes`, `karst`, `reef`, `makatea`, `ecology`, `rivers`, `groundwater`, `memory` (the last five first run 2026-12-07 evening: results below). Labs run at below-normal priority by themselves. Also `diag/lab3d.py` (3D volume on a chunk) with `diag/block3d.py` (synthetic coastal blocks: --rock, --stands, --core, --valley; then `bake-volume.py --out BLOCK --workers 3`, which fails harmlessly at colours), `diag/spreadlab.py`, `diag/falls.py`.
- **First runs of the five new labs (2026-12-07 evening; runs in `$WORK/labs/NAME`):**
  - `rivers`: works. 37 channels, 9 oxbow lakes on the 3 km plain, plain sinuosity p50/max 1.54/3.02; drainage density 0.47 km/km2 (channels above the river threshold only).
  - `ecology`: works. Treeline 2500 m both sides, forest on 56% of the land, meadows 7%. Defects: the lee is barely drier than the windward (lowland trees 0.52 vs 0.66; Kona/Waimea are grass and dry forest); willow (a riparian type, HAND < 1-3 m) dominant on whole bands of hillside (check what HAND the cone gives); still the Canary flora (Flora blockers).
  - `makatea`: works. Limestone on land 13.6 km2, p50/p90 5.9/28 m, up to 113 m; a rim on 8% of rays, 5 terraces. Too thin (Mangaia 20-60 m) and no rim around a lower interior (Mangaia's interior basin: the basalt weathers down, the limestone stands).
  - `groundwater`: found and fixed (69279f1): rivers were fixed heads at the ground (the table pinned to the streambeds) and the rock ~4 orders too tight. Now 0.4 m above the sea 1-3 km in, 1.5 m at 6-12 km (Kona, Hilo 1-3 m). **No inland seeps now**: high-level (dike-held) and perched water are a missing process (windward valleys' perennial streams).
  - `memory`: fixed (the grid was stuck at 533 cells; numba's compile timed). Full map: evolution ~6.9 GB, ~2 min a 30 m step; ecology ~2.8 GB, ~9 min (full10: 8 min). Still to add: the volume chunk.
- **t5 measured** (`diag/profile.py`, `falls.py`, shore rise by thirds): land 1313 km2 (t4 1221), north top 1238 m (1096); waterfalls into the sea 62 -> 13; north-third shore rise within 150 m p50/p90 101/145 -> 32/83 m, >60 m 72 -> 26%: **farLoad's late lift raised the north's platforms out of the surf and abandoned its cliffs** (real: Barbados', Niue's raised cliffs inland). Limestone on land only 0.2 -> 1.5 km2. The old side's lift and the cliffs' sinking pull against each other: balance them in the coast/makatea labs before t6.

**Settled in labs today (committed):** cliffRetreatMeters 8 -> 20 (sinking coast lab: windward rise 51/95 -> 88/122 m, cliff 44 -> 67%); reef growth 0.6 -> 2 m a step and fastest at its ocean-flushed margin (marginMeters 300, interiorShare 0.15): reef lab crest alive on 96% of rays, a lagoon on 35% (780 m wide, 14 m deep); coast lab with all defaults coherent (cliffs 81/119 m, lee bay mangrove ground 3.0 km2). Earlier today: flank-margin cave tiers, stream caves (conduits.py), streams sinking into limestone (karst.swallowKm2PerKm 3), mangal needs calm water (ecology 'wave'), the 3D front's air-time bound, no soluble speed factor. The "drowned reef" was a bad metric (median of all reef cells): the crest keeps up; on the young side drowning is right (Kohala's drowned reefs).

**Mangal and the surf zone (a24670c, 2026-12-07 evening).** The surf-zone work found two mangal bugs, both fixed: its peat was loose alluvium the sea's mud spread carried onto the reef margin (with the waves sheltered the coral smothered: crest 96 -> 57%), now `peat` is a stack material that stays where it grew; and its calm, (1 - energy)^2, let it grow on open platforms (36% at 0.4), now `mangal.calmEnergy` [0.05, 0.2] (near-still water only). Defaults now: reef lab crest 97%, lagoon 33%; sinking coast lab windward rise 84/120 m, cliff 65%, lee bay mangrove ground 5.8 km2 (was 3.0). Wave breaking (`erode.broken_exposure`, `seafloor.breakDepthMeters`) is written but **off**: at 2 m the reef keeps its crest, but the coast lab's windward cliffs go 65 -> 0% (the surf-zone fade and `_sea_bed`'s foot-depth rule both spend the waves on a shallow platform; sand fills the foot). It needs one shoaling model first. With breaking on, mangroves fill the flat behind the reef (55 km2, lagoon 13%): under steady slow sinking (0.2 mm/yr) mangrove ground keeps up; real lagoons stay open beside mangroves because the ice-age rises (~10 mm/yr) drowned them and the low stands dissolved the lagoon floors. Our timeline has one slow cycle: a missing condition, not a knob.

**Then the queue:** fix the new labs' defects (ecology's lee and willow, makatea's thickness and rim, groundwater's high-level water, memory's volume chunk); balance farLoad's lift against the cliffs (t5); a shoaling model for wave breaking; then the existing labs on open defects: lava 4-fold, collapse threshold and straight edges, spreading's north-toe bars (reproduce), valley hierarchy (erosion lab), the lee coast, the rivers map vs karst (rivers output routes across limestone). Then, only when all are covered, ask Justin for an integration bake.

**t5** (t4 + farLoad, mangal, carbonate fudges; quick bake, `$WORK/exp/t5`) finished 13:04, not measured; a reference only (it predates the caves, karst, reef, cliff and surf work). Measure as t4 was (diag/profile.py, falls.py, seamap.py; limestone on the north).

## Earlier (2026-12-07, afternoon)

**The old side's fudge (Justin, 2026-12-07):** "sacrifice earth reality to allow for more types of thing". The young volcano's side stays volcanically accurate; the old side may carry old-island features: raised reef limestone, karst and its caves, eolianite (sandstone cut). Each fudge is a setting and says so in its `_doc`:
- `farLoad`: a heavy island ~190 km SSW (off the map) bends the plate; its flexural bulge (kei profile, alpha 44 km, `bulgeMeters` 150: real arches lift tens of m) lifts the old north ~150 m late in the run and sinks the far south up to ~60 m.
- reef `smotherMeters` 2, `growthMeters` 0.6; `cement.eolianiteRate` 0.05 (10x); `dunes.rain` [0.6, 1.2]. Coast lab: limestone on land 0.13 -> 8.6 km2 (up to 177 m, thin: ~2 m), eolianite 0.03 -> 4.1 km2 (to 18 m: Maha'ulepu, Bermuda).
- `mangal`: mangroves build their ground toward high water (2 m a step, calm warm water): the lab's mangrove ground 0.75 -> 2.4 km2.

**Caves in the 3D lab (`diag/block3d.py` -> `bake-volume.py` -> `diag/lab3d.py`, a minute a block; see PHENOMENA, Karst).** Fixed on the way: the weathering front's air time is bounded (a sheer drop in S, e.g. the map's open edge, ran the front ~800 m in from the side; full10 chunks unchanged); soluble rock keeps its strength (no speed factor); lab3d's fallen volume was 4x too big. New: flank-margin caves at the lens margin of each stand (tiers), stream caves (`conduits.py`), streams sinking into limestone in 2D (`karst.swallowKm2PerKm`, `diag/labs.py karst`).

**t4** (relaxSteps 180, flexure lag ~0.5 Myr): windward cliffs appear. Rise within 150 m of the shore p50/p90 3/26 -> 8/62 m, shore with >60 m rise 0 -> 11% (north 17%); waterfalls into the sea 2 -> 62; land 1332 -> 1221 km2 (low coast drowned). Still no 150 m cliffs (Hamakua 100-200 m). **t5** (in flight, `$WORK/exp/t5`) = t4 + farLoad, mangal, the carbonate fudges; it predates the cave and karst work, which wait for t6.

## Earlier (2026-12-07, ~01:30)

**Labs first (ISLAND.md working agreement).** On `island-construct`, `diag/labs.py` (lava, rain, collapse, erosion, coast, tubes; minutes each, env knobs LAB_*), `diag/spreadlab.py`, `diag/falls.py` (waterfalls in any heightmap: into the sea / valley heads / on streams) and now **`diag/lab3d.py`: the volume pass in 3D on one 640 m chunk per site** (cliff, tubes, karst, wall picked from the bake, or x,z), 11-40 s a chunk, from a prepared bake's `volume-prep` (read only; a copy of full10's with the new tube paths is at `$WORK/labs/v3d/bake`). It measures overhang volume and reach from open air, closed caves, sea-level notches and the collapse's fallen rock, with a section png.

**Wins (Justin, 2026-12-06), in order:** big dramatic mountains, a healthy mangrove swamp, rivers and creeks, a rocky sea cliff, sand beaches, forest, meadows, highlands. The drawing gives scale, form and the N-S chain only; IoU is not a quality measure.

**Sea cliffs need a sinking island (coast lab, 2026-12-07).** Steady sea: the waves cut a ~480 m platform and stall behind it, then creep rounds the face to ~10 deg (windward rise within 150 m p50 6 m, cliff 0%); faster retreat (cliffRetreatMeters 30) stalls at the same place, rockMaxSlope 8 changes nothing. A steady relative rise of 60-150 m over the run (seaLevel.fallShare [0,0.001], riseShare [0.001,1], lowMeters -60/-150: the same as subsidence) keeps the platform drowned and the cliff active: rise p50 48-54 m, cliff 38-51% of the windward coast, slope p90 39 deg, a ~100 m face in two cells (Hamakua, Kohala: active cliffs on a subsiding island). In the bakes the flexure's lag (relaxSteps 60, ~160 kyr at ~2.7 kyr a step) is spent by step ~600, before the sea is back at 0 (0.85 of the run): today's coast is cut on a standing island. **t4** (in flight, `$WORK/exp/t4`) = t3 + `construction.flexure.relaxSteps=180` (~0.5 Myr, Hawai'i still sinks 2.6 mm/yr with Kohala ~0.5 Myr old) and the new defaults (cloud base, amphitheatres, cliffs, streamline tubes).
**In 3D the cliff is the 2D's**: the waves' recorded work at full10's tallest coast is <=15 units a waterline, mostly on lowstand lines (-36..0 m); even a 6x deeper notch removes <=16 m a column. The 3D sharpens a step the 2D makes; it can't make one.
**Tubes in 3D**: the streamline paths curve (old ones ruler-straight); carved only near erosion's openings, their roofs mostly fall (~120k m3 a chunk): skylights and trenches. Karst and headwall chunks: no overhangs (headwall 71 deg, no undercut).

**t3** (quick: vertical motion on: core 0.15 at 6 km, underplate 1, swell 1200 m; flank collapse riftPore 0.8; old rain/coast/tubes): top 4025 m, land 1332 km2, four separate summits, no postshield mesa, slopes p50/p90 16/31 deg; 561 waterfalls (2 into the sea, 508 at valley heads, 51 on streams), p50/p90/max 43/167/805 m. Into-the-sea falls need active sea cliffs (hanging valleys: Moloka'i north shore): t4's question too.

**Open, by lab:** lava 4-fold artefact (D-infinity direction + a separate lateral spread, untried); collapse needs >=3 km, 12 deg, pore >=0.85, and its sector edges are straight (rotation residual 0.16); spreading's bars at the north toe (reproduce in spreadlab); mangrove tidal flats stay <0.2 km2 in the coast lab; weak valley hierarchy (erosion lab 2.0).

## Older sections

The bake-by-bake history before 2026-12-06 (full5-full10, t1-t3, the
2026-12-03 state, the settled direction) moved verbatim to
`home/HANDOFF-HISTORY.md` on 2026-12-07. Lab results: `home/LABS.md`.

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

## Roadmap: a map, not a queue (2026-12-04)

There is no ordering. Read ISLAND.md "The map: no order" (what stands,
what sits on construction, what has no home; the volcano is built since
2026-12-05), choose the best piece for the state you find, and
say why. Done so far from the old list: oxbows (10 in full5), mud flats
and swamps measured, longshore drift (full6), sea cliffs (full7), notches
and flank-margin caves as the timeline (full8). Snow on the summit is not
a priority. **Scale-up: never without Justin.**
