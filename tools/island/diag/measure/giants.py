"""The handful of great valleys: how much of the cutting they hold, how wide they are, how tall and steep their walls.
(Justin, 2026-12-11: hone in on the few massive gorges that make wide valleys and ridgelines with tall walls.)

  python diag/measure/giants.py [-v] NAME[:MINAGE] ...     (as macro.py; -v lists each island's five largest valleys)

120 m grid. A valley = the ground of one drainage basin lying more than 100 m below the ridge tops' 3 km envelope (macro.py), at least
1 km2. (-p: the old definition, a connected patch of such ground; patches join through a cut-up summit and then hide the hierarchy.)
  n: valleys per 100 km2 of the ground measured;  top1 / top3: share of all the valleys' missing volume in the largest one / three
  (a hierarchy: a few hold most of it; a comb: many equal ones)
  For the three largest, pooled: area km2 each; depth = p90 of metres below the envelope; width = across the valley at half its depth
  (twice the p90 of the distance to the patch's edge, m); walls = slope p50/p90 (deg) of the patch's ground steeper than 15 deg;
  floor = share of the patch flatter than 10 deg and in the lower half of its depth (a flat floor: Waipi'o, Hanalei; a V has none)
  relief/width: depth over width (a slot ~1, a wide valley 0.1-0.3)
"""
import os, sys
import numpy as np
from scipy import ndimage as nd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coastshape, macro


def measure(h, c, m=None, k=3, basins=True):
    h = np.maximum(h, 0.0)
    env = nd.grey_closing(h, footprint=macro.disk(int(round(3000 / c))))
    ok = h > 30.0
    if m is not None:
        ok &= m
    d = np.where(ok, env - h, 0.0)
    if basins:                                                # one valley = the deep ground of one drainage basin
        from skimage.segmentation import watershed
        land = h > 0.0
        shore = land & nd.binary_dilation(~land, np.ones((3, 3), bool))
        mk = np.zeros(h.shape, np.int32)
        mk[shore] = np.arange(1, shore.sum() + 1)
        bas = watershed(h, mk, mask=land, connectivity=2)   # floods up from each shore cell: the basin draining to it
        _, lab = np.unique(np.where(d > 100.0, bas, 0), return_inverse=True)
        lab = lab.reshape(h.shape)
        n = int(lab.max())
    else:
        lab, n = nd.label(d > 100.0)
    if n == 0:
        return None
    idx = np.arange(1, n + 1)
    area = nd.sum(np.ones_like(d), lab, idx) * c * c / 1e6
    vol = nd.sum(d, lab, idx)
    keep = idx[area >= 1.0]
    if len(keep) == 0:
        return None
    order = keep[np.argsort(-vol[keep - 1])]
    gy, gx = np.gradient(h, c)
    sl = np.degrees(np.arctan(np.hypot(gy, gx)))
    rows = []
    for i in order[:5]:
        r = lab == i
        dd = d[r]
        half = r & (d > 0.5 * np.percentile(dd, 90))          # the valley at half its depth
        w = 2 * np.percentile(nd.distance_transform_edt(half)[half], 90) * c if half.any() else 0.0
        steep = sl[r][sl[r] > 15]
        rows.append(dict(area=area[i - 1], depth=np.percentile(dd, 90), mx=dd.max(), width=w,
                         wall=np.percentile(steep, [50, 90]) if len(steep) else np.array([0.0, 0.0]),
                         floor=(r & (sl < 10) & (d > 0.5 * np.percentile(dd, 90))).sum() / r.sum(), vol=vol[i - 1] * c * c / 1e9))
    tot = vol[keep - 1].sum()
    t3 = rows[:k]
    W = np.array([x['vol'] for x in t3])
    avg = lambda key: float(sum(x[key] * x['vol'] for x in t3) / W.sum())
    return dict(km2=ok.sum() * c * c / 1e6, n=len(keep) / (ok.sum() * c * c / 1e8), top1=vol[order[0] - 1] / tot, top3=vol[order[:3] - 1].sum() / tot,
                area=[x['area'] for x in t3], depth=avg('depth'), width=avg('width'),
                wall=[float(sum(x['wall'][j] * x['vol'] for x in t3) / W.sum()) for j in (0, 1)], floor=avg('floor'), rows=rows)


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a not in ('-v', '-p')]
    print(f"{'':28}    km2 | valleys /100 km2 | volume in top 1 / 3 | three largest: km2 | depth p90 m | width m | depth/width | walls p50/p90 deg | flat floor")
    for nm in args:
        base, _ = macro.split(nm)
        h, c = coastshape.load(base)
        o = measure(h, c, macro.age_mask(nm, h.shape, c), basins='-p' not in sys.argv)
        lbl = os.path.basename(os.path.dirname(nm)) if nm.endswith('.npz') else nm
        if o is None:
            print(f'{lbl:28} no valley over 100 m deep and 1 km2'); continue
        print(f"{lbl:28} {o['km2']:6.0f} | {o['n']:5.1f} | {o['top1']*100:3.0f}% {o['top3']*100:3.0f}% | " + '/'.join(f'{a:.0f}' for a in o['area']) +
              f" | {o['depth']:4.0f} | {o['width']:5.0f} | {o['depth']/max(o['width'],1):.2f} | {o['wall'][0]:3.0f}/{o['wall'][1]:3.0f} | {o['floor']*100:3.0f}%")
        if '-v' in sys.argv:
            for x in o['rows']:
                print(f"    {x['area']:6.1f} km2, {x['vol']:6.2f} km3, depth p90 {x['depth']:4.0f} (max {x['mx']:4.0f}) m, width {x['width']:5.0f} m, walls {x['wall'][0]:3.0f}/{x['wall'][1]:3.0f} deg, floor {x['floor']*100:3.0f}%")
