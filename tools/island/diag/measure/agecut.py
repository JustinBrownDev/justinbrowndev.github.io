"""How cut the land is by its surface age (the hydro check: young lava should
stay near uncut under infiltration; old ground cut as before).

  python diag/measure/agecut.py [--half M] BAKE [BAKE ...]   (half-window, default 375 m; 1500 m saturates)

Valley depth at a land cell: the ground's morphological closing over 750 m
(valleys narrower than that filled to their rims) less the ground: a
smooth slope reads 0, a gully or valley its depth. By the age
since lava last covered the ground (evolution.npz surfaceAge, kyr): the
share of land in valleys over 30 / 100 m deep, depth p90, by wind side
(windward: the wetter half by the bake's own rain if present, else the
island's NE half).
Bench (2026-12-10, LABS 'Instruments fixed'): on a cone of designed V valleys the 750 m closing reads the share
>30 m at ~0.85 of the cut; on a set hundreds of metres deep it under-reads the share >100 m (0.14 vs 0.18 at a
3 km window, where it saturates; the cut itself 0.21 counts interfluves lowered by overlapping valleys). Compare
bakes at the same --half; quote both 375 and 1500 when the valleys are deep."""
import sys, os, numpy as np
from scipy import ndimage as nd
args = sys.argv[1:]
half = 375.
if args and args[0] == '--half':
    half = float(args[1]); args = args[2:]
for b in args:
    d = np.load(os.path.join(b, 'evolution.npz'))
    h = d['height'].astype(np.float64); c = float(d['cellMeters'])
    age = d['surfaceAge'].astype(np.float64) if 'surfaceAge' in d.files else None
    land = h > 20
    k = int(round(half / c)) * 2 + 1
    dep = nd.grey_closing(h, size=(k, k)) - h
    H, W = h.shape
    yy, xx = np.nonzero(land)
    cy, cx = yy.mean(), xx.mean()
    Y, X = np.mgrid[0:H, 0:W]
    ne = ((X - cx) - (Y - cy)) > 0          # NE of the centre line (rows grow south)
    print(f'{b}: {c:.0f} m, half-window {half:.0f} m, land {land.sum() * c * c / 1e6:.0f} km2, age field {"yes" if age is not None else "no"}')
    bands = [(0, 100), (100, 300), (300, 800), (800, 1e9)] if age is not None else [(None, None)]
    for side, sm in (('NE', ne), ('SW', ~ne)):
        for a0, a1 in bands:
            m = land & sm
            if a0 is not None:
                m &= (age >= a0) & (age < a1)
            if m.sum() < 50:
                continue
            dd = dep[m]
            lab = f'{a0}-{a1 if a1 < 1e8 else "+"} kyr' if a0 is not None else 'all'
            print(f'  {side} {lab:12s} {m.sum() * c * c / 1e6:6.0f} km2: in valleys >30 m {np.mean(dd > 30):5.1%}, >100 m {np.mean(dd > 100):5.1%}, depth p50/p90 {np.median(dd):4.0f}/{np.percentile(dd, 90):4.0f} m')
