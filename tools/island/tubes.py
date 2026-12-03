"""Lava tubes (caves) in the volcanic pile.

A runny lava flow crusts over on top while its inside keeps flowing,
insulated; when the eruption ends the molten core drains out and leaves a
tunnel just under the flow's top, following the flow's path downhill. The
island's lava formations lie along its old surface (geology: the beds are
level sets of the rock frame b - pile, b = y - uplift), so a tube lies at a
fixed depth below that old surface and runs down its steepest slope.

  levels: one old surface per `depthsMeters` (how far under the pile's top
     that flow lies, in the rock frame);
  vents: on a lattice of `ventSpacingMeters`, jittered by a fixed hash, a
     share `ventShare` of the points (hashed) where the old surface is
     higher than `ventMinMeters`;
  paths: steepest descent on the old surface (smoothed over
     `pathSmoothMeters`, plus a fixed fractal roughness of `pathRoughMeters`
     up to `pathRoughLongestMeters` across: lava picks its way), while it falls faster than `minSlope` (where it
     flattens the lava ponded and spread: the tube ends) and slower than
     `maxSlope` (on steep slopes lava runs in open channels), at most
     `maxLengthMeters`;
  size: radius `radiusMeters` (min .. max, hashed per tube; at least a
     voxel or two: the volume can't hold a thinner one), swelling and
     narrowing by `swellShare` along it (a fixed 1D value noise over `swellMeters`);
  what's left of it today: the tube rides up with the uplift (world y =
     old surface - depth + uplift); erosion has cut through it where the
     present rock surface (E) comes down to its roof: those are its
     entrances. Only the stretches within `keepMeters` (along the tube) of
     an entrance are carved, and only under rock (sealed tubes are never
     seen, and every polygon counts); never in the crystalline intrusion
     (below `roof`), never below `minWorldMeters`.
Roof falls (skylights) are the volume's own collapse rule.
Nothing random. Returns a list of tubes, each (N, 4): x, y, z, radius (m).
"""
import numpy as np
from scipy import ndimage as nd

import geology


