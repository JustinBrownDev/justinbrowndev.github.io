"""Valleys as drainages, depth rim to floor (measures fix pass, items 1-2, 2026-12-10; LABS 'Instruments fixed').

A valley is a channel: a D8 flow line on the filled ground whose drainage area is at least `amin` km2 where it
crosses the contour z (the cell at or above z whose receiver is below it: on the filled ground that happens once
per flow line). Its depth is read on the cross-section through that cell, perpendicular to the channel's own
direction (its trace `trace` m up and down the line): the floor is the lowest ground within 1.5 cells of the
channel; walking out each side, the rim is the highest ground passed before the walk
  - leaves the mask (or the land),
  - reaches another channel of comparable size (area >= max(amin, frac x own)) after coming down >= `climb` m
    from a crest (the interfluve between them is crossed),
  - or comes back down below half of the height climbed (another trough, its channel too small to be counted),
  - or reaches `reach` m.
depth = the lower rim - floor (what water would fill to before spilling: the closing's depth in the narrow limit);
width = the cross-section's width at half that depth. A channel counts as a valley if its depth >= dmin.
No window: a valley 3 km wide reads like one 300 m wide (valleybench2.py).

usage: valleydepth.py NAME|q-BAKE|PATH.npz ...            the four defect metrics with bootstrap bands (60 m)
       valleydepth.py --sweep NAME ...                   n and metrics over amin, dmin, reach, frac, climb
       valleydepth.py [--native] [--z SHARE] NAME ...    --native: DEMs and bakes at their own 30 m;
                                                         --z: the contour at SHARE x the edifice's summit (item 3)"""

import os, sys, json, numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from skimage.measure import find_contours
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', '..')); sys.path.insert(0, HERE)
import hydro, realvalleys as rv  # noqa: E402

DEFAULTS = dict(amin=0.3, dmin=20., reach=3000., frac=0.3, climb=10., trace=300.)


def network(h, c):
    """Filled ground, receivers, drainage area (km2) and each cell's main donor (its largest upstream neighbour)."""
    hz = np.where(np.isfinite(h), h, -50.)
    out = hz <= 0
    out[0, :] = out[-1, :] = out[:, 0] = out[:, -1] = True
    f, order = hydro.route(hz, out)
    recv, _ = hydro.receivers(f, out)
    A = hydro.accumulate(order, recv, np.full(hz.size, c * c)) / 1e6
    don = -np.ones(hz.size, np.int64)
    i = np.flatnonzero(recv >= 0)
    o = i[np.lexsort((A[i], recv[i]))]                     # grouped by receiver, largest area last
    last = np.r_[recv[o][1:] != recv[o][:-1], True]
    don[recv[o][last]] = o[last]
    return dict(h=hz, f=f, recv=recv, A=A, don=don, c=float(c))


def _end(net, i, n, nxt):
    for _ in range(n):
        j = nxt[i]
        if j < 0:
            break
        i = j
    return i


