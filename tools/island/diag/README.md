# Diagnostics

Small tools for looking at a bake without the browser, or at the browser without a person.

- `seamap.py OUTDIR PNG [x0 x1 z0 z1]`: shaded map of a 2D bake's `volume.npz` (land, sand, mud, sea depth), optionally a window in metres.
- `cavecount.py OUTDIR`: roofed air voxels (caves, overhangs) per cached volume chunk (`volume-cache/`).
- `shoot.mjs VIEWS.json OUTDIR`: headless Chrome screenshots of http://127.0.0.1:8123/ (the server must be running: `node tools/visual-harness/serve.mjs --port 8123`). Each view: `{name, x, z, y | aboveGround, lx, lz, ly?, fov?}` in world metres (x east, z south); `views-example.json` shows the shape.
- `animate.py BAKEDIR OUT.gif [--azimuth 225] [--elevation 30] [--exaggeration 2.5] [--mode surface|change] [--window x0,z0,x1,z1] [--stride N] [--fps 12]`: the 2D evolution as an isometric GIF from the bake's `frames.npz` (frames.py; island.json `frames`: every `everySteps` steps on a `cellMeters` grid). Hill-shaded, material colours, the sea at each step's level, a sea-level gauge; `change` colours land red where it wore down and blue where it built up since the previous frame.
- `volume_film.py BAKEDIR OUT.gif --region x0,z0,x1,z1 [--frames 12] [--azimuth 225] [--elevation 32]`: the volume's own process as a film: the weathering front re-run on the region's chunks (from the bake's `volume-prep/`) with 1/frames .. all of its time, the rock surface (marching cubes, final frame) drawn by a small z-buffer rasterizer; rock only, blue below today's sea level. Writes nothing into the bake. ~30-40 s a frame for 2x2 chunks.
