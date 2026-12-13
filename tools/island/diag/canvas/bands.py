"""Relief by scale on land, the mountain's broad form taken out band by band.
On a 240 m grid: R_s = G(s) - G(2s) (land-normalised Gaussians, sigma = s/2), |R_s| p50 / p90 in m, s = 240 ... 3840 m.
usage: bands.py NAME=path[.npy|.npz][@lon0,lat0,lon1,lat1] ..."""
import sys, json, os
import numpy as np
from scipy import ndimage as nd
G = 240.0
SC = [240, 480, 960, 1920, 3840]


def coarsen(a, f):
    if f <= 1:
        return a
    H, W = a.shape[0] // f * f, a.shape[1] // f * f
    return a[:H, :W].reshape(H // f, f, W // f, f).mean((1, 3))


def load(spec):
    box = None
    if '@' in spec:
        spec, bx = spec.split('@'); box = [float(v) for v in bx.split(',')]
    if spec.endswith('.npz'):
        d = np.load(spec); h = d['height'].astype(float); c = float(d['cell'])
        age = d['age'].astype(float) if 'age' in d.files else None
        return h, c, age
    h = np.nan_to_num(np.load(spec).astype(float)); jj = json.load(open(spec[:-4] + '.json')); c = float(jj['res'])
    if box:
        l0, a0, l1, a1 = jj['bbox_lonlat']; H, W = h.shape
        x0, x1 = sorted(int((v - l0) / (l1 - l0) * W) for v in (box[0], box[2]))
        y0, y1 = sorted(int((a1 - v) / (a1 - a0) * H) for v in (box[1], box[3]))
        h = h[max(y0, 0):y1, max(x0, 0):x1]
    return h, c, None


def nG(h, m, sig):
    if sig <= 0:
        return h
    return nd.gaussian_filter(h * m, sig) / np.maximum(nd.gaussian_filter(m.astype(float), sig), 1e-6)


def measure(h, c, minh=20.0):
    f = max(1, int(round(G / c))); h = coarsen(h, f); c = c * f
    m = h > minh
    # (keep ground at least 1 km from the shore: a sea cliff is not the flank's texture)
    inner = nd.binary_erosion(m, iterations=int(1000 / c))
    gs = [nG(h, m, 0)] + [nG(h, m, s / c / 2) for s in SC]
    rows = []
    for i in range(len(SC)):
        r = np.abs(gs[i] - gs[i + 1])[inner]
        rows.append(np.percentile(r, [50, 90]))
    gy, gx = np.gradient(nG(h, m, 2), c)
    sl = np.degrees(np.arctan(np.hypot(gy, gx)))[inner]
    return inner.sum() * c * c / 1e6, h.max(), np.median(sl), rows


if __name__ == '__main__':
    print(f"{'':22s} {'km2':>6s} {'top':>5s} {'slope':>5s}  " + '  '.join(f'{s:>5d}-{2 * s:<5d}' for s in SC) + '   (|band| p50/p90, m)')
    for a in sys.argv[1:]:
        nm, sp = a.split('=', 1)
        h, c, age = load(sp)
        km2, top, sl, rows = measure(h, c)
        print(f'{nm:22s} {km2:6.0f} {top:5.0f} {sl:5.1f}  ' + '  '.join(f'{r[0]:5.1f}/{r[1]:<5.1f}' for r in rows))
