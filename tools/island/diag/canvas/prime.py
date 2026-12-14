"""Prime a built island's domes with the canvas's valleys: the merge of the canvas into the composed (tongue) work.

  CANVAS_CELL=240 python diag/canvas/prime.py IN.npz OUT.npz [line_m=750] [own_share]      (PRIME_GIANT=0.5: the giants spend half their age)

IN: any ground on the world's map (height, cell; a lab-isle.npz or a snap; `age` kyr if it has one, else each volcano's
own age from the canvas's VOL by the dome a cell belongs to). The canvas's valleys tool (canvas12-M's settings: giants'
trunks in capped corridors, no cut under the line, no cut through a rise, the cut low-passed 250 m) cuts the ground as it
stands: nothing else is changed. OUT: `ground` (the primed ground), `height` (the same), `core`, `sink` 0: a canvas for
`labs.py canvas` (LAB_CANVAS), which then runs the long model on it."""
import os
import sys

import numpy as np
import scipy.ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
src, dst = sys.argv[1], sys.argv[2]
line = float(sys.argv[3]) if len(sys.argv) > 3 else 750.0
share = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
giant = float(os.environ.get('PRIME_GIANT', 1.0))      # the share of its age a giant's basin spends (canvas12-M: 1)
sys.argv = [sys.argv[0], os.path.dirname(os.path.dirname(HERE)), dst, '0.62']
sys.path.insert(0, HERE)
import canvas as cv

z = np.load(src)
h = z['height'].astype(float)
assert abs(float(z['cell']) - cv.C) < 1e-6 and h.shape == cv.SHAPE, (float(z['cell']), cv.C, h.shape, cv.SHAPE)
parts = [(nm, x, zz, age, None, 0.0) for nm, x, zz, sh, age, sl in cv.VOL]
if 'age' in z:
    age = np.maximum(z['age'].astype(float), 1.0)
else:
    best = np.full(cv.SHAPE, -1e30); age = np.zeros(cv.SHAPE)
    for nm, x, zz, a, _, _ in parts:
        r = np.hypot(cv.X - x * 1000, cv.Z - zz * 1000)
        e = float(h[r < 3000.0].max()) - np.tan(np.radians(7.0)) * r
        age = np.where(e > best, a, age); best = np.maximum(best, e)
    age = nd.gaussian_filter(age, 3000.0 / cv.C)
core = np.zeros(cv.SHAPE)
for nm, x, zz, a, _, _ in parts:
    core = np.maximum(core, np.exp(-((cv.X - x * 1000) ** 2 + (cv.Z - zz * 1000) ** 2) / 6000.0 ** 2) * min(a / 1300.0, 1.5))
base = line if share <= 0 else share * cv.own_top(h, parts)
out, info = cv.valleys(h, age, wander=cv.wander_field(h, age, parts, 'coast', w0=140.0), flutes=True, rain=cv.rainfall(h), core=core, kcore=6.0,
                       carve=0.06, carve_giant=giant, rounds=4, giant_km2=(20.0, 50.0), cap=1000.0, small=0.15, join=0.004, climb=15.0,
                       through=False, floor_m=0.0, base=base, low=(base, base + 400.0), lowpass=250.0)
land = h > 0
print(f'primed {os.path.basename(os.path.dirname(src))}: {((h - out) * land).sum() * cv.C ** 2 / 1e9:.0f} km3 cut ({((h - out) * land).sum() / (h * land).sum():.1%} of the land above the sea); '
      f'deepest {np.max(h - out):.0f} m; top {h.max():.0f} -> {out.max():.0f} m')
if line >= 9e4:
    out = h.copy()                     # (no line the island reaches: the ground as it is, the control)
np.savez_compressed(dst, height=out.astype(np.float32), ground=out.astype(np.float32), cell=cv.C, core=core.astype(np.float32), sink=0.0)
