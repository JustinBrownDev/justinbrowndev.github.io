"""Where a channel bed's lowering comes from, by drainage area (the incision audit, 2026-12-10).
Reads an erosion lab run with LAB_TRACE=1 (lab-erosion-trace.npz: each stage's lowered / raised / rock-taken
metres per cell over the run) and its lab-erosion.npz; bins the channel cells (D8 on the final ground) by area
and prints each stage's mean lowering and raising there, the rock taken by incision and by weathering, and the
net. A river rewarded by its water cuts more where the area is larger; a floor fed by its walls and refilled
by its own load shows big raise terms cancelling big lower terms.
usage: channelbudget.py LABDIR [LABDIR ...]"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', '..')); sys.path.insert(0, HERE)
import valleydepth as vd  # noqa: E402

BINS = ((0.3, 1), (1, 3), (3, 10), (10, 30), (30, 1e9))
for d in sys.argv[1:]:
    z = np.load(os.path.join(d, 'lab-erosion.npz')); h = z['height'].astype(float); c = float(z['cell'])
    t = np.load(os.path.join(d, 'lab-erosion-trace.npz'))
    stages = sorted(set(k.split('.')[0] for k in t.files))
    A = vd.network(h, c)['A'].reshape(h.shape); land = h > 20
    print(f'== {os.path.basename(d)} ({c:.0f} m): mean metres per cell over the run, channel cells by area (km2)')
    print(f'{"stage":12s} ' + ' '.join(f'{f"{lo:g}-{hi:g}" if hi < 1e8 else f">{lo:g}":>17s}' for lo, hi in BINS) + '   (lower / raise; rock)')
    ms = [land & (A >= lo) & (A < hi) for lo, hi in BINS]
    tot = [0.] * len(BINS)
    for st in stages:
        lo_, ra_, rk_ = t[f'{st}.lower'], t[f'{st}.raise'], t[f'{st}.rock']
        vals = [(lo_[m].mean(), ra_[m].mean(), rk_[m].mean()) for m in ms]
        if max(max(v[0], v[1]) for v in vals) < 0.5:
            continue
        for k, v in enumerate(vals):
            tot[k] += v[1] - v[0]
        print(f'{st:12s} ' + ' '.join(f'{v[0]:6.0f}/{v[1]:5.0f};{v[2]:4.0f}' for v in vals))
    print(f'{"net":12s} ' + ' '.join(f'{v:17.0f}' for v in tot))
