"""Dike walls in a baked mesh: how high they stand and how even their crests are.

  python diag/dikewall.py BAKEDIR [--set key.path=json ...] [--png OUT.png] [--window x0,z0,x1,z1]

A dike is a hard vertical sheet a few metres wide (geology.dikes); the
volume's weathering leaves it standing as a wall. Sampled at single points
of a grid coarser than the sheet, the wall comes out in beads: a row of
teeth along its line (full-g3: thousands of them, 5-8 m high, a tooth every
12-30 m). This reads ground.bin (BAKEDIR/ground.bin or .gz), finds the
dikes' centre lines from the same geology the bake used (island.json and
--set), and measures the ground's top along each against the ground 12 m to
either side:

  wall     how far the crest stands above its sides (m): p10 / p50 / p90
  teeth    the crest's unevenness along the line: the p10..p90 spread of the
           wall's height about its 60 m running median (m), and the share of
           the wall's own height that is (0 = an even wall, ~1 = all teeth)

A defect measure, not a quality one: an even wall and no wall both score 0
teeth; read it with the wall's height.
"""
import argparse, gzip, json, os, struct, sys
import numpy as np
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
ISL = os.path.dirname(HERE)
sys.path.insert(0, ISL)
import geology  # noqa: E402


def load_ground(path):
    buf = (gzip.open(path, 'rb') if path.endswith('.gz') else open(path, 'rb')).read()
    count = struct.unpack_from('<I', buf, 4)[0]
    o = 8
    pad = lambda n: (n + 3) & ~3
    P, T, base = [], [], 0
    for _ in range(count):
        kind, nv, nt, ib = struct.unpack_from('<4I', buf, o)
        f = np.frombuffer(buf, '<f4', 6, o + 16).astype(np.float64)
        o += 40
        q = np.frombuffer(buf, '<u2', nv * 3, o).reshape(-1, 3)
        o += pad(nv * 6)
        if kind == 0:
            o += pad(nv * 3) + pad(nv)
        t = np.frombuffer(buf, '<u2' if ib == 2 else '<u4', nt * 3, o).reshape(-1, 3).astype(np.int64)
        o += pad(nt * 3 * ib)
        if kind == 0:
            P.append(f[:3] + q * (f[3:] / 65535))
            T.append(t + base)
            base += nv
    return np.concatenate(P), np.concatenate(T)


def top_grid(P, T, x0, z0, nx, nz, g):
    """The mesh's highest point over each cell centre of a g-metre grid (NaN: none)."""
    top = np.full((nz, nx), np.nan)
    a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    lo = np.minimum(np.minimum(a, b), c)
    hi = np.maximum(np.maximum(a, b), c)
    keep = (hi[:, 0] >= x0) & (lo[:, 0] <= x0 + nx * g) & (hi[:, 2] >= z0) & (lo[:, 2] <= z0 + nz * g)
    for A, B, C, l, h in zip(a[keep], b[keep], c[keep], lo[keep], hi[keep]):
        i0, i1 = max(0, int(np.ceil((l[0] - x0) / g - 0.5))), min(nx - 1, int(np.floor((h[0] - x0) / g - 0.5)))
        j0, j1 = max(0, int(np.ceil((l[2] - z0) / g - 0.5))), min(nz - 1, int(np.floor((h[2] - z0) / g - 0.5)))
        if i1 < i0 or j1 < j0:
            continue
        xs = x0 + (np.arange(i0, i1 + 1) + 0.5) * g
        zs = z0 + (np.arange(j0, j1 + 1) + 0.5) * g
        X, Z = np.meshgrid(xs, zs)
        d = (B[2] - C[2]) * (A[0] - C[0]) + (C[0] - B[0]) * (A[2] - C[2])
        if d == 0:
            continue
        u = ((B[2] - C[2]) * (X - C[0]) + (C[0] - B[0]) * (Z - C[2])) / d
        v = ((C[2] - A[2]) * (X - C[0]) + (A[0] - C[0]) * (Z - C[2])) / d
        m = (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9)
        if not m.any():
            continue
        y = u * A[1] + v * B[1] + (1 - u - v) * C[1]
        sub = top[j0:j1 + 1, i0:i1 + 1]
        sub[m] = np.fmax(sub[m], y[m])
    return top


