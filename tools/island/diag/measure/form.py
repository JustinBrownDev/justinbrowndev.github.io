"""The island's general form: is it peaks standing over low ground, or one dome?

  python diag/measure/form.py [--map] LAB.npz ... [q-NAME ...]     (npz with height, cell; bakes by name; --map: the island as text)

  low: share of the land under 300 m and under a fifth of the top (lowland against the peaks)
  hyps: land height p25/p50/p75 over the top (a cone 0.13/0.29/0.50; a dome more, peaks over plains less)
  peaks: summits standing > 300 m above every saddle to higher ground (their prominence), highest first
  sea view: mean over the coast's land (under 100 m) of the highest ground within 15 km (what stands over the shore)
"""
import os, sys
import numpy as np
from scipy import ndimage as nd

E = os.path.join(os.environ.get('ISLAND_WORK', 'work'), 'exp')


def load(nm):
    if nm.startswith('q-'):
        d = np.load(os.path.join(E, nm, 'evolution.npz')); h = d['height'].astype(float); c = float(d['cellMeters'])
    else:
        d = np.load(nm); h = d['height'].astype(float); c = float(d['cell'])
    f = max(1, int(round(240 / c)))
    H, W = h.shape[0] // f * f, h.shape[1] // f * f
    return h[:H, :W].reshape(H // f, f, W // f, f).mean((1, 3)), c * f


def prominences(h, minp=300.0):
    """Peaks by prominence: lower the water from the top; a peak's key saddle is the level at which its island joins a higher one."""
    pk = (h == nd.maximum_filter(h, size=9)) & (h > minp)
    ys, xs = np.nonzero(pk)
    order = np.argsort(-h[ys, xs])
    out = []
    levels = np.arange(h.max(), 0, -25.0)
    for j, i in enumerate(order):
        y, x = ys[i], xs[i]
        if j == 0:
            out.append((h[y, x], h[y, x])); continue
        for L in levels[levels < h[y, x]]:
            lab, _ = nd.label(h >= L)
            if h[lab == lab[y, x]].max() > h[y, x] + 1e-6:
                if h[y, x] - L >= minp:
                    out.append((h[y, x], h[y, x] - L))
                break
    return out


def ascii_map(h, c, km=2.0):
    """The island as text, km per character across (half as many rows: characters are tall):
    ' ' sea, '.' under 100 m, ':' under 300, '-' under 600, '=' under 1000, 'o' under 1500, 'O' under 2000, '0' under 3000, '#' above."""
    f = max(1, int(round(km * 1000 / c)))
    H, W = h.shape[0] // (2 * f) * 2 * f, h.shape[1] // f * f
    a = h[:H, :W].reshape(H // (2 * f), 2 * f, W // f, f).mean((1, 3))
    lv = np.array([0, 100, 300, 600, 1000, 1500, 2000, 3000])
    ch = np.array(list(' .:-=oO0#'))
    rows = [''.join(ch[np.searchsorted(lv, r, side='right')]) for r in a]
    while rows and not rows[0].strip():
        rows.pop(0)
    while rows and not rows[-1].strip():
        rows.pop()
    return chr(10).join(r.rstrip() for r in rows)


if __name__ == '__main__':
    maps = '--map' in sys.argv
    for nm in [a for a in sys.argv[1:] if a != '--map']:
        h, c = load(nm)
        land = h > 0
        top = h.max()
        q = np.percentile(h[land], [25, 50, 75]) / top
        pr = prominences(np.where(land, h, 0.0))
        k = int(15000 / c)
        mx = nd.maximum_filter(h, footprint=np.hypot(*np.mgrid[-k:k + 1, -k:k + 1]) <= k)
        coast = land & (h < 100)
        tag = os.path.basename(os.path.dirname(nm)) if nm.endswith('.npz') else nm
        print(f'{tag:22s} land {land.sum() * c * c / 1e6:5.0f} km2 top {top:5.0f} m | low: under 300 m {(h[land] < 300).mean():4.0%}, under top/5 {(h[land] < top / 5).mean():4.0%} | hyps {q[0]:.2f}/{q[1]:.2f}/{q[2]:.2f} | '
              f'sea view {mx[coast].mean():5.0f} m | peaks ' + ', '.join(f'{a:.0f} ({p:.0f})' for a, p in pr[:8]))
        if maps:
            print(ascii_map(h, c))
