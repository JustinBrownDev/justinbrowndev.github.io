"""The canvas labs as pictures: each run's starting ground beside what the long model made of it, one scale, a km grid.

  python diag/canvas/labsheet.py OUT.png COMPOSE_DIR [x0,x1,z0,z1]      every run in COMPOSE_DIR (lab-canvas-start.npz, lab-isle.npz)

Top row: the canvas as handed over (sunk); bottom row: after the run. The optional window (km) zooms every panel."""
import glob
import os
import sys

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource

out, root = sys.argv[1], sys.argv[2]
win = [float(v) for v in sys.argv[3].split(',')] if len(sys.argv) > 3 else None
runs = sorted(d for d in glob.glob(os.path.join(root, '*')) if os.path.exists(os.path.join(d, 'lab-isle.npz')))
ls = LightSource(315, 35)
fig, ax = plt.subplots(2, len(runs), figsize=(6.6 * len(runs), 15.5 if win is None else 13.0), squeeze=False)
for j, d in enumerate(runs):
    for i, (f, t) in enumerate((('lab-canvas-start.npz', 'the canvas'), ('lab-isle.npz', 'after the long model'))):
        z = np.load(os.path.join(d, f)); h = z['height'].astype(float); c = float(z['cell'])
        rgb = ls.shade(np.maximum(h, -30), cmap=plt.cm.gist_earth, vert_exag=2, dx=c, dy=c, blend_mode='soft', vmin=-500, vmax=3600)
        rgb[h <= 0] = [.8, .87, .93, 1]
        a = ax[i, j]
        a.imshow(rgb, extent=[0, h.shape[1] * c / 1e3, h.shape[0] * c / 1e3, 0])
        st = 10 if win is None else 2
        a.set_xticks(range(0, 101, st)); a.set_yticks(range(0, 121, st)); a.grid(color='k', alpha=.15, lw=.5); a.tick_params(labelsize=7)
        if win:
            a.set_xlim(win[0], win[1]); a.set_ylim(win[3], win[2])
        a.set_title(f'{os.path.basename(d)}: {t}\nland {(h > 0).sum() * c * c / 1e6:.0f} km2, top {h.max():.0f} m', fontsize=10)
fig.suptitle(f'{os.path.basename(out)[:-4]}: the canvas and what the long model made of it ({int(c)} m cells, grid {10 if win is None else 2} km)', fontsize=14)
fig.tight_layout(); fig.savefig(out, dpi=70)
