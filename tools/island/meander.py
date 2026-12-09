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
channel widths to either side). The reaches' centrelines migrate for
`years` (at today's base level, in steps of `yearsPerStep`; `rateWidths` is
per year), all of a course's reaches together on the whole course:

- a bank moving into ground higher than the floodplain (the valley wall)
  slows by exp(-excess / wallMeters), so meanders stay on the valley floor;
- a bank needs ground to cut: where the ground beyond the outer bank is the
  sea there is none, and the bend doesn't move (a channel's mouth builds
  out as a delta, much more slowly; not modelled);
- a reach's ends are held where it meets the course's steeper or confined
  parts;
- wherever two parts of the course come within `cutoffWidths` channel
  widths with a loop longer than `minLoopWidths` widths between them (in a
  reach or across into the rest of the course) the river cuts through, and
  the loop is kept as an oxbow lake;
- courses are done largest first; a bend that reaches a larger river (one
  already done) is captured: the course flows into that river there and its
  lower channel is abandoned (the lower channel isn't kept as a lake: it
  runs down the valley and wouldn't hold water along its length).

Before a course migrates, it joins the larger rivers as they now lie: it
ends at its first contact with one (a larger river's bend swept across it),
or, if it flowed into one that has moved away, runs on straight to it.
Nothing random: the only perturbation is the courses' own shapes.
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


def _arc(P):
    return np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]


def _runs(mask):
    """(first, last) index of each run of True."""
    e = np.flatnonzero(np.diff(np.r_[0, mask.astype(np.int8), 0]))
    return list(zip(e[::2], e[1::2] - 1))


class _Course:
    """A course as points (metres: x east, z south) with, per point: width
    (m), the reach it belongs to (-1: fixed, doesn't migrate) and, for fixed
    points, their id (to find them again after the course is cut)."""

    def __init__(self, P, wd, rid):
        self.P, self.wd, self.rid = P, wd, rid
        self.pid = np.where(rid < 0, np.arange(len(P)), -1)

    def keep(self, idx):
        self.P, self.wd, self.rid, self.pid = self.P[idx], self.wd[idx], self.rid[idx], self.pid[idx]

    def splice(self, a, b, P):
        """Replace points a..b (a mobile run) by P (the same run, re-spaced)."""
        old = np.linspace(0, 1, b - a + 1)
        new = np.linspace(0, 1, len(P))
        rid = self.rid[a:b + 1][np.clip(np.round(new * (b - a)).astype(int), 0, b - a)]
        wd = np.interp(new, old, self.wd[a:b + 1])
        self.P = np.r_[self.P[:a], P, self.P[b + 1:]]
        self.wd = np.r_[self.wd[:a], wd, self.wd[b + 1:]]
        self.rid = np.r_[self.rid[:a], rid, self.rid[b + 1:]]
        self.pid = np.r_[self.pid[:a], np.full(len(P), -1), self.pid[b + 1:]]


def run(courses, height, step, cfg, sea=None, log=print):
    """courses: [(points (N, 2) as (row, col) in samples, width per point (m), src)]
    on a grid of `step` m, largest first. sea: the sea (H, W), or None.
    Returns the courses with their gentle reaches meandered, and the oxbow
    lakes as [(points (M, 2) as (row, col), width)]."""
    if not cfg or not cfg.get('enabled', True):
        return courses, []
    H, W = height.shape
    if sea is None:
        sea = np.zeros((H, W), bool)
    at = lambda Q: nd.map_coordinates(height, [np.clip(Q[:, 1] / step, 0, H - 1), np.clip(Q[:, 0] / step, 0, W - 1)], order=1)
    wet = lambda Q: sea[np.clip(np.round(Q[:, 1] / step).astype(int), 0, H - 1), np.clip(np.round(Q[:, 0] / step).astype(int), 0, W - 1)]
    out, lakes = [], []
    done_P, done_W, orig = [], [], []
    st = dict(gentle=0.0, plain=0.0, reach=0.0, joined=0, joinedKm=0.0, extended=0, cut=0, captured=0)
    sinu = []
    dt = cfg['yearsPerStep']
    nsteps = int(round(cfg['years'] / dt))
    for pts, width, src in courses:
        Pm = np.c_[pts[:, 1], pts[:, 0]] * step                       # metres: x east, z south
        wd = np.asarray(width, np.float64) * (step if cfg.get('widthInSamples') else 1.0)
        # ---- joining the larger rivers as they now lie
        dtree = cKDTree(np.vstack(done_P)) if done_P else None
        if dtree is not None:
            DP, DW = dtree.data, np.concatenate(done_W)
            dist, j = dtree.query(Pm)
            hit = np.flatnonzero(dist < (wd + DW[j]) / 2)
            flowed_in = cKDTree(np.vstack(orig)).query(Pm[-1])[0] < 0.5 * step
            if len(hit) and hit[0] < len(Pm) - 1:
                i = hit[0]
                lost = _arc(Pm[i:])[-1]
                if lost > 4 * wd[i]:
                    st['joined'] += 1
                    st['joinedKm'] += lost / 1000
                Pm, wd = np.r_[Pm[:i + 1], DP[j[i]][None]], np.r_[wd[:i + 1], wd[i]]
            elif flowed_in and dist[-1] > 0.5 * step:
                m = max(int(np.ceil(dist[-1] / (0.25 * step))), 1)
                seg = Pm[-1] + (DP[j[-1]] - Pm[-1]) * (np.arange(1, m + 1) / m)[:, None]
                Pm, wd = np.r_[Pm, seg], np.r_[wd, np.full(m, wd[-1])]
                st['extended'] += 1
        orig.append(np.c_[pts[:, 1], pts[:, 0]] * step)
        # ---- the gentle floodplain reaches
        s = _arc(Pm)
        zc = np.minimum.accumulate(at(Pm))                               # the channel never climbs downstream
        win = cfg['slopeWindowMeters']
        slope = (np.interp(s - win / 2, s, zc) - np.interp(s + win / 2, s, zc)) / win
        d = np.gradient(Pm, axis=0)
        nrm = np.c_[-d[:, 1], d[:, 0]] / (np.hypot(d[:, 0], d[:, 1])[:, None] + 1e-12)
        floor = np.ones(len(Pm), bool)
        for side in (-1, 1):
            floor &= at(Pm + side * nrm * (cfg['minFloorWidths'] * wd)[:, None]) < zc + cfg['floodplainMeters']
        ok = (slope < cfg['maxSlope']) & floor & (zc > -1)
        seg_len = np.r_[np.diff(s), 0]
        st['gentle'] += seg_len[slope < cfg['maxSlope']].sum()
        st['plain'] += seg_len[ok].sum()
        ok = nd.binary_opening(ok, iterations=3)
        reaches = []   # per reach: ends, levels, width, spacing, memory factor
        parts, i0 = [], 0
        for a, b in _runs(ok):
            w = float(np.median(wd[a:b + 1]))
            if s[b] - s[a] < cfg['minReachWidths'] * w:
                continue
            ds = max(w * cfg['spacingWidths'], 0.5 * step)
            r = len(reaches)
            reaches.append(dict(A=Pm[a].copy(), B=Pm[b].copy(), za=zc[a], zb=zc[b], w=w, ds=ds,
                                k=np.exp(-ds / (cfg['memoryWidths'] * w)), L0=s[b] - s[a]))
            st['reach'] += s[b] - s[a]
            Q = _resample(Pm[a:b + 1], ds)
            parts += [(Pm[i0:a], wd[i0:a], -1), (Q, np.full(len(Q), w), r)]
            i0 = b + 1
        parts.append((Pm[i0:], wd[i0:], -1))
        if not reaches:
            out.append((np.c_[Pm[:, 1], Pm[:, 0]] / step, wd, src))
            done_P.append(Pm); done_W.append(wd)
            continue
        c = _Course(np.vstack([p for p, _, _ in parts if len(p)]),
                    np.concatenate([x for _, x, _ in parts if len(x)]),
                    np.concatenate([np.full(len(p), r) for p, _, r in parts if len(p)]))
        fixed = c.pid >= 0
        own_tree, own_ids = (cKDTree(c.P[fixed]), c.pid[fixed]) if fixed.any() else (None, None)
        npid = len(c.pid)
        # ---- migration
        for it in range(nsteps):
            for a, b in reversed(_runs(c.rid >= 0)):   # last first: re-spacing a run moves the indices after it
                if b - a < 5:
                    continue
                Q = c.P[a:b + 1]
                rid = c.rid[a:b + 1]
                rr = reaches[int(np.bincount(rid).argmax())]
                C, n = _curvature(Q)
                C = nd.gaussian_filter1d(C, cfg['smoothPoints'], mode='nearest')
                # the near-bank velocity: here and upstream (an exponential memory)
                I = np.empty_like(C)
                acc, k = 0.0, rr['k']
                for q in range(len(C)):
                    acc = acc * k + C[q] * (1 - k)
                    I[q] = acc
                R = cfg['omega'] * C + cfg['gamma'] * I
                w = c.wd[a:b + 1]
                # the outer bank moves out (away from the centre of curvature)
                move = -cfg['rateWidths'] * dt * w * w * R
                side = Q + np.sign(move)[:, None] * n * w[:, None]   # the bank the bend moves into
                # the channel's level: falling evenly from its reach's head to its foot (along the valley)
                lvl = np.empty(len(Q))
                for r in np.unique(rid):
                    m_ = rid == r
                    A, B = reaches[r]['A'], reaches[r]['B']
                    v = B - A
                    t = np.clip(((Q[m_] - A) @ v) / max(v @ v, 1e-9), 0, 1)
                    lvl[m_] = reaches[r]['za'] + (reaches[r]['zb'] - reaches[r]['za']) * t
                # the valley wall resists; beyond the shore there is no bank to cut
                move *= np.exp(-np.maximum(at(side) - (lvl + cfg['floodplainMeters']), 0) / cfg['wallMeters'])
                move[wet(side)] = 0
                move = np.clip(move, -cfg['maxStepShare'] * rr['ds'], cfg['maxStepShare'] * rr['ds'])
                move[:2] = 0
                move[-2:] = 0
                c.P[a:b + 1] = Q + n * move[:, None]
                # re-spaced only once the spacing has drifted: every re-spacing (linear between the old
                # points) shaves the bends a little, and done every step it damped their growth by the
                # number of steps (a finer time step grew fewer loops)
                sg = np.hypot(*np.diff(c.P[a:b + 1], axis=0).T)
                if sg.max() > 1.5 * rr['ds'] or sg.min() < 0.5 * rr['ds']:
                    c.splice(a, b, _resample(c.P[a:b + 1], rr['ds']))
            # ---- cutoffs (anywhere on the course) and capture by a larger river
            while True:
                mi = np.flatnonzero(c.rid >= 0)
                if not len(mi):
                    break
                s = _arc(c.P)
                lim = cfg['cutoffWidths'] * c.wd
                pairs = set()
                for u, v in cKDTree(c.P[mi]).query_pairs(lim[mi].max()):
                    pairs.add((mi[u], mi[v]))
                if own_tree is not None:
                    where = np.full(npid, -1)
                    where[c.pid[c.pid >= 0]] = np.flatnonzero(c.pid >= 0)
                    for u, lst in enumerate(own_tree.query_ball_point(c.P[mi], lim[mi].max())):
                        for x in lst:
                            jx = where[own_ids[x]]
                            if jx >= 0:
                                pairs.add((min(mi[u], jx), max(mi[u], jx)))
                cut = None
                for lo, hi in sorted(pairs):
                    wl = max(c.wd[lo], c.wd[hi])
                    if (s[hi] - s[lo] > cfg['minLoopWidths'] * wl
                            and np.hypot(*(c.P[hi] - c.P[lo])) < cfg['cutoffWidths'] * wl):
                        cut = (lo, hi, wl)
                        break
                if cut:
                    lo, hi, wl = cut
                    lakes.append((c.P[lo:hi + 1].copy(), wl))
                    c.keep(np.r_[np.arange(lo + 1), np.arange(hi, len(c.P))])
                    st['cut'] += 1
                    continue
                if dtree is not None:
                    dd, jj = dtree.query(c.P[mi])
                    cap = np.flatnonzero((dd < cfg['cutoffWidths'] * c.wd[mi])
                                         & (s[-1] - s[mi] > cfg['minLoopWidths'] * c.wd[mi]))
                    if len(cap):
                        i = mi[cap[0]]
                        c.keep(np.arange(i + 1))
                        c.P = np.r_[c.P, dtree.data[jj[cap[0]]][None]]
                        c.wd = np.r_[c.wd, c.wd[-1]]
                        c.rid = np.r_[c.rid, -1]
                        c.pid = np.r_[c.pid, -1]
                        st['captured'] += 1
                        continue
                break
        for r, rr in enumerate(reaches):
            m_ = c.rid == r
            if m_.sum() > 1:
                sinu.append(_arc(c.P[m_])[-1] / max(np.hypot(*(rr['B'] - rr['A'])), 1))
        out.append((np.c_[c.P[:, 1], c.P[:, 0]] / step, c.wd, src))
        done_P.append(c.P); done_W.append(c.wd)
    lakes = [(np.c_[o[:, 1], o[:, 0]] / step, w) for o, w in lakes if len(o) >= 4]
    log(f'meanders: {st["gentle"] / 1000:.1f} km of gentle course, {st["plain"] / 1000:.1f} km of it on a floodplain; '
        f'{st["reach"] / 1000:.1f} km of gentle floodplain reaches, sinuosity '
        f'{np.round(np.percentile(sinu, [10, 50, 90]), 2) if sinu else "-"} (p10/50/90), {len(lakes)} oxbow lakes; '
        f'courses joining a larger river where it now lies: {st["joined"]} cut short (by {st["joinedKm"]:.1f} km: its bends swept over them), {st["extended"]} run on to it; '
        f'{st["captured"]} captured by a larger river')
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
