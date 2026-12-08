"""Overhanging ground (normal y < -0.2) by height, finest meshes of a ground.bin.
usage: python overhang.py DIR [DIR ...]"""
import struct, sys, os
import numpy as np


def meshes(path):
    buf = open(path, 'rb').read()
    assert buf[:4] == b'ISL2'
    pad = lambda n: (n + 3) & ~3
    o = 8
    for _ in range(struct.unpack_from('<I', buf, 4)[0]):
        k, nv, nt, ib = struct.unpack_from('<4I', buf, o)
        x0, y0, z0, sx, sy, sz = struct.unpack_from('<6f', buf, o + 16)
        p = o + 40
        pos = np.frombuffer(buf, '<u2', nv * 3, p).reshape(nv, 3).astype(np.float64) / 65535 * [sx, sy, sz] + [x0, y0, z0]
        p += pad(nv * 6)
        col = None
        if k == 0:
            col = np.frombuffer(buf, 'u1', nv * 3, p).reshape(nv, 3)
            p += pad(nv * 3) + pad(nv)
        tris = np.frombuffer(buf, '<u2' if ib == 2 else '<u4', nt * 3, p).reshape(nt, 3).astype(np.int64)
        p += pad(nt * 3 * ib)
        o = p
        yield k, pos, tris, col, max(sx, sz)


for d in sys.argv[1:]:
    ms = [m for m in meshes(os.path.join(d, 'ground.bin')) if m[0] == 0]
    fine = min(m[4] for m in ms)
    bins = np.array([-200, -100, -60, -40, -20, -5, 5, 20, 50, 100, 200, 500, 5000])
    area = np.zeros(len(bins) - 1)
    tot = 0.0
    for k, pos, tris, col, size in ms:
        if size > fine * 1.5:
            continue
        a, b, c = pos[tris[:, 0]], pos[tris[:, 1]], pos[tris[:, 2]]
        n = np.cross(b - a, c - a)
        A = np.linalg.norm(n, axis=1) / 2
        ny = n[:, 1] / np.maximum(2 * A, 1e-9)
        y = (a[:, 1] + b[:, 1] + c[:, 1]) / 3
        tot += A.sum()
        m = ny < -0.2
        area += np.histogram(y[m], bins, weights=A[m])[0]
    print(f'{d}: ground {tot / 1e6:.2f} km2, overhang {area.sum() / 1e6:.3f} km2 (m2 by height):')
    print('   ' + '  '.join(f'[{bins[i]},{bins[i + 1]}) {area[i]:.0f}' for i in range(len(area)) if area[i] > 0))
