#!/usr/bin/env python
"""The ground in levels of detail, for the browser (home/ground.js).

    python build-lod.py [--assets ../../assets/island] [--work DIR] [--levels N]

Reads the packaged ground (ground.bin.gz or its parts, surface.bin.gz, paint.bin.gz: what
build-tiles.py wrote) and writes assets/island/lod/: the same surface at every level of
lod.json, cut into square cells and filed in blocks, and an index of them. The browser
draws near cells from level 0 (the bake's mesh, unchanged) and further ones from coarser
levels, so a frame holds a bounded number of triangles wherever the viewer stands, and
only the ground near the viewer is ever downloaded at full detail.

How a level is made (settings: lod.json):
  1. the level below, simplified again with the bake's own simplifier (volume.decimate) to
     the level's tolerance; along the shore one point per `shoreHoldMeters x tolerance`
     square is held, so gentle coasts keep their waterline.
     The baked mesh has open edges inside the land (where caves and contacts were spliced in:
     ~126 km of them above the sea) and the simplifier holds every point on an open edge, so
     below ~0.45 M triangles it can go no further. The far levels ("source": "heightfield")
     therefore start again from the baked ground seen from straight above, sampled every
     heightfieldMeters: one clean sheet with no seams (and no overhangs: from that far, none show);
  2. every point's colour, plants and light: the mean of the baked points it stands for
     (each baked point goes to its nearest point of the level; weighed by the ground
     each covers), so a far level shows the average of what it replaced, not a sample;
  3. normals from the level's whole surface (no light step where cells meet);
  4. cut on the planes between cells (cell = cellMeters x 2^level), each triangle split
     where it crosses one: cells of different levels meet along straight vertical joins;
  5. per cell: triangles sorted into binsPerCell x binsPerCell squares (for finding the ground
     under a point and for collision without searching the cell), a skirt hung from the
     cell's edges (the two levels' shapes differ by up to their tolerances: the skirt covers
     the slit), positions as uint16 steps of cell / 32768 from the cell's corner.

Files (little-endian), lod/L<level>/<bx>_<bz>.bin.gz, 'ISL3':
  uint32 magic 'ISL3', uint32 level, uint32 cell count, then per cell
    int32 ci, cj; float32 y0 (m); uint32 nv, nt (all triangles), ntGround (without the skirt), indexBytes (2 | 4)
    uint16 bins[binsPerCell^2]   triangles per bin (row by row, x fastest), ground triangles only, in file order
    uint16 pos[nv * 4]     x, y, z in steps (x, z from the cell's corner, y from y0), w: 1 on a skirt's lower edge
    int8   normal[nv * 3]  (/127)            (padded to 4 bytes, as every block below)
    uint8  color[nv * 3]   sRGB
    uint8  facet[nv]
    uint8  surf[nv * 4]    plants, trees, sky, sun
    uint8  paint[nv * 4]   hardness, bed, loose depth, coarse share
    uint16 | uint32 index[nt * 3]
lod/index.json: the settings, and per level its cells [ci, cj, yMin, yMax, triangles, hasLake] and totals.
lod/water.bin.gz: the lakes' and rivers' meshes ('ISL2', as in ground.bin).
"""
import argparse
import gzip
import hashlib
import json
import os
import shutil
import struct
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import groundfile  # noqa: E402
import numba as nb  # noqa: E402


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


