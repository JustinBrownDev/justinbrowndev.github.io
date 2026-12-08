# Flank spreading alone on a synthetic cone: is it free of the grid?
#   python spreadlab.py NAME [steps] [key=json ...]   (keys under construction.vertical)
# Runs the same cone twice, rifts at az and az+30 deg; rotates the second's change back and
# diffs (rotation residual: 0 for a grid-free process); and the share of the change's
# gradient energy within 3 deg of the grid axes (isotropic: 13%). Writes NAME.png.
import sys, json, time, numpy as np, scipy.ndimage as nd
sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__file__), '..'))
import importlib, construct
import ledger; ledger.start('spread', sys.argv[1:])
name = sys.argv[1]; steps = int(sys.argv[2]) if len(sys.argv) > 2 else 120
cc = json.load(open(__import__('os').path.join(__import__('os').path.dirname(__file__), '..', 'island.json')))['construction']
cc['vertical'].update(spreadShare=1.0)
for kv in sys.argv[3:]:
    k, v = kv.split('=', 1); cc['vertical'][k] = json.loads(v)
lc = 120.0; n = 601; c0 = n // 2 * lc
Z, X = np.mgrid[0:n, 0:n] * lc
r = np.hypot(X - c0, Z - c0)
import os
cone = np.maximum(-4000.0, 2500 - r * float(os.environ.get('CONE_SLOPE', '0.25')))  # 0.12 reaches the map's edges

def run(az):
    con = construct.Construction(cc, [(c0, c0)], 900)
    con.v[0]['rifts'] = [az, az + np.pi * 0.8]
    hl = cone.copy(); t0 = int(np.ceil(con.v[0]['birth']))
    el = np.zeros((n, n), bool); el[:2] = el[-2:] = True; el[:, :2] = el[:, -2:] = True
    for k in range(steps):
        d = con._spread(t0 + k, hl, np.zeros((n, n)), lc, el)
        if d is not None: hl = hl + d
    return hl - cone

t = time.time()
a = run(0.3)
b = run(0.3 + np.radians(30))
# rotate b back by 30 deg about the centre (the cone is symmetric; rows are z down, so the
# rift's azimuth increases clockwise on screen: rotate by +30 in scipy's sense)
m = r < (n // 2 - 20) * lc
def resid(sg):
    br = nd.rotate(b, sg * 30, reshape=False, order=1, mode='nearest')
    return np.sqrt(((a - br)[m] ** 2).mean()) / max(np.sqrt((a[m] ** 2).mean()), 1e-9), br
res, br = min(resid(1), resid(-1), key=lambda q: q[0])
gy, gx = np.gradient(a, lc); e = gx ** 2 + gy ** 2
ang = np.degrees(np.arctan2(gy, gx)) % 90
ax_ = (np.minimum(ang, 90 - ang) < 3) & m
axis_share = e[ax_].sum() / e[m].sum()
ed = np.zeros((n, n), bool); w_ = int(3000 / lc); ed[:w_] = ed[-w_:] = True; ed[:, :w_] = ed[:, -w_:] = True
edge_pile = a[ed].max() / max(a.max(), 1e-9)
print(f'{name}: {time.time()-t:.0f} s, steps {steps}; change max {a.max():.0f} min {a.min():.0f} m; edge pile {a[ed].max():.0f} m ({edge_pile:.2f} of max); '
      f'rotation residual {res:.2f}; axis-aligned gradient share {axis_share:.2f} (isotropic 0.13); '
      f'volume in {a.sum()*lc*lc/1e9:.1f} km3')
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.colors import LightSource
fig, axs = plt.subplots(1, 4, figsize=(18, 5))
v = np.percentile(np.abs(a[m]), 99)
for i, (f, tt) in enumerate(((a, 'change, rifts at az'), (br, 'rifts +30, rotated back'), (a - br, 'difference'))):
    im = axs[i].imshow(f, cmap='RdBu_r', vmin=-v, vmax=v); axs[i].set_title(tt); plt.colorbar(im, ax=axs[i], shrink=0.7)
axs[3].imshow(LightSource(315, 35).shade(cone + a, plt.cm.gist_earth, vert_exag=3, dx=lc, dy=lc, vmin=-4000, vmax=3500))
axs[3].set_title('ground after')
for x in axs: x.axis('off')
fig.suptitle(f'{name}: residual {res:.2f}, axis share {axis_share:.2f}')
fig.tight_layout(); fig.savefig(f'{name}.png', dpi=60)
