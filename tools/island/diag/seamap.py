# usage: python seamap.py OUTDIR PNG [x0 x1 z0 z1 metres]
import sys, numpy as np
from PIL import Image
from scipy import ndimage as nd
out, png = sys.argv[1], sys.argv[2]
v = np.load(out + '/volume.npz'); h = v['height'].astype(float); s = v['soil']; g = v['coarse']; sand = v['sand']; al = v['alluvium']
step = 15
if len(sys.argv) > 3:
    x0, x1, z0, z1 = [int(float(a) / step) for a in sys.argv[3:7]]
    h, s, g, sand, al = (a[z0:z1, x0:x1] for a in (h, s, g, sand, al))
edge = np.ones_like(h, bool); edge[1:-1, 1:-1] = False
lab, _ = nd.label(h < 0); sea = np.isin(lab, np.unique(lab[edge & (h < 0)])) & (h < 0)
gy, gx = np.gradient(h, step)
shade = np.clip(0.75 + 0.5 * (-gx * 0.7 - gy * 0.7) / np.sqrt(1 + gx * gx + gy * gy), 0.3, 1.2)
land = np.array([0.55, 0.62, 0.42])[None, None] * np.ones(h.shape + (3,))
hi = np.clip(h / 1500, 0, 1)[..., None]; land = land * (1 - hi) + np.array([0.6, 0.55, 0.5]) * hi
mud = np.clip((s - g - sand) / np.maximum(s, 1e-3), 0, 1) * (h < 3) * np.clip(al / 1.0, 0, 1)
land = land * (1 - mud[..., None]) + np.array([0.42, 0.36, 0.28]) * mud[..., None]
sd = np.clip(sand / 1.0, 0, 1)[..., None] * (h > -3)[..., None]; land = land * (1 - sd) + np.array([0.93, 0.85, 0.6]) * sd
cs = np.clip(g / np.maximum(s, 1e-3), 0, 1)[..., None] * (s > 0.5)[..., None] * 0.6; land = land * (1 - cs) + np.array([0.6, 0.6, 0.6]) * cs
rgb = land * shade[..., None]
dep = np.clip(-h / 80, 0, 1)[..., None]
water = np.array([0.45, 0.75, 0.8]) * (1 - dep) + np.array([0.05, 0.2, 0.4]) * dep
rgb = np.where(sea[..., None], water * (0.85 + 0.15 * shade[..., None]) * 0.6 + rgb * 0.4 * (1 - dep), rgb)
img = (np.clip(rgb, 0, 1) * 255).astype(np.uint8)
im = Image.fromarray(img)
if im.width > 1400: im = im.resize((1400, int(im.height * 1400 / im.width)))
im.save(png)
print('sea km2', float(sea.sum()) * step * step / 1e6, 'land', float((~sea).sum()) * step * step / 1e6)
