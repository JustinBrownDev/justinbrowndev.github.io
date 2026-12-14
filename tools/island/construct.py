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
def _flow(H, vent, V, area, cell, L, hc, tan_min, h_min, h_max, sea_factor, p, edge, out, M, Mf, Md, cool, m0=0.0, mexp=0.0):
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
            if m0 > 0.0 and m > m0:
                # a flow is as deep as its discharge makes it (flows.channelKm3, channelExponent): lava
                # gathered into a gulch runs many times deeper than the same lava spread over an open
                # slope (depth ~ discharge^(1/3) for a viscous flow on a slope), and what it leaves when
                # the eruption ends is deeper too: valley-filling flows (h_max does not bound them)
                h *= (m / m0) ** mexp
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


def _taper_iso(B, h, tmax, cell, it):
    """Conserving relaxation where the ground h is steeper than tmax (the
    shoved toe of a slipping flank can't stand steeper than its critical
    taper: it fails and spreads): across each cell face the slope's full
    magnitude (both directions, so the grid's axes are not favoured) above
    tmax moves ground downhill, an eighth of the excess a pass. Only B, the
    ground the spreading piled up, can move; h moves with it. Returns B."""
    h = h.copy()
    for _ in range(it):
        gy, gx = np.gradient(h, cell)
        sx = (h[:, 1:] - h[:, :-1]) / cell
        sy = (h[1:] - h[:-1]) / cell
        mx = np.hypot(sx, 0.5 * (gy[:, 1:] + gy[:, :-1]))
        my = np.hypot(sy, 0.5 * (gx[1:] + gx[:-1]))
        ex = np.maximum(mx - tmax, 0) / np.maximum(mx, 1e-12)
        ey = np.maximum(my - tmax, 0) / np.maximum(my, 1e-12)
        if ex.max() <= 1e-4 and ey.max() <= 1e-4:
            break
        qx = 0.125 * ex * sx * cell          # + : from the right cell to the left (it is higher)
        qy = 0.125 * ey * sy * cell
        qx = np.where(qx > 0, np.minimum(qx, 0.25 * B[:, 1:]), np.maximum(qx, -0.25 * B[:, :-1]))
        qy = np.where(qy > 0, np.minimum(qy, 0.25 * B[1:]), np.maximum(qy, -0.25 * B[:-1]))
        d = np.zeros_like(B)
        d[:, :-1] += qx
        d[:, 1:] -= qx
        d[:-1] += qy
        d[1:] -= qy
        B += d
        h += d
    return B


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

    def __init__(self, cc, summits, total, shares=None, births=None):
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
        self._along = (proj - proj.min()) / span if n else np.zeros(0)   # each summit's place along the track, 0..1
        hs = cc['hotspot']
        # where the plume is under the plate: along the track, from the first summit at startShare of
        # the run to the last at endShare (and on past it), the swell's centre
        self._hot = (P[0] + self.track * (proj.min() if n else 0.0), span, hs['startShare'], hs['endShare'])
        self._swell0 = None
        self.v = []
        for i in range(n):
            tb = (hs['startShare'] + (hs['endShare'] - hs['startShare']) * (proj[i] - proj.min()) / span) * total
            if births is not None and births[i] is not None:
                # (`world.summitsKm` [x, z, share, born]: born at that share of the run whatever its place on the track: a
                # late, small volcano on older ground: rejuvenated vents, a late shield between two giants)
                tb = float(births[i]) * total
            self.v.append({'x': P[i, 0], 'z': P[i, 1], 'birth': tb, 'rifts': None, 'erupted': 0.0, 'post': 0.0})
        # the hotspot's output grows through the run (hotspot.fluxGrowth: the last volcano's volume over
        # the first's; the Hawaiian ridge's flux rose several times over the last few Myr, and the Big
        # Island's shields dwarf the older islands'), the mean per volcano volumeKm3
        gr = float(hs.get('fluxGrowth', 1.0))
        u = (proj - proj.min()) / span if n else np.zeros(0)
        sc = gr ** u
        sc = sc / sc.mean() if n else sc
        if shares is not None and n:
            # (`world.summitsKm` [x, z, share]: the plume's supply was not even: each volcano's share of the lava)
            sc = sc * np.asarray(shares, np.float64)
            sc = sc / sc.mean()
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
        # each volcano its own history (`construction.perVolcano`: a list beside world.summitsKm, null or
        # {lifeShare, peakShare, shape, yieldPa, eruptionKm3}: what it has replaces the island's): the plume's
        # supply was not the same under each (a shield at peak supply erupts large fluid flows fast; one on a
        # waning supply builds slowly from smaller, stiffer ones and stands steeper)
        pv = cc.get('perVolcano') or []
        for i in range(n):
            o = pv[i] if i < len(pv) and pv[i] else None
            if not o:
                continue
            self.v[i]['own'] = o
            if any(q in o for q in ('lifeShare', 'peakShare', 'shape')):
                li = float(o.get('lifeShare', cc['volcano']['lifeShare'])) * total
                ki, pi = float(o.get('shape', k)), float(o.get('peakShare', pk))
                ti = np.arange(0, int(3 * li) + 1) / li
                fi = ti ** ki * np.exp(-ki * ti / pi)
                self.v[i]['pulse'] = fi / fi.sum() * cc['volcano']['volumeKm3'] * 1e9
                self.v[i]['cum'] = np.cumsum(fi) / fi.sum()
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
            # (a level coarser than the lava's grid, a coarse lab: the lava still runs at gridMeters, on a grid u times
            # finer than the level's. Until 2026-12-12 it ran on the level's own cells there, and a flow one coarse cell
            # wide is too wide and so too short: the x7 shield stood 5,840 m at 240 m cells against 3,915 m at 120.)
            self.u = max(1, int(round(cell / fc['gridMeters']))) if self.k == 1 else 1
            self.lshape = (-(-shape[0] // self.k), -(-shape[1] // self.k)) if self.u == 1 else (shape[0] * self.u, shape[1] * self.u)
            # the ground is never perfectly even: lava picks its way by small irregularities (a fixed
            # fractal of position, roughMeters), and each eruption sees its own window of it (an offset
            # by a hash, as DOWNFLOW perturbs the ground per path), so the flows wander and, together,
            # favour no direction of the grid
            P = self.pad = 64
            lc = cell * self.k / self.u
            Z, X = np.mgrid[0:self.lshape[0] + 2 * P, 0:self.lshape[1] + 2 * P].astype(np.float64) * lc
            self.rough = (fc['roughMeters'] * geology.fbm2(X, Z, fc['roughLongestMeters'], 2 * lc, 0.5, 517)
                          if fc['roughMeters'] > 0 else np.zeros(X.shape))
        self.shape, self.cell = shape, cell

    def floor(self, shape, cell):
        """The ground the volcanoes start on: the old sea floor at -baseDepthMeters, and on it what was
        there before them (`construction.floor`, optional): the crust's own fabric (hills: abyssal
        hills, rows of ridges `meters` high, `acrossMeters` apart and `alongMeters` long, running at
        azimuthDeg; a fixed fractal of position, irregular) and older volcanoes long dead (seamounts:
        [x km, z km, top m (below the sea: negative), radius km, flat share]: a cone with its top cut
        flat by the waves of its day over flat share of its radius, a guyot)."""
        base = float(self.cc['baseDepthMeters'])
        b = np.full(shape, -base)
        f = self.cc.get('floor')
        if not f:
            return b
        Z, X = (np.mgrid[0:shape[0], 0:shape[1]].astype(np.float64) + 0.5) * cell
        hl = f.get('hills')
        if hl and hl.get('meters', 0) > 0:
            az = np.radians(hl.get('azimuthDeg', 0.0))
            u, v = X * np.sin(az) - Z * np.cos(az), X * np.cos(az) + Z * np.sin(az)   # along, across the rows
            b = b + hl['meters'] * geology.fbm2(v, u * hl['acrossMeters'] / hl['alongMeters'], hl['acrossMeters'], hl['acrossMeters'] / 8, 0.8, 911)
        for sm in f.get('seamounts') or []:
            x, z, top, rad = sm[:4]
            flat = sm[4] if len(sm) > 4 else 0.3
            r = np.hypot(X - x * 1000.0, Z - z * 1000.0) / (rad * 1000.0)
            b = np.maximum(b, -base + (top + base) * np.clip((1.0 - r) / max(1.0 - flat, 1e-6), 0.0, 1.0))
        return b

    def supply(self, i, t):
        a = int(np.floor(t - self.v[i]['birth']))
        pu = self.v[i].get('pulse', self._pulse)
        return float(pu[a]) * self.v[i].get('scale', 1.0) if 0 <= a < len(pu) else 0.0

    def postshield(self, i, t):
        """True once volcano i's supply has waned into the postshield stage:
        past postshield.startShare of its supply, the magma stalls deeper,
        evolves (hawaiite, mugearite) and erupts stiff from scattered vents
        about the summit (Mauna Kea's and Haleakala's caps)."""
        ps = self.cc.get('postshield')
        if not ps or not ps.get('enabled', True):
            return False
        a = int(np.floor(t - self.v[i]['birth']))
        cu = self.v[i].get('cum', self._cum)
        return 0 <= a < len(cu) and cu[a] > ps['startShare']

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
        sd = rc.get('stressDegrees')
        if sd:
            # the regional stress turning along the chain (`rifts.stressDegrees` [at the first summit, at the last], compass
            # bearings of the direction dikes open along; turned through the smaller angle, rifts being axes): a bend in the
            # plate's stress under the chain, as the Hawaiian volcanoes' rifts turn from island to island. Outside the map:
            # a precondition, like the track itself, which it replaces for the rifts
            d0, d1 = float(sd[0]), float(sd[1])
            dd = (d1 - d0 + 90.0) % 180.0 - 90.0
            th = np.radians(d0 + dd * float(self._along[i]))
            along_track = np.arctan2(-np.cos(th), np.sin(th))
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

    def altered(self, X, Z, alt):
        """0..1: rock weakened by the summit's caldera fill and hydrothermal alteration (`geology.alteration`):
        a Gaussian summitMeters wide on each born volcano's summit, riftShare of that along its rifts
        (the core's riftMeters wide)."""
        rc, oc = self.cc['rifts'], self.cc['core']
        mw = np.zeros_like(X)
        for v in self.v:
            if v['rifts'] is None:
                continue
            dz, dx = Z - v['z'], X - v['x']
            mw = np.maximum(mw, np.exp(-(dz * dz + dx * dx) / alt['summitMeters'] ** 2))
            if alt.get('riftShare', 0) > 0:
                for az in v['rifts']:
                    cz, cx = np.sin(az), np.cos(az)
                    along = dz * cz + dx * cx
                    across = -dz * cx + dx * cz
                    on = np.clip(1 - along / rc['lengthMeters'], 0, 1) * (along > 0)
                    mw = np.maximum(mw, alt['riftShare'] * on * np.exp(-(across / oc['riftMeters']) ** 2))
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
            if (v.get('own') or {}).get('collapse') is False:
                continue        # (`construction.perVolcano` collapse: false: its rifts never pressurize a flank to failure)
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
        u = self.u
        lc = cell * k / u
        # the ground and the held ocean on the lava's grid
        Hh, W = b.shape
        if u > 1:
            # (the level is coarser than the lava's grid: the ground between the level's cell centres, bilinear)
            cy = np.clip((np.arange(Hh * u) + 0.5) / u - 0.5, 0, Hh - 1)
            cx = np.clip((np.arange(W * u) + 0.5) / u - 0.5, 0, W - 1)
            hl = nd.map_coordinates(h, np.meshgrid(cy, cx, indexing='ij'), order=1, mode='nearest')
            el = np.repeat(np.repeat(edge, u, 0), u, 1)
            # (and the lava's own fine relief, which the level's cells cannot hold: flow margins, levees, channels
            # between flows: what the last flows left below the level's scale, kept for the next ones)
            if getattr(self, 'detail', None) is None or self.detail.shape != hl.shape:
                self.detail = np.zeros_like(hl)
            self._up = lambda q: nd.map_coordinates(q, np.meshgrid(cy, cx, indexing='ij'), order=1, mode='nearest')
            hl = hl + self.detail
        else:
            hp = np.pad(h, ((0, self.lshape[0] * k - Hh), (0, self.lshape[1] * k - W)), mode='edge')
            hl = hp.reshape(self.lshape[0], k, self.lshape[1], k).mean((1, 3))
            ep = np.pad(edge, ((0, self.lshape[0] * k - Hh), (0, self.lshape[1] * k - W)), mode='edge')
            el = ep.reshape(self.lshape[0], k, self.lshape[1], k).any((1, 3))
        addl = np.zeros(self.lshape)
        M = None
        cal = cc.get('caldera') or {}
        cal_on = bool(cal.get('enabled'))
        drained = {}
        for i, v in enumerate(self.v):
            V = self.supply(i, t)
            if V <= 0:
                continue
            if v['rifts'] is None:
                self._rifts(i, h, cell)
            post = self.postshield(i, t)
            ps = cc['postshield'] if post else None
            ekm3, ypa = (ps['eruptionKm3'], ps['yieldPa']) if post else (fc['eruptionKm3'], fc['yieldPa'])
            if not post and v.get('own'):
                ekm3, ypa = float(v['own'].get('eruptionKm3', ekm3)), float(v['own'].get('yieldPa', ypa))
            if fc.get('wholeEruptions', False):
                # eruptions are whole events: a waning volcano's trickle of supply gathers (in its
                # magma store) until it holds one eruption's worth, then erupts it all: rarer
                # eruptions late in life, not a sliver of lava down a valley every step forever
                # (which kept the old volcano's valley floors fresh, drinking under `infiltration`)
                v['store'] = v.get('store', 0.0) + V
                if v['store'] < ekm3 * 1e9:
                    continue
                V, v['store'] = v['store'], 0.0
            if M is None:
                M = np.zeros(hl.size)
                Mf = np.zeros(hl.size)
                Md = np.zeros(hl.size)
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
                             float(fc.get('coolMeters', 0.0)),
                             float(fc.get('channelKm3', 0.0)) * 1e9, float(fc.get('channelExponent', 0.0)))
                v['erupted'] += kept
                if post:
                    v['post'] += kept
                elif (v.get('own') or {}).get('caldera', cal_on) and cal and _hash(i, int(t), e, 0) >= cc['rifts']['summitShare']:   # (`perVolcano` caldera: true / false: this volcano's own)
                    drained[i] = drained.get(i, 0.0) + kept     # (a rift eruption: vents() takes the same hash)
                self.flows += 1
        # back on the level's grid (bilinear: the thickness, not a staircase of lava-grid cells)
        if u > 1:
            add = addl.reshape(Hh, u, W, u).mean((1, 3)) * ~edge      # (each level cell: the mean of the lava laid on it)
            touched = np.repeat(np.repeat(add > 1e-3, u, 0), u, 1)
            self.detail = np.where(touched, (hl + addl) - self._up(h + add), self.detail)
        elif k > 1:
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
        # the ground's own motion: the magma that stays underground, and the plume's swell
        lift, iload = self._vertical(t, b.shape, cell)
        # the flanks spread seaward from the rifts the dikes open
        vc = cc.get('vertical') or {}
        if vc.get('spreadShare', 0.0) > 0:
            if u > 1:
                dT = self._spread(t, h + add, uplift, cell, edge)       # (on the level's own grid)
            else:
                up_ = np.pad(uplift, ((0, self.lshape[0] * k - Hh), (0, self.lshape[1] * k - W)), mode='edge')
                ul = up_.reshape(self.lshape[0], k, self.lshape[1], k).mean((1, 3))
                dT = self._spread(t, hl + addl, ul, lc, el)
            if dT is not None:
                dT = nd.zoom(dT, k, order=1, mode='nearest')[:Hh, :W] if k > 1 else dT[:Hh, :W]
                lift = lift + dT
                iload = dT if iload is None else iload + dT
        # flexure: the load (lighter under water: it displaces water, not air)
        fl = cc['flexure']
        if fl['share'] > 0:
            load = (add + (iload if iload is not None else 0.0)) * np.where(h < L, fl['underWaterShare'], 1.0)
            if on.any() or iload is not None:
                self.pending += fl['share'] * _wide_lowpass(load, cell, fl['flexMeters'])
            sink = self.pending / max(fl['relaxSteps'], 1.0)
            self.pending -= sink
        else:
            sink = np.zeros_like(b)
        # the summit caldera (`construction.caldera`): lava erupted from a rift was drawn from the store
        # under the summit, and the store's roof founders after it (Kilauea 2018: 0.8 km3 of collapse for
        # ~1 km3 erupted down the rift). A block radiusMeters across (x the volcano's scale^(1/3)), its
        # wall wallMeters wide, sinks by drainShare of the rift's lava over its area, less as the floor
        # nears maxDepthMeters below the rim (the block comes to rest on the store's floor). Summit
        # eruptions pond in it and fill it; what is left when the shield stage ends is the caldera the
        # valleys later head in (Kaua'i's Olokele, West Maui's 'Iao, East Moloka'i's).
        if drained:
            Zc, Xc = np.mgrid[0:Hh, 0:W].astype(np.float64) * cell
            hn = b + s + add
            cal0 = cal
            for i, dv in drained.items():
                v = self.v[i]
                # (`perVolcano` caldera: {radiusMeters, wallMeters, drainShare, maxDepthMeters}: this volcano's own
                # caldera, what it names replacing construction.caldera's; true: the island's)
                own = (v.get('own') or {}).get('caldera')
                cal = dict(cal0, **own) if isinstance(own, dict) else cal0
                r0 = cal['radiusMeters'] * v.get('scale', 1.0) ** (1.0 / 3.0)
                d = np.hypot(Zc - v['z'], Xc - v['x'])
                q = np.clip((r0 - d) / cal['wallMeters'] + 0.5, 0, 1)
                blk = q * q * (3 - 2 * q)
                ring = (d > r0 + cal['wallMeters']) & (d < r0 + 2 * cal['wallMeters'] + 2 * cell)
                if blk.sum() <= 0 or not ring.any():
                    continue
                depth = float(hn[ring].mean() - (hn * blk).sum() / blk.sum())
                room = float(np.clip(1.0 - depth / cal['maxDepthMeters'], 0, 1))
                sink = sink + cal['drainShare'] * dv * room / (blk.sum() * cell * cell) * blk
                v['caldera'] = depth
        return add, sink - lift * ~edge

    def _spread(self, t, hl, ul, lc, el):
        """Flank spreading (construction.vertical, on the lava's grid): the
        change in the ground's height this step, or None.
        Dikes injected into a rift open it, and the flank beside it is
        pushed seaward on a weak layer at the volcano's base (the old sea
        floor's clays): Kilauea's south flank moves 6-10 cm/yr, about what its
        rifts' dikes open (~0.1 km3/yr over ~100 km of rift, ~10 km deep).
        Here spreadShare of a shield volcano's supply sets how fast its rifts
        open (each rift an equal part, a band widthMeters wide along its
        lengthMeters; the dikes fill the gap the flanks leave, so the
        column there keeps its height). The flank on each side moves straight
        away from the rift at the opening's half,
        the volume over twice the rift's length times the column's height
        (the ground above the volcano's base, baseDepthMeters down, carried
        with the subsidence), as far as the broad ground (smoothed over
        spreadSmoothMeters) falls away that way: fully where its slope reaches
        spreadSlope, less where it is gentler (a flank against an older
        neighbour is buttressed: Kilauea's north side, against Mauna Loa). It
        is fastest at the rift (the dikes open there; the gap they leave is
        the dike), runs out across spreadFlankMeters past the rift's ends and
        sides (fading over spreadRampMeters), and dies
        where the column thins below spreadFullMeters (the toe, where the
        slipping flank shoves into the sea floor: the outer bench off
        Kilauea, folded and thrust). The column moves by an upwind flux
        (conserving it)."""
        vc, rc = self.cc['vertical'], self.cc['rifts']
        T0 = np.maximum(hl - (-float(self.cc['baseDepthMeters']) + ul), 0.0)
        sm = vc.get('spreadSmoothMeters', 3000.0) / lc
        hs = nd.gaussian_filter(hl, sm, mode='nearest')
        gy, gx = np.gradient(hs, lc)
        Z, X = np.mgrid[0:hl.shape[0], 0:hl.shape[1]].astype(np.float64) * lc
        ux, uy, src = np.zeros(hl.shape), np.zeros(hl.shape), np.zeros(hl.shape)
        L = rc['lengthMeters']; wr = rc['widthMeters']
        ramp = vc.get('spreadRampMeters', 3000.0); fl = vc.get('spreadFlankMeters', 40000.0)
        sl = vc.get('spreadSlope', 0.05)
        # the slipping column thins out to the toe (smoothed: the toe is the volcano's, not a lava front's)
        thick = np.clip(nd.gaussian_filter(T0, 1000.0 / lc, mode='nearest') / vc.get('spreadFullMeters', 3000.0), 0, 1)
        sig = lambda q: 0.5 * (1.0 + np.tanh(q))
        any_ = False
        for i, v in enumerate(self.v):
            V = self.supply(i, t)
            if V <= 0 or self.postshield(i, t) or not v['rifts']:
                continue
            Vr = vc['spreadShare'] * V / len(v['rifts'])
            dz, dx = Z - v['z'], X - v['x']
            for az in v['rifts']:
                cz, cx = np.sin(az), np.cos(az)
                along = dz * cz + dx * cx
                across = -dz * cx + dx * cz
                # the flank beside the rift: its length (fading over ramp past its ends), out to
                # spreadFlankMeters either side
                wa = sig(along / ramp) * sig((L - along) / ramp) * np.exp(-(np.maximum(np.abs(across) - fl, 0) / ramp) ** 2)
                core = np.exp(-(across / wr) ** 2) * wa
                if core.sum() <= 0:
                    continue
                H = max(float((T0 * core).sum() / core.sum()), 500.0)
                U = Vr / (2.0 * L * H)
                # each side moves straight away from the rift (the dikes open across it), as far as the
                # ground falls away that way (a side against higher ground is buttressed); the speed
                # passes smoothly through zero across the dike zone (tanh over widthMeters)
                nx, nz = cz, -cx
                fall_p = np.clip(-(gx * nx + gy * nz) / sl, 0, 1)
                fall_m = np.clip((gx * nx + gy * nz) / sl, 0, 1)
                fall = np.where(across > 0, fall_p, fall_m)
                k_ = U * wa * fall * thick
                ux += k_ * np.tanh(across / wr) * nx
                uy += k_ * np.tanh(across / wr) * nz
                # the dikes: the gap that opening leaves (the column times the speed's rise across the zone)
                src += T0 * k_ / np.cosh(across / wr) ** 2 / wr
                any_ = True
        if not any_:
            return None
        T = T0.copy()
        n = max(1, int(np.ceil(max(np.abs(ux).max(), np.abs(uy).max()) / (0.4 * lc))))
        fx = 0.5 * (ux[:, 1:] + ux[:, :-1]) / n
        fy = 0.5 * (uy[1:] + uy[:-1]) / n
        for _ in range(n):
            T += src / n
            Fx = fx * np.where(fx > 0, T[:, :-1], T[:, 1:])
            Fy = fy * np.where(fy > 0, T[:-1], T[1:])
            dT = np.zeros_like(T)
            dT[:, :-1] -= Fx
            dT[:, 1:] += Fx
            dT[:-1] -= Fy
            dT[1:] += Fy
            T += dT / lc
            # the map's edge is open: what moves onto the held ocean edge leaves the map (the sea floor
            # goes on beyond it; holding the flank there would shove it up against the edge)
            T = np.where(el, T0, T)
        # where the spreading steepened the ground past the critical taper, it fails and spreads
        # (only ground the spreading raised: the volcano's own slopes are the lava's and the collapse's)
        B0 = np.maximum(T - T0, 0.0)
        B = _taper_iso(B0.copy(), hl + (T - T0), vc.get('spreadTaper', 0.3), lc, 20)
        T = T - B0 + B
        return T - T0

    def _vertical(self, t, shape, cell):
        """The ground's vertical motion this step besides the lava and its
        load (construction.vertical): (the rise, m per cell; the added load,
        m of rock, or 0).
        - core: magma that stalls in the summit's reservoir and crystallises
          there (olivine cumulates and gabbro; the dense cores under
          Kilauea and every Hawaiian summit, seen in gravity) inflates the
          edifice from inside: coreShare of the volcano's supply through its
          shield stage, a Gaussian coreMeters wide; dense rock, so it loads
          the plate like the lava.
        - underplate: magma ponded at the base of the crust (4-6 km under
          Hawai'i, the Marquesas, the Canaries' La Palma) is lighter than the
          mantle it displaces: underplateShare of the supply, a Gaussian
          underplateMeters wide, lifts the ground by its thickness times
          1 - underplateDensity / mantleDensity, compensated as it goes.
        - swell: the plume's buoyancy domes the plate (the Hawaiian swell:
          ~1.2 km high, ~1000 km across, longer downstream as the heated
          plate cools); swellMeters at its centre over the plume, a Gaussian
          swellRadiusMeters across and downstreamShare times longer behind;
          the ground rises as the plume comes and sinks as it passes."""
        vc = self.cc.get('vertical') or {}
        cs, us, sw = vc.get('coreShare', 0.0), vc.get('underplateShare', 0.0), vc.get('swellMeters', 0.0)
        if not (cs or us or sw):
            return 0.0, None
        # all of it is broad (km and more): reckoned on a coarse grid (500 m or the level's cell)
        f = max(1, int(500.0 / cell))
        cshape = (-(-shape[0] // f), -(-shape[1] // f))
        Z, X = np.mgrid[0:cshape[0], 0:cshape[1]].astype(np.float64) * (cell * f)
        lift = np.zeros(cshape)
        iload = np.zeros(cshape)
        for i, v in enumerate(self.v):
            V = self.supply(i, t)
            if V <= 0 or self.postshield(i, t):
                continue
            r2 = (Z - v['z']) ** 2 + (X - v['x']) ** 2
            for share, m, net, ld in ((cs, vc.get('coreMeters', 4000.0), 1.0, True),
                                      (us, vc.get('underplateMeters', 25000.0),
                                       1.0 - vc.get('underplateDensity', 2950.0) / vc.get('mantleDensity', 3300.0), False)):
                if share <= 0:
                    continue
                gk = np.exp(-r2 / m ** 2)
                # the volume over the Gaussian's whole area (the part beyond the map is lost with it)
                th = share * V * gk / (np.pi * m * m)
                lift += net * th
                if ld:
                    iload += th
        if sw:
            P0, span, s0, s1 = self._hot
            def swell(tt):
                c = P0 + self.track * span * (tt / self.total - s0) / max(s1 - s0, 1e-9)
                dz, dx = Z - c[1], X - c[0]
                along = dz * self.track[1] + dx * self.track[0]     # + ahead of the plume (south)
                across = -dz * self.track[0] + dx * self.track[1]
                R = vc.get('swellRadiusMeters', 300000.0)
                Ra = np.where(along < 0, R * vc.get('downstreamShare', 3.0), R)
                return sw * np.exp(-(along / Ra) ** 2 - (across / R) ** 2)
            if self._swell0 is None or self._swell0[0] != cshape:
                self._swell0 = (cshape, swell(t))
            now = swell(t + 1)
            lift += now - self._swell0[1]
            self._swell0 = (cshape, now)
        if f > 1:
            up = lambda a: nd.zoom(a, f, order=1, mode='nearest')[:shape[0], :shape[1]]
            lift, iload = up(lift), up(iload)
        return lift, (iload if cs else None)