def tubes(pile, up, E, roof, step, cfg, log=print):
    if not cfg or not cfg.get('enabled', True):
        return []
    H, W = pile.shape
    f = max(1, int(round(cfg['pathCellMeters'] / step)))
    c = step * f
    sm = nd.gaussian_filter(pile, cfg['pathSmoothMeters'] / step)[::f, ::f]
    h, w = sm.shape
    # lava picks its way by the small relief of the ground it ran over (fixed fractal roughness)
    Zc, Xc = np.mgrid[0:h, 0:w].astype(np.float64) * c
    rg = cfg['pathRoughMeters'] * geology.fbm2(Xc, Zc, cfg['pathRoughLongestMeters'], 2 * c, 0.5, 311)
    at = lambda a, x, z: nd.map_coordinates(a, [np.atleast_1d(z) / step, np.atleast_1d(x) / step], order=1, mode='nearest')
    out = []
    sp = cfg['ventSpacingMeters']
    nvx, nvz = int(W * step / sp) + 1, int(H * step / sp) + 1
    DY = [-1, -1, -1, 0, 0, 1, 1, 1]
    DX = [-1, 0, 1, -1, 1, -1, 0, 1]
    stats = dict(vents=0, paths=0, entrances=0, kept=0.0, length=0.0)
    for li, depth in enumerate(cfg['depthsMeters']):
        salt = 300 + 7 * li
        for iz in range(nvz):
            for ix in range(nvx):
                if (geology.hash01(ix, iz, salt) + 1) / 2 > cfg['ventShare']:
                    continue
                x = (ix + 0.5 + 0.4 * geology.hash01(ix, iz, salt + 1)) * sp
                z = (iz + 0.5 + 0.4 * geology.hash01(ix, iz, salt + 2)) * sp
                i, j = int(z / c), int(x / c)
                if not (0 <= i < h and 0 <= j < w) or sm[i, j] < cfg['ventMinMeters']:
                    continue
                stats['vents'] += 1
                # the lava's path down the old surface
                path = [(i, j)]
                seen = {(i, j)}
                L = 0.0
                while L < cfg['maxLengthMeters']:
                    # downhill by the old surface; among the ways down, the one its small relief favours
                    best, score, bi, bj, bd = 0.0, -1e9, -1, -1, 1.0
                    for k in range(8):
                        ii, jj = i + DY[k], j + DX[k]
                        if 0 <= ii < h and 0 <= jj < w and (ii, jj) not in seen:
                            dd = np.hypot(DY[k], DX[k])
                            s = (sm[i, j] - sm[ii, jj]) / (dd * c)
                            if s >= cfg['minSlope']:
                                q = s + (rg[i, j] - rg[ii, jj]) / (dd * c)
                                if q > score:
                                    best, score, bi, bj, bd = s, q, ii, jj, dd
                    if bi < 0 or best > cfg['maxSlope']:
                        break
                    seen.add((bi, bj))
                    i, j = bi, bj
                    path.append((i, j))
                    L += bd * c
                if L < cfg['minLengthMeters']:
                    continue
                stats['paths'] += 1
                P = np.array(path, float) * c + c / 2                        # (z, x) metres
                # smooth (Chaikin) and resample at radius-scale spacing
                for _ in range(3):
                    q = np.empty((2 * len(P) - 2, 2))
                    q[0::2] = 0.75 * P[:-1] + 0.25 * P[1:]
                    q[1::2] = 0.25 * P[:-1] + 0.75 * P[1:]
                    P = q
                seg = np.hypot(*np.diff(P, axis=0).T)
                s = np.r_[0, np.cumsum(seg)]
                n = max(int(s[-1] / cfg['spacingMeters']), 2)
                t = np.linspace(0, s[-1], n)
                zz, xx = np.interp(t, s, P[:, 0]), np.interp(t, s, P[:, 1])
                r0, r1 = cfg['radiusMeters']
                tid = ix * 7919 + iz * 104729 + li
                rad = r0 + (r1 - r0) * (geology.hash01(tid, 0, salt + 3) + 1) / 2
                rad = rad * (1 + cfg['swellShare'] * geology.vnoise1(t / cfg['swellMeters'] + 13.7 * li, salt + 4))
                yb = at(pile, xx, zz) - depth                              # the tube's middle, in the rock frame
                yw = yb + at(up, xx, zz)                                   # ... and where it is now
                top = yw + rad
                Ew = at(E, xx, zz)
                inside = (top < Ew) & (yb - rad > at(roof, xx, zz)) & (yw - rad > cfg['minWorldMeters'])
                opening = (top >= Ew - cfg['entranceRoofMeters']) & (yw - rad < Ew) & (yb - rad > at(roof, xx, zz))                     & (yw - rad > cfg['minWorldMeters'])
                if not opening.any():
                    continue
                stats['entrances'] += int(np.sum(np.diff(np.r_[0, opening.astype(int)]) == 1))
                # within keepMeters (along the tube) of an entrance
                ent = t[opening]
                near = np.min(np.abs(t[:, None] - ent[None, :]), axis=1) <= cfg['keepMeters']
                keep = near & (inside | opening)
                if keep.sum() < 3:
                    continue
                stats['kept'] += keep.sum() * (t[1] - t[0])
                stats['length'] += t[-1]
                # each kept run as its own tube
                lab, nr = nd.label(keep)
                for r in range(1, nr + 1):
                    m = lab == r
                    if m.sum() >= 3:
                        out.append(np.c_[xx[m], yw[m], zz[m], rad[m]])
    log(f"lava tubes: {stats['vents']} vents, {stats['paths']} flows long enough, {stats['length'] / 1000:.1f} km of tube "
        f"(their paths), {stats['entrances']} entrances cut by erosion; {len(out)} caves carved, "
        f"{stats['kept'] / 1000:.2f} km in all")
    return out


def carve(air, tubes_, x0, z0, k0, h):
    """Mark the voxels inside any tube in a chunk's air mask (nx, nz, ny):
    sample (i, j, k) at x = x0 + i h, z = z0 + j h, y = (k0 + k) h."""
    nx, nz, ny = air.shape
    for T in tubes_:
        x, y, z, r = T[:, 0], T[:, 1], T[:, 2], T[:, 3]
        m = (x + r >= x0) & (x - r <= x0 + (nx - 1) * h) & (z + r >= z0) & (z - r <= z0 + (nz - 1) * h)
        if not m.any():
            continue
        for p in np.nonzero(m)[0]:
            i0, i1 = int(np.floor((x[p] - r[p] - x0) / h)), int(np.ceil((x[p] + r[p] - x0) / h))
            j0, j1 = int(np.floor((z[p] - r[p] - z0) / h)), int(np.ceil((z[p] + r[p] - z0) / h))
            q0, q1 = int(np.floor((y[p] - r[p]) / h)) - k0, int(np.ceil((y[p] + r[p]) / h)) - k0
            i0, j0, q0 = max(i0, 0), max(j0, 0), max(q0, 0)
            i1, j1, q1 = min(i1, nx - 1), min(j1, nz - 1), min(q1, ny - 1)
            if i0 > i1 or j0 > j1 or q0 > q1:
                continue
            I, J, K = np.mgrid[i0:i1 + 1, j0:j1 + 1, q0:q1 + 1]
            # a tube is wider than it is tall, with a flat floor of the last lava that drained
            dx = (x0 + I * h - x[p]) / r[p]
            dz = (z0 + J * h - z[p]) / r[p]
            dy = ((k0 + K) * h - y[p]) / (0.7 * r[p])
            inside = (dx * dx + dz * dz + dy * dy <= 1.0) & (dy > -0.6)
            air[i0:i1 + 1, j0:j1 + 1, q0:q1 + 1] |= inside
