"""Real islands vs bakes, same hillshade and the same valley measure (agecut's:
grey closing over 750 m less the ground). usage: realcmp.py OUT.png ($ISLAND_DEM: the DEMs; $ISLAND_WORK/exp: the bakes)
The DEMs: realdem.py (needs requests, rasterio), e.g. kohala -155.95 19.95 -155.55 20.28 30."""
import sys, json, os, numpy as np
from scipy import ndimage as nd
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource

D = os.environ.get('ISLAND_DEM') or os.path.join(os.environ.get('ISLAND_WORK', 'work'), 'dem')   # realdem.py's outputs
E = os.path.join(os.environ.get('ISLAND_WORK', 'work'), 'exp')                                  # the bakes
real = [('kohala', 'Kohala (~250-500 kyr; Waipio, Pololu)'), ('w_maui', 'West Maui (~1.3 Myr)'),
        ('molokai_e', 'East Molokai (~1.5 Myr; N sea cliffs)'), ('kauai', 'Kauai (~4-5 Myr)'),
        ('hualalai', 'Hualalai (young, mostly <10 kyr)')]


HALF = float(os.environ.get('REALCMP_HALF', 375))   # the closing's half-window; agecut.py's bench: 1500 saturates


def valleys(h, c, land):
    k = int(round(HALF / c)) * 2 + 1
    dep = nd.grey_closing(np.where(np.isfinite(h), h, 0), size=(k, k)) - h
    d = dep[land]
    return np.mean(d > 30), np.mean(d > 100), np.percentile(d, 90)


def block(h, f):
    H, W = (h.shape[0] // f) * f, (h.shape[1] // f) * f
    return h[:H, :W].reshape(H // f, f, W // f, f).mean((1, 3))


panels = []
for n, lab in real:
    h = np.load(os.path.join(D, n + '.npy')).astype(np.float64)
    c = json.load(open(os.path.join(D, n + '.json')))['res']
    land = np.isfinite(h) & (h > 20)
    v30, v100, p90 = valleys(h, c, land)
    panels.append((h, c, f'{lab}\nvalleys >30 m {v30:.0%}, >100 m {v100:.0%}, p90 {p90:.0f} m', land))
# the bakes' old north volcano: a box over the old NE ground (surfaceAge >= 100 kyr), 30 m
for b in os.environ.get('BAKES', 'q-base,q-hydro,q-falls').split(','):
    d = np.load(os.path.join(E, b, 'evolution.npz'))
    h = d['height'].astype(np.float64); c = float(d['cellMeters']); age = d['surfaceAge']
    import realvalleys; old = realvalleys.oldmask(age, h, c)   # closed over the late lava down the valley floors
    yy, xx = np.nonzero(old)
    y0, y1 = np.percentile(yy, [1, 99]).astype(int); x0, x1 = np.percentile(xx, [1, 99]).astype(int)
    pad = int(3000 / c)
    y0, x0 = max(y0 - pad, 0), max(x0 - pad, 0); y1, x1 = y1 + pad, x1 + pad
    hc = h[y0:y1, x0:x1]
    land = hc > 20
    o = old[y0:y1, x0:x1]
    v30, v100, p90 = valleys(hc, c, o)
    panels.append((hc, c, f'bake {b}: old north (>=100 kyr)\nvalleys >30 m {v30:.0%}, >100 m {v100:.0%}, p90 {p90:.0f} m', land))
n = len(panels)
cols = 4
rows = (n + cols - 1) // cols
fig, axs = plt.subplots(rows, cols, figsize=(6 * cols, 6 * rows))
ls = LightSource(315, 40)
for ax, (h, c, t, land) in zip(axs.ravel(), panels):
    hh = np.where(np.isfinite(h), h, 0)
    rgb = ls.shade(np.where(hh > 0, hh, 0), plt.cm.gist_earth, vert_exag=1.5, dx=c, dy=c, vmin=-400, vmax=max(hh.max(), 1500), blend_mode='soft')
    rgb[~(hh > 0)] = (0.1, 0.2, 0.35, 1)
    ax.imshow(rgb)
    ax.set_title(t, fontsize=10)
    km = 10000 / c
    ax.plot([10, 10 + km], [h.shape[0] - 15] * 2, 'w', lw=3)
    ax.text(10, h.shape[0] - 25, '10 km', color='w', fontsize=9)
    ax.axis('off')
for ax in axs.ravel()[n:]:
    ax.axis('off')
fig.tight_layout()
fig.savefig(sys.argv[1], dpi=55)
for _, _, t, _ in panels:
    print(t.replace('\n', ' | '))
