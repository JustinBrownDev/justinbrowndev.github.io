"""Construction: the volcano is built (ISLAND.md roadmap step 10).

A high oceanic island is constructional. The plate carries the ground over
a fixed mantle plume, so volcanoes are born one after another along a
track; each grows through a shield stage (most of its volume, from vents
at its summit and along two rift zones) and wanes. Its flows run downhill
from their vents and stop where they have spent themselves, filling
valleys and craters; under the sea lava quenches and piles steeper
(pillow lavas, hyaloclastite), so a slope break forms at the shoreline.
The load bends the plate: the ground sinks under it, spread over the
plate's flexural length, and keeps sinking as the mantle under it yields.
Erosion works on all of it at the same time (erode._level).

What it takes from the drawing: only seeds, once. The first summits are
the drawn broad shape's highest points; the hotspot's track runs through
them north to south. Nothing else (ISLAND.md principle 2).

No random numbers: every eruption's vent comes from a fixed hash of
(volcano, step, eruption).

The pieces (`construction` in island.json):
- hotspot / volcanoes: birth time from the position along the track,
  a supply curve through the volcano's life, volumeKm3 each.
- rifts: dikes open across the least compressive stress. A new volcano's
  rifts run along the contours of what is already there (it is buttressed
  by the older neighbour's flank: Kilauea's rifts along Mauna Loa's); on
  open ocean floor, along the track (Kohala, Ko'olau).
- flows (_flow): an eruption's volume passed downhill cell by cell, the
  highest first; each cell keeps the lava's yield thickness for its slope
  (a Bingham fluid: h = tau / (rho g sin theta)), more under the sea;
  hollows fill and spill over their lowest rim. The lava sees the ground
  plus a fixed roughness (roughMeters), so flows wander off the grid's
  eight directions.
- flexure: the added rock's load, low-passed over flexMeters (zero
  beyond the map), times share, sinks the ground over relaxSteps.
- the rock it leaves: the envelope the flows laid along (the pile the
  geology's layers follow) and the dense core of dikes and gabbro under
  each summit and along its rifts (the intrusion roof).
"""
import heapq

import numpy as np
from numba import njit
from scipy import ndimage as nd

import geology



def _hash(*k):
    """Fixed hash of integers -> [0, 1) (splitmix64 over the keys)."""
    M = (1 << 64) - 1
    h = 0x9E3779B97F4A7C15
    for v in k:
        h = (h ^ ((int(v) & 0xFFFFFFFF) + 0x9E3779B97F4A7C15 + ((h << 6) & M) + (h >> 2))) & M
        h = ((h ^ (h >> 30)) * 0xBF58476D1CE4E5B9) & M
        h = ((h ^ (h >> 27)) * 0x94D049BB133111EB) & M
        h ^= h >> 31
    return (h >> 11) / float(1 << 53)