def heightfield_mesh(pos, tris, h):
    """The ground seen from straight above as one sheet: points on a grid of h metres, two
    triangles a square (cut along the diagonal whose ends are nearer in height)."""
    x0 = np.floor(pos[:, 0].min() / h) * h
    z0 = np.floor(pos[:, 2].min() / h) * h
    nx = int(np.ceil((pos[:, 0].max() - x0) / h)) + 1
    nz = int(np.ceil((pos[:, 2].max() - z0) / h)) + 1
    H = raster_top(pos, tris, x0, z0, h, nx, nz)
    ok = np.isfinite(H)
    for _ in range(2):   # a node the ground missed (a slit between spliced pieces) with ground on three sides or more: their mean
        Hp = np.pad(np.where(ok, H, 0), 1); kp = np.pad(ok, 1).astype(np.int8)
        cnt = kp[:-2, 1:-1] + kp[2:, 1:-1] + kp[1:-1, :-2] + kp[1:-1, 2:]
        tot = Hp[:-2, 1:-1] + Hp[2:, 1:-1] + Hp[1:-1, :-2] + Hp[1:-1, 2:]
        fill = ~ok & (cnt >= 3)
        H[fill] = tot[fill] / cnt[fill]
        ok |= fill
    idx = np.full(H.shape, -1, np.int64)
    idx[ok] = np.arange(int(ok.sum()))
    jj, ii = np.nonzero(ok)
    P = np.stack([x0 + ii * h, H[ok].astype(np.float64), z0 + jj * h], 1)
    q = ok[:-1, :-1] & ok[:-1, 1:] & ok[1:, :-1] & ok[1:, 1:]
    a, b, c, d = idx[:-1, :-1][q], idx[:-1, 1:][q], idx[1:, :-1][q], idx[1:, 1:][q]   # (i,j) (i+1,j) (i,j+1) (i+1,j+1)
    diag = np.abs(H[:-1, :-1][q] - H[1:, 1:][q]) <= np.abs(H[:-1, 1:][q] - H[1:, :-1][q])   # cut a-d, else b-c
    # facing up: x east, z south, y up -> (a, c, b) winds upward
    T = np.concatenate([np.stack([a, c, d], 1)[diag], np.stack([a, d, b], 1)[diag],
                        np.stack([a, c, b], 1)[~diag], np.stack([b, c, d], 1)[~diag]]).astype(np.int32)
    used = np.unique(T)
    remap = np.full(len(P), -1, np.int64); remap[used] = np.arange(len(used))
    return P[used], remap[T].astype(np.int32)

NA = 12  # attribute columns: colour (3, linear light), facet, surf (4), paint (4); 0..1 (bytes / 255)


def srgb_to_linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def vertex_normals(pos, tris):
    a, b, c = pos[tris[:, 0]], pos[tris[:, 1]], pos[tris[:, 2]]
    fn = np.cross(b - a, c - a)
    n = np.zeros_like(pos)
    for k in range(3):
        for ax in range(3):
            n[:, ax] += np.bincount(tris[:, k], fn[:, ax], len(pos))
    L = np.linalg.norm(n, axis=1)
    n[L > 0] /= L[L > 0, None]
    n[L == 0] = (0, 1, 0)
    return n


