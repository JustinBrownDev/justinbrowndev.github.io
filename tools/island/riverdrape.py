#!/usr/bin/env python3
"""The rivers' water laid on the ground the page draws (lod/water.bin.gz's ribbons).

The bake lays a river's ribbon on the 2D height map's carved channel; the ground the page draws is
the volume's mesh, which in places stands above that channel (diag/rivercheck.py: the ground stood
above the water across the whole channel on 72 of full-g3's 530 km). Here the water finds its level
on the packaged ground itself:

  bed      the lowest ground across the channel at each point of the course (the middle `across` of its width)
  level    the course's surface (rivers.json), or the bed + liftMeters where that is higher; then, from the
           mouth upstream, never lower than the water below it (water stands behind a sill; it does not
           run uphill)
  ribbon   flat across at that level, out to the banks: where the ground first stands above the level, going
           outward from the course's half width (the bake's carve is wider than the course). Where a bar
           stands above the level the ground shows through. With it goes the ground under each of its
           points (kind 3 in water.bin: the same points, y the ground's), so the page knows the water's depth;
           in the middle no less than depthPerWidth x the course's width

Where the bed stands more than maxRaiseMeters above the course's surface the two bakes disagree by more
than a sill (a roof over the stream, a wall of the volume across it): the water is left where the course
has it, under the ground, and the reach is counted (`left`).

Settings: lod.json "rivers". Used by build-lod.py; alone, it writes lod/water.bin.gz again from the
packaged ground:   python riverdrape.py [--assets DIR] [--report FILE.json]
"""
import argparse
import gzip
import json
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import groundfile  # noqa: E402
import numba as nb  # noqa: E402
from scipy import ndimage as nd  # noqa: E402

DEFAULTS = {'liftMeters': 0.3, 'maxRaiseMeters': 4.0, 'gridMeters': 1.0, 'across': 0.8, 'samples': 17, 'bankMeters': 25.0, 'edgeMeters': 1.5, 'depthMaxMeters': 20.0, 'depthPerWidth': 0.04}


@nb.njit(cache=True)
def raster_top(pos, tris, x0, z0, h, nx, nz):
    """The highest ground over each node (x0 + i h, z0 + j h) of a grid: (nz, nx) float32, -inf where none."""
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


