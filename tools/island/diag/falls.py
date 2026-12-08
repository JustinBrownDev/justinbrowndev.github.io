"""Waterfalls in a heightmap: where a stream drops steeply.

  python diag/falls.py BAKE_OR_NPZ [--min-km2 0.3] [--png out.png]

The model has no waterfall rule: a fall is where the landform puts a stream
over a step. Real ones on high islands: hanging valleys whose streams
leave the plateau over a sea cliff (Moloka'i's north shore: Kahiwa,
Papalaua), amphitheatre headwalls (Hi'ilawe, 440 m, at the head of
Waipi'o), knickpoints where a stream crosses a hard flow or a fault.
Routes water over the ground (rain uniform, or the bake's own if it has
one), follows every stream (draining at least --min-km2) down to the sea,
and marks where it falls: a run of channel steeper than 35 degrees
(cell to cell) dropping at least 20 m. Each fall: its height, its
catchment, and where it is: into the sea (its foot within 2 cells of the
sea), at a valley head (the ground beside its lip within 200 m stands
higher than the lip on both sides... a box canyon), else on the stream.
Reads an evolution.npz (a bake dir), or any npz with 'height' and 'cell'.
"""
import argparse, os, sys
import numpy as np
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import hydro  # noqa: E402


def falls(h, cell, min_km2=0.3, rain=None, sea_level=0.0, steep_deg=35.0, min_drop=20.0):
    H, W = h.shape
    sea = h <= sea_level
    lab, n = nd.label(sea)
    # the sea is what touches the map's edge
    edge_l = np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]])
    outlet = np.isin(lab, edge_l[edge_l > 0])
    f, order = hydro.route(h, outlet)
    recv, dist = hydro.receivers(f, outlet)
    w = (np.ones_like(h) if rain is None else rain) * cell * cell
    A = hydro.accumulate(order, recv, w.ravel())
    river = (A >= min_km2 * 1e6) & ~outlet.ravel()
    hf = h.ravel()
    tanS = np.tan(np.radians(steep_deg))
    # each river cell's drop to its receiver, per metre
    idx = np.nonzero(river)[0]
    r = recv[idx]
    ok = r >= 0
    idx, r = idx[ok], r[ok]
    dd = dist[idx] * cell
    steep = np.zeros(H * W, bool)
    steep[idx] = (hf[idx] - hf[r]) / np.maximum(dd, 1e-9) > tanS
    # chain the steep cells into falls: from each steep cell whose upstream neighbour (any river cell
    # draining into it) isn't steep, follow the receivers while steep
    up_steep = np.zeros(H * W, bool)
    up_steep[recv[steep & (recv >= 0)][recv[steep & (recv >= 0)] >= 0]] = True
    heads = np.nonzero(steep & ~up_steep)[0]
    seaD = nd.distance_transform_edt(~outlet) * cell
    out = []
    for hd in heads:
        i = hd
        cells = []
        while i >= 0 and steep[i]:
            cells.append(i)
            i = recv[i]
        foot = i if i >= 0 else cells[-1]
        drop = hf[hd] - hf[foot]
        if drop < min_drop:
            continue
        y, x = divmod(hd, W)
        fy, fx = divmod(foot, W)
        # where: into the sea, at a valley head (a box canyon: the lip's ground falls away to the
        # foot but the rim beside it within 200 m stands higher), on the stream
        into_sea = seaD[fy, fx] <= 2 * cell
        rr = max(1, int(200 / cell))
        y0, y1, x0, x1 = max(0, y - rr), min(H, y + rr + 1), max(0, x - rr), min(W, x + rr + 1)
        rim = np.percentile(h[y0:y1, x0:x1], 90)
        head = (not into_sea) and rim > hf[hd] + 0.5 * drop
        kind = 'sea' if into_sea else ('head' if head else 'stream')
        out.append(dict(y=y, x=x, drop=float(drop), km2=float(A[hd] / 1e6), kind=kind, top=float(hf[hd])))
    return out, A.reshape(H, W), river.reshape(H, W)


def summary(fs):
    if not fs:
        return 'no waterfalls'
    d = np.array([f['drop'] for f in fs])
    kinds = {k: sum(f['kind'] == k for f in fs) for k in ('sea', 'head', 'stream')}
    big = sorted(fs, key=lambda f: -f['drop'])[:5]
    return (f'{len(fs)} waterfalls (into the sea {kinds["sea"]}, at valley heads {kinds["head"]}, on streams {kinds["stream"]}); '
            f'height p50/p90/max {np.percentile(d, 50):.0f}/{np.percentile(d, 90):.0f}/{d.max():.0f} m; tallest: '
            + ', '.join(f'{f["drop"]:.0f} m ({f["kind"]}, {f["km2"]:.1f} km2)' for f in big))


def main():
    import ledger
    ledger.start('falls', sys.argv[1:])
    ap = argparse.ArgumentParser()
    ap.add_argument('src')
    ap.add_argument('--min-km2', type=float, default=0.3)
    ap.add_argument('--png')
    a = ap.parse_args()
    p = os.path.join(a.src, 'evolution.npz') if os.path.isdir(a.src) else a.src
    d = np.load(p)
    h = d['height'].astype(np.float64)
    cell = float(d['cellMeters'] if 'cellMeters' in d else d['cell'])
    fs, A, river = falls(h, cell, a.min_km2)
    print(summary(fs))
    if a.png:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        from matplotlib.colors import LightSource
        fig, ax = plt.subplots(1, 1, figsize=(9, 11))
        ax.imshow(LightSource(315, 35).shade(np.clip(h, -500, None), plt.cm.gist_earth, vert_exag=2, dx=cell, dy=cell))
        ax.contour(h, [0], colors='b', linewidths=0.4)
        col = {'sea': 'c', 'head': 'r', 'stream': 'y'}
        for f in fs:
            ax.plot(f['x'], f['y'], 'o', ms=2 + f['drop'] / 40, mfc='none', mec=col[f['kind']])
        ax.set_title('waterfalls: cyan into the sea, red valley heads, yellow on streams (size: height)')
        fig.tight_layout()
        fig.savefig(a.png, dpi=70)


if __name__ == '__main__':
    sys.exit(main())
