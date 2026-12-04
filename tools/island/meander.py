"""Meandering rivers and oxbow lakes (Howard & Knutson 1984), on the river
courses the landscape evolution leaves.

On a gentle floodplain a river doesn't run straight. At a bend the water
runs fastest round the outside and a spiral flow sweeps the bed toward the
inside: the outer bank erodes, the inner bank grows a point bar, and the
bend moves outward and downstream. The speed of the near-bank water at a
point depends on the curvature there and, more strongly, on the curvature
upstream (the flow carries its momentum round the bend):

    R(s) = omega * C(s) + gamma * (upstream curvature, weighted exp(-alpha * distance))

and the bank moves out at E * R (Ikeda, Parker & Sawai 1981; Howard &
Knutson 1984: omega -1, gamma 2.5, alpha from the channel's friction and
depth). Loops grow until two meet across the neck; the river cuts through
and the abandoned loop is an oxbow lake.

Here: every course is cut into reaches where the valley is gentle
(`maxSlope` over `slopeWindowMeters`) and the floor is a floodplain (ground
within `floodplainMeters` of the channel for at least `minFloorWidths`
channel widths to either side). Each reach's centreline migrates for
`years` (at today's base level, in steps of `yearsPerStep`; `rateWidths` is per
year); a bank moving into ground higher than the floodplain
(the valley wall) slows by exp(-excess / wallMeters), so meanders stay on
the valley floor. Ends are held. Necks narrower than `cutoffWidths`
channel widths are cut and the loop kept as an oxbow lake.
Nothing random: the only perturbation is the course's own shape.
"""
import numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree


def _resample(P, ds):
    seg = np.hypot(*np.diff(P, axis=0).T)
    s = np.r_[0, np.cumsum(seg)]
    if s[-1] < 2 * ds:
        return P
    n = max(int(round(s[-1] / ds)), 2)
    t = np.linspace(0, s[-1], n + 1)
    return np.c_[np.interp(t, s, P[:, 0]), np.interp(t, s, P[:, 1])]


def _curvature(P):
    """Signed curvature (1/m, + turning left) and left normals at each point."""
    d = np.gradient(P, axis=0)
    dd = np.gradient(d, axis=0)
    sp = np.hypot(d[:, 0], d[:, 1]) + 1e-12
    C = (d[:, 0] * dd[:, 1] - d[:, 1] * dd[:, 0]) / sp ** 3
    n = np.c_[-d[:, 1], d[:, 0]] / sp[:, None]
    return C, n


def _migrate(P, w, ground, level_of, cfg, step):
    """Migrate one reach (P: (N, 2) metres, x east and z south). Returns
    the new centreline and the oxbow loops it cut off."""
    ds = max(w * cfg['spacingWidths'], 0.5 * step)
    P = _resample(P, ds)
    alpha = 1.0 / (cfg['memoryWidths'] * w)
    k = np.exp(-alpha * ds)
    oxbows = []
    H, W = ground.shape
    at = lambda Q: nd.map_coordinates(ground, [np.clip(Q[:, 1] / step, 0, H - 1), np.clip(Q[:, 0] / step, 0, W - 1)], order=1)
    # time: `years` at today's base level in steps of `yearsPerStep` (rateWidths is per year)
    dt = cfg['yearsPerStep']
    for it in range(int(round(cfg['years'] / dt))):
        C, n = _curvature(P)
        C = nd.gaussian_filter1d(C, cfg['smoothPoints'], mode='nearest')
        # the near-bank velocity: here and upstream (an exponential memory)
        I = np.empty_like(C)
        acc = 0.0
        for i in range(len(C)):
            acc = acc * k + C[i] * (1 - k)
            I[i] = acc
        R = cfg['omega'] * C + cfg['gamma'] * I
        # the outer bank moves out (away from the centre of curvature)
        move = -cfg['rateWidths'] * dt * w * w * R
        # the valley wall resists: ground beyond the bank higher than the floodplain
        side = P - np.sign(move)[:, None] * n * w
        lvl = level_of(P)
        excess = np.maximum(at(side) - (lvl + cfg['floodplainMeters']), 0)
        move *= np.exp(-excess / cfg['wallMeters'])
        move = np.clip(move, -cfg['maxStepShare'] * ds, cfg['maxStepShare'] * ds)
        move[:2] = 0
        move[-2:] = 0
        P = P + n * move[:, None]
        # re-spaced only once the spacing has drifted: every re-spacing (linear between the old
        # points) shaves the bends a little, and done every step it damped their growth by the
        # number of steps (a finer time step grew fewer loops)
        seg = np.hypot(*np.diff(P, axis=0).T)
        if seg.max() > 1.5 * ds or seg.min() < 0.5 * ds:
            P = _resample(P, ds)
        # neck cutoffs
        tree = cKDTree(P)
        gap = int(np.ceil(cfg['minLoopWidths'] * w / ds))
        cut = True
        while cut:
            cut = False
            for i, j in sorted(tree.query_pairs(cfg['cutoffWidths'] * w)):
                if j - i > gap:
                    oxbows.append(P[i:j + 1].copy())
                    P = np.r_[P[:i + 1], P[j:]]
                    tree = cKDTree(P)
                    cut = True
                    break
    return P, oxbows


