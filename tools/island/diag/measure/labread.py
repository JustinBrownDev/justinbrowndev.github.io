"""read.py LABDIR ... : valleydepth at 400 m with bands, the log residual sd about the area trend, valley-wall slopes, bed loose."""
import os, sys, numpy as np
from scipy import ndimage as nd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..', '..'))
import valleydepth as vd
for d in sys.argv[1:]:
    p = d if d.endswith('.npz') else os.path.join(d, 'lab-erosion.npz')
    if not os.path.exists(p) and not d.endswith('.npz'):
        try: h, c, m = vd.load(d); z = None
        except Exception as e: print(d, 'ERR', e); continue
    else:
        z = np.load(p); h = z['height'].astype(float); c = float(z['cell']); m = h > 20
    net = vd.network(h, c); v = vd.measure(h, c, m, 400., net=net); a, dp = v['area'], v['depth']
    nm = os.path.basename(d.rstrip('/'))[:14]
    if len(a) < 8: print(nm, 'n', len(a)); continue
    la, ld = np.log(a), np.log(dp); res = ld - np.polyval(np.polyfit(la, ld, 1), la)
    P, T = vd.band(vd.pp, a, dp), vd.band(vd.tail, a, dp); C = vd.cvband(v['gaps'])
    gy, gx = np.gradient(h, c); sl = np.degrees(np.arctan(np.hypot(gy, gx)))
    inc = nd.grey_closing(h, size=int(1500 / c) | 1) - h; vg = m & (inc > 30)
    s90, s99 = np.percentile(sl[vg], [90, 99]) if vg.sum() > 50 else (np.nan, np.nan)
    bed = ''
    if z is not None and 'soil' in z.files:
        ch = (net['A'].reshape(h.shape) >= 1) & m
        bed = f' | bed loose p50 {np.median(z["soil"][ch]):.1f} m'
    v4 = vd.measure(h, c, m, 0.4 * vd.summit(h, m), net=net)
    # giants over their neighbours: each of the deepest tenth over the median of its 6 neighbours along the contour
    # (real: Kohala x2.3, E Moloka'i 4.1, Kaua'i 3.8, W Maui 3.7; a comb of like canyons reads x1.5-2)
    _t = np.argsort(dp)[-max(3, len(dp) // 10):]; gnb = np.median([dp[i] / np.median([dp[(i + j) % len(dp)] for j in (-3, -2, -1, 1, 2, 3)]) for i in _t])
    print(f'{nm:14s} n={len(a):3d} d p50 {np.median(dp):4.0f} p90 {np.percentile(dp,90):4.0f} max {dp.max():4.0f} | p90/p50 {P[0]:.2f} [{P[1]:.2f}-{P[2]:.2f}] | tail10 x{T[0]:.2f} [{T[1]:.2f}-{T[2]:.2f}] | nbr x{gnb:.2f} | res sd {res.std():.2f} | CV {C[0]:.2f} | n@0.4 {len(v4["area"])} | wall p90/p99 {s90:.0f}/{s99:.0f} deg, vg {vg.sum()/m.sum()*100:.0f}%{bed}', flush=True)
