"""Rock heterogeneity by scale and direction: does the rock differ from one
valley to the next?

    python diag/measure/rockscale.py BAKE [--age-min STEPS] [--field hard|K]

Reads BAKE/evolution.npz (hard: the surface rock's hardness 0..1 the
evolution's last step used, before rotting) and reports, on land of surface
age >= --age-min steps (the old ground, where valleys are cut):

- the erodibility factor stream power gets from it (1 - (1 - hardErodibility)
  x hard, from BAKE/settings.json): its p5/p50/p95 and range in decades
  (real basalt: massive flow cores vs clinker vs ash span 1-2+ decades);
- the variance of log10(factor) by wavelength band (FFT on a box of old
  ground): how much of the rock's variation is at the scale of joint blocks
  (< 250 m), hillslopes (250 m - 1 km), valleys (1-4 km), sectors (> 4 km);
- the semivariogram of the factor at 0.5, 1, 2 km along the slope and across
  it (directions from the smoothed surface): rock that differs across the
  slope at valley spacing gives neighbouring valleys different rock.
"""
import argparse, json, os
import numpy as np
import scipy.ndimage as nd

ap = argparse.ArgumentParser()
ap.add_argument('bake')
ap.add_argument('--age-min', type=float, default=100)
ap.add_argument('--field', default='hard')
args = ap.parse_args()

z = np.load(os.path.join(args.bake, 'evolution.npz'))
cell = float(z['cellMeters'])
h = z['height'].astype(np.float64)
age = z['surfaceAge']
hard = z['hard'].astype(np.float64)
cfg = json.load(open(os.path.join(args.bake, 'settings.json')))
he = cfg['geology']['hardErodibility']
fac = 1 - (1 - he) * hard
lf = np.log10(fac)
old = (h > 0) & (age >= args.age_min)
print(f'{args.bake}: cell {cell:.0f} m, old land (age >= {args.age_min:.0f} steps) {old.sum() * cell * cell / 1e6:.0f} km2')
q = np.quantile(fac[old], [0.05, 0.5, 0.95])
print(f'erodibility factor p5/p50/p95 {q[0]:.3f} / {q[1]:.3f} / {q[2]:.3f}: p5-p95 range {np.log10(q[2] / q[0]):.3f} decades '
      f'(full {np.log10(fac[old].max() / fac[old].min()):.2f})')

# spectrum on the largest box of old ground
ys, xs = np.nonzero(old)
dist = nd.distance_transform_edt(old)
cy, cx = np.unravel_index(np.argmax(dist), dist.shape)
r = int(dist[cy, cx] / np.sqrt(2))
n = 1 << int(np.log2(2 * r))
box = (slice(cy - n // 2, cy + n // 2), slice(cx - n // 2, cx + n // 2))
a = lf[box] - lf[box].mean()
win = np.outer(np.hanning(n), np.hanning(n))
P = np.abs(np.fft.fft2(a * win)) ** 2
k = np.hypot(*np.meshgrid(np.fft.fftfreq(n, cell), np.fft.fftfreq(n, cell)))
lam = np.where(k > 0, 1 / np.maximum(k, 1e-12), np.inf)
tot = P[k > 0].sum()
print(f'box {n * cell / 1000:.1f} km square at ({cx * cell / 1000:.1f}, {cy * cell / 1000:.1f}) km; std log10 factor {a.std():.4f}')
for lo, hi, name in [(0, 250, 'blocks <250 m'), (250, 1000, 'hillslopes 0.25-1 km'), (1000, 4000, 'valleys 1-4 km'), (4000, 1e9, 'sectors >4 km')]:
    s = P[(lam >= lo) & (lam < hi)].sum() / tot
    print(f'  {name:22s} {100 * s:5.1f}% of the variance (std {a.std() * np.sqrt(s):.4f})')

# along vs across slope
hs = nd.gaussian_filter(np.where(h > 0, h, 0), 1000 / cell)
gy, gx = np.gradient(hs)
gn = np.hypot(gy, gx) + 1e-12
uy, ux = gy / gn, gx / gn
m = old & (gn > 0.01 * cell) & (dist > 2200 / cell)
iy, ix = np.nonzero(m)
st = max(1, iy.size // 200000)
iy, ix = iy[st // 2::st], ix[st // 2::st]
print('semivariogram of log10 factor (along slope / across slope), and of a 500 m mean:')
lfs = nd.uniform_filter(lf, int(500 / cell) | 1)
for d in (500, 1000, 2000):
    out = []
    for f in (lf, lfs):
        row = []
        for vy, vx in ((uy, ux), (-ux, uy)):   # along (downslope), across (contour)
            py = np.clip(np.round(iy + vy[iy, ix] * d / cell).astype(int), 0, h.shape[0] - 1)
            px = np.clip(np.round(ix + vx[iy, ix] * d / cell).astype(int), 0, h.shape[1] - 1)
            ok = old[py, px]
            row.append(0.5 * np.mean((f[iy, ix][ok] - f[py, px][ok]) ** 2))
        out.append(row)
    print(f'  {d:5d} m: cells {out[0][0]:.2e} / {out[0][1]:.2e}   500 m mean {out[1][0]:.2e} / {out[1][1]:.2e}')
