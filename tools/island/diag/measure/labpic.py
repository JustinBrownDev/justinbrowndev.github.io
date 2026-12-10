"""pic.py OUT.png LABDIR[:title] ... : hillshades side by side (top) and valley depth below the 1.5 km closing (bottom)."""
import os, sys, numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.colors import LightSource
from scipy import ndimage as nd
out = sys.argv[1]; items = [a.split('::') for a in sys.argv[2:]]
n = len(items); fig, ax = plt.subplots(2, n, figsize=(5.2 * n, 10.4), squeeze=False)
for k, it in enumerate(items):
    d = it[0]; z = np.load(d if d.endswith('.npz') else os.path.join(d, 'lab-erosion.npz')); h = z['height'].astype(float); c = float(z['cell'])
    ys, xs = np.nonzero(h > 0); sl = (slice(ys.min() - 5, ys.max() + 5), slice(xs.min() - 5, xs.max() + 5)); h = h[sl]
    ax[0, k].imshow(LightSource(315, 35).shade(h, plt.cm.gist_earth, vert_exag=2, dx=c, dy=c, vmin=-1500, vmax=h.max() + 300))
    ax[0, k].set_title(it[1] if len(it) > 1 else os.path.basename(d), fontsize=11)
    inc = (nd.grey_closing(h, size=int(1500 / c) | 1) - h) * (h > 0)
    im = ax[1, k].imshow(inc, cmap='magma', vmin=0, vmax=400); ax[1, k].set_title('depth below the 1.5 km closing, m (0-400)', fontsize=10)
    for a in ax[:, k]: a.set_xticks([]); a.set_yticks([])
fig.tight_layout(); fig.savefig(out, dpi=70); print(out)
