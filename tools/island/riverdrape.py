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

FALL_DEFAULTS = {'sideMeters': 15, 'backMeters': 30, 'aheadMeters': 30, 'aheadPerDrop': 0.6, 'minSlope': 0.7, 'minShare': 0.4, 'minMeters': 8.0, 'stepMeters': 2.0,
                 'runoffMetersPerYear': 2.5, 'widthPerSqrtCms': 4.0, 'minWidth': 1.0, 'smoothMeters': 3.0, 'shareMeters': 12.0}
LAKE_DEFAULTS = {'gridMeters': 2.0, 'padMeters': 304.0, 'cellMeters': 16.0, 'touchMeters': 16.0, 'minDepthMeters': 0.3, 'minHa': 0.2}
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


def lakes(pos, tris, water, cfg=None, log=print):
    """The lakes laid on the packaged ground. The bake's lake meshes (kind 1) say where the lakes are; the ground the
    page draws has its own basin at each, with its own lip (on full-g3 the bake's level stood from 10 m under to 3 m
    over it, and a third of the lakes' area was drawn under the ground). A closed basin fills to its lip: each basin
    of the drawn ground that a bake's lake touches (deeper than minDepthMeters somewhere, at least minHa) is a lake at
    its spill level. -> ([{level, x0, z0, h, mask, pos, tris}], report rows)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from skimage.morphology import reconstruction
    cfg = {**LAKE_DEFAULTS, **(cfg or {})}
    h, pad, cell = cfg['gridMeters'], cfg['padMeters'], cfg['cellMeters']
    tx, tz = pos[tris, 0], pos[tris, 2]
    tx0, tx1, tz0, tz1 = tx.min(1), tx.max(1), tz.min(1), tz.max(1)
    del tx, tz
    out, rows, seen = [], [], []
    for kind, p, t in water:
        if kind != 1 or not len(t):
            continue
        p = p.astype(np.float64)
        _, inv = np.unique(np.round(p * 4).astype(np.int64), axis=0, return_inverse=True)
        tt = inv.ravel()[t]
        n = int(tt.max()) + 1
        A = coo_matrix((np.ones(len(tt) * 3), (np.r_[tt[:, 0], tt[:, 1], tt[:, 2]], np.r_[tt[:, 1], tt[:, 2], tt[:, 0]])), shape=(n, n))
        nc, lab = connected_components(A, directed=False)
        tl = lab[tt[:, 0]]
        for c in range(nc):
            tc = t[tl == c]
            v = p[np.unique(tc)]
            was = float(np.median(v[:, 1]))
            x0 = np.floor((v[:, 0].min() - pad) / cell) * cell; z0 = np.floor((v[:, 2].min() - pad) / cell) * cell
            f = int(round(cell / h))
            nx = (int((v[:, 0].max() + pad - x0) / cell) + 1) * f; nz = (int((v[:, 2].max() + pad - z0) / cell) + 1) * f
            m = (tx1 >= x0) & (tx0 <= x0 + nx * h) & (tz1 >= z0) & (tz0 <= z0 + nz * h)
            G = raster_top(pos, tris[m], x0, z0, h, nx, nz).astype(np.float64)
            W = np.isfinite(raster_top(p, tc, x0, z0, h, nx, nz))
            hole = ~np.isfinite(G)
            Gc = np.where(hole, 0.0, np.maximum(G, 0.0))        # (the sea stands at 0 m; off the ground, the sea)
            seed = np.full_like(Gc, Gc.max() + 1.0)
            seed[0, :], seed[-1, :], seed[:, 0], seed[:, -1] = Gc[0, :], Gc[-1, :], Gc[:, 0], Gc[:, -1]
            seed[hole] = 0.0
            F = reconstruction(seed, Gc, method='erosion')      # the level water stands at over each node before it runs off the box
            d = F - Gc
            labs, _ = nd.label(d > 0)
            ids = np.unique(labs[nd.binary_dilation(W, iterations=int(round(cfg['touchMeters'] / h)))])
            under_was = float(((was - G)[W & ~hole] < 0).mean()) if (W & ~hole).any() else 0.0
            row = {'x': round(float(v[:, 0].mean())), 'z': round(float(v[:, 2].mean())), 'bakeHa': round(float(W.sum() * h * h / 1e4), 1), 'bakeLevel': round(was, 2),
                   'bakeUnderGround': round(under_was, 2), 'lakes': []}
            for b in ids[ids > 0]:
                mb = labs == b
                level = float(np.median(F[mb]))
                ha = float(mb.sum() * h * h / 1e4)
                if d[mb].max() < cfg['minDepthMeters'] or ha < cfg['minHa'] or level <= 0.3:
                    continue
                ys, xs = np.nonzero(mb)
                at = (round(x0 + xs.mean() * h), round(z0 + ys.mean() * h), round(level, 1))
                if at in seen:      # (two of the bake's lakes in one basin)
                    continue
                seen.append(at)
                # the mesh: squares of cellMeters wherever the basin is, and one more around (the shore is where the ground cuts it)
                coarse = nd.binary_dilation(mb.reshape(nz // f, f, nx // f, f).any((1, 3)), structure=np.ones((3, 3), bool))
                cy, cx = np.nonzero(coarse)
                Wc = nx // f + 1
                corners = np.unique(np.r_[cy * Wc + cx, (cy + 1) * Wc + cx, cy * Wc + cx + 1, (cy + 1) * Wc + cx + 1])
                vid = -np.ones((nz // f + 1) * Wc, np.int64)
                vid[corners] = np.arange(len(corners))
                a, bb, cc, e = vid[cy * Wc + cx], vid[cy * Wc + cx + 1], vid[(cy + 1) * Wc + cx], vid[(cy + 1) * Wc + cx + 1]
                lp = np.c_[x0 + (corners % Wc) * cell, np.full(len(corners), level), z0 + (corners // Wc) * cell]
                out.append({'level': level, 'x0': x0, 'z0': z0, 'h': h, 'mask': mb, 'pos': lp, 'tris': np.r_[np.c_[a, cc, bb], np.c_[bb, cc, e]].astype(np.int32)})
                row['lakes'].append({'ha': round(ha, 1), 'level': round(level, 2), 'depth_p50_max': [round(float(np.median(d[mb])), 2), round(float(d[mb].max()), 1)]})
            rows.append(row)
    n_new = sum(len(r['lakes']) for r in rows)
    log(f"lakes: the bake's {len(rows)} ({sum(r['bakeHa'] for r in rows):.0f} ha, {sum(r['bakeHa'] * r['bakeUnderGround'] for r in rows):.0f} ha of it under the drawn ground); "
        f"on the drawn ground {n_new} basins, {sum(l['ha'] for r in rows for l in r['lakes']):.0f} ha; none found at {sum(1 for r in rows if not r['lakes'])}")
    return out, rows


def lake_level(lks, xy):
    """The level of the lake over each point (x, z), nan where none."""
    lv = np.full(len(xy), np.nan)
    for L in lks:
        nz, nx = L['mask'].shape
        i = np.round((xy[:, 0] - L['x0']) / L['h']).astype(int); j = np.round((xy[:, 1] - L['z0']) / L['h']).astype(int)
        ok = (i >= 0) & (i < nx) & (j >= 0) & (j < nz)
        ok[ok] = L['mask'][j[ok], i[ok]]
        lv[ok] = L['level']
    return lv


def drape(pos, tris, rivers, cfg=None, log=print, lks=()):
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
        lake = lake_level(lks, p[:, :2])            # in a lake, the lake's level (lakes())
        inlake = np.isfinite(lake) & ~sea
        level = np.where(inlake, lake, level)
        left &= ~inlake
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
            # (with no bank the water has no edge to stand against: it thins out to nothing there, as on a flat it would spread)
            bedv[s::3] = np.c_[xy[:, 0], np.where(np.isfinite(ge) & found, ge, level), xy[:, 1]]
        v[1::3] = np.c_[p[:, 0], level, p[:, 1]]
        # the middle's depth: the mesh's, or what a river of this width has where that is more (depth goes with width:
        # hydraulic geometry; the mesh cannot hold a bed a metre under a sill it draws 0.3 m under the water)
        deep = np.maximum(np.where(np.isfinite(bed), level - bed, 0.0), cfg['depthPerWidth'] * 2 * p[:, 3])
        bedv[1::3] = np.c_[p[:, 0], level - deep, p[:, 1]]
        bedv[:, 1] = np.clip(bedv[:, 1], v[:, 1] - cfg['depthMaxMeters'], v[:, 1] + 2.0)
        bedv[np.repeat(inlake, 3), 1] = v[np.repeat(inlake, 3), 1]     # in a lake the water is the lake's: the ribbon has no depth (the page draws nothing of it)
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


def falls(pos, tris, F, cfg=None, log=print):
    """The bake's falls (falls.npy of the lips model, as assets/island-hydro/falls2.json rows: lip x, lip z, foot x,
    foot z, 2D y at the lip, at the foot, drop, pool, drainage km2, age) found on the packaged ground. The lip and
    foot are corners of the 30 m grid the falls were worked on; the ground the page draws has the face somewhere
    near. Along the line from behind the lip to past the foot, the lowest ground within sideMeters of the line at
    each metre (the notch the stream runs in; it moves sideways at most a metre a metre) is the stream's path, and
    the fall is its steepest stretch: the run that drops the most over minSlope (rise over run). A fall whose
    stretch drops less than minShare of the model's drop, or less than minMeters, is not on this ground (`lost`).
    -> (points (n, 3), per point [width m, metres down the path from the lip, the fall's number], report rows).
    Width: the lips model's own (widthPerSqrtCms x sqrt(mean flow), the flow from runoffMetersPerYear over the
    drainage), at least minWidth."""
    cfg = {**FALL_DEFAULTS, **(cfg or {})}
    tx, tz = pos[tris, 0], pos[tris, 2]
    tx0, tx1, tz0, tz1 = tx.min(1), tx.max(1), tz.min(1), tz.max(1)
    del tx, tz
    side, back, h = int(cfg['sideMeters']), int(cfg['backMeters']), 1.0
    P, A, rows = [], [], []
    F = np.asarray(F, np.float64)
    rows = [None] * len(F)
    for k in np.argsort(-F[:, 8], kind='stable'):      # the larger streams first: where two of the bake's falls find one face, it is the larger's
        f = F[k]
        lx, lz, fx, fz, drop, area = f[0], f[1], f[2], f[3], f[6], f[8]
        u = np.array([fx - lx, fz - lz]); L = np.hypot(*u); u /= L
        n = np.array([-u[1], u[0]])
        ahead = int(L + cfg['aheadMeters'] + cfg['aheadPerDrop'] * drop)
        pad = max(back, ahead) + side + 4
        x0, z0 = lx - pad, lz - pad
        nn = int(2 * pad / h) + 1
        m = (tx1 >= x0) & (tx0 <= x0 + nn * h) & (tz1 >= z0) & (tz0 <= z0 + nn * h)
        G = raster_top(pos, tris[m], x0, z0, h, nn, nn).astype(np.float64)
        G[~np.isfinite(G)] = 1e6
        st = np.arange(-back, ahead + 1)
        off = np.arange(-side, side + 1)
        X = lx + st[:, None] * u[0] + off[None, :] * n[0]; Z = lz + st[:, None] * u[1] + off[None, :] * n[1]
        Y = G[np.clip(np.round((Z - z0) / h).astype(int), 0, nn - 1), np.clip(np.round((X - x0) / h).astype(int), 0, nn - 1)]
        # the notch: start at the lowest across the line at the lip, then at each metre the lowest of the three nearest
        o = np.empty(len(st), int)
        o[back] = int(np.argmin(Y[back]))
        for i in range(back + 1, len(st)):
            a = max(o[i - 1] - 1, 0); o[i] = a + int(np.argmin(Y[i, a:o[i - 1] + 2]))
        for i in range(back - 1, -1, -1):
            a = max(o[i + 1] - 1, 0); o[i] = a + int(np.argmin(Y[i, a:o[i + 1] + 2]))
        y = Y[np.arange(len(st)), o]
        # the path drawn: the notch's sideways steps of a metre smoothed (water does not zigzag by the grid)
        os_ = nd.gaussian_filter1d(o.astype(np.float64) - side, cfg['smoothMeters'], mode='nearest')
        px, pz = lx + st * u[0] + os_ * n[0], lz + st * u[1] + os_ * n[1]
        run = np.hypot(np.diff(px), np.diff(pz))
        gain = (y[:-1] - y[1:]) - cfg['minSlope'] * run      # the steepest stretch: the run of the most drop over minSlope
        best, cur, a, bs, be = 0.0, 0.0, 0, 0, 0
        for i, gi in enumerate(gain):
            if cur <= 0:
                cur, a = 0.0, i
            cur += gi
            if cur > best:
                best, bs, be = cur, a, i + 1
        found = float(y[bs] - y[be]) if be > bs else 0.0
        ok = found >= max(cfg['minShare'] * drop, cfg['minMeters']) and y[bs] < 1e5 and y[be] > 0.0
        pts = np.c_[px[bs:be + 1], y[bs:be + 1], pz[bs:be + 1]]
        shared = False
        if ok and P:
            near = np.linalg.norm(pts[:, None, :] - np.vstack(P)[None, :, :], axis=2).min(1) < cfg['shareMeters']
            shared = near.mean() > 0.3
        rows[k] = {'fall': int(k), 'x': round(lx), 'z': round(lz), 'drop': round(drop, 1), 'found': round(found, 1), 'run': int(be - bs), 'drawn': bool(ok and not shared), 'shared': bool(shared)}
        if not ok or shared:
            continue
        q = 0.0 if area <= 0 else cfg['runoffMetersPerYear'] * area * 1e6 / 3.156e7
        width = max(cfg['minWidth'], cfg['widthPerSqrtCms'] * np.sqrt(q))
        keep = np.r_[0, 1 + np.nonzero(np.diff(np.floor(np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1)) / cfg['stepMeters'])) > 0)[0] + 0, len(pts) - 1]
        pts = pts[np.unique(np.clip(keep, 0, len(pts) - 1))]
        along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        P.append(pts); A.append(np.c_[np.full(len(pts), width), along, np.full(len(pts), float(len(P) - 1))])
    d = [r for r in rows if r['drawn']]
    log(f"falls: {len(rows)} in the bake, {sum(1 for r in rows if r['shared'])} on a face a larger one has, {len(d)} found on the drawn ground (the steepest stretch drops at least {cfg['minShare']} of the model's drop); "
        f"found / model drop p10 p50 p90: {np.percentile([r['found'] / r['drop'] for r in rows], [10, 50, 90]).round(2).tolist()}; drawn drops p50 {np.median([r['found'] for r in d]):.0f} m, max {max(r['found'] for r in d):.0f} m")
    return (np.vstack(P), np.vstack(A), rows) if P else (np.zeros((0, 3)), np.zeros((0, 3)), rows)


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
    pos = g['pos'].astype(np.float64)
    cfg = dict(cfg or {})
    lks, lrows = lakes(pos, g['tris'], g['water'], cfg.pop('lakes', None), log)
    ribbons, rows = drape(pos, g['tris'], rivers, cfg, log, lks)
    rows = {'lakes': lrows, 'rivers': rows}
    extra = []
    fpath = os.path.join(assets, '..', 'island-hydro', 'falls2.json')
    if os.path.exists(fpath):
        # the falls: kind 4, the points of every fall's path (no triangles: the page builds the ribbons); kind 5, with each
        # point its width (x), its metres down the path (y) and its fall's number (z)
        fp, fa, rows['falls'] = falls(pos, g['tris'], json.load(open(fpath)), cfg.pop('falls', None), log)
        if len(fp):
            extra = [(4, fp, np.zeros((0, 3), np.int32)), (5, fa, np.zeros((0, 3), np.int32))]
    else:
        cfg.pop('falls', None)
    # a river is two meshes: its ribbon (kind 2), then the ground under each of its points (kind 3, no triangles)
    none = np.zeros((0, 3), np.int32)
    return [(1, L['pos'], L['tris']) for L in lks] + [m for p, t, b in ribbons for m in ((2, p, t), (3, b, none))] + extra, rows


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
