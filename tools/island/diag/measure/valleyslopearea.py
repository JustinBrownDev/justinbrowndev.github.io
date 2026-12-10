"""slopearea.py NAME ... : channel bed slope (over ~500 m along the stream) by drainage area, p25/p50/p75, and the share
of channel length steeper than 0.3 (falls and headwalls)."""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..', '..'))
import valleydepth as vd
BINS = ((0.3, 1), (1, 3), (3, 10), (10, 30), (30, 1e9))
print('name            ' + ' '.join(f'{f"{lo:g}-{hi:g}" if hi < 1e8 else f">{lo:g}":>22s}' for lo, hi in BINS) + '   km2: slope p25/p50/p75 (share > 0.3)')
for nm in sys.argv[1:]:
    p = os.path.join(nm, 'lab-erosion.npz') if os.path.exists(os.path.join(nm, 'lab-erosion.npz')) else nm
    h, c, m = vd.load(p); net = vd.network(h, c); hz = net['h'].ravel(); recv = net['recv']; A = net['A']
    k = max(1, int(round(480 / c))); j = np.arange(hz.size); d = np.zeros(hz.size)
    for _ in range(k):
        r = recv[j]; ok = r >= 0; jj = np.where(ok, r, j)
        d += np.where(ok, np.hypot(jj // h.shape[1] - j // h.shape[1], jj % h.shape[1] - j % h.shape[1]) * c, 0); j = jj
    S = np.where(d > 0, (hz - hz[j]) / np.maximum(d, 1), np.nan)
    ok = m.ravel() & (hz > 30) & np.isfinite(S) & (hz[j] > 0)
    out = []
    for lo, hi in BINS:
        s = S[ok & (A >= lo) & (A < hi)]
        out.append(f'{np.percentile(s,25):.3f}/{np.median(s):.3f}/{np.percentile(s,75):.3f} ({np.mean(s>0.3)*100:2.0f}%)' if len(s) > 20 else '        -        ')
    print(f'{os.path.basename(nm.rstrip("/"))[:14]:14s}  ' + ' '.join(f'{o:>22s}' for o in out), flush=True)