def drape(pos, tris, rivers, cfg=None, log=print):
    """-> ([(pos (n, 3) float64, tris (m, 3) int32, bed (n, 3): the ground under each point)] one ribbon a river, report rows)."""
    cfg = {**DEFAULTS, **(cfg or {})}
    h, lift, cap = cfg['gridMeters'], cfg['liftMeters'], cfg['maxRaiseMeters']
    tx, tz = pos[tris, 0], pos[tris, 2]
    tx0, tx1, tz0, tz1 = tx.min(1), tx.max(1), tz.min(1), tz.max(1)
    del tx, tz
    S = np.linspace(-cfg['across'], cfg['across'], cfg['samples'])
    out, rows = [], []
    for ri, pts in enumerate(rivers):
        p = np.array(pts, np.float64)
        if len(p) < 2:
            continue
        pad = p[:, 3].max() + cfg['bankMeters'] + 4
        x0 = np.floor((p[:, 0].min() - pad) / h) * h; z0 = np.floor((p[:, 1].min() - pad) / h) * h
        nx = int((p[:, 0].max() + pad - x0) / h) + 2; nz = int((p[:, 1].max() + pad - z0) / h) + 2
        m = (tx1 >= x0) & (tx0 <= x0 + nx * h) & (tz1 >= z0) & (tz0 <= z0 + nz * h)
        G = raster_top(pos, tris[m], x0, z0, h, nx, nz)
        t = np.gradient(p[:, :2], axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
        n = np.c_[-t[:, 1], t[:, 0]]

        def ground(s, more=0.0):
            xy = p[:, :2] + n * (p[:, 3:4] * s + more)
            return G[np.clip(np.round((xy[:, 1] - z0) / h).astype(int), 0, nz - 1), np.clip(np.round((xy[:, 0] - x0) / h).astype(int), 0, nx - 1)]
        A = np.array([ground(s) for s in S])
        A[~np.isfinite(A)] = np.inf
        bed = A.min(0)
        surf = p[:, 2]
        need = np.where(np.isfinite(bed), bed + lift, surf)
        left = need - surf > cap                    # (not a sill: the bakes disagree; the water stays where the course has it)
        sea = surf <= 0.0                           # (the course's end, at the sea's level: the sea's own surface)
        level = np.where(left | sea, surf, np.maximum(surf, need))
        level = np.maximum.accumulate(level[::-1])[::-1]    # from the mouth upstream: never lower than the water below
        level = np.where(sea, surf, level)
        # The ribbon: three points across (an edge, the middle, an edge). An edge lies where the ground first stands above
        # the level going outward from the course's half width (the bake's carve is wider than the course: the water
        # reaches the bank), edgeMeters into the bank; with no bank within bankMeters (a low side), at the half width
        # (`open`). With each point goes the ground under it (the middle: the bed), so the page knows the water's depth.
        bank = int(round(cfg['bankMeters'] / h))
        v, bedv, open_ = np.empty((3 * len(p), 3)), np.empty((3 * len(p), 3)), np.zeros(len(p), bool)
        for s, sign in ((0, 1), (2, -1)):
            Gk = np.array([ground(sign, sign * k * h) for k in range(bank + 1)])
            over = Gk >= level
            found = over.any(0) & ~sea
            off = np.where(found, over.argmax(0) * h + cfg['edgeMeters'], 0.0)
            off = nd.maximum_filter1d(off, 3, mode='nearest')    # (a point's bank found a step late does not notch the edge)
            open_ |= ~found & ~sea
            xy = p[:, :2] + n * (p[:, 3:4] + off[:, None]) * sign
            ge = G[np.clip(np.round((xy[:, 1] - z0) / h).astype(int), 0, nz - 1), np.clip(np.round((xy[:, 0] - x0) / h).astype(int), 0, nx - 1)]
            v[s::3] = np.c_[xy[:, 0], level, xy[:, 1]]
            bedv[s::3] = np.c_[xy[:, 0], np.where(np.isfinite(ge), ge, level), xy[:, 1]]
        v[1::3] = np.c_[p[:, 0], level, p[:, 1]]
        # the middle's depth: the mesh's, or what a river of this width has where that is more (depth goes with width:
        # hydraulic geometry; the mesh cannot hold a bed a metre under a sill it draws 0.3 m under the water)
        deep = np.maximum(np.where(np.isfinite(bed), level - bed, 0.0), cfg['depthPerWidth'] * 2 * p[:, 3])
        bedv[1::3] = np.c_[p[:, 0], level - deep, p[:, 1]]
        bedv[:, 1] = np.clip(bedv[:, 1], v[:, 1] - cfg['depthMaxMeters'], v[:, 1] + 2.0)
        k = np.arange(len(p) - 1) * 3
        tri = np.r_[np.c_[k, k + 3, k + 1], np.c_[k + 1, k + 3, k + 4], np.c_[k + 1, k + 4, k + 2], np.c_[k + 2, k + 4, k + 5]].astype(np.int32)
        out.append((v, tri, bedv))
        seg = np.r_[np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1), 0] / 1000
        land = ~sea
        under = (bed > level) & land                # the whole middle of the channel under the ground, as drawn now
        was = (bed > surf) & land                   # ... and as the course had it
        # how far the water stands over its lower bank (the ground bankMeters outside the ribbon: the bake's carve is wider
        # than the ribbon): a sheet in the air where this is large
        hover = np.maximum(level - np.minimum(ground(1, cfg['bankMeters']), ground(-1, -cfg['bankMeters'])), 0)
        hover[~np.isfinite(hover)] = 0
        rows.append({'river': ri, 'km': round(float(seg.sum()), 2), 'wasUnder_km': round(float(seg[was].sum()), 2), 'under_km': round(float(seg[under].sum()), 2),
                     'left_km': round(float(seg[left & land].sum()), 2), 'raised_km': round(float(seg[(level > surf + 0.01)].sum()), 2),
                     'raise_p50_p90_max': [round(float(x), 2) for x in np.percentile((level - surf)[level > surf + 0.01], [50, 90, 100])] if (level > surf + 0.01).any() else None,
                     'openEdge_km': round(float(seg[open_ & land].sum()), 2), 'hover_over1m_km': round(float(seg[(hover > 1) & land].sum()), 2), 'hover_max': round(float(hover[land].max()) if land.any() else 0, 2),
                     'leftWorst': None if not (left & land).any() else (lambda j: {'x': round(p[j, 0]), 'z': round(p[j, 1]), 'bedOverSurface': round(float((bed - surf)[j]), 1)})(int(np.argmax(np.where(left & land, bed - surf, -1))))})
    tot = lambda key: sum(r[key] for r in rows)
    log(f"rivers: {len(rows)}, {tot('km'):.1f} km; the channel's middle under the ground: was {tot('wasUnder_km'):.1f} km, now {tot('under_km'):.1f} km "
        f"(left, over {cap} m: {tot('left_km'):.1f} km); raised {tot('raised_km'):.1f} km; an edge with no bank {tot('openEdge_km'):.1f} km; water over 1 m above its lower bank {tot('hover_over1m_km'):.1f} km")
    return out, rows


