#!/usr/bin/env python3
"""Is each river's water drawn above the ground the page draws?

Reads the packaged ground and water (assets/island, as the browser gets them: groundfile.py) and
rivers.json. For each river, on a 2 m grid over its course:
  ribbon    the river's own mesh (the highest of it over each node)
  ground    the ground's mesh (the highest of it over each node)
A node of the ribbon is `buried` where the ground stands above it. Also, at each point of the course,
the ground's height less the course's surface (rivers.json): at the middle, and at the two edges.

usage: python rivercheck.py [--assets DIR] [--out FILE.json] [--png FILE.png]
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import groundfile  # noqa: E402
import numba as nb  # noqa: E402


@nb.njit(cache=True)
def raster_top(pos, tris, x0, z0, h, nx, nz):
    H = np.full((nz, nx), -np.inf, np.float32)
    for t in range(tris.shape[0]):
        a, b, c = tris[t, 0], tris[t, 1], tris[t, 2]
        ax, ay, az = pos[a, 0], pos[a, 1], pos[a, 2]
        bx, by, bz = pos[b, 0], pos[b, 1], pos[b, 2]
        cx, cy, cz = pos[c, 0], pos[c, 1], pos[c, 2]
        d = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz)
        if d == 0.0:
            continue
        i0 = max(0, int(np.ceil((min(ax, bx, cx) - x0) / h))); i1 = min(nx - 1, int(np.floor((max(ax, bx, cx) - x0) / h)))
        j0 = max(0, int(np.ceil((min(az, bz, cz) - z0) / h))); j1 = min(nz - 1, int(np.floor((max(az, bz, cz) - z0) / h)))
        for j in range(j0, j1 + 1):
            z = z0 + j * h
            for i in range(i0, i1 + 1):
                x = x0 + i * h
                u = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / d
                v = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / d
                if u < -1e-9 or v < -1e-9 or u + v > 1.0 + 1e-9:
                    continue
                y = u * ay + v * by + (1.0 - u - v) * cy
                if y > H[j, i]:
                    H[j, i] = y
    return H


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--assets', default=os.path.join(HERE, '..', '..', '..', 'assets', 'island'))
    ap.add_argument('--out', default=None)
    ap.add_argument('--step', type=float, default=2.0)
    args = ap.parse_args()
    try:
        import psutil
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS if os.name == 'nt' else 10)
    except Exception:
        pass
    assets = os.path.abspath(args.assets)
    g = groundfile.load(assets)
    pos, tris = g['pos'].astype(np.float64), g['tris']
    tx = pos[tris, 0]; tz = pos[tris, 2]
    tx0, tx1, tz0, tz1 = tx.min(1), tx.max(1), tz.min(1), tz.max(1)
    del tx, tz
    ribbons = [(p.astype(np.float64), t) for kind, p, t in g['water'] if kind == 2 and len(p)]
    rivers = json.load(open(os.path.join(assets, 'rivers.json')))
    h = args.step
    rows = []
    for ri, pts in enumerate(rivers):
        p = np.array(pts, np.float64)
        pad = p[:, 3].max() + 8
        x0 = np.floor((p[:, 0].min() - pad) / h) * h; z0 = np.floor((p[:, 1].min() - pad) / h) * h
        nx = int((p[:, 0].max() + pad - x0) / h) + 2; nz = int((p[:, 1].max() + pad - z0) / h) + 2
        x1, z1 = x0 + nx * h, z0 + nz * h
        m = (tx1 >= x0) & (tx0 <= x1) & (tz1 >= z0) & (tz0 <= z1)
        G = raster_top(pos, tris[m], x0, z0, h, nx, nz)
        R = np.full((nz, nx), -np.inf, np.float32)
        for rp, rt in ribbons:
            if rp[:, 0].max() < x0 or rp[:, 0].min() > x1 or rp[:, 2].max() < z0 or rp[:, 2].min() > z1:
                continue
            R = np.maximum(R, raster_top(rp, rt, x0, z0, h, nx, nz))
        # this river's own strip only (others' ribbons may cross the box): nodes within the half width of the course
        t = np.gradient(p[:, :2], axis=0); t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
        n = np.c_[-t[:, 1], t[:, 0]]

        def at(F, xy):
            i = np.clip(np.round((xy[:, 0] - x0) / h).astype(int), 0, nx - 1); j = np.clip(np.round((xy[:, 1] - z0) / h).astype(int), 0, nz - 1)
            return F[j, i]
        prof = {}
        for name, s in (('mid', 0.0), ('half', 0.5), ('halfR', -0.5), ('edge', 0.9), ('edgeR', -0.9)):
            xy = p[:, :2] + n * p[:, 3:4] * s
            gg, rr = at(G, xy), at(R, xy)
            prof[name] = (gg, rr)
        land = p[:, 2] > 0.05   # (the course's last points are at the sea)
        gm, rm = prof['mid']
        ok = np.isfinite(gm) & np.isfinite(rm) & land
        across = np.stack([prof[k][0] - prof[k][1] for k in prof])   # ground less ribbon, five places across
        okA = np.isfinite(across).all(0) & land
        buried_any = (across > 0).any(0) & okA
        buried_all = (across > 0).all(0) & okA
        seg = np.r_[np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1), 0]
        rows.append({
            'river': ri, 'points': len(p), 'km': round(seg.sum() / 1000, 2), 'from': [round(p[0, 0]), round(p[0, 1])], 'to': [round(p[-1, 0]), round(p[-1, 1])],
            'halfWidth': [round(p[:, 3].min(), 1), round(p[:, 3].max(), 1)],
            'noRibbon_km': round(seg[~np.isfinite(rm) & land].sum() / 1000, 2),
            'buriedAny_km': round(seg[buried_any].sum() / 1000, 2), 'buriedAll_km': round(seg[buried_all].sum() / 1000, 2),
            # the ground at the middle less the course's surface (negative: a bed below the water), and less the ribbon as drawn
            'bed_p10_p50_p90': [round(float(v), 2) for v in np.percentile((gm - p[:, 2])[ok], [10, 50, 90])] if ok.any() else None,
            'ribbonOverSurface_p50_p90_max': [round(float(v), 2) for v in np.percentile((rm - p[:, 2])[ok], [50, 90, 100])] if ok.any() else None,
            'worst': None if not buried_any.any() else (lambda k: {'x': round(p[k, 0]), 'z': round(p[k, 1]), 'groundOverRibbon': round(float(across[:, k].max()), 2), 'surface': p[k, 2]})(int(np.argmax(np.where(buried_any, across.max(0), -9)))),
        })
        r = rows[-1]
        print(f"{ri:3d} {r['km']:6.2f} km  buried anywhere across {r['buriedAny_km']:5.2f}  wholly {r['buriedAll_km']:5.2f}  no ribbon {r['noRibbon_km']:5.2f}  bed {r['bed_p10_p50_p90']}  worst {r['worst']}", flush=True)
    km = sum(r['km'] for r in rows)
    print(f"all: {km:.1f} km; buried anywhere across {sum(r['buriedAny_km'] for r in rows):.1f} km; wholly {sum(r['buriedAll_km'] for r in rows):.1f} km; no ribbon {sum(r['noRibbon_km'] for r in rows):.1f} km")
    if args.out:
        json.dump(rows, open(args.out, 'w'), indent=1)


if __name__ == '__main__':
    main()
