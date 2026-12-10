"""profiles.py OUT.png NAME ... : long profiles (thalweg, and the ground's 3 km closing over it: the rim) of each one's
deepest valleys at the 400 m crossing, from the sea up to the head (main donor)."""
import os, sys, numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from scipy import ndimage as nd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..', '..'))
import valleydepth as vd
out = sys.argv[1]; names = sys.argv[2:]
fig, ax = plt.subplots(1, len(names), figsize=(5.5 * len(names), 4.6), squeeze=False)
for k, nm in enumerate(names):
    h, c, m = vd.load(nm); net = vd.network(h, c); v = vd.measure(h, c, m, 400., net=net)
    H, W = h.shape; hz = net['h']; recv, don, A = net['recv'], net['don'], net['A']
    rim = nd.grey_closing(hz, size=int(3000 / c) | 1)
    o = np.argsort(-v['depth'])[:4]
    txt = []
    for j, kk in enumerate(o):
        i0 = int(v['pos'][kk, 0]) * W + int(v['pos'][kk, 1])
        dn = [i0]
        while recv[dn[-1]] >= 0 and hz.ravel()[dn[-1]] > 0: dn.append(recv[dn[-1]])
        up = [i0]
        while don[up[-1]] >= 0 and A[don[up[-1]]] >= 0.05: up.append(don[up[-1]])
        path = np.array(dn[::-1] + up[1:]); y, x = path // W, path % W
        s = np.r_[0, np.cumsum(np.hypot(np.diff(y), np.diff(x)) * c)] / 1e3
        z = hz[y, x]; r = rim[y, x]
        col = f'C{j}'
        ax[0, k].plot(s, z, col, lw=1.6); ax[0, k].plot(s, r, col, lw=0.7, ls='--')
        # the steepest 1 km of the thalweg (knick height) and where the floor is at half the head's height
        n1 = max(1, int(1000 / c)); kn = max((z[n1:] - z[:-n1]).max(), 0) if len(z) > n1 else 0
        txt.append(f'{v["depth"][kk]:.0f} m deep, {v["area"][kk]:.1f} km2: steepest km {kn:.0f} m')
    ax[0, k].axhline(400, color='k', lw=0.4)
    ax[0, k].set_title(f'{os.path.basename(os.path.dirname(nm)) if nm.endswith(".npz") else nm} ({c:.0f} m)\n' + '\n'.join(txt), fontsize=8)
    ax[0, k].set_xlabel('km from the sea along the stream'); ax[0, k].set_ylabel('m'); ax[0, k].set_ylim(0, 1800)
    print(nm, txt, flush=True)
fig.suptitle('The four deepest valleys at the 400 m crossing: stream bed (solid) and the rim over it (dashed, 3 km closing)', fontsize=10)
fig.tight_layout(); fig.savefig(out, dpi=80); print(out)
