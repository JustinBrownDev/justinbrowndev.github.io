# Diagnostics

Small tools for looking at a bake without the browser, or at the browser without a person.

- `seamap.py OUTDIR PNG [x0 x1 z0 z1]`: shaded map of a 2D bake's `volume.npz` (land, sand, mud, sea depth), optionally a window in metres.
- `cavecount.py OUTDIR`: roofed air voxels (caves, overhangs) per cached volume chunk (`volume-cache/`).
- `shoot.mjs VIEWS.json OUTDIR`: headless Chrome screenshots of http://127.0.0.1:8123/ (the server must be running: `node tools/visual-harness/serve.mjs --port 8123`). Each view: `{name, x, z, y | aboveGround, lx, lz, ly?, fov?}` in world metres (x east, z south); `views-example.json` shows the shape.