def measure(h, c, mask, z=400., net=None, **kw):
    """-> dict of arrays per valley: area km2, depth, width m, floor, rimL/rimR, pos (row, col), and 'chan' (all
    crossing channels before the depth cut, for the record)."""
    p = {**DEFAULTS, **kw}
    net = net or network(h, c)
    H, W = net['h'].shape; f, recv, A, hz = net['f'].ravel(), net['recv'], net['A'], net['h']
    mk = mask.ravel()
    i = np.flatnonzero((A >= p['amin']) & (f >= z) & mk & (recv >= 0))
    i = i[f[recv[i]] < z]
    chan = (A >= p['amin']).reshape(H, W)
    Ach = nd.maximum_filter(np.where(chan, A.reshape(H, W), 0.), 3)   # 8-connected lines can slip between samples
    step = c / 2; s = np.arange(step, p['reach'] + step / 2, step); nt = max(2, int(round(p['trace'] / c)))
    m_f = mask.astype(float) * (hz > 20)
    rows = []
    for k in i:
        up, dn = _end(net, k, nt, net['don']), _end(net, k, nt, recv)
        t = np.array([dn // W - up // W, dn % W - up % W], float)
        if not t.any():
            continue
        t /= np.hypot(*t); q = np.array([-t[1], t[0]])
        y0, x0 = k // W, k % W
        prof = np.r_[-s[::-1], 0., s] / c
        P = np.array([y0 + prof * q[0], x0 + prof * q[1]])
        hs = nd.map_coordinates(hz, P, order=1, mode='nearest')
        ms = nd.map_coordinates(m_f, P, order=0, mode='constant', cval=0.) > 0.5
        As = nd.map_coordinates(Ach, P, order=0, mode='constant', cval=0.)
        mid = len(s); floor = hz[y0, x0]                  # the channel cell itself (a neighbour may be another valley)
        rim = []; wid = []
        big = max(p['amin'], p['frac'] * A[k])
        for side in (1, -1):
            hh, mm, aa = hs[mid::side][1:], ms[mid::side][1:], As[mid::side][1:]
            run = floor; peak = floor; stop = len(hh)
            for j in range(len(hh)):
                if not mm[j]:
                    stop = j; break
                if (j + 1) * step > 2 * c and aa[j] >= big and run - hh[j] >= p['climb']:
                    stop = j; break
                if run - floor > 2 * p['climb'] and hh[j] < floor + 0.5 * (run - floor):
                    stop = j; break
                run = max(run, hh[j])
            rim.append(run); wid.append((hh[:stop], s[:stop]))
        d = min(rim) - floor
        half = floor + 0.5 * d
        ws = []
        for hh, ss in wid:
            j = np.flatnonzero(hh >= half)
            ws.append(ss[j[0]] if len(j) else (ss[-1] if len(ss) else 0.))
        rows.append((A[k], d, ws[0] + ws[1], floor, rim[0], rim[1], y0, x0, q[0], q[1], ws[0], ws[1]))
    r = np.array(rows).reshape(-1, 12)
    keep = r[:, 1] >= p['dmin']
    # a channel crossing the contour on a bigger valley's wall, inside its half-depth width, drains into it: one valley
    for k in np.argsort(-r[:, 0]):
        if not keep[k]:
            continue
        dy, dx = r[:, 6] - r[k, 6], r[:, 7] - r[k, 7]
        across = (dy * r[k, 8] + dx * r[k, 9]) * c; along = np.abs(dy * r[k, 9] - dx * r[k, 8]) * c
        half = np.where(across >= 0, r[k, 10], r[k, 11]) + c
        inside = (np.abs(across) <= half) & (along <= np.maximum(3 * c, half)) & (r[:, 0] < r[k, 0])
        keep &= ~inside
    out = dict(chan=r, area=r[keep, 0], depth=r[keep, 1], width=r[keep, 2], floor=r[keep, 3], rimL=r[keep, 4],
               rimR=r[keep, 5], pos=r[keep, 6:8])
    out['gaps'], out['L'] = gaps(net['f'], c, mask, z, out['pos'])
    out['per10km'] = len(out['area']) / (out['L'] / 1e4) if out['L'] > 5e3 else np.nan
    return out


def gaps(f, c, mask, z, pos):
    """Spacing between consecutive valleys (in their order along the traced contour, only where the line stays in the
    mask between them), measured across the edifice's regional slope (its ground smoothed over 3 km)."""
    pts, lid, tt = [], [], []
    lines = [ln for ln in find_contours(f, z) if len(ln) > 3]
    for n, line in enumerate(lines):
        seg = np.hypot(*np.diff(line, axis=0).T) * c; sc = np.r_[0, np.cumsum(seg)]
        if sc[-1] < 2e3:
            continue
        t = np.arange(0, sc[-1], c / 2)
        pp = np.c_[np.interp(t, sc, line[:, 0]), np.interp(t, sc, line[:, 1])]
        pts.append(pp); lid.append(np.full(len(t), n)); tt.append(t)
    if not pts:
        return np.array([]), 0.
    pts, lid, tt = np.vstack(pts), np.concatenate(lid), np.concatenate(tt)
    inm = nd.map_coordinates(mask.astype(float), pts.T, order=0) > 0.5
    L = inm.sum() * c / 2                                   # contour length in the mask, m
    if len(pos) < 2:
        return np.array([]), L
    dist, j = cKDTree(pts).query(pos)
    ok = np.flatnonzero(dist < 3)
    fs = nd.gaussian_filter(np.maximum(f, 0.), 3000. / c); gy, gx = np.gradient(fs)   # the edifice's regional slope
    g = []
    for n in np.unique(lid[j[ok]]):
        mine = ok[lid[j[ok]] == n]; mine = mine[np.argsort(tt[j[mine]])]
        on = lid == n
        for u, v in zip(mine[:-1], mine[1:]):
            a, b = tt[j[u]], tt[j[v]]
            if b > a and inm[on & (tt >= a) & (tt <= b)].all():
                # across the regional slope: along the line a deep valley's indentation would count into its gaps,
                # and straight between them its crossing kilometres upstream of its neighbours' would
                mid = np.round((pos[u] + pos[v]) / 2).astype(int); gr = np.array([gy[mid[0], mid[1]], gx[mid[0], mid[1]]])
                tdir = np.array([-gr[1], gr[0]]) / (np.hypot(*gr) + 1e-12)
                g.append(abs(np.dot(pos[v] - pos[u], tdir)) * c)
    return np.array(g), L


# ---- statistics (as valleystats.py, on the new valleys) ----
def tail(a, d):
    la, ld = np.log(a), np.log(d); r = ld - np.polyval(np.polyfit(la, ld, 1), la)
    return np.exp(r[r >= np.percentile(r, 90)].mean() - np.median(r))
pp = lambda a, d: np.percentile(d, 90) / np.median(d)
def scatter(a, d):
    la, ld = np.log(a), np.log(d); r = ld - np.polyval(np.polyfit(la, ld, 1), la)
    return np.exp(np.percentile(r, 90) - np.percentile(r, 10))
def band(fn, a, d, B=400):
    rng = np.random.default_rng(2); n = len(a)
    v = [fn(a[i], d[i]) for i in (rng.integers(0, n, n) for _ in range(B))]
    return fn(a, d), np.percentile(v, 10), np.percentile(v, 90)
def cvband(g, B=400):
    if len(g) < 4:
        return np.nan, np.nan, np.nan
    rng = np.random.default_rng(3); cv = lambda x: x.std() / x.mean()
    v = [cv(g[rng.integers(0, len(g), len(g))]) for _ in range(B)]
    return cv(g), np.percentile(v, 10), np.percentile(v, 90)


SUMMIT = {}   # the edifice's own summit, m (item 3): real ones measured on the DEM inside the mask; see summit()


def summit(h, mask):
    """The edifice's summit: the highest ground inside the mask's own connected land, (smoothed over 3 cells)."""
    return float(np.nanmax(np.where(mask, nd.uniform_filter(np.nan_to_num(h), 3), -1)))


def load(nm, at60=True):
    """Real DEMs at 60 m (at60 False: native 30 m), bakes coarsened to 60 m (at60 False: their own 30 m), labs as are."""
    if nm.startswith('q-'):
        d = np.load(os.path.join(rv.E, nm, 'evolution.npz')); h = d['height'].astype(float); c = float(d['cellMeters'])
        m = rv.oldmask(d['surfaceAge'], h, c)
        if at60 and c < 60:
            h, m = rv.coarsen(h, 2), rv.coarsen(m.astype(float), 2) > 0.5; c *= 2
        return h, c, m
    if nm.endswith('.npz'):
        d = np.load(nm); h = d['height'].astype(float); return h, float(d['cell']), h > 20
    f = 2 if at60 else 1
    h = rv.coarsen(np.load(f'{rv.D}/{nm}.npy').astype(float), f); c = f * json.load(open(f'{rv.D}/{nm}.json'))['res']
    return h, c, rv.realmask(nm.split('.')[0], h)


def line(nm, v, extra=''):
    a, d = v['area'], v['depth']
    if len(a) < 6:
        return f'{os.path.basename(nm)[:14]:14s} n={len(a)} too few {extra}'
    P, T, S, C = band(pp, a, d), band(tail, a, d), band(scatter, a, d), cvband(v['gaps'])
    return (f'{os.path.basename(nm)[:14]:14s} {extra}n={len(a):4d} ({v["per10km"]:4.1f}/10 km) | depth p50 {np.median(d):4.0f} p90 {np.percentile(d, 90):4.0f} | '
            f'p90/p50 {P[0]:4.2f} [{P[1]:.2f}-{P[2]:.2f}] | tail10 x{T[0]:4.2f} [{T[1]:.2f}-{T[2]:.2f}] | '
            f'spacing CV {C[0]:4.2f} [{C[1]:.2f}-{C[2]:.2f}] | scatter x{S[0]:4.2f} | width p50 {np.median(v["width"]):4.0f}')


if __name__ == '__main__':
    args = sys.argv[1:]
    if args and args[0] == '--sweep':
        var = [('base', {}), ('amin 0.1', {'amin': 0.1}), ('amin 1', {'amin': 1.0}), ('dmin 10', {'dmin': 10.}),
               ('dmin 40', {'dmin': 40.}), ('reach 1k', {'reach': 1000.}), ('reach 3k', {'reach': 3000.}),
               ('frac 0.1', {'frac': 0.1}), ('frac 1', {'frac': 1.0}), ('climb 5', {'climb': 5.}), ('climb 25', {'climb': 25.})]
        for nm in args[1:]:
            h, c, m = load(nm); net = network(h, c)
            for vn, kw in var:
                print(line(nm, measure(h, c, m, 400., net=net, **kw), f'{vn:9s} '), flush=True)
        sys.exit()
    share = None; at60 = True
    if args and args[0] == '--native':
        at60 = False; args = args[1:]
    if args and args[0] == '--z':
        share = float(args[1]); args = args[2:]
    for nm in args:
        h, c, m = load(nm, at60)
        z = 400. if share is None else share * summit(h, m)
        print(line(nm, measure(h, c, m, z), f'{c:3.0f} m z {z:4.0f} '), flush=True)
