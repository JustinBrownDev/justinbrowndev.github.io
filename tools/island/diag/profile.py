"""Profile a 2D bake's relief: the numbers and a picture to judge its mountains by.

  python diag/profile.py BAKE [BAKE ...] [--png out.png]

For each bake (a dir with evolution.npz): land area, top, land above
1/2/3 km, slope percentiles (all land, above 1 km), the map edge's
clearance, the highest point in each third north to south, and the
hypsometry. The png: the shaded map with the long profile's line, the
long profile (the ridge's crest: the highest cell across each row) and
a cross-section through the summit, every bake on the same axes. Reads
only; writes nothing but the png. Real islands for scale are printed
beside it (summit m, length km).
"""
import argparse, os, sys
import numpy as np

REAL = [('Reunion', 3070, 63), ('Tenerife', 3715, 80), ('Fogo', 2829, 26),
        ('Pico', 2351, 46), ('Maui (Haleakala)', 3055, 77), ('Hawaii (Mauna Kea)', 4207, 150)]


def load(b):
    d = np.load(os.path.join(b, 'evolution.npz'))
    return d['height'].astype(np.float64), float(d['cellMeters'])


def stats(name, h, c):
    gy, gx = np.gradient(h, c)
    sl = np.degrees(np.arctan(np.hypot(gy, gx)))
    land = h > 0
    H, W = h.shape
    ys, xs = np.nonzero(land)
    a = lambda m: round(m.sum() * c * c / 1e6)
    print(f'== {name}  ({W}x{H} cells of {c:g} m)')
    print(f'  land {a(land)} km2, top {h.max():.0f} m, above 1/2/3 km: {a(h > 1000)}/{a(h > 2000)}/{a(h > 3000)} km2')
    print(f'  slope on land p50/p90 {np.percentile(sl[land], [50, 90]).round(1)} deg;'
          + (f' above 1 km p50/p90 {np.percentile(sl[h > 1000], [50, 90]).round(1)}' if (h > 1000).any() else ''))
    print(f'  land extent {(xs.max() - xs.min()) * c / 1e3:.1f} x {(ys.max() - ys.min()) * c / 1e3:.1f} km;'
          f' edge clearance W/E/N/S {xs.min() * c / 1e3:.1f}/{(W - 1 - xs.max()) * c / 1e3:.1f}/'
          f'{ys.min() * c / 1e3:.1f}/{(H - 1 - ys.max()) * c / 1e3:.1f} km')
    print('  top by third N/mid/S', [round(h[int(H * p):int(H * q)].max()) for p, q in ((0, 1 / 3), (1 / 3, 2 / 3), (2 / 3, 1))])
    q = np.percentile(h[land], [10, 25, 50, 75, 90, 99]).round()
    print(f'  land height p10/25/50/75/90/99 {q}')
    print(f'  sea floor at the edge (median) {np.median(np.concatenate([h[0], h[-1], h[:, 0], h[:, -1]])):.0f} m')
    return sl


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('bakes', nargs='+')
    ap.add_argument('--png', default=None)
    a = ap.parse_args()
    data = []
    for b in a.bakes:
        h, c = load(b)
        stats(os.path.basename(b.rstrip('/\\')), h, c)
        data.append((os.path.basename(b.rstrip('/\\')), h, c))
    print('  real islands (summit m, length km):', ', '.join(f'{n} {t}/{L}' for n, t, L in REAL))
    if not a.png:
        return
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.colors import LightSource
    n = len(data)
    fig, ax = plt.subplots(2, n + 1, figsize=(5 * (n + 1), 9), squeeze=False)
    for i, (name, h, c) in enumerate(data):
        H, W = h.shape
        ext = (0, W * c / 1e3, H * c / 1e3, 0)
        ls = LightSource(315, 35)
        rgb = ls.shade(np.clip(h, -4000, 4500), plt.cm.terrain, vmin=-4000, vmax=4500, vert_exag=2, dx=c, dy=c)
        ax[0, i].imshow(rgb, extent=ext)
        ax[0, i].contour(np.arange(W) * c / 1e3, np.arange(H) * c / 1e3, h, [0], colors='k', linewidths=0.6)
        ty, tx = np.unravel_index(np.argmax(h), h.shape)
        ax[0, i].axhline(ty * c / 1e3, color='r', lw=0.6)
        ax[0, i].set_title(f'{name}: top {h.max():.0f} m')
        ax[0, i].set_xlabel('km')
        crest = h.max(1)
        ax[0, n].plot(np.arange(H) * c / 1e3, crest, label=name)
        ax[1, n].plot((np.arange(W) - tx) * c / 1e3, h[ty], label=name)
        land = h > 0
        hs = np.sort(h[land])[::-1]
        ax[1, i].plot(np.arange(hs.size) * c * c / 1e6, hs)
        ax[1, i].set_title(f'{name}: hypsometry')
        ax[1, i].set_xlabel('km2 above'); ax[1, i].set_ylabel('m')
        ax[1, i].grid(alpha=0.3)
    for t, L in [(t, L) for _, t, L in REAL]:
        ax[0, n].axhline(t, color='0.8', lw=0.5)
    ax[0, n].axhline(0, color='b', lw=0.5)
    ax[0, n].set_title('long profile: highest cell of each row (N to S); grey: real summits')
    ax[0, n].set_xlabel('km from north edge'); ax[0, n].legend()
    ax[1, n].axhline(0, color='b', lw=0.5)
    ax[1, n].set_title('cross-section W-E through the summit')
    ax[1, n].set_xlabel('km from summit'); ax[1, n].legend()
    for r in (0, 1):
        ax[r, n].grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(a.png, dpi=90)
    print('wrote', a.png)


if __name__ == '__main__':
    sys.exit(main())
