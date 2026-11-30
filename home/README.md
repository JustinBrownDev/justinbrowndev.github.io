# Homepage world

The homepage (`/`) is an island, 60 km tip to tip, streamed progressively:
a hand drawing grown into a landscape by simulation (uplift, erosion, soil,
water). No randomness: the same inputs always bake to the same island.
**Vision, principles and roadmap: `home/ISLAND.md` (read it first).**
The old city lives at `/world/`, untouched. The earlier procedural
traversal-web attempt is archived on `archive/worldgen`.

## Pipeline

1. `tools/island/source/island-drawing.png` — the drawing (colours = biomes).
2. `tools/island/bake-heightmap.py` (+ `erode.py`, `hydro.py`, `geology.py`; needs numpy, scipy, scikit-image,
   Pillow, numba) with `tools/island/island.json`
   (all settings) → `tools/island/out/`: height, lake water surface, three-biome
   blend, river courses, preview. Shores are shaped by a smooth distance to the
   water's edge, so coasts and lake shores are curves, not grid steps. The land
   is weathered by rain (with a rain shadow), rivers, soil creep, slumping and
   wind, over a 3D geology (`geology.py`: hard crystalline cores under the
   mountains, dipping beds of irregular thickness elsewhere, irregular,
   segmented joint sets through both, all from a fixed hash, no sine waves; carried up by
   uplift so erosion exhumes deeper rock) and a heavy soil blanket weathered
   from it, which gathers in hollows and on
   benches and is stripped from ridges, steep faces and gullies. The bedrock
   is big jointed blocks, mostly buried, breaking through where the soil is
   thin; water is routed around them, and they ship in the full-detail tiles.
   The landscape is grown: it starts low and is uplifted toward the drawing's
   broad heights while erosion works on it, coarse to fine (120/60/30 m).
   Rivers are wherever enough rain drains. See the script headers for every
   step. `tools/island/compare-topo.py` measures slope/relief against a real
   elevation grid (a measuring tool; no longer a target). The bake also writes a moisture map:
   rain, the topographic wetness index (where runoff gathers in hollows and
   gullies), and a riparian band along rivers and lakes.
3. `tools/island/build-tiles.py` → `assets/island/` gzipped tile pyramid (each
   coarser level filtered from the one below) + manifest + `rivers.json`.

```
python tools/island/bake-heightmap.py && python tools/island/check.py && python tools/island/build-tiles.py
```

- `tools/island/check.py` — metrics, invariants and `out/relief.png` for a bake
  (settings: `checks` in `island.json`).
- `bake-heightmap.py --quick` (skip the finest level, → `out/quick`),
  `--set key=json` (one-bake override); `tools/island/experiment.py` bakes
  variants in parallel into `out/exp/` and tabulates their metrics.

## Runtime

- `main.js` — renderer, sky, sea plane, spawn (lookout by the lake with an
  island), frame loop. `window.__world` exposes the pieces for debugging.
- `terrain.js` — quadtree tile streaming: whole island first, finer tiles
  nearest-first; a tile swaps to its children only once all have loaded;
  edges and corners snap onto coarser neighbours (no cracks); blended biome
  vertex colours; lakes drawn from the baked water surface; rivers drawn as
  smooth ribbons along their courses, per tile; collision
  registered only for drawn tiles near the player. Tunables in `TERRAIN_DEFAULTS`.
- Ground colour (in `terrain.js`): the drawn biome on soil (greened where
  deep soil collects in the high country), bedrock coloured by its bed
  (`geology.js`, the browser twin of the bake's `geology.py`; `check.py`
  verifies they agree) where the soil is gone, drawn snow except on steep faces.
- `scatter.js` — shared: things placed over the ground near the player by a
  fixed function of position, built into instanced meshes in chunks.
- `vegetation.js` — placeholder trees and shrubs within ~800 m: temperature
  from altitude (treeline, conifers up high), moisture for density, size and
  greenness, soil depth (trees need soil), within the cover the drawn biome
  allows (more where deep soil has collected).
- `skin.js` — near the player (300 m) the ground is rebuilt at ~1.9 m in
  120 m chunks from what it is made of, each material with its own polygons:
  bare rock as flat-faced blocks meeting in steps (flat-shaded, hard beds
  standing out), soil soft and lumpy, sand smooth with wind ripples, snow in
  soft drifts. The level-0 tile under a built chunk leaves a hole there;
  skirts hide where the skin ends. Tunables in `SKIN_DEFAULTS`. (There are no
  placed rocks: boulders and talus will come from simulated rockfall. The
  bake still writes outcrop blocks into level-0 tiles; the browser ignores
  them.)
- `player.js` — box body: mouse-look, WASD, Shift sprint, jump, F to fly.
- `collision.js` — generic box-vs-triangle collision over any mesh.

## Keys

click = capture mouse · WASD = walk · Shift = sprint · Space = jump ·
F = fly (Space up, Shift down, P = fast flight on/off) · T = back to spawn
