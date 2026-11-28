"""Bedrock outcrops for the island bake.

The bedrock is a mass of big jointed blocks (corestones). Under soil they are
hidden; where erosion has thinned or stripped the soil their tops break
through as enormous boulders. The bake decides every block once (fixed
function of position, no seed), stamps their tops onto the surface water is
routed over (so drainage goes around rock), and writes them out; the browser
draws them as rock and the ground mesh stays the soil surface.

  place():  candidate blocks on a jittered grid; size, shape and how deeply
            buried each one is (deeper soil buries it more; fully buried
            blocks are dropped).
  stamp():  raise a height grid by the visible tops (for drainage).
"""
import numpy as np
from numba import njit
from scipy import ndimage as nd

from erode import _hash01

FIELDS = ('x', 'z', 'cy', 'r', 'sx', 'sy', 'sz', 'yaw', 'shape')
SHAPES = 4


def _u(ix, iz, salt):
    return (_hash01(ix, iz, salt) + 1) / 2  # [0, 1)


def place(height, soil, land, step, cfg):
    """height, soil: full-resolution grids (m). land: where blocks may stand.
    Returns a dict of arrays (FIELDS): centre x, z (m), centre height cy (m),
    radius r (m), axis scales sx, sy, sz, yaw (rad), shape index."""
    H, W = height.shape
    G = cfg['outcropSpacing']
    iz, ix = np.mgrid[0:int(H * step / G), 0:int(W * step / G)]
    iz, ix = iz.ravel().astype(np.int64), ix.ravel().astype(np.int64)
    x = (ix + _u(ix, iz, 21)) * G
    z = (iz + _u(ix, iz, 22)) * G
    at = np.array([z / step, x / step])
    ok = nd.map_coordinates(land.astype(np.float32), at, order=0) > 0.5
    ok &= _u(ix, iz, 23) < cfg['outcropDensity']
    ix, iz, x, z, at = ix[ok], iz[ok], x[ok], z[ok], at[:, ok]
    s = nd.map_coordinates(soil, at, order=1)
    # the deeper the soil, the more of the block it hides
    bury = cfg['outcropBuryBare'] + (1 - cfg['outcropBuryBare']) * np.clip(s / cfg['outcropHiddenBySoil'], 0, 1)
    seen = bury < 0.97
    ix, iz, x, z, at, bury = ix[seen], iz[seen], x[seen], z[seen], at[:, seen], bury[seen]
    g = nd.map_coordinates(height, at, order=1)
    u = _u(ix, iz, 24)
    r = cfg['outcropRadius'][0] + (cfg['outcropRadius'][1] - cfg['outcropRadius'][0]) * u * u
    sy = 0.5 + 0.35 * _u(ix, iz, 25)
    sx = 0.8 + 0.45 * _u(ix, iz, 26)
    sz = 0.8 + 0.45 * _u(ix, iz, 27)
    return {
        'x': x, 'z': z,
        'cy': g - r * sy * bury,             # the block's centre sits this far down
        'r': r, 'sx': sx, 'sy': sy, 'sz': sz,
        'yaw': _u(ix, iz, 28) * 2 * np.pi,
        'shape': np.floor(_u(ix, iz, 29) * SHAPES).astype(np.int64),
    }


@njit(cache=True)
def _stamp(top, x, z, cy, r, sx, sy, sz, yaw, step):
    H, W = top.shape
    for k in range(x.shape[0]):
        ax, az, ry = r[k] * sx[k], r[k] * sz[k], r[k] * sy[k]  # semi-axes (m)
        c, s = np.cos(yaw[k]), np.sin(yaw[k])
        cx, cz = x[k] / step, z[k] / step
        R = max(ax, az) / step
        for j in range(max(0, int(cz - R)), min(H, int(cz + R) + 2)):
            for i in range(max(0, int(cx - R)), min(W, int(cx + R) + 2)):
                dx, dz = (i - cx) * step, (j - cz) * step
                u = (dx * c - dz * s) / ax      # along the block's own axes
                v = (dx * s + dz * c) / az
                d2 = u * u + v * v
                if d2 >= 1:
                    continue
                y = cy[k] + ry * np.sqrt(1 - d2)
                if y > top[j, i]:
                    top[j, i] = y
    return top


def stamp(height, blocks, step):
    """height with every block's visible top raised onto it (each block's
    footprint is an ellipse along its own axes)."""
    top = height.astype(np.float64).copy()
    b = blocks
    return _stamp(top, b['x'], b['z'], b['cy'], b['r'], b['sx'], b['sy'], b['sz'], b['yaw'], step)