def pad4(b):
    return b + b'\0' * (-len(b) % 4)


def pack_water(meshes):
    """[(kind, pos, tris)] -> the bytes of water.bin.gz ('ISL2')."""
    blobs = []
    for kind, p, t in meshes:
        org = p.min(0).astype(np.float32)
        size = np.maximum(p.max(0) - org, 1e-3).astype(np.float32)
        q = np.rint((p - org) / (size.astype(np.float64) / 65535)).astype('<u2')
        ib = 2 if len(p) <= 65536 else 4
        blobs.append(struct.pack('<4I', kind, len(p), len(t), ib) + org.tobytes() + size.tobytes() + pad4(q.tobytes())
                     + pad4(t.astype('<u2' if ib == 2 else '<u4').tobytes()))
    return gzip.compress(struct.pack('<II', 0x324c5349, len(blobs)) + b''.join(blobs), 6, mtime=0)


def water_meshes(g, assets, cfg=None, log=print):
    """The packaged water with the rivers laid again: [(kind, pos, tris)], report rows."""
    rivers = json.load(open(os.path.join(assets, 'rivers.json')))
    ribbons, rows = drape(g['pos'].astype(np.float64), g['tris'], rivers, cfg, log)
    # a river is two meshes: its ribbon (kind 2), then the ground under each of its points (kind 3, no triangles)
    none = np.zeros((0, 3), np.int32)
    return [(k, p, t) for k, p, t in g['water'] if k == 1] + [m for p, t, b in ribbons for m in ((2, p, t), (3, b, none))], rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--assets', default=os.path.join(HERE, '..', '..', 'assets', 'island'))
    ap.add_argument('--config', default=os.path.join(HERE, 'lod.json'))
    ap.add_argument('--report', default=None)
    ap.add_argument('--dry', action='store_true', help='measure only: write nothing')
    args = ap.parse_args()
    try:
        import psutil
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS if os.name == 'nt' else 10)
    except Exception:
        pass
    assets = os.path.abspath(args.assets)
    cfg = json.load(open(args.config)).get('rivers')
    meshes, rows = water_meshes(groundfile.load(assets), assets, cfg)
    if args.report:
        json.dump(rows, open(args.report, 'w'), indent=1)
    if not args.dry:
        with open(os.path.join(assets, 'lod', 'water.bin.gz'), 'wb') as fh:
            fh.write(pack_water(meshes))
        print('wrote', os.path.join(assets, 'lod', 'water.bin.gz'))


if __name__ == '__main__':
    main()
