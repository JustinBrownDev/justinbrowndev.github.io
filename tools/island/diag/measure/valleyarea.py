"""Why the bakes' valleys are all alike: at each valley's crossing of a contour (realvalleys.py's runs deeper
than 30 m), its drainage area (single flow on the filled ground) and depth. Heavy-tailed areas on real islands
and even ones in a bake = the network never consolidates (no capture); like areas but unlike depths = the
erosion law. Prints area p50/p90 and p90/p50, depth p90/p50, the slope of log depth on log area, and the
scatter: p90/p10 of depth about its area's trend (valleys of one size differing in depth).
usage: valleyarea.py NAME [...]   real DEMs ($ISLAND_DEM, at 60 m)
       valleyarea.py bake BAKE [...]   ($ISLAND_WORK/exp/BAKE/evolution.npz, old ground >= 100 kyr)
       valleyarea.py lab PATH.npz [...]   (a lab's height + cell, e.g. lab-erosion.npz; land above 20 m)"""
import json, os, sys
import numpy as np
from scipy import ndimage as nd
from skimage.measure import find_contours
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hydro  # noqa: E402
import realvalleys as rv  # noqa: E402


def areas(h, c, mask, z=400, thr=30):
    hz = np.where(np.isfinite(h), h, -50.)
    out = hz <= 0
    out[0, :] = out[-1, :] = out[:, 0] = out[:, -1] = True
    f, order = hydro.route(hz, out)
    recv, _ = hydro.receivers(f, out)
    A = hydro.accumulate(order, recv, np.full(hz.size, c * c)).reshape(hz.shape) / 1e6
    k = int(round(375 / c)) * 2 + 1
    dep = nd.grey_closing(hz, size=(k, k)) - hz
    Amax = nd.maximum_filter(A, 3)
    aa, dd, pp = [], [], []
    for line in find_contours(hz, z):
        seg = np.hypot(*np.diff(line, axis=0).T) * c
        s = np.r_[0, np.cumsum(seg)]
        if s[-1] < 2e3:
            continue
        t = np.arange(0, s[-1], c / 2)
        p = np.c_[np.interp(t, s, line[:, 0]), np.interp(t, s, line[:, 1])].T
        inm = nd.map_coordinates(mask.astype(float), p, order=0) > 0.5
        d = nd.map_coordinates(dep, p, order=1)
        a = nd.map_coordinates(Amax, p, order=0)
        lab, n = nd.label((d > thr) & inm)
        if n == 0:
            continue
        ix = np.arange(1, n + 1)
        aa += list(nd.maximum(a, lab, ix))
        dd += list(nd.maximum(d, lab, ix))
        pp += [p[:, j] for j in nd.maximum_position(d, lab, ix)]
    return np.array(aa), np.array(dd), np.array(pp).reshape(-1, 2)


WIND = {'tahiti': 100, 'reunion': 120}   # the trades' source, deg (Hawai'i 60); bakes and labs: island.json's windFromDegrees


def side(h, c, wfrom):
    """W / L / x per cell: the slope's facing at 3 km within 60 deg of the wind's source (realcover.side)."""
    hs = nd.gaussian_filter(np.nan_to_num(h), 3000 / c); gy, gx = np.gradient(hs)
    az = np.degrees(np.arctan2(-gx, gy)) % 360
    dd = lambda a: np.abs((az - a + 180) % 360 - 180)
    return np.where(dd(wfrom) < 60, 'W', np.where(dd((wfrom + 180) % 360) < 60, 'L', 'x'))


if __name__ == '__main__':
    args = sys.argv[1:]
    mode = args[0] if args and args[0] in ('bake', 'lab') else 'real'
    names = args[1:] if mode != 'real' else args
    print('name            n   area km2 p50/p90 (p90/p50, max/p50) | depth p90/p50 | d log depth / d log area (r), scatter (p90/p10 of depth about its area trend)')
    for nm in names:
        if mode == 'bake':
            d = np.load(os.path.join(rv.E, nm, 'evolution.npz'))
            h = d['height'].astype(float); c = float(d['cellMeters']); m = rv.oldmask(d['surfaceAge'], h, c)
        elif mode == 'lab':
            d = np.load(nm); h = d['height'].astype(float); c = float(d['cell']); m = h > 20
        else:
            h = rv.coarsen(np.load(f'{rv.D}/{nm}.npy').astype(float), 2); c = 2 * json.load(open(f'{rv.D}/{nm}.json'))['res']
            m = rv.realmask(nm.split('.')[0], h)
        for z in (400,):
            a, dp, pos = areas(h, c, m, z)
            if len(a) < 5:
                print(f'{nm:15s} too few'); continue
            la, ld = np.log(np.maximum(a, 1e-3)), np.log(dp)
            b = np.polyfit(la, ld, 1)[0]; r = np.corrcoef(la, ld)[0, 1]
            fit = np.polyfit(la, ld, 1); res = ld - np.polyval(fit, la)   # depth about its area's trend: the per-valley scatter
            sc = np.exp(np.percentile(res, 90) - np.percentile(res, 10))
            p50, p90 = np.percentile(a, [50, 90]); q50, q90 = np.percentile(dp, [50, 90])
            wf = WIND.get(os.path.basename(nm).split('.')[0], 60) if mode == 'real' else json.load(open(os.path.join(os.path.dirname(rv.__file__), '..', '..', 'island.json')))['windFromDegrees']
            if mode == 'bake':
                wf = json.load(open(os.path.join(rv.E, nm, 'settings.json'))).get('windFromDegrees', wf)
            sd = side(h, c, wf)[pos[:, 0].astype(int), pos[:, 1].astype(int)]
            bys = ' '.join(f'{k} n={np.sum(sd == k)} {np.median(dp[sd == k]):.0f}/{np.percentile(dp[sd == k], 90):.0f}' if np.sum(sd == k) > 2 else f'{k} n={np.sum(sd == k)}' for k in 'WLx')
            print(f'{os.path.basename(nm):15s} {len(a):4d} {p50:6.2f}/{p90:6.2f} ({p90 / p50:5.1f}, {a.max() / p50:6.0f}) | {q90 / q50:4.2f} | {b:5.2f} ({r:4.2f}) scatter x{sc:4.2f} | depth p50/p90 by side: {bys}')
