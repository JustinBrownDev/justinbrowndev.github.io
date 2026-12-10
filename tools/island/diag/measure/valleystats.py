"""Valley statistics with their noise and their free choices (audit 2026-12-10; LABS 'Instruments checked').
valleyarea.py's crossings (depth = grey closing minus height, runs deeper than thr along the z contour), with:
  p90/p50 of depth, tail10 (mean of the top-10% depth residuals about the log area trend over the median: the
  giants; independent of n), scatter (p90/p10 of those residuals: blind to the top 10%, so blind to giants),
  spacing CV (realvalleys.crossings), each with a bootstrap 10-90% band.
usage: valleystats.py NAME|q-BAKE|PATH.npz ...           (bakes finer than 60 m are coarsened to 60 m, as the DEMs)
       valleystats.py --sweep NAME ...                  (the choices: half-window 750/1500 m, contour 250/600, thr 15/60)
Caveat (valleybench.py): the closing reads a valley wider than ~2 x half fully only if narrower: V valleys 0.8 at
900 m wide, 0.48 at 1.5 km; flat floors wider than ~1.2 km read 0. Deep valley sets are compressed most."""

import os, sys, json, numpy as np
from scipy import ndimage as nd
from skimage.measure import find_contours
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', '..')); sys.path.insert(0, HERE)
import hydro, realvalleys as rv
def areas(h, c, mask, z=400, thr=30, half=375):
    hz = np.where(np.isfinite(h), h, -50.); out = hz <= 0
    out[0, :] = out[-1, :] = out[:, 0] = out[:, -1] = True
    f, order = hydro.route(hz, out); recv, _ = hydro.receivers(f, out)
    A = hydro.accumulate(order, recv, np.full(hz.size, c * c)).reshape(hz.shape) / 1e6
    k = int(round(half / c)) * 2 + 1
    dep = nd.grey_closing(hz, size=(k, k)) - hz; Amax = nd.maximum_filter(A, 3)
    aa, dd = [], []
    for line in find_contours(hz, z):
        seg = np.hypot(*np.diff(line, axis=0).T) * c; s = np.r_[0, np.cumsum(seg)]
        if s[-1] < 2e3: continue
        t = np.arange(0, s[-1], c / 2); p = np.c_[np.interp(t, s, line[:, 0]), np.interp(t, s, line[:, 1])].T
        inm = nd.map_coordinates(mask.astype(float), p, order=0) > 0.5
        d = nd.map_coordinates(dep, p, order=1); a = nd.map_coordinates(Amax, p, order=0)
        lab, n = nd.label((d > thr) & inm)
        if n == 0: continue
        ix = np.arange(1, n + 1); aa += list(nd.maximum(a, lab, ix)); dd += list(nd.maximum(d, lab, ix))
    return np.array(aa), np.array(dd)
def stats(a, d, boot=400):
    la, ld = np.log(np.maximum(a, 1e-3)), np.log(d)
    def sc(ix):
        r = ld[ix] - np.polyval(np.polyfit(la[ix], ld[ix], 1), la[ix]); return np.exp(np.percentile(r, 90) - np.percentile(r, 10))
    rng = np.random.default_rng(1); n = len(a); bs = [sc(rng.integers(0, n, n)) for _ in range(boot)]
    r = ld - np.polyval(np.polyfit(la, ld, 1), la)
    giants = np.exp(np.sort(r)[-3:].mean() - np.median(r))
    return sc(np.arange(n)), np.percentile(bs, [10, 90]), np.percentile(d, 90) / np.median(d), giants
def load(nm):
    if nm.startswith('q-'):
        d = np.load(os.path.join(rv.E, nm, "evolution.npz")); h = d['height'].astype(float); c = float(d['cellMeters'])
        return h, c, rv.oldmask(d['surfaceAge'], h, c)
    if nm.endswith('.npz'):
        d = np.load(nm); h = d['height'].astype(float); return h, float(d['cell']), h > 20
    h = rv.coarsen(np.load(f"{rv.D}/{nm}.npy").astype(float), 2); c = 2 * json.load(open(f"{rv.D}/{nm}.json"))['res']
    return h, c, rv.realmask(nm.split('.')[0], h)
def tail(a, d):
    la, ld = np.log(a), np.log(d); r = ld - np.polyval(np.polyfit(la, ld, 1), la)
    return np.exp(r[r >= np.percentile(r, 90)].mean() - np.median(r))
def band(f, a, d, B=400):
    rng = np.random.default_rng(2); n = len(a)
    v = [f(a[i], d[i]) for i in (rng.integers(0, n, n) for _ in range(B))]
    return f(a, d), np.percentile(v, 10), np.percentile(v, 90)
pp = lambda a, d: np.percentile(d, 90) / np.median(d)
def coarsen2(h, m):
    return rv.coarsen(h, 2), rv.coarsen(m.astype(float), 2) > 0.5

if __name__ == '__main__':
    args = sys.argv[1:]
    if args and args[0] == '--sweep':
        variants = [('base', {}), ('half 750', {'half': 750}), ('half 1500', {'half': 1500}), ('z 250', {'z': 250}),
                    ('z 600', {'z': 600}), ('thr 15', {'thr': 15}), ('thr 60', {'thr': 60})]
        for nm in args[1:]:
            h, c, m = load(nm)
            for vn, kw in variants:
                a, d = areas(h, c, m, **kw)
                if len(a) < 6:
                    print(f'{nm:14s} {vn:10s} n={len(a)}'); continue
                s, b, p9, _ = stats(a, d); t = band(tail, a, d)
                print(f'{os.path.basename(nm)[:14]:14s} {vn:10s} n={len(a):4d} scatter x{s:4.2f} [{b[0]:.2f}-{b[1]:.2f}] p90/p50 {p9:4.2f} tail10 x{t[0]:4.2f} depth p50 {np.median(d):4.0f}', flush=True)
        sys.exit()
    for nm in args:
        h, c, m = load(nm)
        if nm.startswith('q-') and c < 60:
            h, m = coarsen2(h, m); c *= 2
        a, d = areas(h, c, m)
        p = band(pp, a, d); t = band(tail, a, d)
        k = rv.crossings(h, c, m, 400)
        print(f'{nm:12s} {c:3.0f} m n={len(a):3d} | depth p50 {np.median(d):4.0f} | p90/p50 {p[0]:4.2f} [{p[1]:.2f}-{p[2]:.2f}] | tail10 x{t[0]:4.2f} [{t[1]:.2f}-{t[2]:.2f}] | spacing CV {k[1]:.2f}', flush=True)
