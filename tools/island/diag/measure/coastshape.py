"""How much do the valleys shape the coast? (Justin, 2026-12-11: on real islands the cutting dominates the coast's shape, not just its texture.)

  python diag/measure/coastshape.py NAME ...     (real: kauai.cop tahiti.cop ...; bakes: q-NAME; labs: PATH.npz with height, cell)

Everything on a 120 m grid, the largest island only, shore at 0 m.
  bays: sea inside the outline closed at 1.5 km (inlets up to 3 km wide: valley mouths, not the necks between volcanoes):
        share of the land's area, count per 100 km of smooth coast, reach inland p50/p90 (m)
  shore: length at 120 m over the length of the outline smoothed at 1.5 km (1 = a smooth outline)
  floors: share of the land under 30 m that lies > 1 km inside the smooth outline (valley floors graded to the sea), in km2 too
  cliff: highest ground within 600 m of each shore cell: p10/p50/p90 m; cut = share of the shore over 100 m, mouth = share under 15 m
  turn: how often the shore changes between cut (> 100 m) and low (< 30 m), per 100 km (cliffs broken by valley mouths)
"""
import json, os, sys
import numpy as np
from scipy import ndimage as nd

E = os.path.join(os.environ.get('ISLAND_WORK', 'work'), 'exp')
D = os.environ.get('ISLAND_DEM', 'work/datasets/dem')
G = 120.0


def load(nm):
    if nm.startswith('q-') or nm.startswith('full'):
        d = np.load(os.path.join(E, nm, 'evolution.npz')); h = d['height'].astype(float); c = float(d['cellMeters'])
    elif nm.endswith('.npz'):
        d = np.load(nm); h = d['height'].astype(float); c = float(d['cell'])
    else:
        h = np.load(os.path.join(D, nm + '.npy')).astype(float); c = float(json.load(open(os.path.join(D, nm + '.json')))['res'])
        h = np.nan_to_num(h, nan=0.0)
    f = max(1, int(round(G / c)))
    H, W = h.shape[0] // f * f, h.shape[1] // f * f
    return h[:H, :W].reshape(H // f, f, W // f, f).mean((1, 3)), c * f


def disk(r):
    y, x = np.ogrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r


def perimeter(m):
    """Shore length in cells (edges between land and sea, with the usual 0.948 staircase correction left out: ratios only)."""
    return (m[1:] != m[:-1]).sum() + (m[:, 1:] != m[:, :-1]).sum()


def measure(h, c):
    pad = int(4000 / c)
    h = np.pad(h, pad, constant_values=0.0)
    land = h > 0.0
    lab, n = nd.label(land)
    if n > 1:
        land = lab == (np.bincount(lab.ravel())[1:].argmax() + 1)
    land = nd.binary_fill_holes(land)            # (lakes are not the sea)
    h = np.where(land, h, 0.0)
    r = int(round(1500 / c))
    closed = nd.binary_closing(land, disk(r))
    smooth = nd.binary_opening(closed, disk(r))
    bays = closed & ~land
    blab, bn = nd.label(bays)
    din = nd.distance_transform_edt(closed) * c   # distance inside the closed outline
    reach = nd.maximum(din, blab, np.arange(1, bn + 1)) if bn else np.array([])
    area = nd.sum(bays, blab, np.arange(1, bn + 1)) * c * c / 1e6 if bn else np.array([])
    keep = (reach > 2 * c) & (area > 0.1)         # (a bay at least 0.1 km2 reaching > 240 m in)
    smooth_len = perimeter(smooth) * c / 1000.0
    out = dict(land=land.sum() * c * c / 1e6, top=h.max(),
               bay_share=bays.sum() / land.sum(), bay_n=keep.sum() / smooth_len * 100,
               reach=np.percentile(reach[keep], [50, 90]) if keep.any() else np.array([0, 0]),
               shore=perimeter(land) / max(perimeter(smooth), 1))
    ds = nd.distance_transform_edt(smooth) * c
    low = land & (h < 30.0)
    out['floor_km2'] = (low & (ds > 1000)).sum() * c * c / 1e6
    out['floor_share'] = out['floor_km2'] / out['land']
    # the shore, in order along the outline: highest ground within 600 m
    hi = nd.maximum_filter(h, footprint=disk(int(round(600 / c))))
    shore = land & ~nd.binary_erosion(land)
    v = hi[shore]
    out['cliff'] = np.percentile(v, [10, 50, 90])
    out['cut'] = (v > 100).mean(); out['mouth'] = (v < 15).mean()
    seq = walk(land)
    s = hi[seq[:, 0], seq[:, 1]]
    state = np.where(s > 100, 1, np.where(s < 30, -1, 0))
    st = state[state != 0]
    out['turn'] = (st[1:] != st[:-1]).sum() / (len(seq) * c / 1000.0) * 100 if len(st) > 1 else 0.0
    return out


def walk(land):
    """Cells along the longest shoreline contour, in order."""
    from skimage import measure as sk
    cs = sk.find_contours(land.astype(float), 0.5)
    c = max(cs, key=len)
    return np.round(c).astype(int)


if __name__ == '__main__':
    print(f"{'':22} land km2  top m | bays: share  /100km  reach p50/p90 | shore | floors: km2 share | cliff p10/p50/p90 m   cut  mouth | turn /100km")
    for nm in sys.argv[1:]:
        h, c = load(nm)
        o = measure(h, c)
        lbl = os.path.basename(nm).replace('.npz', '')
        print(f"{lbl:22} {o['land']:7.0f} {o['top']:6.0f} | {o['bay_share']*100:10.2f}% {o['bay_n']:6.1f} {o['reach'][0]:7.0f}/{o['reach'][1]:5.0f} | {o['shore']:5.2f} | "
              f"{o['floor_km2']:10.1f} {o['floor_share']*100:5.2f}% | {o['cliff'][0]:5.0f}/{o['cliff'][1]:5.0f}/{o['cliff'][2]:5.0f} {o['cut']*100:5.0f}% {o['mouth']*100:5.0f}% | {o['turn']:6.1f}")
