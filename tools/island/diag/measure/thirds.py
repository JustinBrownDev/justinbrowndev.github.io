import sys, json, numpy as np
from scipy import ndimage as nd
for b in sys.argv[1:]:
    d = np.load(f'{b}/volume.npz'); h = d['height']; sea = d['sea'].astype(bool)
    step = json.load(open(f'{b}/island.meta.json'))['metersPerSample']
    land = ~sea
    shore = land & nd.binary_dilation(sea)
    k = int(150 / step)
    rise = nd.maximum_filter(np.where(land, h, 0), size=2 * k + 1)
    ys = np.nonzero(land.any(1))[0]; y0, y1 = ys.min(), ys.max()
    out = []
    for i, nm in enumerate(('north', 'middle', 'south')):
        a, c = y0 + (y1 - y0) * i // 3, y0 + (y1 - y0) * (i + 1) // 3
        m = shore.copy(); m[:a] = False; m[c:] = False
        r = rise[m]
        out.append(f'{nm} {np.percentile(r, 50):.0f}/{np.percentile(r, 90):.0f} m, >60 m {np.mean(r > 60):.0%}')
    print(b, step, 'm;', '; '.join(out))