@njit(cache=True)
def _flow(H, vent, V, area, cell, L, hc, tan_min, h_min, h_max, sea_factor, p, edge, out, M, Mf, Md, cool):
    """One flow over the ground H + out (`out`: the lava laid so far this
    step, added to). V (m3) leaves the vent; the highest cell holding lava
    goes first (a max-heap on the surface). A cell with lower neighbours
    keeps the yield thickness for its slope and hands the rest down to them
    by (drop / distance)^p. A cell with none (a crater, a valley floor
    dammed by earlier lava) ponds: it fills to just above its lowest rim
    and spills the rest over it, so lava fills hollows instead of stacking
    in one cell. Lava reaching the held ocean edge is lost. Returns the m3
    that stayed. A cell keeps lava for the length of path it arrived over
    (1 or sqrt 2 cells, weighted by what came each way: Mf), or flows run
    farther along the grid's diagonals and every shield comes out square.
    M, Mf, Md (zeros, flat) are scratch, left zero. Cooling (cool > 0, m):
    the lava stiffens as it travels (its crust thickens, its yield strength
    rises by orders of magnitude from vent to front: cooling-limited flows,
    Pinkerton and Wilson 1994): the yield thickness grows as
    exp(path / cool), the path the lava came along from the vent (Md, the
    metres weighted by what came each way), so most lava stops within a
    few cool lengths of its vent and the shield steepens about its summit
    and rifts."""
    Hh, W = H.shape
    dy = (-1, -1, -1, 0, 0, 1, 1, 1)
    dx = (-1, 0, 1, -1, 1, -1, 0, 1)
    M[vent] = V
    Mf[vent] = V
    Md[vent] = 0.0
    heap = [(-(H.flat[vent] + out.flat[vent]), vent)]
    left = V
    kept = 0.0
    while len(heap) > 0 and left > V * 1e-6:
        _, c = heapq.heappop(heap)
        m = M[c]
        if m <= 0.0:
            continue
        fac = Mf[c] / m
        dm = Md[c] / m
        M[c] = 0.0
        Mf[c] = 0.0
        Md[c] = 0.0
        y, x = c // W, c % W
        if edge[y, x]:
            left -= m
            continue
        sc = H[y, x] + out[y, x]
        smax = 0.0
        tot = 0.0
        low = 1e30
        kl = -1
        for k in range(8):
            yy, xx = y + dy[k], x + dx[k]
            if yy < 0 or yy >= Hh or xx < 0 or xx >= W:
                continue
            sn = H[yy, xx] + out[yy, xx]
            if sn < low:
                low = sn
                kl = k
            d = sc - sn
            if d > 0:
                dist = cell * (1.4142135623730951 if dy[k] != 0 and dx[k] != 0 else 1.0)
                sl = d / dist
                if sl > smax:
                    smax = sl
                tot += sl ** p
        if kl < 0:
            continue
        if tot > 0.0:
            tn = max(smax, tan_min)
            h = hc * np.sqrt(1.0 + tn * tn) / tn
            if cool > 0.0:
                h *= np.exp(min(dm / cool, 30.0))
            h = min(max(h, h_min), h_max)
            if sc < L:
                h *= sea_factor
            keep = min(m, h * area * fac)
        else:
            # a pond: rise to a little above the lowest rim, spill the rest over it
            keep = min(m, (low - sc + h_min) * area)
        out[y, x] += keep / area
        kept += keep
        left -= keep
        rest = m - keep
        if rest <= 0.0:
            continue
        sc = H[y, x] + out[y, x]
        if tot > 0.0:
            for k in range(8):
                yy, xx = y + dy[k], x + dx[k]
                if yy < 0 or yy >= Hh or xx < 0 or xx >= W:
                    continue
                sn = H[yy, xx] + out[yy, xx]
                d = sc - keep / area - sn   # (the shares by the drops before this cell's own lava)
                if d > 0:
                    dist = cell * (1.4142135623730951 if dy[k] != 0 and dx[k] != 0 else 1.0)
                    n = yy * W + xx
                    q = rest * (d / dist) ** p / tot
                    M[n] += q
                    Mf[n] += q * dist / cell
                    Md[n] += q * (dm + dist)
                    heapq.heappush(heap, (-sn, n))
        else:
            yy, xx = y + dy[kl], x + dx[kl]
            n = yy * W + xx
            M[n] += rest
            Mf[n] += rest * (1.4142135623730951 if dy[kl] != 0 and dx[kl] != 0 else 1.0)
            Md[n] += rest * (dm + cell * (1.4142135623730951 if dy[kl] != 0 and dx[kl] != 0 else 1.0))
            heapq.heappush(heap, (-(H[yy, xx] + out[yy, xx]), n))
    # whatever is still in flight (the heap ran past the cut-off) is dropped
    while len(heap) > 0:
        _, c = heapq.heappop(heap)
        M[c] = 0.0
        Mf[c] = 0.0
        Md[c] = 0.0
    return kept