def run(courses, height, step, cfg, log=print):
    """courses: [(points (N, 2) as (row, col) in samples, width per point, src)]
    on a grid of `step` m. Returns the courses with their gentle reaches
    meandered, and the oxbow lakes as [(points (M, 2) as (row, col), width)]."""
    if not cfg or not cfg.get('enabled', True):
        return courses, []
    out, lakes = [], []
    total_reach = 0.0
    sinu = []
    stats = [0.0, 0.0]
    for pts, width, src in courses:
        Pm = np.c_[pts[:, 1], pts[:, 0]] * step                     # metres: x east, z south
        seg = np.hypot(*np.diff(Pm, axis=0).T)
        s = np.r_[0, np.cumsum(seg)]
        zc = nd.map_coordinates(height, [pts[:, 0], pts[:, 1]], order=1)
        zc = np.minimum.accumulate(zc)                               # the channel never climbs downstream
        win = cfg['slopeWindowMeters']
        slope = (np.interp(s - win / 2, s, zc) - np.interp(s + win / 2, s, zc)) / win
        # floodplain: ground within floodplainMeters of the channel, minFloorWidths widths out to both sides
        d = np.gradient(Pm, axis=0)
        nrm = np.c_[-d[:, 1], d[:, 0]] / (np.hypot(d[:, 0], d[:, 1])[:, None] + 1e-12)
        reach_w = width * step if cfg.get('widthInSamples') else width
        floor = np.ones(len(Pm), bool)
        for side in (-1, 1):
            q = Pm + side * nrm * (cfg['minFloorWidths'] * reach_w)[:, None]
            g = nd.map_coordinates(height, [np.clip(q[:, 1] / step, 0, height.shape[0] - 1),
                                            np.clip(q[:, 0] / step, 0, height.shape[1] - 1)], order=1)
            floor &= g < zc + cfg['floodplainMeters']
        ok = (slope < cfg['maxSlope']) & floor & (zc > -1)
        stats[0] += (slope < cfg['maxSlope']).sum() * 0.25 * step
        stats[1] += ok.sum() * 0.25 * step
        ok = nd.binary_opening(ok, iterations=3)
        lab, nr = nd.label(ok)
        newP, newW = [], []
        i0 = 0
        for r in range(1, nr + 1):
            idx = np.nonzero(lab == r)[0]
            a, b = idx[0], idx[-1]
            if s[b] - s[a] < cfg['minReachWidths'] * np.median(reach_w[a:b + 1]):
                continue
            w = float(np.median(reach_w[a:b + 1]))
            za, zb = zc[a], zc[b]
            ends = (Pm[a], Pm[b])
            def level_of(Q, za=za, zb=zb, ends=ends):
                # the channel's level: falling evenly from the reach's head to its foot (by distance along the valley)
                v = ends[1] - ends[0]
                t = np.clip(((Q - ends[0]) @ v) / max(v @ v, 1e-9), 0, 1)
                return za + (zb - za) * t
            P2, ox = _migrate(Pm[a:b + 1], w, height, level_of, cfg, step)
            L0, L1 = s[b] - s[a], np.hypot(*np.diff(P2, axis=0).T).sum()
            sinu.append(L1 / max(np.hypot(*(Pm[b] - Pm[a])), 1))
            total_reach += L0
            newP += [Pm[i0:a], P2]
            newW += [width[i0:a], np.full(len(P2), width[a:b + 1].mean())]
            i0 = b + 1
            for o in ox:
                if len(o) >= 4:
                    lakes.append((np.c_[o[:, 1], o[:, 0]] / step, w))
        newP.append(Pm[i0:])
        newW.append(width[i0:])
        P = np.vstack([p for p in newP if len(p)])
        Wd = np.concatenate([x for x in newW if len(x)])
        out.append((np.c_[P[:, 1], P[:, 0]] / step, Wd, src))
    log(f'meanders: {stats[0] / 1000:.1f} km of gentle course, {stats[1] / 1000:.1f} km of it on a floodplain; '
        f'{total_reach / 1000:.1f} km of gentle floodplain reaches, sinuosity '
        f'{np.round(np.percentile(sinu, [10, 50, 90]), 2) if sinu else "-"} (p10/50/90), {len(lakes)} oxbow lakes')
    return out, lakes


def carve_oxbows(height, water, has_water, sea, oxbows, step, cfg):
    """Each cut-off loop as a lake: its old channel, partly silted up
    (`oxbowDepthMeters` of water in its middle), standing a little below the
    floodplain around it (`oxbowSurfaceBelowMeters` under the loop's low
    ground), with banks at `oxbowBankSlope`. In place; returns how many."""
    from scipy.spatial import cKDTree
    H, W = height.shape
    n = 0
    for pts, w in oxbows:
        P = _resample(pts, 0.25)
        g = nd.map_coordinates(height, P.T, order=1)
        surf = float(np.percentile(g, 20)) - cfg['oxbowSurfaceBelowMeters']
        if surf <= 0.3:
            continue   # on the tidal flats: a creek of the sea, not a lake
        half = w / 2 / step
        bank = half + cfg['oxbowBankMeters'] / step
        y0, x0 = np.maximum(np.floor(P.min(0) - bank - 1).astype(int), 0)
        y1, x1 = np.minimum(np.ceil(P.max(0) + bank + 2).astype(int), [H, W])
        cy, cx = np.mgrid[y0:y1, x0:x1]
        d, _ = cKDTree(P).query(np.c_[cy.ravel(), cx.ravel()])
        d = d.reshape(cy.shape)
        ok = (d < bank) & ~sea[y0:y1, x0:x1]
        bed = np.where(d < half, surf - cfg['oxbowDepthMeters'] * (1 - (d / max(half, 1e-3)) ** 2),
                       surf + (d - half) * step * cfg['oxbowBankSlope'])
        hv = height[y0:y1, x0:x1]
        height[y0:y1, x0:x1] = np.where(ok, np.minimum(hv, bed), hv)
        wet = ok & (d < half)
        water[y0:y1, x0:x1] = np.where(wet, surf, water[y0:y1, x0:x1])
        has_water[y0:y1, x0:x1] |= wet
        n += 1
    return n
