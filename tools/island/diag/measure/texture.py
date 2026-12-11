"""Fine texture of volcanic ground that rivers have not cut: real shields against the bakes and the stage lab.

  python diag/measure/texture.py hualalai mauna_kea q-def:0-10 q-def:10-300 EXP/lab-stage.npz:0-300

Real DEMs by name ($ISLAND_DEM), bakes as q-NAME, labs as an npz with height, cell (and age, kyr); ':LO-HI'
keeps the ground whose surface is LO to HI kyr old (bakes: surfaceAge in steps of the run, 2400 kyr / 900).
All on a 120 m grid (the lava grid; the real DEMs and the bakes block-averaged to it), ground above 300 m.
  band: |G(240 m) - G(1000 m)| of the height, p50 / p90 (m): bumps a few hundred metres across
        (cones, flow fronts, gullies), the mountain's own curve taken out
  cones: tops standing > 30 m above the ground within 1 km (grey opening), per 100 km2, their height p50
  slope p50 (deg)
"""
import os, sys, json
import numpy as np
from scipy import ndimage as nd

D = os.environ.get('ISLAND_DEM') or os.path.join(os.environ.get('ISLAND_WORK', 'work'), 'dem')
E = os.path.join(os.environ.get('ISLAND_WORK', 'work'), 'exp')
G = 120.0


def coarsen(a, f):
    if f <= 1:
        return a
    H, W = a.shape[0] // f * f, a.shape[1] // f * f
    return a[:H, :W].reshape(H // f, f, W // f, f).mean((1, 3))


def load(arg):
    nm, _, rng = arg.rpartition(':') if (':' in arg[2:] and arg.rsplit(':', 1)[1][:1].isdigit()) else (arg, '', '')
    lo, hi = (float(v) for v in rng.split('-')) if rng else (0.0, 1e9)
    age = None
    if nm.startswith('q-'):
        d = np.load(os.path.join(E, nm, 'evolution.npz')); h = d['height'].astype(float); c = float(d['cellMeters'])
        age = d['surfaceAge'].astype(float) * 2400.0 / 900.0
    elif nm.endswith('.npz'):
        d = np.load(nm); h = d['height'].astype(float); c = float(d['cell']); age = d['age'].astype(float) if 'age' in d.files else None
    else:
        h = np.nan_to_num(np.load(f'{D}/{nm}.npy').astype(float)); c = float(json.load(open(f'{D}/{nm}.json'))['res'])
    f = max(1, int(round(G / c)))
    h = coarsen(h, f)
    m = h > 300
    if age is not None:
        a = coarsen(age, f)
        m &= (a >= lo) & (a <= hi)
    return h, c * f, m


def measure(h, c, m):
    band = np.abs(nd.gaussian_filter(h, 240 / c / 2) - nd.gaussian_filter(h, 1000 / c / 2))
    k = int(1000 / c) | 1
    prom = h - nd.grey_opening(h, size=k)
    pk = (h == nd.maximum_filter(h, size=int(600 / c) | 1)) & (prom > 30) & m
    gy, gx = np.gradient(h, c)
    sl = np.degrees(np.arctan(np.hypot(gy, gx)))
    km2 = m.sum() * c * c / 1e6
    return km2, np.percentile(band[m], [50, 90]), pk.sum() / max(km2, 1e-9) * 100, (np.median(prom[pk]) if pk.any() else 0.0), np.median(sl[m])


if __name__ == '__main__':
    for arg in sys.argv[1:]:
        h, c, m = load(arg)
        if m.sum() < 100:
            print(f'{arg:34s} no ground'); continue
        km2, b, cones, ch, sl = measure(h, c, m)
        print(f'{arg:34s} {c:.0f} m {km2:6.0f} km2 | band p50/p90 {b[0]:4.1f}/{b[1]:5.1f} m | cones {cones:5.1f} /100 km2 (p50 {ch:3.0f} m) | slope p50 {sl:4.1f} deg')
