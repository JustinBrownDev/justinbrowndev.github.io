"""Ground truth for valleydepth.py (the drainage valleys, rim-to-floor depth), as valleybench.py was for the closing:
A straight V/U valleys of known depth and top width on a 0.15 plane, read at their crossing of the mid contour;
B bare cone and concave shield (should read no valleys); C the cone of designed valleys (valleybench_cone.cone):
read/true depth and the recovered p90/p50, tail10 and spacing CV against the designed ones.
usage: valleybench2.py [A] [B] [C]"""
import sys, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', '..')); sys.path.insert(0, HERE)
import valleydepth as vd  # noqa: E402

parts = sys.argv[1:] or ['A', 'B', 'C']


def straight(c, D, W, shape, slope=0.15):
    n = int(12000 / c); y, x = (np.mgrid[0:n, 0:n] + 0.5) * c
    z = 2000 - slope * y; d = np.abs(x - 6000.0)
    cut = D * np.clip(1 - d / (W / 2), 0, 1) if shape == 'V' else D * np.clip((W / 2 - d) / (W / 4), 0, 1)
    return z - cut


if 'A' in parts:
    for c in (30, 60, 120):
        for shape in ('V', 'U'):
            rows = []
            for W in (200, 300, 600, 900, 1500, 2500, 3000):
                cells = []
                for D in (50, 200, 600):
                    h = straight(c, D, W, shape); m = np.ones_like(h, bool)
                    v = vd.measure(h, c, m, 1100., dmin=0.)
                    x = v['pos'][:, 1] * c + c / 2
                    j = np.flatnonzero(np.abs(x - 6000) <= W / 2 + c)
                    Dg = (2000 - 0.15 * ((np.arange(h.shape[0]) + 0.5) * c))[:, None] - h   # the cut the grid holds
                    cells.append(f'{v["depth"][j[np.argmin(np.abs(x[j] - 6000))]] / Dg.max():4.2f}' if len(j) else ' -- ')
                rows.append(' '.join(cells))
            print(f'{c:4d} m {shape}: read/(cut on the grid) D 50/200/600 at W 200|300|600|900|1500|2500|3000: ' + ' | '.join(rows), flush=True)

if 'B' in parts:
    for c in (30, 60, 120):
        n = int(40000 / c); y, x = (np.mgrid[0:n, 0:n] + 0.5) * c; r = np.hypot(y - 20000, x - 20000)
        for name, h in (('straight cone', 2500 - 0.125 * r), ('concave shield', 2500 * np.exp(-r / 8000.0))):
            m = h > 20
            v = vd.measure(h, c, m, 400., dmin=0.)
            ch = v['chan']
            print(f'  {c:4d} m {name:15s}: channels crossing 400 m {len(ch)}, depth p50/p99/max '
                  f'{np.percentile(ch[:, 1], 50) if len(ch) else 0:5.1f}/{np.percentile(ch[:, 1], 99) if len(ch) else 0:5.1f}/{ch[:, 1].max() if len(ch) else 0:5.1f} m; '
                  f'valleys (>= 20 m) {np.sum(ch[:, 1] >= 20) if len(ch) else 0}', flush=True)

def arc_truth(h, c, azv, yy, xx, fl):
    from scipy import ndimage as nd
    az = np.sort(azv); out = []
    for a, rr, f0 in zip(np.arctan2(yy, xx), np.hypot(yy, xx), fl):
        i = np.argmin(np.abs((az - a + np.pi) % (2 * np.pi) - np.pi)); rims = []
        for sd in (1, -1):
            da = ((az[(i + sd) % len(az)] - a) + np.pi) % (2 * np.pi) - np.pi; t = np.linspace(0, da, 200)
            rims.append(nd.map_coordinates(h, [(rr * np.sin(a + t) + 22000) / c - 0.5, (rr * np.cos(a + t) + 22000) / c - 0.5], order=1).max())
        out.append(min(rims) - f0)
    return np.array(out)


if 'C' in parts:
    import valleybench_cone as vc   # noqa: E402  (its module body runs its own table; guarded below)

if 'C' in parts:
    for true in (2.0, 4.0):
        for dscale in (1.0, 3.0):
            for c in (30, 60, 120):
                h, azv, D = vc.cone(c, true=true, dscale=dscale)
                m = h > 20
                v = vd.measure(h, float(c), m, 400.)
                yy = (v['pos'][:, 0] + 0.5) * c - 22000; xx = (v['pos'][:, 1] + 0.5) * c - 22000
                k = np.argmin(np.abs((np.arctan2(yy, xx)[:, None] - azv[None] + np.pi) % (2 * np.pi) - np.pi), axis=1)
                yi, xi = v['pos'][:, 0].astype(int), v['pos'][:, 1].astype(int)
                # truth: the lower of the two interfluves along the arc to the neighbouring designed valleys, minus the
                # floor (deep valleys 35 deg walled overlap their neighbours: 22-29% of the deep set's interfluves stand
                # below the cone, so the designed cut overstates their relief)
                Dt = arc_truth(h, c, azv, yy, xx, h[yi, xi])
                rd = v['depth'] / Dt
                # designed spacing along the 400 m contour (radius r400): gaps between the designed azimuths
                r400 = 20000 * (1 - 400 / 2500); af = np.sort(azv[np.unique(k)]); g = 2 * r400 * np.sin(np.diff(np.r_[af, af[0] + 2 * np.pi]) / 2)   # chords between the designed valleys found
                print(f'true x{true} depth x{dscale} {c:4d} m: found {len(Dt)}/{len(D)} (unique {len(set(k))}) | read/true p50 {np.median(rd):.2f} '
                      f'[p10 {np.percentile(rd, 10):.2f} p90 {np.percentile(rd, 90):.2f}] | p90/p50 designed {vd.pp(None, Dt):.2f} read {vd.pp(None, v["depth"]):.2f} | '
                      f'tail10 designed-matched {vd.tail(v["area"], Dt):.2f} read {vd.tail(v["area"], v["depth"]):.2f} | '
                      f'spacing CV designed {g.std() / g.mean():.2f} read {np.std(v["gaps"]) / np.mean(v["gaps"]):.2f}', flush=True)
