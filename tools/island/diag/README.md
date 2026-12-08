# Diagnostics

Small tools for looking at a bake without the browser, or at the browser without a person.

- `seamap.py OUTDIR PNG [x0 x1 z0 z1]`: shaded map of a 2D bake's `volume.npz` (land, sand, mud, sea depth), optionally a window in metres.
- `cavecount.py OUTDIR`: roofed air voxels (caves, overhangs) per cached volume chunk (`volume-cache/`).
- `shoot.mjs VIEWS.json OUTDIR`: headless Chrome screenshots of http://127.0.0.1:8123/ (the server must be running: `node tools/visual-harness/serve.mjs --port 8123`). Each view: `{name, x, z, y | aboveGround, lx, lz, ly?, fov?}` in world metres (x east, z south); `views-example.json` shows the shape.
- `animate.py BAKEDIR OUT.gif [--azimuth 225] [--elevation 30] [--exaggeration 2.5] [--mode surface|change] [--window x0,z0,x1,z1] [--stride N] [--fps 12]`: the 2D evolution as an isometric GIF from the bake's `frames.npz` (frames.py; island.json `frames`: every `everySteps` steps on a `cellMeters` grid). Hill-shaded, material colours, the sea at each step's level, a sea-level gauge; `change` colours land red where it wore down and blue where it built up since the previous frame.
- `volume_film.py BAKEDIR OUT.gif --region x0,z0,x1,z1 [--frames 12] [--azimuth 225] [--elevation 32]`: the volume's own process as a film: the weathering front re-run on the region's chunks (from the bake's `volume-prep/`) with 1/frames .. all of its time, the rock surface (marching cubes, final frame) drawn by a small z-buffer rasterizer; rock only, blue below today's sea level. Writes nothing into the bake. ~30-40 s a frame for 2x2 chunks.

## Labs and the ledger

- `labs.py NAME [key.path=json ...]`: the labs (one process, or a few, on a synthetic setup with a metric for the defect); `lab3d.py`, `spreadlab.py`, `falls.py`, `ctest.py` likewise. The inventory of what has a lab and what doesn't is `home/LABS.md` on master.
- `ledger.py`: **every lab run is recorded** in `ledger/runs/` (one JSON file a run, committed: when, machine, commit and uncommitted diff, island.json/ecology.json hashes, overrides, LAB_* env, why (`LAB_NOTE`), time, peak memory, status, the headline metrics (`ledger.metric`), everything printed). Pictures are copied to `ledger/png/` (local). `python diag/ledger.py [--lab NAME] [--last N]`, `show ID`, `diff ID`, `note ID TEXT` (a verdict), `md` (a table for LABS.md). `LAB_LEDGER=0` skips a throwaway run. **Run parallel labs each from its own scratch folder**: a lab writes its pictures (`lab-NAME.png`) to the working folder and the ledger copies every picture there newer than its start, so two runs in one folder record each other's pictures (the metrics are fine).

## Measures (`measure/`, one-off scripts kept so the numbers in HANDOFF can be re-made)

- `thirds.py BAKE...`: shore rise within 150 m by thirds of the island (north/middle/south); used for t4/t5.
- `mkcliff.py EV.npz [cell]`: the same cliff measure on a lab's cached evolution (`LAB_EVCACHE`).
- `mgmeas.py EV.npz`: mangal peat area and the ground by height band around the tides (reef lab cache).
- `gwvalley.py EV.npz [depth]`: cut a valley into the groundwater lab's cone and find its springs (Waiahole).
- `hand.py CONE.npz`: HAND (height above nearest drainage) on the ecology lab's cone (the willow bug).
- `overhang.py BAKE...`: overhanging ground by height in a ground.bin's finest meshes.
- `catalog.py`: **every lab the island needs, built or stubbed** (74: what it asks, code, setup, metric, references, where in the design). `python diag/labs.py list|built|stubs|new`; `python diag/labs.py NAME` runs a built lab or prints a stub's card; `python diag/catalog.py md` regenerates the table in home/LABS.md. A new lab: write it in labs.py and set its catalog status to built (labs.py checks the two agree).