def _wide_lowpass(a, cell, meters):
    """Gaussian low-pass over `meters`, zero beyond the map (the plate
    outside carries no load), on a coarse grid."""
    f = max(1, int(meters / cell / 8))
    Hh, W = a.shape
    pad = np.pad(a, ((0, (-Hh) % f), (0, (-W) % f)))
    c = pad.reshape(pad.shape[0] // f, f, pad.shape[1] // f, f).mean((1, 3))
    c = nd.gaussian_filter(c, meters / cell / f, mode='constant')
    return nd.zoom(c, f, order=1)[:Hh, :W]


def seeds(target, cell, cc):
    """The first summits, once, from the drawing (a seed, not a constraint):
    the highest points of its broad shape (low-passed over seedSmoothMeters),
    at least seedSpacingMeters apart, above seedMinShare of the highest;
    then the chain along the drawn land's long axis (its principal axis,
    trackEndMeters inside each tip), a volcano every seedSpacingMeters
    where none is near. -> list of (x, z) metres, ordered along the track
    (north first)."""
    sp = cc['seedSpacingMeters']
    land = target > 0
    sm = nd.gaussian_filter(np.maximum(target, 0).astype(np.float64), cc['seedSmoothMeters'] / cell)
    rad = max(1, int(sp / cell / 2))
    peak = (sm == nd.maximum_filter(sm, size=2 * rad + 1)) & (sm > cc['seedMinShare'] * sm.max())
    ys, xs = np.nonzero(peak)
    out = []
    for _, y, x in sorted(zip(sm[ys, xs], ys, xs), reverse=True):
        if all(np.hypot((y * cell - zz), (x * cell - xx)) >= sp for xx, zz in out):
            out.append((float(x * cell), float(y * cell)))
    ys, xs = np.nonzero(land)
    pts = np.c_[xs, ys].astype(np.float64) * cell
    c = pts.mean(0)
    ax = np.linalg.svd(pts - c, full_matrices=False)[2][0]
    if ax[1] < 0:
        ax = -ax                                   # pointing south
    pr = (pts - c) @ ax
    lo, hi = pr.min() + cc['trackEndMeters'], pr.max() - cc['trackEndMeters']
    n = max(1, int(np.floor((hi - lo) / sp)) + 1)
    for q in np.linspace(lo, hi, n) if n > 1 else [0.5 * (lo + hi)]:
        # (on the drawn land's own midline at q, not the straight axis: where the drawn land curves
        # away, a point on the axis lies far out at sea, at the map's edge)
        sel = np.abs(pr - q) < 0.5 * sp
        x, z = pts[sel].mean(0) if sel.any() else c + q * ax
        if all(np.hypot(z - zz, x - xx) >= sp for xx, zz in out):
            out.append((float(x), float(z)))
    out.sort(key=lambda p: (np.array(p) - c) @ ax)
    return out


class Construction:
    """The volcanoes and their state through the run (persists across the
    evolution's levels; its grids follow the level's)."""

    def __init__(self, cc, summits, total):
        self.cc, self.total = cc, total
        n = len(summits)
        P = np.array(summits, np.float64).reshape(-1, 2)
        # the track: north to south through the first and last summits (the plate's motion, reversed)
        if n >= 2:
            d = P[-1] - P[0]
            self.track = d / max(np.hypot(*d), 1.0)
        else:
            self.track = np.array([0.0, 1.0])
        proj = (P - P[0]) @ self.track if n else np.zeros(0)
        span = max(proj.max() - proj.min(), 1.0) if n else 1.0
        hs = cc['hotspot']
        self.v = []
        for i in range(n):
            tb = (hs['startShare'] + (hs['endShare'] - hs['startShare']) * (proj[i] - proj.min()) / span) * total
            self.v.append({'x': P[i, 0], 'z': P[i, 1], 'birth': tb, 'rifts': None, 'erupted': 0.0, 'post': 0.0})
        # the hotspot's output grows through the run (hotspot.fluxGrowth: the last volcano's volume over
        # the first's; the Hawaiian ridge's flux rose several times over the last few Myr, and the Big
        # Island's shields dwarf the older islands'), the mean per volcano volumeKm3
        gr = float(hs.get('fluxGrowth', 1.0))
        u = (proj - proj.min()) / span if n else np.zeros(0)
        sc = gr ** u
        sc = sc / sc.mean() if n else sc
        for i in range(n):
            self.v[i]['scale'] = float(sc[i])
        life = cc['volcano']['lifeShare'] * total
        self.life = life
        # the supply through a volcano's life: a gamma-shaped pulse (rising,
        # peaking at peakShare of its life, a long waning tail), volumeKm3 in all
        k = cc['volcano']['shape']
        tau = np.arange(0, int(3 * life) + 1) / life
        pk = cc['volcano']['peakShare']
        f = tau ** k * np.exp(-k * tau / pk)
        self._pulse = f / f.sum() * cc['volcano']['volumeKm3'] * 1e9
        # the share of its supply a volcano has erupted by each step of its life (the postshield stage
        # begins when it passes postshield.startShare)
        self._cum = np.cumsum(f) / f.sum()
        self.shape = None
        self.env = self.pending = None
        self.flows = 0

    # ---- grids, carried from level to level ----
    def grids(self, shape, cell, b, uplift):
        if self.shape is None:
            self.env = (b - uplift).astype(np.float64)
            self.pending = np.zeros(shape)
        elif self.shape != shape:
            z = (shape[0] / self.shape[0], shape[1] / self.shape[1])
            self.env = nd.zoom(self.env, z, order=1)[:shape[0], :shape[1]]
            self.pending = nd.zoom(self.pending, z, order=1)[:shape[0], :shape[1]]
            if self.env.shape != shape:
                self.env = np.pad(self.env, ((0, shape[0] - self.env.shape[0]), (0, shape[1] - self.env.shape[1])), mode='edge')
                self.pending = np.pad(self.pending, ((0, shape[0] - self.pending.shape[0]), (0, shape[1] - self.pending.shape[1])), mode='edge')
        if self.shape != shape:
            # lava runs on its own grid (flows.gridMeters) whatever the level's, so a flow's width and
            # reach are in metres, not cells
            fc = self.cc['flows']
            self.k = max(1, int(round(fc['gridMeters'] / cell)))
            self.lshape = (-(-shape[0] // self.k), -(-shape[1] // self.k))
            # the ground is never perfectly even: lava picks its way by small irregularities (a fixed
            # fractal of position, roughMeters), and each eruption sees its own window of it (an offset
            # by a hash, as DOWNFLOW perturbs the ground per path), so the flows wander and, together,
            # favour no direction of the grid
            P = self.pad = 64
            lc = cell * self.k
            Z, X = np.mgrid[0:self.lshape[0] + 2 * P, 0:self.lshape[1] + 2 * P].astype(np.float64) * lc
            self.rough = (fc['roughMeters'] * geology.fbm2(X, Z, fc['roughLongestMeters'], 2 * lc, 0.5, 517)
                          if fc['roughMeters'] > 0 else np.zeros(X.shape))
        self.shape, self.cell = shape, cell

    def floor(self, shape, cell):
        """The ground the volcanoes start on: an old submarine platform."""
        return np.full(shape, -float(self.cc['baseDepthMeters']))

    def supply(self, i, t):
        a = int(np.floor(t - self.v[i]['birth']))
        return float(self._pulse[a]) * self.v[i].get('scale', 1.0) if 0 <= a < len(self._pulse) else 0.0

    def postshield(self, i, t):
        """True once volcano i's supply has waned into the postshield stage:
        past postshield.startShare of its supply, the magma stalls deeper,
        evolves (hawaiite, mugearite) and erupts stiff from scattered vents
        about the summit (Mauna Kea's and Haleakala's caps)."""
        ps = self.cc.get('postshield')
        if not ps or not ps.get('enabled', True):
            return False
        a = int(np.floor(t - self.v[i]['birth']))
        return 0 <= a < len(self._cum) and self._cum[a] > ps['startShare']

    def _rifts(self, i, h, cell):
        """Rift azimuths for a volcano born now: across the least
        compressive stress. Where older ground leans on it the rifts run
        along its contours (perpendicular to the broad slope); on open sea
        floor along the track."""
        rc = self.cc['rifts']
        v = self.v[i]
        sm = nd.gaussian_filter(h, rc['stressMeters'] / cell)
        gy, gx = np.gradient(sm, cell)
        y = int(np.clip(v['z'] / cell, 0, h.shape[0] - 1))
        x = int(np.clip(v['x'] / cell, 0, h.shape[1] - 1))
        g = np.array([gy[y, x], gx[y, x]])
        gn = np.hypot(*g)
        along_track = np.arctan2(self.track[1], self.track[0])   # (dz, dx) -> angle in the (z, x) plane
        if gn > rc['buttressSlope']:
            a = np.arctan2(g[0], g[1]) + np.pi / 2             # along the contours
            w = 1.0
            # the regional stress along the chain (the plate's flexure under the line of loads opens
            # cracks along it) against the older neighbour's buttress: trackWeight of the chain's
            # direction (rifts are axes: averaged on the doubled angle)
            tw = float(rc.get('trackWeight', 0.0))
            if tw > 0:
                cx_ = (1 - tw) * np.cos(2 * a) + tw * np.cos(2 * along_track)
                sx_ = (1 - tw) * np.sin(2 * a) + tw * np.sin(2 * along_track)
                a = 0.5 * np.arctan2(sx_, cx_)
        else:
            a, w = along_track, 0.0
        az = [a, a + np.pi + rc['bendRadians']]
        v['rifts'] = az
        v['buttressed'] = w

    def vents(self, i, t, n, post=False):
        """n vents for volcano i at step t: at the summit (summitShare) or
        along a rift, nearer the summit more often; a hash per eruption. In
        the postshield stage: cinder cones scattered about the summit
        (a Gaussian of postshield.ventMeters), the rifts quiet."""
        rc, v = self.cc['rifts'], self.v[i]
        out = []
        for k in range(n):
            u = [_hash(i, int(t), k, j) for j in range(4)]
            if post:
                # (cones thin out away from the summit: a Gaussian of ventMeters, not an even disk, which
                # built a flat mesa with a cliff at its rim)
                r = self.cc['postshield']['ventMeters'] * np.sqrt(-2.0 * np.log(1.0 - 0.99 * u[1]))
                a = 2 * np.pi * u[2]
                out.append((v['x'] + r * np.cos(a), v['z'] + r * np.sin(a)))
            elif u[0] < rc['summitShare']:
                r = rc['summitMeters'] * np.sqrt(u[1])
                a = 2 * np.pi * u[2]
                out.append((v['x'] + r * np.cos(a), v['z'] + r * np.sin(a)))
            else:
                az = v['rifts'][int(u[1] * len(v['rifts'])) % len(v['rifts'])]
                d = rc['lengthMeters'] * u[2] ** rc['decay']
                off = (u[3] - 0.5) * rc['widthMeters']
                cz, cx = np.sin(az), np.cos(az)
                out.append((v['x'] + d * cx - off * cz, v['z'] + d * cz + off * cx))
        return out

    def core(self, X, Z):
        """0..1: the dense core of dikes and gabbro under each born
        volcano's summit and along its rifts (the old intrusion weight)."""
        rc, oc = self.cc['rifts'], self.cc['core']
        mw = np.zeros_like(X)
        for v in self.v:
            if v['rifts'] is None:
                continue
            dz, dx = Z - v['z'], X - v['x']
            mw = np.maximum(mw, np.exp(-(dz * dz + dx * dx) / oc['summitMeters'] ** 2))
            for az in v['rifts']:
                cz, cx = np.sin(az), np.cos(az)
                along = dz * cz + dx * cx
                across = -dz * cx + dx * cz
                on = np.clip(1 - along / rc['lengthMeters'], 0, 1) * (along > 0)
                mw = np.maximum(mw, on * np.exp(-(across / oc['riftMeters']) ** 2))
        return mw

    def intrusion(self, X, Z, t, meters):
        """0..1: how strongly dikes are being injected near each point now:
        the volcanoes in their shield stage (erupting, not yet postshield:
        the rifts take dikes through the whole shield stage and go quiet
        after), their summits and rifts (a Gaussian `meters` wide across).
        Dikes intruding a rift raise the pore pressure in the flank beside it
        and push it seaward (Kilauea's south flank, the Hilina slump; Iverson
        1995, Elsworth and Voight 1995): the trigger of giant collapses."""
        rc = self.cc['rifts']
        mw = np.zeros_like(X)
        for i, v in enumerate(self.v):
            if v['rifts'] is None:
                continue
            if self.supply(i, t) <= 0 or self.postshield(i, t):
                continue
            act = 1.0
            dz, dx = Z - v['z'], X - v['x']
            m = np.exp(-(dz * dz + dx * dx) / meters ** 2)
            for az in v['rifts']:
                cz, cx = np.sin(az), np.cos(az)
                along = dz * cz + dx * cx
                across = -dz * cx + dx * cz
                on = np.clip(1 - along / rc['lengthMeters'], 0, 1) * (along > 0)
                m = np.maximum(m, on * np.exp(-(across / meters) ** 2))
            mw = np.maximum(mw, act * m)
        return mw

    def pile(self, cell):
        """The surface the flows were laid along (rock frame), smoothed: the
        geology's layers follow it."""
        return self.cc['pileShare'] * nd.gaussian_filter(self.env, self.cc['pileSmoothMeters'] / cell, mode='nearest')

    def roof(self, X, Z, cell):
        """The top of the dense core (rock frame): coreDepth below the pile
        under the summits and rifts, deep elsewhere."""
        mw = self.core(X, Z)
        return self.pile(cell) / max(self.cc['pileShare'], 1e-9) - self.cc['core']['depthMeters'] - (1 - np.clip(mw * 2, 0, 1)) * 5000

    # ---- one step ----
    def step(self, t, b, s, g, w, a, sa, stk, last, uplift, L, edge, cell):
        """Erupt this step's lava over the ground, in place. Returns (the
        metres of rock added per cell, the subsidence to apply this step)."""
        cc = self.cc
        fc = cc['flows']
        h = b + s
        k, P = self.k, self.pad
        lc = cell * k
        # the ground and the held ocean on the lava's grid
        Hh, W = b.shape
        hp = np.pad(h, ((0, self.lshape[0] * k - Hh), (0, self.lshape[1] * k - W)), mode='edge')
        hl = hp.reshape(self.lshape[0], k, self.lshape[1], k).mean((1, 3))
        ep = np.pad(edge, ((0, self.lshape[0] * k - Hh), (0, self.lshape[1] * k - W)), mode='edge')
        el = ep.reshape(self.lshape[0], k, self.lshape[1], k).any((1, 3))
        addl = np.zeros(self.lshape)
        M = None
        for i, v in enumerate(self.v):
            V = self.supply(i, t)
            if V <= 0:
                continue
            if v['rifts'] is None:
                self._rifts(i, h, cell)
            if M is None:
                M = np.zeros(hl.size)
                Mf = np.zeros(hl.size)
                Md = np.zeros(hl.size)
            post = self.postshield(i, t)
            ps = cc['postshield'] if post else None
            ekm3, ypa = (ps['eruptionKm3'], ps['yieldPa']) if post else (fc['eruptionKm3'], fc['yieldPa'])
            hmax = ps['maxMeters'] if post else fc['maxMeters']
            # eruption sizes: real ones span orders of magnitude (most small, most of the volume in the
            # few large), so flow lengths do too and their fronts pile at every distance from the vent
            # (convex shields); log-uniform over sizeRange around eruptionKm3 (1: all the same), a fixed
            # hash per eruption, scaled to this step's supply
            rr = float(fc.get('sizeRange', 1.0))
            if rr > 1.0:
                lo_, hi_ = ekm3 * 1e9 / np.sqrt(rr), ekm3 * 1e9 * np.sqrt(rr)
                n = max(1, int(np.ceil(V / ((hi_ - lo_) / np.log(rr)))))
                vs = np.array([lo_ * rr ** _hash(i, int(t), e, 11) for e in range(n)])
                vs *= V / vs.sum()
            else:
                n = max(1, int(np.ceil(V / (ekm3 * 1e9))))
                vs = np.full(n, V / n)
            for e, (x, z) in enumerate(self.vents(i, t, n, post)):
                iy, ix = int(z / lc), int(x / lc)
                if not (0 <= iy < self.lshape[0] and 0 <= ix < self.lshape[1]) or el[iy, ix]:
                    continue
                oy, ox = int(_hash(i, int(t), e, 7) * 2 * P), int(_hash(i, int(t), e, 8) * 2 * P)
                rg = self.rough[oy:oy + self.lshape[0], ox:ox + self.lshape[1]]
                kept = _flow(hl + rg, iy * self.lshape[1] + ix, vs[e], lc * lc, lc, L,
                             ypa / (fc['density'] * 9.81), fc['minSlope'], fc['minMeters'], hmax,
                             fc['seaFactor'], fc['spreadExponent'], el, addl, M, Mf, Md,
                             float(fc.get('coolMeters', 0.0)))
                v['erupted'] += kept
                if post:
                    v['post'] += kept
                self.flows += 1
        # back on the level's grid (bilinear: the thickness, not a staircase of lava-grid cells)
        if k > 1:
            add = nd.zoom(addl, k, order=1, mode='nearest')[:Hh, :W] * ~edge
        else:
            add = addl[:Hh, :W] * ~edge
        on = add > 1e-3
        add = add * on
        if on.any():
            # the loose layer under the new flows is buried (baked into the
            # pile), the rotted rock under them is no longer at the surface,
            # and the layers the run laid there leave the record
            b += s * on + add
            s[on] = 0.0
            g[on] = 0.0
            a[on] = 0.0
            sa[on] = 0.0
            w[on] = 0.0
            stk.scale(np.where(on, 0.0, 1.0))
            last[on] = float(t)
            self.env = np.where(on, b - uplift, np.maximum(self.env, b - uplift))
        # flexure: the load (lighter under water: it displaces water, not air)
        fl = cc['flexure']
        if fl['share'] > 0:
            load = add * np.where(h < L, fl['underWaterShare'], 1.0)
            if on.any():
                self.pending += fl['share'] * _wide_lowpass(load, cell, fl['flexMeters'])
            sink = self.pending / max(fl['relaxSteps'], 1.0)
            self.pending -= sink
        else:
            sink = np.zeros_like(b)
        return add, sink