def measure(P, T, geo, window=None, g=1.0, side=12.0, run=60.0, min_y=3.0):
    if window is None:
        window = (P[:, 0].min(), P[:, 2].min(), P[:, 0].max(), P[:, 2].max())
    x0, z0, x1, z1 = window
    nx, nz = int((x1 - x0) / g), int((z1 - z0) / g)
    top = top_grid(P, T, x0, z0, nx, nz, g)
    X, Z = np.meshgrid(x0 + (np.arange(nx) + 0.5) * g, z0 + (np.arange(nz) + 0.5) * g)
    dk = geology.dikes(X, Z, geo)
    # the sides: the ground `side` metres either way across the sheet (its normal is (cos a, sin a) in x, z)
    a = np.radians(geo['dikeAngle'])
    s = side / g
    at = lambda k: nd.map_coordinates(np.nan_to_num(top, nan=-1e9), [np.arange(nz)[:, None] + k * s * np.sin(a) + 0 * X,
                                                                    np.arange(nx)[None, :] + k * s * np.cos(a) + 0 * X], order=1, mode='nearest')
    l, r = at(-1), at(1)
    wall = top - 0.5 * (l + r)
    ok = np.isfinite(top) & (l > -1e8) & (r > -1e8) & (top > min_y) & (np.minimum(l, r) > min_y)
    # the centre line: the sheet's maximum across itself
    crest = ok & (dk > 0.6) & (dk >= nd.maximum_filter(dk, footprint=np.ones((1, int(2 * s) + 1), bool)) - 1e-12)
    # along the line: rotate so the sheet runs along one axis, bin by plane and by position along it
    u = (X * np.cos(a) + Z * np.sin(a))
    v = (-X * np.sin(a) + Z * np.cos(a))
    lab, n = nd.label(nd.binary_dilation(crest, iterations=2))
    walls, teeth = [], []
    for k in range(1, n + 1):
        m = crest & (lab == k)
        if m.sum() < 40 / g:
            continue
        o = np.argsort(v[m])
        w = wall[m][o]
        vv = v[m][o]
        # one value per metre along the line
        b = np.floor((vv - vv[0]) / g).astype(np.int64)
        wm = np.full(b[-1] + 1, np.nan)
        np.fmax.at(wm, b, w)
        wm = wm[np.isfinite(wm)]
        if len(wm) < 40 / g:
            continue
        med = nd.median_filter(wm, size=int(run / g) | 1, mode='nearest')
        walls.append(wm)
        teeth.append(wm - med)
    if not walls:
        return None, (top, dk, crest, wall, window)
    W, D = np.concatenate(walls), np.concatenate(teeth)
    q = lambda v_, p: float(np.percentile(v_, p))
    stood = W > 1.0   # where a wall stands at all
    res = {'lines': len(walls), 'metres': int(len(W) * g), 'wall': [round(q(W, p), 2) for p in (10, 50, 90)],
           'teeth': round(q(D, 90) - q(D, 10), 2), 'stoodShare': round(float(stood.mean()), 3)}
    res['teethShare'] = round(res['teeth'] / max(res['wall'][2], 1e-6), 2)
    return res, (top, dk, crest, wall, window)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('bake')
    ap.add_argument('--set', action='append', default=[])
    ap.add_argument('--png')
    ap.add_argument('--window')
    ap.add_argument('--min-y', type=float, default=3.0)
    args = ap.parse_args()
    cfg = json.load(open(os.path.join(ISL, 'island.json')))
    for kv in args.set:
        k, v = kv.split('=', 1)
        d = cfg
        *path, last = k.split('.')
        for p_ in path:
            d = d[p_]
        d[last] = json.loads(v)
    path = args.bake if os.path.isfile(args.bake) else os.path.join(args.bake, 'ground.bin')
    if not os.path.exists(path):
        path += '.gz'
    P, T = load_ground(path)
    window = tuple(map(float, args.window.split(','))) if args.window else None
    res, (top, dk, crest, wall, window) = measure(P, T, cfg['geology'], window, min_y=args.min_y)
    print(json.dumps(res))
    if args.png:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        gy, gx = np.gradient(np.nan_to_num(top, nan=0.0))
        sh = np.clip((0.5 * gx + 0.5 * gy + 0.7) / np.sqrt(gx * gx + gy * gy + 1) / 0.99, 0, 1)
        x0, z0, x1, z1 = window
        fig, ax = plt.subplots(1, 2, figsize=(20, 10))
        ax[0].imshow(sh, cmap='gray', extent=(x0, x1, z1, z0), vmin=0, vmax=1)
        ax[0].set_title('the mesh from above (lit from the north-west)')
        im = ax[1].imshow(np.where(np.isfinite(top), wall, np.nan), cmap='RdBu_r', vmin=-8, vmax=8, extent=(x0, x1, z1, z0))
        ax[1].contour(np.linspace(x0, x1, dk.shape[1]), np.linspace(z0, z1, dk.shape[0]), dk, levels=[0.5], colors='k', linewidths=0.3)
        ax[1].set_title('ground above its sides 12 m across the dikes (m); dikes outlined  ' + json.dumps(res))
        plt.colorbar(im, ax=ax[1], shrink=0.7)
        for a_ in ax:
            a_.set_xlabel('x east (m)')
            a_.set_ylabel('z south (m)')
            a_.grid(alpha=0.3)
        plt.savefig(args.png, dpi=70, bbox_inches='tight')


if __name__ == '__main__':
    main()
