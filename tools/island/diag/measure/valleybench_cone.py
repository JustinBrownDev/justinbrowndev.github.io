"""Whole pipeline (valleyarea.areas + realvalleys.crossings) on a cone with N radial V valleys of known depth at
the 400 m contour. Depths: trend x lognormal (true scatter set), walls at 35 deg (width ~2.9 x depth).
Matches each found crossing to its designed valley by azimuth."""
import sys, numpy as np
import os; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', '..')); sys.path.insert(0, HERE)
import valleyarea as va, realvalleys as rv
def cone(c, N=80, true=3.0, seed=3, wall=35.0, dscale=1.0):
    rng = np.random.default_rng(seed)
    R, top = 20000.0, 2500.0; n = int(44000 / c)
    y, x = (np.mgrid[0:n, 0:n] + 0.5) * c - 22000
    r = np.hypot(y, x); az = np.arctan2(y, x)
    h = top * (1 - r / R)
    azv = np.linspace(-np.pi, np.pi, N, endpoint=False) + rng.uniform(-0.3, 0.3, N) * 2 * np.pi / N
    rh = rng.uniform(3000, 12000, N)                       # head radius: valleys of different length
    r400 = R * (1 - 400 / top)
    D400 = dscale * 60 * ((r400 - rh) / 5000) ** 0.6 * np.exp(rng.normal(0, np.log(true) / 2.563, N))
    cut = np.zeros_like(h)
    tw = np.tan(np.radians(wall))
    for a, hd, D in zip(azv, rh, D400):
        dd = np.abs((az - a + np.pi) % (2 * np.pi) - np.pi) * r     # distance across, m
        prof = D * np.clip((r - hd) / (r400 - hd), 0, None) ** 0.8  # deepening down-valley
        prof = np.minimum(prof, np.maximum(h + 50, 0))
        cut = np.maximum(cut, prof - dd * tw)
    h = h - np.maximum(cut, 0)
    h[r > R] = -50
    return h, azv, D400
if __name__ == '__main__':
    for true in (2.0, 4.0):
        for dscale in (1.0, 3.0):
            for c in (30, 60, 120):
                h, azv, D = cone(c, true=true, dscale=dscale)
                m = h > 20
                a, dp, pos = va.areas(h, float(c), m, 400)
                n_ = h.shape[0]; yy = (pos[:, 0] + 0.5) * c - 22000; xx = (pos[:, 1] + 0.5) * c - 22000
                k = np.argmin(np.abs((np.arctan2(yy, xx)[:, None] - azv[None] + np.pi) % (2 * np.pi) - np.pi), axis=1)
                Dt = D[k]
                la = np.log(a); fit = lambda d: np.exp(np.diff(np.percentile(np.log(d) - np.polyval(np.polyfit(la, np.log(d), 1), la), [10, 90]))[0])
                designed = np.exp(np.diff(np.percentile(np.log(D) - np.polyval(np.polyfit(np.log(np.maximum(20000 * (1 - 400 / 2500) - 0, 1) - 0 + 0 * D + 1), np.log(D), 0), np.log(np.ones_like(D))), [10, 90]))[0])
                kk = rv.crossings(h, float(c), m, 400)
                print(f'true x{true} depth x{dscale} {c:4d} m: found {len(a)}/{len(D)} (unique {len(set(k))}), read/true depth p50 {np.median(dp / Dt):.2f} '
                      f'(deep half {np.median((dp / Dt)[Dt > np.median(Dt)]):.2f}) | scatter tool x{fit(dp):.2f}, true depths x{fit(Dt):.2f} | true p90/p50 {np.percentile(D,90)/np.median(D):.2f} read {kk[3][1]/kk[3][0]:.2f} | spacing CV {kk[1]:.2f}')