def vertex_areas(pos, tris):
    a, b, c = pos[tris[:, 0]], pos[tris[:, 1]], pos[tris[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1) / 3
    w = np.zeros(len(pos))
    for k in range(3):
        w += np.bincount(tris[:, k], area, len(pos))
    return w


def shore_hold(pos, tris, size):
    """Points to hold along the shore: of the points of triangles that cross 0 m, the one
    nearest 0 m in each square of `size` metres."""
    y = pos[:, 1][tris]
    cross = (y.min(1) < 0) & (y.max(1) > 0)
    v = np.unique(tris[cross])
    hold = np.zeros(len(pos), bool)
    if not len(v) or size <= 0:
        return hold
    key = np.floor(pos[v, 0] / size).astype(np.int64) * 1000003 + np.floor(pos[v, 2] / size).astype(np.int64)
    order = np.lexsort((np.abs(pos[v, 1]), key))
    first = np.r_[True, key[order][1:] != key[order][:-1]]
    hold[v[order[first]]] = True
    return hold


def clip_axis(pos, tris, attr, axis, size):
    """Split every triangle where it crosses a plane `axis` = i * size. New points lie exactly
    on the plane, one per crossed edge (so the two triangles of an edge agree), their attributes
    interpolated. Returns pos, tris, attr."""
    pos_parts, attr_parts = [pos], [attr]
    n = len(pos)
    coord = pos[:, axis].copy()
    done = []
    work = tris
    while len(work):
        x = coord[work]
        lo = x.min(1)
        plane = (np.floor(lo / size) + 1) * size      # the lowest plane above the triangle's lowest point
        straddle = x.max(1) > plane
        done.append(work[~straddle])
        work, plane = work[straddle], plane[straddle]
        if not len(work):
            break
        d = coord[work] - plane[:, None]
        side = np.sign(d).astype(np.int8)
        # rotate each triangle so its first point is the one alone on its side of the plane (or,
        # with a point on the plane, that point)
        zero = side == 0
        has_zero = zero.any(1)
        alone = np.where(has_zero, zero.argmax(1), 0)
        s3 = side.sum(1)                                # no zero: +1 (two above, one below) or -1
        lone_sign = np.where(s3 > 0, -1, 1)
        alone = np.where(has_zero, alone, (side == lone_sign[:, None]).argmax(1))
        r = np.arange(len(work))
        v0, v1, v2 = work[r, alone], work[r, (alone + 1) % 3], work[r, (alone + 2) % 3]

        def cut(a, b, pl):
            """The point of edge a-b on plane pl, one per distinct edge and plane: its index."""
            lo_, hi_ = np.minimum(a, b), np.maximum(a, b)
            key = np.stack([lo_, hi_], 1)
            uk, inv = np.unique(key, axis=0, return_inverse=True)
            inv = inv.reshape(-1)
            pu = np.empty(len(uk)); pu[inv] = pl
            ca, cb = coord[uk[:, 0]], coord[uk[:, 1]]
            t = ((pu - ca) / (cb - ca))[:, None]
            P = _pos_of(uk[:, 0]) * (1 - t) + _pos_of(uk[:, 1]) * t
            P[:, axis] = pu
            A = (_attr_of(uk[:, 0]) * (1 - t) + _attr_of(uk[:, 1]) * t).astype(np.float32)
            return P, A, inv

        def _pos_of(i):
            return np.concatenate(pos_parts)[i] if len(pos_parts) > 1 else pos_parts[0][i]

        def _attr_of(i):
            return np.concatenate(attr_parts)[i] if len(attr_parts) > 1 else attr_parts[0][i]

        if len(pos_parts) > 1:      # (keep the lookups cheap: one array each)
            pos_parts, attr_parts = [np.concatenate(pos_parts)], [np.concatenate(attr_parts)]
        # the edges to cut: with a point on the plane, only v1-v2; otherwise v0-v1 and v0-v2
        hz = has_zero
        ea = np.concatenate([v1[hz], v0[~hz], v0[~hz]])
        eb = np.concatenate([v2[hz], v1[~hz], v2[~hz]])
        ep = np.concatenate([plane[hz], plane[~hz], plane[~hz]])
        P, A, inv = cut(ea, eb, ep)
        new = n + inv
        nz, nn = int(hz.sum()), int((~hz).sum())
        m = new[:nz]
        p, q = new[nz:nz + nn], new[nz + nn:]
        out = [np.stack([v0[hz], v1[hz], m], 1), np.stack([v0[hz], m, v2[hz]], 1),
               np.stack([v0[~hz], p, q], 1), np.stack([p, v1[~hz], v2[~hz]], 1), np.stack([p, v2[~hz], q], 1)]
        pos_parts.append(P); attr_parts.append(A)
        coord = np.concatenate([coord, P[:, axis]])
        n += len(P)
        work = np.concatenate(out).astype(np.int32)
        # (slivers of no area can come of a point within rounding of the plane: dropped at the end)
    tris = np.concatenate(done).astype(np.int32)
    pos, attr = np.concatenate(pos_parts), np.concatenate(attr_parts)
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    return pos, tris[(a != b) & (b != c) & (a != c)], attr


def pad4(b):
    return b + b'\0' * (-len(b) % 4)


def pack_cell(ci, cj, cell, step, pos, nrm, attr, tris, skirt, bins_n):
    """One cell's mesh as bytes, and its (yMin, yMax, triangles). pos, nrm, attr: the cell's own
    points; tris index them."""
    x0, z0 = ci * cell, cj * cell
    # triangles into bins by their middle, row by row
    mid = pos[tris].mean(1)
    bs = cell / bins_n
    bx = np.clip(np.floor((mid[:, 0] - x0) / bs).astype(np.int64), 0, bins_n - 1)
    bz = np.clip(np.floor((mid[:, 2] - z0) / bs).astype(np.int64), 0, bins_n - 1)
    b = bz * bins_n + bx
    order = np.argsort(b, kind='stable')
    tris = tris[order]
    counts = np.bincount(b, minlength=bins_n * bins_n)
    if counts.max() > 65535:
        raise ValueError(f'cell {ci},{cj}: {counts.max()} triangles in one bin')
    # points in the order the triangles first use them
    flat = tris.reshape(-1)
    _, first = np.unique(flat, return_index=True)
    used = flat[np.sort(first)]
    remap = np.full(len(pos), -1, np.int64)
    remap[used] = np.arange(len(used))
    tris = remap[tris]
    pos, nrm, attr = pos[used], nrm[used], attr[used]
    nv_ground, nt_ground = len(pos), len(tris)
    flag = np.zeros(nv_ground, np.uint16)
    # the skirt: from every edge of the cell's mesh that lies on one of the cell's planes
    if skirt > 0:
        e = np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
        opp = np.concatenate([tris[:, 2], tris[:, 0], tris[:, 1]])
        key = np.minimum(e[:, 0], e[:, 1]) * (nv_ground + 1) + np.maximum(e[:, 0], e[:, 1])
        uk, cnt = np.unique(key, return_counts=True)
        once = np.isin(key, uk[cnt == 1])
        e, opp = e[once], opp[once]
        pa, pb = pos[e[:, 0]], pos[e[:, 1]]
        on = np.zeros(len(e), bool)
        for ax, c0 in ((0, x0), (2, z0)):
            for c in (c0, c0 + cell):
                on |= (pa[:, ax] == c) & (pb[:, ax] == c)
        e, opp = e[on], opp[on]
        if len(e):
            bv = np.unique(e)
            low = np.full(nv_ground, -1, np.int64)
            low[bv] = nv_ground + np.arange(len(bv))
            lp = pos[bv].copy(); lp[:, 1] -= skirt
            pos = np.concatenate([pos, lp]); nrm = np.concatenate([nrm, nrm[bv]]); attr = np.concatenate([attr, attr[bv]])
            flag = np.concatenate([flag, np.ones(len(bv), np.uint16)])
            a, bb = e[:, 0], e[:, 1]
            # facing away from the triangle the edge belongs to
            pa, pb = pos[a], pos[bb]
            wall_n = np.cross(pb - pa, np.array([0.0, -1.0, 0.0]))
            flip = np.einsum('ij,ij->i', wall_n, 0.5 * (pa + pb) - pos[opp]) < 0
            a, bb = np.where(flip, bb, a), np.where(flip, a, bb)
            tris = np.concatenate([tris, np.stack([a, low[a], low[bb]], 1), np.stack([a, low[bb], bb], 1)])
    y0 = np.floor(pos[:, 1].min() / step) * step
    q = np.empty((len(pos), 4), np.uint16)
    qf = np.rint(np.stack([(pos[:, 0] - x0) / step, (pos[:, 1] - y0) / step, (pos[:, 2] - z0) / step], 1))
    if qf.min() < 0 or qf.max() > 65535:
        raise ValueError(f'cell {ci},{cj}: positions out of range ({qf.min()}, {qf.max()})')
    q[:, :3] = qf
    q[:, 3] = flag
    a8 = np.rint(np.clip(attr, 0, 1) * 255).astype(np.uint8)
    col = np.rint(linear_to_srgb(attr[:, :3]) * 255).astype(np.uint8)
    n8 = np.rint(np.clip(nrm, -1, 1) * 127).astype(np.int8)
    ib = 2 if len(pos) <= 65536 else 4
    head = struct.pack('<iifIIII', ci, cj, y0, len(pos), len(tris), nt_ground, ib)
    blob = b''.join([head, pad4(counts.astype('<u2').tobytes()), q.tobytes(), pad4(n8.tobytes()), pad4(col.tobytes()),
                     pad4(a8[:, 3].tobytes()), a8[:, 4:8].tobytes(), a8[:, 8:12].tobytes(),
                     pad4(tris.astype('<u2' if ib == 2 else '<u4').tobytes())])
    return blob, float(pos[:nv_ground, 1].min()), float(pos[:nv_ground, 1].max()), int(nt_ground), int(len(tris))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--assets', default=os.path.join(HERE, '..', '..', 'assets', 'island'))
    ap.add_argument('--work', default=None, help='where the simplified levels are kept between runs (default: <assets>/../../.lod-work)')
    ap.add_argument('--levels', type=int, default=None, help='only the first N levels (a quick look)')
    ap.add_argument('--config', default=os.path.join(HERE, 'lod.json'))
    args = ap.parse_args()
    try:
        import psutil
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS if os.name == 'nt' else 10)
    except Exception:
        pass
    cfg = json.load(open(args.config))
    cfg.pop('_', None)
    levels = cfg['levels'][:args.levels] if args.levels else cfg['levels']
    island = json.load(open(os.path.join(HERE, 'island.json')))
    sea_y = island['volume']['seaFloorMeters'] + 0.5
    assets = os.path.abspath(args.assets)
    work = args.work or os.path.abspath(os.path.join(assets, '..', '..', '.lod-work'))
    os.makedirs(work, exist_ok=True)
    out = os.path.join(assets, 'lod')

    t0 = time.time()
    g = groundfile.load(assets)
    man = g['manifest']
    pos0 = g['pos'].astype(np.float64)
    tris0 = g['tris']
    n0 = len(pos0)
    blank = np.zeros((n0, 4), np.uint8)
    attr0 = np.concatenate([srgb_to_linear(g['color'] / 255.0), g['facet'][:, None] / 255.0,
                            (g['surf'] if g['surf'] is not None else blank) / 255.0,
                            (g['paint'] if g['paint'] is not None else blank) / 255.0], 1).astype(np.float32)
    w0 = vertex_areas(pos0, tris0)
    print(f'ground: {len(tris0) / 1e6:.2f} M triangles, {n0 / 1e6:.2f} M points ({time.time() - t0:.0f} s)', flush=True)
    # the lakes' squares (a cell with a lake over it is drawn with the lake's water in its shading)
    lake_boxes = [(p[:, 0].min(), p[:, 0].max(), p[:, 2].min(), p[:, 2].max()) for kind, p, _ in g['water'] if kind == 1 and len(p)]

    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    index = {'version': 1, 'build': man['build'], 'cellMeters': cfg['cellMeters'], 'blockCells': cfg['blockCells'],
             'binsPerCell': cfg['binsPerCell'], 'topLevel': min(cfg['topLevel'], len(levels) - 1), 'levels': []}
    cur_pos, cur_tris = pos0, tris0
    digest = hashlib.sha1(man['build'].encode())
    for L, lv in enumerate(levels):
        tl = time.time()
        tol = lv['toleranceMeters']
        if L == 0:
            pos, tris, attr = pos0, tris0, attr0
        else:
            digest.update(json.dumps([lv, cfg['iterations'], cfg['shoreHoldMeters'], cfg['heightfieldMeters'], sea_y]).encode())
            cache = os.path.join(work, f'L{L}-{digest.hexdigest()[:12]}.npz')
            if os.path.exists(cache):
                z = np.load(cache)
                pos, tris = z['pos'], z['tris']
            else:
                import volume
                if lv.get('source') == 'heightfield' and levels[L - 1].get('source') != 'heightfield':
                    cur_pos, cur_tris = heightfield_mesh(pos0, tris0, cfg['heightfieldMeters'])
                    print(f'  heightfield at {cfg["heightfieldMeters"]} m: {len(cur_tris) / 1e6:.2f} M triangles', flush=True)
                P = cur_pos.copy()
                hold = shore_hold(P, cur_tris, cfg['shoreHoldMeters'] * tol)
                T = volume.decimate(P, cur_tris, hold, tol, lv['maxEdgeMeters'], sea_y, cfg['iterations'])
                u = np.unique(T)
                remap = np.full(len(P), -1, np.int64)
                remap[u] = np.arange(len(u))
                pos, tris = P[u], remap[T].astype(np.int32)
                np.savez(cache, pos=pos, tris=tris)
            cur_pos, cur_tris = pos, tris
            # each baked point to its nearest point of this level: the level's attributes are their means
            from scipy.spatial import cKDTree
            _, nn = cKDTree(pos).query(pos0, workers=-1)
            wsum = np.bincount(nn, w0, len(pos))
            attr = np.empty((len(pos), NA), np.float32)
            for k in range(NA):
                attr[:, k] = np.bincount(nn, w0 * attr0[:, k], len(pos)) / np.maximum(wsum, 1e-30)
            # a point no baked point is nearest to, and the bed (a label, not a quantity): the nearest baked point's
            _, back = cKDTree(pos0).query(pos, workers=-1)
            none = wsum <= 0
            attr[none] = attr0[back[none]]
            attr[:, 9] = attr0[back, 9]
        nrm = vertex_normals(pos, tris)
        cell = cfg['cellMeters'] * 2 ** L
        step = cell / 32768
        # cut on the cells' planes (the normals ride along as attributes)
        A = np.concatenate([attr, nrm.astype(np.float32)], 1)
        P, T = pos, tris
        for axis in (0, 2):
            P, T, A = clip_axis(P, T, A, axis, cell)
        mid = P[T].mean(1)
        ci = np.floor(mid[:, 0] / cell).astype(np.int64)
        cj = np.floor(mid[:, 2] / cell).astype(np.int64)
        key = cj * 100000 + ci
        order = np.argsort(key, kind='stable')
        bounds = np.r_[0, np.nonzero(np.diff(key[order]))[0] + 1, len(order)]
        skirt = cfg['skirtMeters'][0] + cfg['skirtMeters'][1] * tol
        blocks, cells, total, total_all, nbytes = {}, [], 0, 0, 0
        for s0, s1 in zip(bounds[:-1], bounds[1:]):
            t = T[order[s0:s1]]
            u = np.unique(t)
            remap = np.full(len(P), -1, np.int64)
            remap[u] = np.arange(len(u))
            i, j = int(ci[order[s0]]), int(cj[order[s0]])
            Au = A[u]
            n = Au[:, NA:].astype(np.float64)
            n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
            blob, y_min, y_max, nt, nt_all = pack_cell(i, j, cell, step, P[u], n, Au[:, :NA].astype(np.float64), remap[t], skirt, cfg['binsPerCell'])
            x0, z0 = i * cell, j * cell
            lake = any(b[0] <= x0 + cell and b[1] >= x0 and b[2] <= z0 + cell and b[3] >= z0 for b in lake_boxes)
            blocks.setdefault((i // cfg['blockCells'], j // cfg['blockCells']), []).append(blob)
            cells.append([i, j, round(y_min, 1), round(y_max, 1), nt, int(lake)])
            total += nt; total_all += nt_all
        os.makedirs(os.path.join(out, f'L{L}'))
        for (bx, bz), blobs in blocks.items():
            data = gzip.compress(struct.pack('<III', 0x334c5349, L, len(blobs)) + b''.join(blobs), 6, mtime=0)
            nbytes += len(data)
            with open(os.path.join(out, f'L{L}', f'{bx}_{bz}.bin.gz'), 'wb') as fh:
                fh.write(data)
        index['levels'].append({'level': L, 'toleranceMeters': tol, 'cellMeters': cell, 'stepMeters': step, 'skirtMeters': skirt,
                                'triangles': total, 'bytes': nbytes, 'cells': cells})
        print(f'level {L}: tolerance {tol} m, cells of {cell} m: {len(cells)} cells in {len(blocks)} files, '
              f'{total / 1e6:.3f} M triangles (+{(total_all - total) / 1e3:.0f} k skirt), {nbytes / 1e6:.1f} MB  ({time.time() - tl:.0f} s)', flush=True)
    # the water's meshes, as packaged
    blobs = []
    for kind, p, t in g['water']:
        org = p.min(0).astype(np.float32)
        size = np.maximum(p.max(0) - org, 1e-3).astype(np.float32)
        q = np.rint((p - org) / (size.astype(np.float64) / 65535)).astype('<u2')
        ib = 2 if len(p) <= 65536 else 4
        blobs.append(struct.pack('<4I', kind, len(p), len(t), ib) + org.tobytes() + size.tobytes() + pad4(q.tobytes())
                     + pad4(t.astype('<u2' if ib == 2 else '<u4').tobytes()))
    with open(os.path.join(out, 'water.bin.gz'), 'wb') as fh:
        fh.write(gzip.compress(struct.pack('<II', 0x324c5349, len(blobs)) + b''.join(blobs), 6, mtime=0))
    index['water'] = 'water.bin.gz'
    with open(os.path.join(out, 'index.json'), 'w') as fh:
        json.dump(index, fh, separators=(',', ':'))
    print(f'lod: {sum(l["bytes"] for l in index["levels"]) / 1e6:.0f} MB in {out}  ({time.time() - t0:.0f} s)')


if __name__ == '__main__':
    main()
