"""Read the packaged ground (assets/island: ground.bin.gz or its parts, surface.bin.gz,
paint.bin.gz) back as one welded mesh, the way the browser sees it.

load(assets) -> dict:
  pos    (n, 3) float32   the points (x east, y up, z south, m), one per distinct position
  tris   (m, 3) int32
  color  (n, 3) uint8     the bake's sRGB vertex colour
  facet  (n,)   uint8     rock facet (0..255)
  surf   (n, 4) uint8     plants, trees, sky, sun (surface.py), or None
  paint  (n, 4) uint8     hardness, bed, loose depth, coarse share (paint.py), or None
  water  [(kind, pos, tris)]   lakes (1) and rivers (2), as packaged
  manifest
Positions are computed exactly as home/terrain.js does (origin + q * size / 65535, rounded to
float32), so points shared by neighbouring meshes are the same bits and weld by them.
"""
import gzip
import json
import os
import struct

import numpy as np


def _pad(n):
    return (n + 3) & ~3


def read_meshes(assets, man):
    """[(kind, pos float32 (nv, 3), tris int32, color or None, facet or None)] in file order."""
    out = []
    for name in man.get('groundParts') or ['ground.bin.gz']:
        b = gzip.open(os.path.join(assets, name)).read()
        magic, count = struct.unpack_from('<II', b, 0)
        if magic != 0x324c5349:
            raise ValueError(name + ': not ISL2')
        o = 8
        for _ in range(count):
            kind, nv, nt, ib = struct.unpack_from('<4I', b, o)
            org = np.frombuffer(b, '<f4', 3, o + 16).astype(np.float64)
            size = np.frombuffer(b, '<f4', 3, o + 28).astype(np.float64)
            o += 40
            q = np.frombuffer(b, '<u2', nv * 3, o).reshape(nv, 3)
            o += _pad(nv * 6)
            pos = (org + q * (size / 65535)).astype(np.float32)
            col = fac = None
            if kind == 0:
                col = np.frombuffer(b, np.uint8, nv * 3, o).reshape(nv, 3)
                o += _pad(nv * 3)
                fac = np.frombuffer(b, np.uint8, nv, o)
                o += _pad(nv)
            tris = np.frombuffer(b, '<u2' if ib == 2 else '<u4', nt * 3, o).reshape(nt, 3).astype(np.int32)
            o += _pad(nt * 3 * ib)
            out.append((kind, pos, tris, col, fac))
    return out


def _per_vertex(path, counts):
    """surface.bin / paint.bin: {ground mesh index: (nv, 4) uint8}."""
    b = gzip.open(path).read()
    count = struct.unpack_from('<I', b, 8)[0]
    o = 12 + 8 * count
    out = {}
    for k in range(count):
        index, nv = struct.unpack_from('<II', b, 12 + 8 * k)
        if counts.get(index) == nv:
            out[index] = np.frombuffer(b, np.uint8, nv * 4, o).reshape(nv, 4)
        o += nv * 4
    return out


def load(assets):
    man = json.load(open(os.path.join(assets, 'manifest.json')))
    meshes = read_meshes(assets, man)
    ground = [(i, m) for i, m in enumerate(meshes) if m[0] == 0]
    counts = {i: len(m[1]) for i, m in ground}
    surf = _per_vertex(os.path.join(assets, man['lighting']['surface']), counts) if man.get('lighting') else None
    paint = _per_vertex(os.path.join(assets, man['paint']['file']), counts) if man.get('paint') else None
    pos = np.concatenate([m[1] for _, m in ground])
    offs = np.cumsum([0] + [len(m[1]) for _, m in ground])
    tris = np.concatenate([m[2] + o for (_, m), o in zip(ground, offs[:-1])])
    color = np.concatenate([m[3] for _, m in ground])
    facet = np.concatenate([m[4] for _, m in ground])
    blank = lambda i: np.zeros((counts[i], 4), np.uint8)
    S = np.concatenate([surf.get(i, blank(i)) for i, _ in ground]) if surf else None
    Pn = np.concatenate([paint.get(i, blank(i)) for i, _ in ground]) if paint else None
    # weld: one point per distinct position (bits)
    bits = np.ascontiguousarray(pos).view(np.uint32).reshape(-1, 3).astype(np.uint64)
    order = np.lexsort((bits[:, 2], bits[:, 1], bits[:, 0]))
    sb = bits[order]
    first = np.r_[True, np.any(sb[1:] != sb[:-1], axis=1)]
    idx_of = np.empty(len(pos), np.int64)
    idx_of[order] = np.cumsum(first) - 1
    keep = order[first]
    tris = idx_of[tris].astype(np.int32)
    return {
        'pos': pos[keep], 'tris': tris, 'color': color[keep], 'facet': facet[keep],
        'surf': S[keep] if S is not None else None, 'paint': Pn[keep] if Pn is not None else None,
        'water': [(m[0], m[1], m[2]) for m in meshes if m[0] != 0], 'manifest': man,
    }
