"""A synthetic coastal block for the 3D lab: a made-up 2D bake (heights,
the stack of laid-down rock, a history of sea stands) prepared by the
real bake-volume.prepare, so diag/lab3d.py can run the volume pass on it
in seconds without a bake that happens to hold that rock.

  python diag/block3d.py OUTDIR [--rock eolianite|limestone|basalt]
         [--thick 40] [--stands=-10:8,0:16,6:8] [--size 2400]
         [--cell 10] [--plateau 40] [--slope 0.12] [--rough 6] [--coast 900]

The block: sea on the west, a coast at x = coast (m; the sea wider than
volume.edgeMeters, or all of it is taken for the map's open edge) rising at `slope` to a
`plateau` (m), with `rough` m of fixed hashed relief (no randomness).
Under it `thick` m of the chosen rock (a layer of the stack, as the reef
or the cemented dunes leave it) over the volcanic pile. The sea stood at
each height h long enough for w units of the waves' work (--stands h:w,...)
on every land cell at that stand's shore, as timeline.History records of 2
units each (the median record of full10's) on the 60 m evolution grid.
(full10's shore cells got 2 / 16 / 128 units in all, p50 / p90 / p99, and
2 / 8 / 17 at any one metre of level.) Then: python diag/lab3d.py OUTDIR --sites X,Z [--png DIR].
"""
import argparse, json, math, os, sys
import numpy as np
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
ISL = os.path.dirname(HERE)
sys.path.insert(0, ISL)
sys.path.insert(0, HERE)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('out')
    ap.add_argument('--rock', default='eolianite')
    ap.add_argument('--thick', type=float, default=40.0)
    ap.add_argument('--stands', default='-10:8,0:16,6:8')
    ap.add_argument('--size', type=float, default=2400.0)
    ap.add_argument('--coast', type=float, default=900.0)
    ap.add_argument('--cell', type=float, default=10.0)
    ap.add_argument('--plateau', type=float, default=40.0)
    ap.add_argument('--slope', type=float, default=0.12)
    ap.add_argument('--rough', type=float, default=6.0)
    ap.add_argument('--core', type=float, default=0.0, help='inland of this x (m): the volcanic core, no stack, rising at --core-slope')
    ap.add_argument('--core-slope', type=float, default=0.15)
    ap.add_argument('--valley', type=float, default=0.0, help='a valley this deep (m) down the middle (z = size/2), 250 m across')
    ap.add_argument('--set', action='append', default=[])
    ap.add_argument('--heights', default=None, help="a lab's saved ground (labs.py lips with LAB_SAVE=NPZ: H, cell, falls): "
                    "a window of it, --size m square from --at x,z (m), resampled to --cell; its falls go to falls.npy")
    ap.add_argument('--at', default='0,0')
    a = ap.parse_args()
    import timeline, erode
    from volume_film import load_bake_volume
    bv = load_bake_volume()
    cfg = json.load(open(os.path.join(ISL, 'island.json'), encoding='utf-8'))
    for kv in a.set:
        k, v = kv.split('=', 1)
        d = cfg
        *path, last = k.split('.')
        for p_ in path:
            d = d[p_]
        d[last] = json.loads(v)
    os.makedirs(a.out, exist_ok=True)
    n = int(a.size / a.cell)
    Z, X = np.mgrid[0:n, 0:n].astype(np.float64) * a.cell
    x0 = a.coast
    h = np.minimum(a.plateau, (X - x0) * a.slope)
    h = np.where(X < x0, (X - x0) * 0.05, h)                       # the shore face and the sea floor off it
    if a.core > 0:
        h = np.where(X > a.core, a.plateau + (X - a.core) * a.core_slope, h)
    if a.valley > 0:
        # a V across 250 m, its floor falling with the ground (cut in from the coast up)
        v = np.clip(1 - np.abs(Z - a.size / 2) / 125.0, 0, 1)
        h = np.where(X > x0, h - a.valley * v * np.clip((X - x0) / 200.0, 0, 1), h)
    h = h + a.rough * erode.noise((n, n), a.cell, 400.0, 2 * a.cell, 0.5) * (X > x0 - 100)
    h = np.maximum(h, -60.0)
    falls = None
    if a.heights:
        src = np.load(a.heights)
        ax_, az_ = map(float, a.at.split(','))
        sc = float(src['cell'])
        zz, xx = (Z + az_) / sc, (X + ax_) / sc
        h = nd.map_coordinates(src['H'].astype(np.float64), [zz, xx], order=3, mode='nearest')
        x0 = -1e9 if (h > 0).all() else x0
        fr = src['falls'].copy()
        fr[:, [0, 2]] -= ax_
        fr[:, [1, 3]] -= az_
        inside = (fr[:, 0] >= 0) & (fr[:, 0] < a.size) & (fr[:, 1] >= 0) & (fr[:, 1] < a.size)
        falls = fr[inside]
    sea = h <= 0
    soil = np.where(sea, 0.0, 0.3)
    H, W = h.shape
    K = 4
    mat = np.zeros((K, H, W), np.uint8)
    thk = np.zeros((K, H, W), np.float32)
    if a.rock != 'basalt':
        rock = (X <= a.core) if a.core > 0 else np.ones((H, W), bool)
        mat[0] = np.where(rock, timeline.MID[a.rock], 0)
        thk[0] = np.where(rock, a.thick, 0)
    vol = dict(height=h.astype(np.float32), soil=soil.astype(np.float32), coarse=np.zeros((H, W), np.float32),
               saprolite=np.zeros((H, W), np.float32), uplift=np.zeros((H, W), np.float32),
               pile=(h - soil - thk[0]).astype(np.float32),
               roof=np.full((H, W), -1e4, np.float32), water=np.full((H, W), np.nan, np.float32), sea=sea,
               stackMat=mat, stackThk=thk)
    np.savez(os.path.join(a.out, 'volume.npz'), **vol)
    json.dump({'metersPerSample': a.cell}, open(os.path.join(a.out, 'island.meta.json'), 'w'))
    json.dump([], open(os.path.join(a.out, 'rivers.json'), 'w'))
    # (the moisture map, which the ground's colour reads: so the whole of bake-volume.py runs on a block, to its mesh)
    from PIL import Image
    Image.fromarray(np.full((n, n), 128, np.uint8)).save(os.path.join(a.out, 'moisture.png'))
    if falls is not None:
        np.save(os.path.join(a.out, 'falls.npy'), falls)
        print(f'falls in the window: {len(falls)}, drops {falls[:, 4].round(0).tolist()}, pools {falls[:, 5].round(1).tolist()}')
    # the sea's stands: records on the 60 m evolution grid, at the land cells of each stand's shore
    ec = 60.0
    ne = int(a.size / ec)
    he = h.reshape(ne, int(ec / a.cell), ne, int(ec / a.cell)).mean((1, 3)) if (a.size / ec).is_integer() and (ec / a.cell).is_integer() else None
    assert he is not None, 'size must be a multiple of 60 m and 60 m of cell'
    zs, xs, lv, wk = [], [], [], []
    for st in a.stands.split(','):
        lvl, nst = st.split(':')
        lvl, nst = float(lvl), int(math.ceil(float(nst) / 2))
        land = he > lvl
        shore = land & nd.binary_dilation(~land)
        iz, ix = np.nonzero(shore)
        for _ in range(nst):
            zs.append((iz + 0.5) * ec); xs.append((ix + 0.5) * ec)
            lv.append(np.full(len(iz), lvl)); wk.append(np.full(len(iz), 2.0))
    np.savez(os.path.join(a.out, 'history.npz'), z=np.concatenate(zs), x=np.concatenate(xs),
             level=np.concatenate(lv), work=np.concatenate(wk), cellMeters=ec)
    cfg['tubes'] = dict(cfg['tubes'], enabled=False) if cfg.get('tubes') else None
    step, shape = bv.prepare(a.out, cfg)
    np.save(os.path.join(a.out, 'volume-prep', 'bias.npy'), np.zeros(shape, np.float32))
    print(f'block {a.size:.0f} m at {a.cell:g} m: {a.rock} {a.thick:g} m, coast at x = {x0:.0f} m, stands {a.stands}')


if __name__ == '__main__':
    main()
