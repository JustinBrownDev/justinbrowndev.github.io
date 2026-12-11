"""coastpic.py OUT.png LABDIR[::label] ... : coast labs side by side (lab-coast.npz): the shaded map with the
shoreline, and under it the windward profile (along the wind's line, wind from 270: the row through the
centre, westward): the start cone, the ground, and the rock under the loose (sand shaded apart)."""
import os, sys, numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource
out = sys.argv[1]; items = [a.split('::') for a in sys.argv[2:]]
fig, ax = plt.subplots(2, len(items), figsize=(5.2 * len(items), 8.4), squeeze=False, gridspec_kw={'height_ratios': [1.5, 1]})
for i, it in enumerate(items):
    d = np.load(os.path.join(it[0], 'lab-coast.npz')); H = d['height'].astype(float); c = float(d['cell'])
    n = H.shape[0]; c0 = n // 2
    ax[0, i].imshow(LightSource(315, 35).shade(H, plt.cm.gist_earth, vert_exag=2, dx=c, dy=c, vmin=-1500, vmax=1700))
    ax[0, i].contour(H, [0], colors='b', linewidths=0.6); ax[0, i].set_xticks([]); ax[0, i].set_yticks([])
    ax[0, i].set_title(it[-1] if len(it) > 1 else os.path.basename(it[0].rstrip('/')), fontsize=10)
    r = np.arange(8000, 15500, c); k = c0 - (r / c).astype(int)
    R, top = 12000.0, 1500.0
    h0 = np.where(r < R, top * np.clip(1 - r / R, 0, 1) ** 1.2, -(r - R) * 0.15)
    z, s, sa = H[c0, k], d['soil'][c0, k], d['sand'][c0, k]
    a = ax[1, i]
    a.plot(r / 1e3, h0, 'k:', lw=1, label='start')
    a.fill_between(r / 1e3, z - s, z, color='#8a6a3a', label='loose (mud, soil, gravel)')
    a.fill_between(r / 1e3, z - sa, z, color='#e8c860', label='sand')
    a.plot(r / 1e3, z, 'k', lw=1); a.axhline(0, color='b', lw=0.6)
    a.set_ylim(-400, 400); a.set_xlim(8, 15.5); a.set_xlabel('km from the centre, windward'); a.grid(alpha=0.3)
    if i == 0: a.legend(fontsize=7, loc='upper right'); a.set_ylabel('m')
fig.tight_layout(); fig.savefig(out, dpi=70); print(out)
