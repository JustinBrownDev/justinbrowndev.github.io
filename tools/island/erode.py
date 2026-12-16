"""Terrain shaping for the island bake: fixed noise, rain, erosion, rivers.

There is no seed and nothing random: the noise is one fixed function of
position, so the island is the same every bake.

  noise(): fractal value noise (a hash of the lattice point, fixed constants).
  rainfall(): where it rains. Moist air arrives on the prevailing wind, rains
     out where it is forced uphill (orographic lift) and a little everywhere,
     and recharges over the sea: wet windward slopes, a dry rain shadow. The
     rain drifts downwind as it falls (spillover onto the upper lee slopes),
     and maritime showers add a share everywhere, so the lee is dry but not
     one flat value (it used to be clipped to rainMinimum over 38% of the land).
  evolve(): landscape evolution, coarse to fine: the island starts low and is
     uplifted at a fixed rate (from the drawing's broad heights, once) while
     these act on it. The
     land is bedrock under a loose layer, and the loose layer is two kinds of
     material: fines (soil: sand, silt, clay) and coarse (blocks and gravel),
     tracked as the loose depth s and how much of it is coarse, g:
     - rain-fed channel incision (stream power), E = K * Q^m * S, where Q is
       the rain draining through a cell; loose material goes first (fines
       before coarse: coarse moves `coarse.erodibility` times as easily, so
       beds armour), then bedrock, whose strength comes from a 3D geology
       (hardness()): hard crystalline cores under the mountains, a volcanic
       pile of lava flows and ash elsewhere, dikes, all cut by joint sets. Hard rock erodes
       and weathers slowly, so it is exhumed. Rock the water plucks joins
       the load, `coarse.fromIncisedRock` of it as blocks and gravel;
     - the load travels downstream and settles where the water slows
       (erosion-deposition): floodplains, fans, valley fills. Coarse settles
       `coarse.settling` times sooner (gravel in the channels and fans, fines
       carried on) and wears down to fines on the way (`abrasionPerKm`);
       what reaches the sea or a lake is recorded there (beach supply);
     - saprolite (`saprolite`): a weathering front moves into the rock,
       fastest where wet and warm, slower in hard rock and the deeper it
       is; behind it the rock keeps its structure but loses its strength
       (`strength`): rivers cut it nearly as fast as soil, it cannot stand
       as a cliff, and it turns to soil faster. Erosion takes it first, so
       it lies deep on gentle, wet, low ground and is stripped from steep
       and dry ground;
     - weathering turns rock into soil (fines), fastest under thin cover, in
       wet and warm (low) ground, and in soft rock; blocks and gravel break
       down to fines (`coarse.breakdown`, faster where wet and warm);
     - creep moves loose material (bare rock doesn't creep) downhill, faster
       and faster towards a critical slope, so steep faces go bare; blocks
       creep `coarse.creep` times as fast as fines;
     - slumping (talus): loose slopes steeper than their angle of repose
       collapse (fines `talusSlope`, coarse `coarse.reposeSlope`); bare rock
       stands as steep as it is strong (cliffs); rock that falls lands as
       blocks (scree);
     - landslides (`slides`): loose material deeper than its slope can hold
       (friction, cohesion of the fines, less friction where it saturates:
       hollows) fails and runs down the flow path as a debris flow, stopping
       where the ground eases below `runoutSlope` (debris fans), or joining
       a river's load where it reaches one (`riverAreaKm2`);
     - wind: exposed crests lose fines (more where it is dry), dropped
       downwind;
     - plants (`vegetation`): a cover from rain, warmth and the soil to root
       in; roots add cohesion to slides, cover slows creep and the wash of
       loose material, litter adds organic soil (bounded 0..1);
     - sea level (`seaLevel`): low for much of the run (the sea floor near
       the shore held no higher than it, so the coast's base level falls
       and the rivers cut down toward it), then rising back: land it rises
       over is standing water, where the rivers' load settles up to sea
       level (drowned valleys fill as estuaries, marsh, coastal plains);
     - the sea floor (`seafloor`): the sea is ground too. The drawn sea
       starts as the volcano's submarine flank; the sea each step is the
       ground below sea level joined to the open ocean at the map's edge
       (the only cells held), so the coast moves: deltas build out, cliffs
       retreat, the low stand exposes the shelf. Under and at the edge of
       the water (_sea_bed): waves (an exposure from the fetch, fading
       with depth below a wave base) cut the coast back and abrade a
       platform, making blocks, sand and mud; they stir mud up, which
       settles where the water is quiet (deep or sheltered); the swash
       carries sand and gravel shoreward up to the run-up (beaches,
       berms); the bed creeps downslope, faster where waves reach it
       (shelves, delta fronts), and slumps at its repose. A river's bed
       load fills the water at its mouth up to sea level and steps on
       into deeper water (_land_at_mouth: the delta builds out); its mud
       goes into the water. The sand is tracked (part of the fines);
     - uplift: a fixed rate field (`upliftGain` times the drawing's broad
       heights, low-passed over `upliftSmoothMeters`, over the run), nothing
       pulling back toward the drawing; plus isostasy (`isostasy`): where
       erosion unloads the crust it rises by `share` of the net lowering,
       spread over the plate's flexure (`flexMeters`), so peaks rise as
       valleys deepen. It carries the rock (and its
       geology) up, so where erosion is deepest, deeper rock is exhumed.
  rivers(): the river network of the eroded terrain: every cell that drains
     more than a threshold (rain-weighted area), traced downhill from its heads.
"""
import numpy as np
import os as _os
import time as _time
_DBG = bool(_os.environ.get('ERODE_DEBUG'))
# ERODE_SPIKES=<cell m>: on levels at or below that cell size, after each stage count single cells
# standing over 50 m above all eight neighbours, and log the stage that added any (diagnostic)
_SPK = bool(_os.environ.get('ERODE_SPIKES'))
_SPK_CELL = float(_os.environ.get('ERODE_SPIKES') or 0)
_spk_last = [None]


GRAIN = {}


def _spikes(tag, h, t, log):
    fp = np.ones((3, 3), bool)
    fp[1, 1] = False
    n = int((h - nd.maximum_filter(h, footprint=fp) > 50).sum())
    if _spk_last[0] is not None and n > _spk_last[0]:
        log(f'    spikes step {t + 1}: +{n - _spk_last[0]} before {tag} (now {n})')
    _spk_last[0] = n
    if _RGH:
        # grid-scale roughness in a band of height (ERODE_ROUGH=lo,hi m; 1: the
        # shore, -30..3): cells whose four-neighbour curvature is more than
        # 0.5 m off half their diagonal one (smooth relief has them in that
        # ratio; a checkerboard has the four-neighbour one alone); signed
        # change per stage, summed and logged every 50 steps
        l4 = nd.convolve(h, np.array([[0, .25, 0], [.25, -1, .25], [0, .25, 0]]), mode='nearest')
        ld = nd.convolve(h, np.array([[.25, 0, .25], [0, -1, 0], [.25, 0, .25]]), mode='nearest')
        r = int(((np.abs(l4 - ld / 2) > 0.5) & (h > _RGH[0]) & (h < _RGH[1])).sum())
        if _rgh_last[0] is not None:
            _rgh_acc[tag] = _rgh_acc.get(tag, 0) + r - _rgh_last[0]
        _rgh_last[0] = r
        if tag == 'pre-slide' and (t + 1) % 50 == 0:
            log(f'    rough step {t + 1}: {r} now; since last ' + ', '.join(f'before {k} {v:+d}' for k, v in _rgh_acc.items()))
            _rgh_acc.clear()
_RGH = _os.environ.get('ERODE_ROUGH')
_RGH = None if not _RGH else ((-30.0, 3.0) if _RGH == '1' else tuple(float(v) for v in _RGH.split(',')))
_rgh_last, _rgh_acc = [None], {}
from numba import njit, prange
from scipy import ndimage as nd

import frames
import geology
import hydro
import timeline
import construct

DY, DX, DD = hydro.DY, hydro.DX, hydro.DD


# ERODE_TRACE=1 (the labs): what each stage of the evolution did to the ground over the run, summed
# per cell: TRACE[stage] = {'lower', 'raise': the ground (rock + loose) lowered / raised, m; 'rock': rock
# taken, m; 'steps': steps it acted}. Read from the evolution's locals at each stage's timer call: off
# (the default) it touches nothing, and on it only reads, so the outputs are the same either way.
TRACE = {} if _os.environ.get('ERODE_TRACE') else None


class _Stages:
    """Wall time per stage of a level's steps (logged once per level; touches no state); with
    ERODE_TRACE, each stage's change to the ground (TRACE)."""
    def __init__(self):
        self.t = {}
        self.last = _time.perf_counter()
        self.prev = None

    def __call__(self, name):
        now = _time.perf_counter()
        self.t[name] = self.t.get(name, 0.0) + now - self.last
        self.last = now
        if LIPS_DEATHS is not None:
            # (labs) what each stage does to the standing lips' heights and their feet's
            import sys as _sys
            f = _sys._getframe(1).f_locals
            fl = f.get('falls')
            if fl and getattr(f.get('b'), 'ndim', 0) == 2:
                zz = (np.asarray(f['b']) + f['s']).ravel()
                ks = list(fl)
                ft = [fl[k].get('_fe', -1) for k in ks]
                cur = {k: (zz[k], zz[j] if j >= 0 else np.nan) for k, j in zip(ks, ft)}
                if getattr(self, 'lprev', None):
                    st_ = LIPS_DEATHS.setdefault('_stage', {})
                    for k, (a_, c_) in cur.items():
                        if k in self.lprev:
                            pa, pc = self.lprev[k]
                            r_ = st_.setdefault(name, [0.0, 0.0, 0])
                            r_[0] += min(a_ - pa, 0.0)
                            if c_ == c_ and pc == pc:
                                r_[1] += max(c_ - pc, 0.0)
                            r_[2] += 1
                self.lprev = cur
        if TRACE is not None:
            import sys as _sys
            f = _sys._getframe(1).f_locals
            if 'b' in f and 's' in f and getattr(f['b'], 'ndim', 0) == 2:
                rock = np.array(f['b'], dtype=np.float64)
                h = rock + f['s']
                if self.prev is not None and self.prev[0].shape == h.shape:
                    d, dr = h - self.prev[0], rock - self.prev[1]
                    r = TRACE.get(name)
                    if r is None or r['lower'].shape != h.shape:
                        r = TRACE[name] = {k: np.zeros(h.shape) for k in ('lower', 'raise', 'rock')}
                        r['steps'] = 0
                    r['lower'] += np.maximum(-d, 0)
                    r['raise'] += np.maximum(d, 0)
                    r['rock'] += np.maximum(-dr, 0)
                    r['steps'] += bool(np.any(d != 0))
                self.prev = (h, rock)

    def report(self, cell, steps, log):
        tot = sum(self.t.values())
        if tot > 0:
            log(f'  {cell:.0f} m timing: {tot:.0f} s, {tot / max(steps, 1):.2f} s a step: ' + ', '.join(
                f'{k} {v / tot * 100:.0f}%' for k, v in sorted(self.t.items(), key=lambda kv: -kv[1]) if v / tot >= 0.005))


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _hash01(ix, iy, octave):
    """Fixed integer hash of a lattice point -> [-1, 1]."""
    h = (ix.astype(np.uint64) * np.uint64(0x9E3779B1) ^ iy.astype(np.uint64) * np.uint64(0x85EBCA77)
         ^ np.uint64(octave) * np.uint64(0xC2B2AE3D)) & np.uint64(0xFFFFFFFF)
    h ^= h >> np.uint64(15)
    h = (h * np.uint64(0x2C1B3C6D)) & np.uint64(0xFFFFFFFF)
    h ^= h >> np.uint64(12)
    h = (h * np.uint64(0x297A2D39)) & np.uint64(0xFFFFFFFF)
    h ^= h >> np.uint64(15)
    return h.astype(np.float64) / 2 ** 31 - 1.0


def noise(shape, cell, longest, shortest, falloff):
    """Fractal value noise, roughly unit amplitude, on a grid of `cell` metres.
    Octaves from `longest` down to `shortest` wavelength (m); each octave's
    amplitude is (wavelength / longest) ** falloff."""
    H, W = shape
    ys, xs = np.arange(H) * cell, np.arange(W) * cell
    out = np.zeros(shape)
    total = 0.0
    lam, o = float(longest), 0
    while lam >= shortest:
        fy, fx = ys / lam + 0.37 * o, xs / lam + 0.71 * o
        iy, ix = np.floor(fy).astype(np.int64), np.floor(fx).astype(np.int64)
        ty, tx = fy - iy, fx - ix
        sy, sx = ty * ty * ty * (ty * (ty * 6 - 15) + 10), tx * tx * tx * (tx * (tx * 6 - 15) + 10)
        IY, IX = iy[:, None], ix[None, :]
        c00, c10 = _hash01(IX, IY, o), _hash01(IX + 1, IY, o)
        c01, c11 = _hash01(IX, IY + 1, o), _hash01(IX + 1, IY + 1, o)
        SX, SY = sx[None, :], sy[:, None]
        v = (c00 * (1 - SX) + c10 * SX) * (1 - SY) + (c01 * (1 - SX) + c11 * SX) * SY
        a = (lam / longest) ** falloff
        out += a * v
        total += a * a
        lam /= 2
        o += 1
    return out / np.sqrt(total) / 0.6  # value noise has std ~0.6 per octave


def lowpass(a, cell, meters):
    """Gaussian low-pass at `meters`, done on a coarser grid (fast)."""
    f = max(1, int(meters / cell / 4))
    H, W = a.shape
    pad = np.pad(a, ((0, (-H) % f), (0, (-W) % f)), mode='edge')
    c = pad.reshape(pad.shape[0] // f, f, pad.shape[1] // f, f).mean((1, 3))
    c = nd.gaussian_filter(c, meters / cell / f, mode='nearest')
    return nd.zoom(c, f, order=1, mode='nearest')[:H, :W]


def wind_vector(cfg):
    """Unit vector (dy, dx) in grid space that the prevailing wind blows along
    (rows run south, columns east). windFromDegrees is a compass bearing."""
    to = np.radians(cfg['windFromDegrees'] + 180)
    return -np.cos(to), np.sin(to)


def rainfall(h, sea, cell, cfg):
    """The year's rain (land mean = 1): the prevailing wind's (rainfall_wind), and, with `rainWinds`, the other
    weather systems' each as its share of the year (a Kona low's southerlies, a passing cyclone: winds from
    another quarter, and deep enough to have no inversion over them), each rained out over the island as it stands."""
    parts = rainfall_parts(h, sea, cell, cfg)
    return parts[0][0] if len(parts) == 1 else sum(p for p, _ in parts)


def rainfall_parts(h, sea, cell, cfg):
    """The year's rain by weather system: [(its rain field, its wet days a year or None = infiltration.wetDays)],
    the prevailing wind's first; the fields sum to rainfall()."""
    others = [w for w in (cfg.get('rainWinds') or []) if w.get('share', 0) > 0]
    if not others:
        return [(rainfall_wind(h, sea, cell, cfg), None)]
    parts = [((1 - sum(w['share'] for w in others)) * rainfall_wind(h, sea, cell, cfg), None)]
    for w in others:
        c2 = dict(cfg, windFromDegrees=cfg['windFromDegrees'] + w.get('turnDegrees', 180))
        if not w.get('inversion', False):
            c2['inversion'] = None
        parts.append((w['share'] * rainfall_wind(h, sea, cell, c2), w.get('wetDays')))
    return parts


def rainfall_wind(h, sea, cell, cfg):
    """Relative rainfall (land mean = 1) on the grid of `h` under one wind: orographic rain
    (moist air on the prevailing wind, rained out where it is pushed uphill,
    recharged over the sea), drifting downwind as it falls
    (`rainDriftMeters`), plus a maritime share that falls everywhere
    (`rainMaritime`); `rainMinimum` is only a safety floor."""
    f = max(1, int(round(cfg['rainMetersPerSample'] / cell)))
    H, W = h.shape
    ph = np.pad(h, ((0, (-H) % f), (0, (-W) % f)), mode='edge')
    ps = np.pad(sea.astype(float), ((0, (-H) % f), (0, (-W) % f)), mode='edge')
    shp = (ph.shape[0] // f, f, ph.shape[1] // f, f)
    hc = ph.reshape(shp).mean((1, 3))
    sc = ps.reshape(shp).mean((1, 3)) > 0.5
    ccell = cell * f
    vy, vx = wind_vector(cfg)
    Y, X = np.mgrid[0:hc.shape[0], 0:hc.shape[1]].astype(float)
    up = [Y - vy, X - vx]
    hu = nd.map_coordinates(hc, up, order=1, mode='nearest')
    # the trade-wind inversion (`inversion`): the moist air is a layer capped
    # by warm dry air; ground pushing up past the cap lifts dry air, so the
    # rain is made below it (wet windward slopes, a cloud belt at the cap)
    # and the summits above it, and the lee behind them, are dry
    # the cloud base (`inversion.cloudBaseMeters`, the lifting condensation level: ~600 m in
    # the trades): air pushed up below it only cools, it rains once lifted past it, so the
    # windward rain peaks up the slope in the cloud belt (Hilo ~3.2 m/yr at the coast,
    # ~6 m at 700-1000 m), not on the shore
    inv = cfg.get('inversion')
    if inv:
        # (the base varies day to day by cloudBaseSpreadMeters: a soft floor, not a line)
        lo, sp = inv.get('cloudBaseMeters', None), inv.get('cloudBaseSpreadMeters', 300.0)
        if lo is None:
            cap = lambda z: np.minimum(z, inv['meters'])
        else:
            cap = lambda z: np.minimum(lo + sp * np.logaddexp(0.0, (z - lo) / sp), inv['meters'])
        lift = np.maximum(cap(hc) - cap(hu), 0) / ccell
        dry = np.exp(-np.maximum(hc - inv['meters'], 0) / inv['decayMeters'])
    else:
        lift = np.maximum(hc - hu, 0) / ccell          # how steeply the air is pushed up
        dry = 1.0
    frac = np.clip((cfg['rainBase'] * ccell / 1000 + cfg['rainLift'] * lift) * dry, 0, 1)
    q = np.ones(hc.shape)                              # moisture carried by the air
    rain = np.zeros(hc.shape)
    for _ in range(int(np.hypot(*hc.shape)) + 2):      # long enough to cross the map
        qu = nd.map_coordinates(q, up, order=1, mode='nearest')
        rain = qu * frac
        q1 = np.where(sc, 1.0, qu - rain)
        if np.array_equal(q1, q):                      # steady to the bit: every later pass would give the same field
            break
        q = q1
    # drift: rain formed over a slope is still falling as the wind carries
    # it on (exponentially over rainDriftMeters), so it spills over crests
    # onto the upper lee slopes instead of stopping dead at the divide
    L = cfg['rainDriftMeters']
    if L > 0:
        a = np.exp(-ccell / L)
        acc, wsum, k = np.zeros_like(rain), 0.0, 0
        while a ** k > 0.01:
            wk = (1 - a) * a ** k
            acc += wk * (rain if k == 0 else nd.map_coordinates(rain, [Y - k * vy, X - k * vx], order=1, mode='nearest'))
            wsum += wk
            k += 1
        rain = acc / wsum
    rain = np.maximum(nd.gaussian_filter(rain, 1.0), 0)
    rain = nd.zoom(rain, f, order=1)[:H, :W]
    rain = rain / max(rain[~sea].mean(), 1e-9) if (~sea).any() else np.ones_like(rain)   # (no land yet: a built island starts under the sea)
    # maritime showers fall everywhere, whatever the terrain: a share of the
    # land-mean rain on top of the orographic field (land mean stays 1)
    m = cfg['rainMaritime']
    rain = m + (1 - m) * rain
    return np.maximum(rain, cfg['rainMinimum'])


@njit(cache=True)
def _cut_n(d, F, dist, n, s0):
    """The implicit cut over a drop d (m) to the receiver for stream power with a slope exponent n
    (`erosionSlopeExponent`): x + F (x / (s0 dist))^(n - 1) x = d for the drop x left; F = K Q^m / dist is
    the n = 1 rate, kept at the slope s0 (`erosionRefSlope`), faster above it and slower below. Newton from
    x = d (the function is convex and increasing: it converges from above)."""
    c = F / (s0 * dist) ** (n - 1.0)
    x = d
    for _ in range(40):
        fx = x + c * x ** n - d
        dx = fx / (1.0 + c * n * x ** (n - 1.0))
        x -= dx
        if abs(dx) < 1e-9 * d:
            break
    if x < 0.0:
        x = 0.0
    return d - x


FACET_Y = np.array([0, 0, 1, -1])
FACET_X = np.array([1, -1, 0, 0])


@njit(cache=True)
def _facet(b, s, i, W, cell, hi, hr, di):
    """The height and distance the cell `i` is cut toward under `incisionFacet` (see _incise): on the steepest of the
    eight triangular facets round it; (hr, di), the single receiver's, where none is steeper (and at the grid's edge)."""
    y, x = i // W, i % W
    H = b.shape[0] // W
    if y < 1 or x < 1 or y >= H - 1 or x >= W - 1:
        return hr, di
    best = (hi - hr) / di
    for k in range(4):                                  # the four side neighbours ...
        ay, ax = FACET_Y[k], FACET_X[k]
        j1 = (y + ay) * W + x + ax
        h1 = b[j1] + s[j1]
        for sg in (-1, 1):                              # ... each with the corner neighbour on either hand
            j2 = (y + ay + sg * ax) * W + x + ax + sg * ay if ay == 0 else (y + ay) * W + x + sg
            h2 = b[j2] + s[j2]
            s1, s2 = (hi - h1) / cell, (h1 - h2) / cell
            if s1 <= 0.0 or s2 <= 0.0 or s2 >= s1:      # the line leaves through a corner or a side: the receiver's own case
                continue
            sl = (s1 * s1 + s2 * s2) ** 0.5
            if sl > best:
                t = s2 / s1                             # where the line crosses the edge, from the side neighbour (0) to the corner (1)
                best, hr, di = sl, h1 + t * (h2 - h1), cell * (1.0 + t * t) ** 0.5
    return hr, di


@njit(cache=True)
def _incise(b, s, g, order, recv, dist, Q, Ks, Kb, m, fixed, soil_thin, q_channel, q_steep, sk, ce, rock_coarse, out_f, out_g,
            rock_implicit=False, chan=None, n_s=1.0, s0=0.1, facet_w=0, facet_c=1.0):
    """Rain-fed channel incision (stream power), implicit, lowest cell first.
    facet_w (`incisionFacet`; the grid's width, 0: off): the cut is graded to the ground's true downslope direction,
    not to the one neighbour of eight the water is routed to: of the eight triangles round the cell (a side neighbour
    and the corner neighbour next to it, Tarboton 1997) the steepest gives the direction, anywhere between the two,
    and the cell is cut toward the height where that line crosses the edge between them, over its true length. (To
    the single receiver, every valley is a chain of steps along the grid's eight directions and the cut deepens
    exactly that chain: the combs at 0, 45 and 90 degrees, combdir.py 12-15.)
    The loose layer goes first, then bedrock at its own, slower rate. Loose
    material is fines (s - g) and coarse blocks and gravel (g): coarse is
    harder to move (ce times the fines' rate), so the water takes the fines
    first and leaves the coarse behind (an armoured bed). Rock the water
    plucks leaves as load, rock_coarse of it as blocks and gravel.
    Only where enough water gathers to make a channel: Q >= q_channel, or
    on steep ground Q * S^sk >= q_steep (channel heads by slope and area:
    the steeper the ground, the less water it takes to cut a channel);
    above that, hillslopes are shaped by creep and slumping.
    out_f, out_g: metres of fines and coarse taken into the load per cell.
    rock_implicit (`incisionRockImplicit`): the rock under a loose film is solved implicitly with its own
    rate Kb for the share of the step the film left (tau = 1 - loose cut / loose solve), instead of as
    (the loose solve - the film) x Kb / Kl: the loose solve saturates at the drop to the receiver once
    Kl Q^m / dx > ~1, so the rock cut stopped growing with discharge (100x the water cut x2.1 at 120 m,
    x1.4 at 30 m, vs stream power's x10: diag/measure/arearesponse.py), and finer cells saturated
    smaller rivers. chan (if given, uint8 per cell): set to 1 where a channel works this step."""
    for t in range(order.shape[0]):
        i = order[t]
        r = recv[i]
        out_f[i] = 0.0
        out_g[i] = 0.0
        if r < 0 or fixed[i]:
            continue
        hi, hr = b[i] + s[i], b[r] + s[r]
        if hi <= hr:
            continue
        di = dist[i]
        if facet_w > 0:
            hr, di = _facet(b, s, i, facet_w, facet_c, hi, hr, di)
        if Q[i] < q_channel and Q[i] * ((hi - hr) / di) ** sk < q_steep:
            continue
        if chan is not None:
            chan[i] = 1
        sf = s[i] - g[i]
        soil = s[i] > soil_thin
        Kl = Ks[i] * (sf + ce * g[i]) / s[i] if s[i] > 0 else Ks[i]
        K = Kl if soil else Kb[i]
        F = K * Q[i] ** m / di
        e = hi - (hi + F * hr) / (1.0 + F) if n_s == 1.0 else _cut_n(hi - hr, F, di, n_s, s0)
        if soil and rock_implicit:
            es = min(e, s[i])
            eb = 0.0
            if e > es:
                # the film is gone after es / e of the step; the rock at its own rate for the rest,
                # implicit (never below the receiver, whatever Kb)
                hb = hi - es
                if hb > hr:
                    Fb = Kb[i] * Q[i] ** m / di * (1.0 - es / e)
                    eb = hb - (hb + Fb * hr) / (1.0 + Fb) if n_s == 1.0 else _cut_n(hb - hr, Fb, di, n_s, s0)
        elif soil:
            es = min(e, s[i])
            # the rock under it at its own rate for what's left of the step; never below the
            # receiver (rock more erodible than the loose layer, Kb > Kl, under armoured or
            # vegetated beds, cut past it: at bedrockErodibility 3 the ground grew to 1e41 m)
            eb = min((e - es) * Kb[i] / Kl, max(hi - es - hr, 0.0))
        else:
            es = s[i]
            eb = max(e - es, 0.0)
        # which loose material goes: weighted by how easily each moves
        wf, wg = sf, ce * g[i]
        ef = es * wf / (wf + wg) if wf + wg > 0 else 0.0
        ef = min(ef, sf)
        eg = min(es - ef, g[i])
        ef = es - eg
        s[i] -= es
        g[i] -= eg
        b[i] -= eb
        out_f[i] = ef + eb * (1.0 - rock_coarse)
        out_g[i] = eg + eb * rock_coarse


@njit(cache=True)
def _lateral(b, s, g, order, recv, Q, Ks, Kb, fixed, q_channel, q_ref, rate, expo, max_share, rock_coarse, out_f, out_g):
    """Lateral erosion (after Langston & Tucker 2018): a river turning at a
    cell throws its water against the bank on the outside of the turn and
    wears it back toward the channel, so valleys widen into floors the river
    can wander over (floodplains). The water comes in from the biggest
    upstream neighbour and leaves to the receiver; the outer bank is the
    neighbour in the direction (in - out). It is lowered toward the
    channel by rate * (Q / q_ref)^expo * (1 - cos turn) of its height above
    it (at most max_share), loose ground first, rock at Kb / Ks of that;
    what it loses joins the river's load (out_f, out_g, metres over a cell)."""
    H, W = b.shape
    n = H * W
    donor = np.full(n, -1, np.int64)
    best = np.zeros(n)
    for i in range(n):
        r = recv[i]
        if r >= 0 and Q[i] > best[r]:
            best[r] = Q[i]
            donor[r] = i
    bf, sf_, gf = b.reshape(-1), s.reshape(-1), g.reshape(-1)
    for t in range(order.shape[0]):
        i = order[t]
        r = recv[i]
        d = donor[i]
        if r < 0 or d < 0 or fixed[i] or Q[i] < q_channel:
            continue
        yi, xi = i // W, i % W
        iy, ix = yi - d // W, xi - d % W          # the way the water comes in
        oy, ox = r // W - yi, r % W - xi          # ... and goes on
        li = np.hypot(iy, ix)
        lo = np.hypot(oy, ox)
        if li == 0.0 or lo == 0.0:
            continue
        c = (iy * oy + ix * ox) / (li * lo)
        if c > 0.999:
            continue                              # straight on
        vy, vx = iy / li - oy / lo, ix / li - ox / lo
        m = max(abs(vy), abs(vx))
        by, bx = yi + int(np.round(vy / m)), xi + int(np.round(vx / m))
        if by < 0 or by >= H or bx < 0 or bx >= W:
            continue
        j = by * W + bx
        if fixed[j] or j == r or j == d:
            continue
        hc = bf[i] + sf_[i]
        excess = bf[j] + sf_[j] - hc
        if excess <= 0.0:
            continue
        f = min(max_share, rate * (Q[i] / q_ref) ** expo * (1.0 - c))
        e = f * excess
        es = min(e, sf_[j])
        eb = min((e - es) * Kb[j] / Ks[j], excess - es) if Ks[j] > 0 else 0.0   # (never below the channel)
        eg = gf[j] * es / sf_[j] if sf_[j] > 0 else 0.0
        sf_[j] -= es
        gf[j] -= eg
        bf[j] -= eb
        out_f[i] += es - eg + eb * (1.0 - rock_coarse)
        out_g[i] += eg + eb * rock_coarse


@njit(cache=True)
def _deposit(s, g, order, recv, ef, eg, Q, area, G, Gc, abrasion, dist, fixed, sea_f, sea_g, room):
    """Sediment: what the channels took (ef fines, eg coarse; metres over a
    cell) travels downstream, highest cell first; each cell keeps the share
    G * area / Q of the load passing through (erosion-deposition, as in Davy &
    Lague / Yuan et al.): little where much water flows, so big rivers carry
    it on, and it settles where flow spreads and slows (floodplains, fans).
    Coarse load settles Gc / G times sooner (gravel stays in the channels and
    fans, the fines go on), and wears down to fines as it travels (abrasion:
    the share 1 - exp(-abrasion * distance) per step). What reaches the sea or
    a lake (a fixed cell) is added to sea_f / sea_g there.
    room: standing water (a lake as the land stands this step: the depth of
    water over the cell, 0 where none). Water that stands drops its load:
    coarse, then fines, settle there up to the water's depth (a delta builds
    out into the lake and fills it); only what doesn't fit goes on toward
    the outlet."""
    Lf = np.zeros(s.size)
    Lg = np.zeros(s.size)
    sf = s.ravel()
    gf = g.ravel()
    for t in range(order.shape[0] - 1, -1, -1):
        i = order[t]
        if fixed[i]:
            sea_f[i] += Lf[i]
            sea_g[i] += Lg[i]
            continue
        lf = Lf[i] + ef[i]
        lg = Lg[i] + eg[i]
        if room[i] > 0.0:
            dg = min(lg, room[i])
            df = min(lf, room[i] - dg)
        else:
            df = lf * min(1.0, G * area / Q[i])
            dg = lg * min(1.0, Gc * area / Q[i])
        sf[i] += df + dg
        gf[i] += dg
        r = recv[i]
        if r >= 0:
            lg -= dg
            worn = lg * (1.0 - np.exp(-abrasion * dist[i]))
            Lf[r] += lf - df + worn
            Lg[r] += lg - worn


@njit(cache=True)
def _q(drop, crit):
    if drop <= 0:
        return 0.0
    r = min(drop / crit, 0.95)
    return drop / (1.0 - r * r)


@njit(cache=True)
def _creep(b, s, g, kd, fixed, crit, cc):
    """Soil creep: loose material (only loose: bare rock doesn't creep) moves
    to lower neighbours, nonlinearly (Roering): in proportion to the drop,
    and increasingly fast as the slope approaches the critical slope `crit`
    (drop per cell), so steep faces shed it. Coarse blocks creep cc times as
    fast as fines; what moves carries the mix of where it came from."""
    H, W = b.shape
    ds = np.zeros((H, W))
    dg = np.zeros((H, W))
    for y in range(H):
        for x in range(W):
            if fixed[y, x] or s[y, x] <= 0:
                continue
            share = g[y, x] / s[y, x]
            k = kd[y, x] * (1.0 - (1.0 - cc) * share)
            h = b[y, x] + s[y, x]
            out = 0.0
            for n in (1, 3, 4, 6):
                ny, nx = y + DY[n], x + DX[n]
                if 0 <= ny < H and 0 <= nx < W:
                    out += _q(h - b[ny, nx] - s[ny, nx], crit)
            out *= k
            if out <= 0:
                continue
            f = k * min(1.0, s[y, x] / out)
            for n in (1, 3, 4, 6):
                ny, nx = y + DY[n], x + DX[n]
                if 0 <= ny < H and 0 <= nx < W:
                    q = _q(h - b[ny, nx] - s[ny, nx], crit) * f
                    ds[y, x] -= q
                    dg[y, x] -= q * share
                    if not fixed[ny, nx]:
                        ds[ny, nx] += q
                        dg[ny, nx] += q * share
    s += ds
    g += dg


@njit(cache=True)
def _talus(b, s, g, fixed, max_drop, iters, loose_only=False, retreat=np.inf, cell=1.0):
    """Slumping: any cell more than max_drop[y, x] (per cell of distance) above
    a neighbour sheds half its largest excess, loose material first then
    rock, shared among all the neighbours it stands too high above in
    proportion to how far too high (not all to the steepest one: that cut
    straight grooves along the grid's eight directions into every steep
    slope). Every move in a pass is worked out from the same state and then
    applied (no sweep order, so no direction is favoured). A hollow fed from
    several sides at once takes in no more than half its smallest gap to the
    cells feeding it: falling material fills a hollow up to its rim, it does
    not heap up above the slopes it came from (taking each feeder's share
    in full piled single cells hundreds of metres above everything around
    them). What falls lands as loose material: rock as blocks (coarse),
    loose material with the mix it had. Loose material only holds its angle
    of repose; strong bare rock can stand far steeper (cliffs). loose_only:
    only loose material moves (a cell sheds at most what it holds), the rock
    under it stays (`talusTwoPhase`'s first phase). retreat (m, this call):
    rock goes at a rate, not at once (`rockfallMetersPerKyr`): a face of
    height F (the cell over its lowest neighbour) going back `retreat` sheds
    at most F x retreat / cell of rock from the cell over the call's passes
    (inf: all its excess, the old rule); loose material still goes at once."""
    H, W = b.shape
    shed = np.zeros((H, W))
    db = np.zeros((H, W))
    ds = np.zeros((H, W))
    dg = np.zeros((H, W))
    inflow = np.zeros((H, W))
    gap = np.zeros((H, W))
    take = np.zeros((H, W))
    ex = np.zeros(8)
    for _ in range(iters):
        # what each cell would be sent, and its smallest gap below a feeder
        inflow[:] = 0.0
        gap[:] = 1e30
        for y in range(H):
            for x in range(W):
                if fixed[y, x]:
                    continue
                h = b[y, x] + s[y, x]
                best, tot = 0.0, 0.0
                for k in range(8):
                    ex[k] = 0.0
                    ny, nx = y + DY[k], x + DX[k]
                    if ny < 0 or nx < 0 or ny >= H or nx >= W:
                        continue
                    d = h - b[ny, nx] - s[ny, nx] - max_drop[y, x] * DD[k]
                    if d > 0:
                        ex[k] = d
                        tot += d
                        if d > best:
                            best = d
                if best <= 0:
                    continue
                for k in range(8):
                    if ex[k] <= 0:
                        continue
                    ny, nx = y + DY[k], x + DX[k]
                    inflow[ny, nx] += best * 0.5 * ex[k] / tot
                    if ex[k] < gap[ny, nx]:
                        gap[ny, nx] = ex[k]
        for y in range(H):
            for x in range(W):
                take[y, x] = 1.0
                if inflow[y, x] > 0.5 * gap[y, x]:
                    take[y, x] = 0.5 * gap[y, x] / inflow[y, x]
        db[:] = 0.0
        ds[:] = 0.0
        dg[:] = 0.0
        for y in range(H):
            for x in range(W):
                if fixed[y, x]:
                    continue
                h = b[y, x] + s[y, x]
                best, tot = 0.0, 0.0
                for k in range(8):
                    ex[k] = 0.0
                    ny, nx = y + DY[k], x + DX[k]
                    if ny < 0 or nx < 0 or ny >= H or nx >= W:
                        continue
                    d = h - b[ny, nx] - s[ny, nx] - max_drop[y, x] * DD[k]
                    if d > 0:
                        ex[k] = d
                        tot += d
                        if d > best:
                            best = d
                if best <= 0:
                    continue
                mv = 0.0
                for k in range(8):
                    if ex[k] > 0:
                        mv += best * 0.5 * ex[k] / tot * take[y + DY[k], x + DX[k]]
                mv0 = mv
                if loose_only and mv > s[y, x]:
                    mv = s[y, x]
                if retreat < np.inf and mv > s[y, x]:
                    face = 0.0
                    for k in range(8):
                        ny, nx = y + DY[k], x + DX[k]
                        if ny < 0 or nx < 0 or ny >= H or nx >= W:
                            continue
                        dz = h - b[ny, nx] - s[ny, nx]
                        if dz > face:
                            face = dz
                    room = max(face * retreat / cell - shed[y, x], 0.0)
                    if mv - s[y, x] > room:
                        mv = s[y, x] + room
                if mv <= 0:
                    continue
                fs = min(mv, s[y, x])
                gs = fs * g[y, x] / s[y, x] if s[y, x] > 0 else 0.0
                ds[y, x] -= fs
                dg[y, x] -= gs
                db[y, x] -= mv - fs
                shed[y, x] += mv - fs
                for k in range(8):
                    if ex[k] <= 0:
                        continue
                    ny, nx = y + DY[k], x + DX[k]
                    if fixed[ny, nx]:
                        continue
                    w = best * 0.5 * ex[k] / tot * take[ny, nx] / mv0
                    ds[ny, nx] += mv * w
                    dg[ny, nx] += (gs + (mv - fs)) * w
        b += db
        s += ds
        g += dg
        for y in range(H):
            for x in range(W):
                if s[y, x] < 0:
                    s[y, x] = 0.0
                if g[y, x] < 0:
                    g[y, x] = 0.0
                if g[y, x] > s[y, x]:
                    g[y, x] = s[y, x]


@njit(cache=True)
def _slide(b, s, g, f, order, recv, dist, Q, Qw, cell, coh, wet_area, water, tan_f, tan_g, runout, q_river, spread, fixed, sea_f, sea_g, to_f, to_g):
    """Shallow landslides and debris flows. The loose layer on a slope is
    held by friction and, for fines, cohesion (soil and roots); water in it
    takes part of the friction away (infinite-slope stability, as in
    SHALSTAB / Montgomery & Dietrich). Where it is deeper than it can hold,
    the excess fails: the critical depth is coh * fines share /
    (cos^2 * (slope - tan_phi * (1 - water * m))), with tan_phi between the
    fines' and the coarse's, and m how saturated it gets: the upslope area
    per metre of contour over wet_area / sin(slope) (hollows saturate,
    noses don't; Qw: the flow that wets the soil, Q's mean rain, or an
    event's storm: `events`). What fails runs down the flow path as a debris flow and
    stops where the ground eases below `runout`, filling up to that gradient
    (debris fans at the foot of slopes and in valley floors, where the rivers
    take it on), the rest running on. Highest cell
    first, so a slide can start more slides below it only through what it
    lands on. Debris reaching a river (Q >= q_river) joins its load instead
    (to_f / to_g, metres over the cell where it entered): the river carries
    it on and drops it by its own rules, so slides feed the rivers rather
    than damming them. Debris reaching the sea or a lake is added to
    sea_f / sea_g."""
    Df = np.zeros(s.size)
    Dg = np.zeros(s.size)
    bf, sf, gf = b.ravel(), s.ravel(), g.ravel()
    for t in range(order.shape[0] - 1, -1, -1):
        i = order[t]
        if fixed[i]:
            sea_f[i] += Df[i]
            sea_g[i] += Dg[i]
            continue
        r = recv[i]
        slope = (bf[i] + sf[i] - bf[r] - sf[r]) / dist[i] if r >= 0 else 0.0
        D = Df[i] + Dg[i]
        if D > 0 and Q[i] >= q_river:
            to_f[i] += Df[i]                 # into the river's load
            to_g[i] += Dg[i]
            Df[i] = 0.0
            Dg[i] = 0.0
            D = 0.0
        if D > 0 and (r < 0 or slope < runout):
            # the flow drops what it carries here: all of it on the flat,
            # none at the runout gradient, never more than brings the ground
            # up to that gradient above the next cell (fans grade to it over
            # many slides); the rest runs on
            room = D if r < 0 else max(0.0, bf[r] + sf[r] + runout * dist[i] - bf[i] - sf[i])
            k = min(room / D, 1.0 - max(slope, 0.0) / runout) if r >= 0 else 1.0
            sf[i] += k * D
            gf[i] += k * Dg[i]
            Df[i] *= 1.0 - k
            Dg[i] *= 1.0 - k
            slope = (bf[i] + sf[i] - bf[r] - sf[r]) / dist[i] if r >= 0 else 0.0
        if r < 0:
            continue
        if sf[i] > 0 and slope > 0:
            share = gf[i] / sf[i]
            tphi = tan_f + (tan_g - tan_f) * share
            sin_t = slope / np.sqrt(1 + slope * slope)
            m = min(1.0, Qw[i] / cell / (wet_area * sin_t))
            tphi *= 1.0 - water * m
            if slope > tphi:
                cos2 = 1.0 / (1 + slope * slope)
                zc = coh[i] * (1.0 - share) / (cos2 * (slope - tphi))
                if sf[i] > zc:
                    ex = sf[i] - zc
                    eg = ex * share
                    sf[i] -= ex
                    gf[i] -= eg
                    Df[i] += ex - eg
                    Dg[i] += eg
        # what runs on spreads over every lower neighbour by slope (like
        # water: `spread` is the exponent), not down one grid line
        if Df[i] + Dg[i] <= 0:
            continue
        H_, W_ = s.shape
        y, x = i // W_, i % W_
        tot = 0.0
        for k in range(8):
            ny, nx = y + DY[k], x + DX[k]
            if 0 <= ny < H_ and 0 <= nx < W_:
                d = f[i] - f[ny * W_ + nx]
                if d > 0:
                    tot += (d / DD[k]) ** spread
        if tot <= 0:
            Df[r] += Df[i]
            Dg[r] += Dg[i]
            continue
        for k in range(8):
            ny, nx = y + DY[k], x + DX[k]
            if 0 <= ny < H_ and 0 <= nx < W_:
                j = ny * W_ + nx
                d = f[i] - f[j]
                if d > 0:
                    w = (d / DD[k]) ** spread / tot
                    Df[j] += Df[i] * w
                    Dg[j] += Dg[i] * w


def hardness(b, X, Z, roof, frame, geo):
    """How strong the bedrock is at elevation b, position (X, Z): 0 .. 1.
    Below `roof` (the top of the intrusion under the mountains) it is hard
    crystalline rock with sheeting joints; above it, the volcanic layered
    beds. Joints weaken both. The rock itself is geology.py; `frame` is its
    x, z-only part (rock_frame())."""
    folded, vj, und, opn, blk = frame
    lo, hi = geo['sedimentHardness']
    sed = lo + (hi - lo) * geology.strata(b, X, Z, geo, folded)
    ig = intrusion(b, roof, geo)
    flow = geology.flow_index(b + geo['dipEast'] * X + geo['dipSouth'] * Z + folded, geo)
    j = np.maximum(np.maximum(np.maximum(vj, 0.0) * geology.joint_open(blk, flow, geo),
                              geology.sheets(b, und, opn, geo) * ig),
                   geology.block_weakness(blk, flow, geo))
    H = (sed * (1 - ig) + geo['intrusionHardness'] * ig) * (1 - geo['jointWeakness'] * j)
    dk = np.maximum(-vj, 0.0)   # dikes (vertical_sheets: negative)
    return H + (geo['dikeHardness'] - H) * dk


def rock_erodibility(hs, geo):
    """How fast stream power cuts rock of strength hs (0..1), relative to the
    weakest: 1 at hs 0, hardErodibility at hs 1. Linear between them by
    default; `erodibilityLog` (true): log-linear (hardErodibility ** hs), as
    real rock erodibility spans orders of magnitude (fractured clinker to
    massive flow cores and dikes: Sklar & Dietrich 2001, Stock & Montgomery
    1999), so equal steps in strength are equal factors, not equal
    differences (linear, the strengths 0.15-0.5 the pile has span ~x1.3)."""
    if geo.get('erodibilityLog', False):
        return geo['hardErodibility'] ** hs
    return 1 - (1 - geo['hardErodibility']) * hs


def intrusion(b, roof, geo):
    """Share of crystalline (intrusion) rock at rock-frame elevation b: 0 .. 1."""
    return np.clip((roof - b) / geo['intrusionContactMeters'] + 0.5, 0, 1)


def intrusion_roof(target, mw, cfg):
    """The top of the intrusion, fixed in the rock (rock frame = b - uplift):
    a set depth below where the surface started, under the mountains only."""
    return target * cfg['upliftStart'] - cfg['geology']['intrusionRoofDepth'] - (1 - np.clip(mw * 2, 0, 1)) * 5000


def rock_frame(X, Z, geo, pile=0.0):
    """The parts of the rock that depend only on x, z (computed once per grid):
    the beds' offset (folds, each fault block's throw, and the old volcano's
    surface `pile` they lie along: bed_surface()), the vertical sheets
    (joints and fault zones, weak, > 0; dikes, hard, < 0:
    geology.vertical_sheets), the sheeting joints, the joint block's id."""
    fw, fs = geology.faults(X, Z, geo)
    jw, blk = geology.joints(X, Z, geo)
    vj = geology.vertical_sheets(np.maximum(jw, fw), geology.dikes(X, Z, geo))
    return (geology.fold(X, Z, geo) + fs - pile, vj) + geology.sheets_frame(X, Z, geo) + (blk,)


def intact(frame):
    """The frame of the intact rock between the joints: no open joints, no
    joint-block weakness, no sheeting joints (dikes kept)."""
    folded, vj, und, opn, blk = frame
    return (folded, np.minimum(vj, 0), und, 0 * opn, -np.ones_like(blk))


def bed_surface(target, cell, cfg):
    """The surface the island's layers were laid down along, in the rock
    frame (subtracted from the beds' elevation): a share (`pileShare`) of
    the drawn broad shape, smoothed over `pileSmoothMeters`, so lava flows
    and ash dip away from the peaks the way they flowed."""
    geo = cfg['geology']
    return geo['pileShare'] * lowpass(np.where(target > 0, target, 0.0), cell, geo['pileSmoothMeters'])


def _resize(a, shape, order=1):
    """Resample a grid to exactly `shape`."""
    out = nd.zoom(a.astype(np.float64), (shape[0] / a.shape[0], shape[1] / a.shape[1]), order=order, mode='nearest')
    out = out[:shape[0], :shape[1]]
    return np.pad(out, ((0, shape[0] - out.shape[0]), (0, shape[1] - out.shape[1])), mode='edge')


def _coarsen(a, f):
    """Block mean by an integer factor (edges padded)."""
    H, W = a.shape
    p = np.pad(a.astype(np.float64), ((0, (-H) % f), (0, (-W) % f)), mode='edge')
    return p.reshape(p.shape[0] // f, f, p.shape[1] // f, f).mean((1, 3))


_COLLAPSES = []   # (step, y m, x m, radius m) of each flank collapse this run (evolve resets it)
_HISTORY = timeline.History()   # the waves' work on bare rock at each waterline of the run (evolve resets it)
_FINE = [30.0]   # the evolution's finest cell (m): History records are kept at it
_FRAMES = frames.Recorder()   # the ground every few steps, for watching the run (diag/animate.py; evolve resets it)
INFIL_LOG = None   # (labs: a list to collect (step, overland share) each step; read-only)
HEADS_LOG = None   # (a list: (step, heads, cells dropped, m3) per step, for labs)
LAB_ALTER = None   # labs without construction: an alteration field (0..1, geology.alteration), as con.altered gives
LAB_SNAP = 0       # labs: write lab-snap-STEP.npz (height above the sea then, cell) every this many steps (0: none)
LAB_SINK = 0.0     # labs without construction: the ground sinks this far a step (m), as a volcano's subsidence does
WALLS_LOG = None     # labs: [(seeping channel cells, floor cells, m3 a cell-area taken)] a step of `heads.wallMetersPerKyr`
FS_LOG = None        # labs: [(step, FS min on land, x km, z km, rift there 0..1, slope deg there, km2 under FS 1, rift max)] at every flank-collapse check
COLLAPSE_LOG = None   # labs: [(step, km3 or minus the drop m, km2, FS min, x km, z km)] of the run's flank collapses and slumps
LAB_PORE = None    # labs without construction: where dikes are being injected now (0..1), for flankCollapse's rift pore pressure
LAB_DIKES = None   # labs without construction: a dike-core field (0..1) for the water table, as con.core gives
SLIDE_LOG = None   # (labs: a list to collect each step's landslides: (step, m3 of loose ground that left the slopes for the rivers, lakes and sea))
WALLS_LOG = None   # (labs: a list to collect (step, wall cells that shed, m3))
EVENT_LOG = None   # (labs: a list to collect each step's great storm: (step, centre (x, z) m, peak mm, slid m3))



@njit(cache=True)
def _ridge_kernel(b, s, g, sea, E, vy, vx, L, cell, hs, vol, runup, hmove, full_e, reach, out):
    """Storm waves throw blocks to their run-up (storm_ridges). For each
    wave height hs[j] (smallest first, so the ridge the small ones build
    stands in the big ones' way): every sea cell beside land takes the
    wave at its exposure (E / full_e, at most 1); above hmove it plucks
    vol[j] x (h - hmove) m3 a metre of shore (its blocks and gravel first,
    then the rock: joint blocks quarried off the platform) and throws it
    landward (against the waves' direction vy, vx) to the farthest ground
    still under its run-up (L + runup x h), within reach cells; where the
    shore itself stands above it (a cliff) the blocks stay at its foot.
    out: [plucked from rock m3, thrown m3, left at cliff feet m3]."""
    H, W = b.shape
    for j in range(hs.shape[0]):
        for y in range(1, H - 1):
            for x in range(1, W - 1):
                if not sea[y, x] or E[y, x] <= 0.0:
                    continue
                if not (not sea[y - 1, x] or not sea[y + 1, x] or not sea[y, x - 1] or not sea[y, x + 1]):
                    continue
                h = hs[j] * min(1.0, E[y, x] / full_e)
                if h <= hmove:
                    continue
                dy, dx = -vy[y, x], -vx[y, x]
                n = (dy * dy + dx * dx) ** 0.5
                if n < 1e-6:
                    continue
                dy /= n
                dx /= n
                R = L + runup * h
                V = vol[j] * (h - hmove) * cell
                # pluck: loose blocks first, then the rock
                d = V / (cell * cell)
                tg = min(g[y, x], d)
                g[y, x] -= tg
                s[y, x] -= tg
                b[y, x] -= d - tg
                out[0] += (d - tg) * cell * cell
                # march landward to the run-up limit
                py, px = y + 0.5, x + 0.5
                ty, tx = -1, -1
                cliff = False
                on_land = False
                for k in range(reach * 2):
                    py += dy * 0.5
                    px += dx * 0.5
                    iy, ix = int(py), int(px)
                    if iy < 1 or ix < 1 or iy >= H - 1 or ix >= W - 1:
                        break
                    if sea[iy, ix]:
                        if on_land:
                            break
                        continue
                    z = b[iy, ix] + s[iy, ix]
                    if z >= R:
                        if not on_land:
                            cliff = True
                        break
                    on_land = True
                    ty, tx = iy, ix
                if ty < 0:
                    ty, tx = y, x
                    if cliff:
                        out[2] += d * cell * cell
                else:
                    out[1] += d * cell * cell
                s[ty, tx] += d
                g[ty, tx] += d


BREACH_LOG = None  # (labs: each step's (step, dams breached, m3 cut))


def breach_dams(b, s, g, room, recv, Q, fixed, dist_m, qch, bk, ef, eg):
    """A dam of loose ground across a channel (a rockfall, a debris flow's
    lobe, a slump into a gorge) fails within the step (`breach`): real
    landslide dams mostly fail within a year (Costa & Schuster 1988), by
    overtopping, the outflow cutting the loose barrier down; a rock sill
    stays (lakes behind rock stand). For each lake (standing water, room >
    0) whose outlet carries a channel (Q >= qch), the barrier on its outflow
    path is cut to the lake's floor, falling slopeMin a metre from it, down
    to its rock at most; what is cut joins the load there (ef, eg) and the
    lake's room goes (it has drained). -> (dams breached, m of ground cut
    summed over cells)."""
    from scipy import ndimage as _nd
    H, W = b.shape
    lake = room.reshape(H, W) > 0
    if not lake.any():
        return 0, 0.0
    lab, n = _nd.label(lake, structure=np.ones((3, 3)))
    z = (b + s).ravel()
    floor = np.asarray(_nd.minimum(z.reshape(H, W), lab, np.arange(1, n + 1)))
    lf = lab.ravel()
    return _breach(b.ravel(), s.ravel(), g.ravel(), room.ravel(), lf, floor, recv, Q, fixed, dist_m, qch,
                   float(bk['slopeMin']), int(bk.get('maxCells', 400)), ef, eg)


@njit(cache=True)
def _breach(b, s, g, room, lf, floor, recv, Q, fixed, dist, qch, smin, maxc, ef, eg):
    nb = 0
    tot = 0.0
    done = np.zeros(floor.size + 1, np.bool_)
    for i in range(b.size):
        L = lf[i]
        if L == 0 or done[L] or Q[i] < qch:
            continue
        r = recv[i]
        if r < 0 or r == i or lf[r] == L:
            continue
        # i: the lake's outlet cell on a channel; cut its barrier
        done[L] = True
        target = floor[L - 1]
        k = r
        cut_any = False
        for _ in range(maxc):
            if k < 0 or fixed[k]:
                break
            target += smin * dist[k]
            z = b[k] + s[k]
            if z <= target:
                break
            c = min(s[k], z - target)
            if c > 0:
                gc = g[k] * c / s[k]
                s[k] -= c
                g[k] -= gc
                ef[k] += c - gc
                eg[k] += gc
                tot += c
                cut_any = True
            if b[k] > target:
                break          # (a rock sill: the lake stays behind it)
            nk = recv[k]
            if nk == k:
                break
            k = nk
        if cut_any:
            nb += 1
    if nb > 0:
        for i in range(b.size):
            L = lf[i]
            if L > 0 and done[L]:
                room[i] = 0.0   # (drained)
    return nb, tot


LIPS_LOG = None    # (labs: a list to collect each step's falls: (step, n, collapses, cells retreated, heights))
LIPS_OUT = None    # (set at the end of a run with lips on: the falls standing, a list of dicts, for the volume)


def falls_records(out):
    """The falls standing at the end of a run (LIPS_OUT) as an (n, 9) float64
    array for the volume: lip x, z, foot x, z (m, the cell's corner as the
    grid's samples are placed), the drop h (m), the pool's depth P (m), the
    blocks lying in it B (m2 per m of width), how far the face has stepped
    back into the lip's cell r (m) and the face's age (years since it last
    fell, or since the fall was born)."""
    rows = []
    for o in out or []:
        W = o['shape'][1]
        c = o['cell']
        rows.append([(o['lip'] % W) * c, (o['lip'] // W) * c, (o['foot'] % W) * c, (o['foot'] // W) * c,
                     o['h'], o['P'], o['B'], o.get('r', 0.0), o.get('now_y', 0.0) - o.get('tc_y', 0.0)])
    return np.array(rows, np.float64).reshape(-1, 9)


def _main_donor(recv, Q):
    """Each cell's upstream neighbour carrying the most water (-1: none)."""
    n = recv.size
    idx = np.nonzero(recv != np.arange(n))[0]
    idx = idx[recv[idx] >= 0]
    o = np.lexsort((Q[idx], recv[idx]))
    rs = recv[idx][o]
    last = np.ones(rs.size, bool)
    last[:-1] = rs[1:] != rs[:-1]
    don = np.full(n, -1, np.int64)
    don[rs[last]] = idx[o][last]
    return don


def lips_find(z, recv, dist_m, Q, fixed, falls, lc, qmin, s=None, g=None):
    """The falls standing on the grid (`lips`): the lips kept from the steps
    before (while the drop below them stays over half of hminMeters) and new
    ones where a channel link drops more than hminMeters, steeper than
    minSlopeDeg, onto land. falls: {lip cell: state}, updated in place.
    The pool is held open by its jet (`poolKeepsOpen`; s, g given): what
    raised a standing fall's foot since its last step (its walls' rockfall,
    creep, the stream's load) is in the pool, not on its floor: it lies there
    as blocks (B), for the jet to grind before it can deepen the pool, and
    leaves as fines (the fall's '_pend', put into the load by lips_step)."""
    n = z.size
    j = recv
    ok = (j >= 0) & (j != np.arange(n))
    jj = np.where(ok, j, 0)
    if s is not None and lc.get('poolKeepsOpen'):
        for i in falls:
            f = falls[i]
            fe = f.get('_fe', -1)
            if fe >= 0 and fe == int(jj[i]) and not fixed[fe]:
                d = min(z[fe] - f['_zfe'], s[fe])
                if d > 0:
                    gd = g[fe] * d / s[fe]
                    s[fe] -= d
                    g[fe] -= gd
                    z[fe] -= d
                    f['B'] += d * dist_m[i]
                    f['_pend'] = (fe, d, gd)
    drop = np.where(ok, z - z[jj], 0.0)
    # a fall stands on rock: a step in loose ground (a rockfall's dam, a fan's front) is a rapid
    lm = lc.get('lipLooseMeters')
    loose = (s > lm) if (s is not None and lm is not None) else np.zeros(n, bool)
    for i in list(falls):
        if drop[i] < lc['hminMeters'] / 2 or fixed[jj[i]] or Q[i] < qmin or loose[i]:
            if '_pend' in falls[i]:
                fe, d, gd = falls[i].pop('_pend')   # (no fall, no pool: it lies where it fell)
                s[fe] += d
                g[fe] += gd
            if LIPS_DEATHS is not None:
                c_ = 'find:' + ('fixed' if fixed[jj[i]] else 'Q' if Q[i] < qmin else 'buried' if loose[i] else 'low' if drop[i] > 0 else 'reversed')
                _death(c_)
                LIPS_DEATHS.setdefault('_rows', []).append((c_, float(Q[i]), falls[i].get('_q', -1.0), float(drop[i]), falls[i].get('_h', -1.0), falls[i]['col'], int(jj[i]) == falls[i].get('_j', -2), float(z[i]), falls[i].get('_z', np.nan), float(z[jj[i]]), i == falls[i].get('_i', -1), falls[i]['born'], float(z[i]) - falls[i].get('_ze', np.nan), (float(z[falls[i]['_fe']]) - falls[i]['_zfe']) if '_fe' in falls[i] else np.nan, int(jj[i]) == falls[i].get('_fe', -9), i == falls[i].get('_ie', -9)))
            del falls[i]
    busy = set()
    for i in falls:
        if LIPS_DEATHS is not None:
            falls[i].update(_q=float(Q[i]), _h=float(drop[i]), _j=int(jj[i]), _z=float(z[i]), _i=i)
        busy.update((i, int(jj[i])))
    new = np.nonzero(ok & ~fixed & ~fixed[jj] & ~loose & (Q >= qmin) & (drop >= lc['hminMeters'])
                     & (drop >= np.tan(np.radians(lc['minSlopeDeg'])) * np.maximum(dist_m, 1e-9)))[0]
    old = set(falls)
    for i in new[np.argsort(-z[new], kind='stable')]:   # the highest first: a fall's pool can't hold another's lip
        i = int(i)
        if i in busy or int(jj[i]) in busy:
            continue
        falls[i] = {'P': 0.0, 'B': 0.0, 'r': 0.0, 'born': -1, 'col': 0}
        busy.update((i, int(jj[i])))
        if LIPS_BIRTHS is not None:
            LIPS_BIRTHS.append(_birth_class(i, z, recv, Q, old))
    return falls


LIPS_BIRTHS = None   # (labs: each new fall's place: (class, cells to the fall below, drop, Q))
LIPS_DEATHS = None   # (labs: {cause: count})


def _death(k):
    LIPS_DEATHS[k] = LIPS_DEATHS.get(k, 0) + 1


def _birth_class(i, z, recv, Q, old):
    """(labs) Where a new fall is born, from its lip down its stream: 'above'
    a standing fall within 20 cells down its stream (a step in that fall's
    gorge or a side stream falling into it), 'far' if one stands further
    down, else 'free' (no standing fall below it)."""
    k = i
    for n in range(1, 400):
        j = int(recv[k])
        if j < 0 or j == k:
            break
        if j in old:
            return ('above' if n <= 20 else 'far', n, float(z[i] - z[int(recv[i])]), float(Q[i]))
        k = j
    return ('free', -1, float(z[i] - z[int(recv[i])]), float(Q[i]))


def lips_step(b, s, g, recv, dist_m, Q, krel, fixed, falls, t, lc, cell, ef, eg, qmin):
    """Falls as objects on the grid (`lips`; the waterfalls lab's lips; Lamb
    et al. 2007, Lamb & Dietrich 2009): a fall is a lip cell over the cell
    its water lands in, its height the drop between them. Stream power
    leaves the lip alone (the caller zeroes its rate): a fall retreats by
    its plunge pool, not by wearing its lip. The jet's work W = q h (q the
    discharge per metre of channel width, the width widthPerSqrtCms x
    sqrt(Q m3/s), the floods' Williams width) first wears the blocks lying
    in the pool (blockWear x poolScour x W), then deepens the pool at
    poolScour x k(rock) x W. When the pool is a block (blockMeters) deep the
    face over it is undermined and falls: the face steps back blockMeters,
    the rubble fills the pool and the rest lies in it as blocks. When the
    face has stepped back a whole cell, the lip cell drops to its pool's
    floor (the rock leaves as blocks and gravel, carried down by the
    deposit pass) and the lip is the next cell up the main stream. The
    pool's depth is sub-cell: it lives on the fall (P), not on the grid,
    for the volume to carve. Substeps of subYears over kyrPerStep. -> (n
    collapses, cells retreated)."""
    z = b + s
    don = _main_donor(recv, Q)
    yrs = lc['kyrPerStep'] * 1000.0
    nsub = max(1, int(np.ceil(yrs / lc['subYears'])))
    dt = yrs / nsub
    blk, kp, kb = lc['blockMeters'], lc['poolScour'], lc['blockWear']
    ro = lc['runoffMetersPerYear']
    ncol = nmove = 0
    out = {}
    th = lc.get('threshold') or {}
    th = th if th.get('enabled') else None
    if th:
        th_D, th_F, th_smin = th['blockMeters'], th['floodRatio'], th.get('minSlope', 0.01)
    # where each fall's foot is now: a fall that moves up its stream within the step leaves its new foot
    # (the cell it just dropped) here, so a fall below that climbs to it meets it where it is
    feet = {int(recv[i]): i for i in falls}
    foot_of = {i: int(recv[i]) for i in falls}
    for i0 in sorted(falls, key=lambda i: -z[i]):
        f = falls[i0]
        if f['born'] < 0:
            f['born'] = t
            f['tc_y'] = t * yrs                        # (the face's age runs from its last fall: the spray's time)
        f['now_y'] = (t + 1) * yrs
        if '_pend' in f:
            fe_, d_, _ = f.pop('_pend')
            ef[fe_] += d_                         # (what fell into the pool leaves, ground to fines)
        i = i0
        alive = True
        for sub in range(nsub):
            j = int(recv[i])
            h = z[i] - z[j]
            if h < lc['hminMeters'] / 2 or fixed[j]:
                if LIPS_DEATHS is not None:
                    _death('step:' + ('fixed' if fixed[j] else 'low-moved' if i != i0 else 'low'))
                alive = False
                break
            qc = ro * Q[i] / 3.156e7                   # m3/s, the mean
            w = max(lc['widthPerSqrtCms'] * np.sqrt(qc), lc['minWidth'])
            W = ro * Q[i] / w * h                      # m2/yr x m
            if th:
                # the threshold: the flood must carry the pool's blocks away down the gorge (Lamb et al. 2007: a
                # fall whose stream cannot clear its boulders stands). Bathurst's (1987) critical unit discharge
                # for blocks of D on the outlet's slope, against the flood's (floodRatio x the mean, same width)
                j2 = int(recv[j])
                So = max((z[j] - z[j2]) / max(dist_m[j], 1e-9), th_smin) if j2 >= 0 and j2 != j else th_smin
                if th_F * qc / w < 0.15 * 3.132 * th_D ** 1.5 * So ** -1.12:
                    f['held'] = f.get('held', 0) + 1
                    continue
            if f['B'] > 0:
                f['B'] = max(f['B'] - kp * kb * W * dt * blk, 0.0)
            else:
                f['P'] += kp * krel[j] * W * dt
            if f['P'] >= blk:
                # the face is undermined and falls
                ncol += 1
                f['col'] += 1
                f['tc_y'] = t * yrs + (sub + 1) * dt
                f['r'] += blk
                f['B'] += max(h * blk - f['P'] * blk, 0.0)
                f['P'] = 0.0
                if f['r'] >= dist_m[i]:
                    # the lip has stepped back a cell: it drops to the pool's floor
                    k = int(don[i])
                    floor = z[j] + 1e-3 * dist_m[i]
                    lr = max(b[i] - floor, 0.0)
                    # (the face's rock is the pool's blocks, B: the jet grinds them before they leave, as fines)
                    ef[i] += s[i] - g[i] + lr
                    eg[i] += g[i]
                    b[i] -= lr
                    s[i] = g[i] = 0.0
                    z[i] = b[i]
                    nmove += 1
                    f['r'] -= dist_m[i]
                    if k < 0 or fixed[k] or Q[k] < qmin:
                        if LIPS_DEATHS is not None:
                            _death('moved:' + ('none' if k < 0 else 'fixed' if fixed[k] else 'Q'))
                        alive = False
                        break
                    if feet.get(foot_of[i0]) == i0:
                        del feet[foot_of[i0]]
                    feet[i] = i0
                    foot_of[i0] = i
                    if k in feet and feet[k] != i0:
                        # it has climbed into the pool of the fall above: the pool's cell drops to this floor
                        # too, and the two are one fall (the drops add: Hi'ilawe)
                        lr = max(b[k] - floor, 0.0)
                        ef[k] += s[k] + lr
                        b[k] -= lr
                        s[k] = g[k] = 0.0
                        z[k] = b[k]
                        if LIPS_DEATHS is not None:
                            _death('merged')
                        alive = False
                        break
                    i = k
        if not alive and feet.get(foot_of[i0]) == i0:
            del feet[foot_of[i0]]   # (a fall that died or joined the one above has no pool to climb into)
        if alive and i not in out:
            # (the foot as the step leaves it: what raises it before the next step fell into the pool)
            f['_fe'] = int(recv[i])
            f['_zfe'] = float(z[f['_fe']])
            if LIPS_DEATHS is not None:
                f['_ze'] = float(z[i]); f['_ie'] = i
            out[i] = f
    # a fall that has climbed into the pool of the one above is part of it now
    pools = {int(recv[i]) for i in out}
    if LIPS_DEATHS is not None:
        for i in out:
            if i in pools:
                _death('in-pool')
    out = {i: f for i, f in out.items() if i not in pools}
    falls.clear()
    falls.update(out)
    return ncol, nmove


def storm_ridges(b, s, g, sea, E, vy, vx, L, cell, t, wc, kyr_per_step):
    """Storm waves on the event clock (`stormWaves`): the step's waves as
    bins of the annual maximum (a Gumbel law, mode modeMeters, scale
    scaleMeters: Hawai'i's winter swell), from exceedance 0.5 a year down
    to once in the step, then the step's own largest (its quantile a hash
    of the step: one world, no randomness), each throwing blocks to its
    run-up (Nott 2003: blocks off a platform above ~hmove; the storms lab's
    law, blockM3 a metre of shore per metre of wave a year). Real: boulder
    ridges +3-6 m on Pacific basalt and atoll coasts; cliff-top storm
    deposits on the exposed Atlantic (Aran Islands, Cox et al. 2012).
    Returns [plucked from rock, thrown, left at cliff feet] m3."""
    years = kyr_per_step * 1000.0
    nb = wc['bins']
    e = np.logspace(np.log10(0.5), np.log10(1.0 / years), nb + 1)
    pm = np.sqrt(e[:-1] * e[1:])
    w = e[:-1] - e[1:]
    gum = lambda p: wc['modeMeters'] - wc['scaleMeters'] * np.log(-np.log(1.0 - p))
    u = min(max((float(geology.hash01_at(int(t), 13, 4713)) + 1) / 2, 1e-9), 1 - 1e-9)
    hmax = wc['modeMeters'] - wc['scaleMeters'] * np.log(-np.log(u) / years)   # the step's block maximum
    # (no wave past what the ocean has shown: the largest significant wave heights measured, ~19 m)
    hs = np.minimum(np.append(gum(pm), hmax), wc['maxWaveMeters'])
    vol = np.append(years * w * wc['blockM3'], wc['blockM3'])
    out = np.zeros(3)
    _ridge_kernel(b, s, g, sea, E.astype(np.float64), vy.astype(np.float64), vx.astype(np.float64), float(L), float(cell),
                  hs.astype(np.float64), vol.astype(np.float64), float(wc['runup']), float(wc['moveMeters']),
                  float(wc['fullExposure']), int(round(wc['reachMeters'] / cell)), out)
    return out, float(hmax)

def storm_event(t, X, Z, P_mm, land, cell, ec, stm):
    """The step's great storm (`events`: the event clock). Each step's
    largest rain day, a fixed function of the step (a hash: no random
    numbers): its centre somewhere over the land, its peak the largest day
    of the step's span (kyrPerStep x wetDays days of the local storm law: a
    block maximum, its quantile from the hash), falling off over
    footprintMeters (a storm cell or a hurricane's rain band: Kaua'i's April
    2018 storm, ~1.3 m in 24 h over the north shore, hundreds of slides);
    elsewhere an ordinary year's largest day. Returns (mm that day per cell,
    centre (x, z) m)."""
    from scipy.special import gamma
    k, wd = stm['stormShape'], stm['wetDays']
    s = np.maximum(P_mm, 0) / wd / gamma(1 + 1 / k)
    ys, xs = np.nonzero(land)
    if ys.size == 0:
        return np.zeros_like(X), (0.0, 0.0)
    pick = int((geology.hash01_at(int(t), 7, 4711) + 1) / 2 * ys.size) % ys.size
    cx, cz = X[ys[pick], xs[pick]], Z[ys[pick], xs[pick]]
    u = min(max((float(geology.hash01_at(int(t), 11, 4712)) + 1) / 2, 1e-6), 1 - 1e-6)
    n_days = wd * stm['kyrPerStep'] * 1000.0
    p_max = -np.log(u) / n_days                        # the block maximum's daily exceedance
    # (the storm law's tail can't run past what the air can hold: the probable maximum precipitation;
    # the world's 24-h record is 1825 mm, Foc-Foc, Reunion, 1966)
    d_max = np.minimum(s * (-np.log(p_max)) ** (1 / k), ec['pmpMm'])
    d_typ = np.minimum(s * np.log(wd) ** (1 / k), ec['pmpMm'])   # an ordinary year's largest day
    wgt = np.exp(-((X - cx) ** 2 + (Z - cz) ** 2) / (2 * (ec['footprintMeters'] / 2) ** 2))
    return d_typ + (d_max - d_typ) * wgt, (float(cx), float(cz))


def infiltration_capacity(age_kyr, climate, ic):
    """The ground's infiltration capacity, mm a wet day. Fresh lava drinks
    nearly anything (clinker, cooling joints, tubes: Hawai'i's young flows
    carry no streams; Kona, Mauna Loa); weathering fills its pores with clay
    (Lohse & Dietrich 2005 on the Hawaiian chronosequence: water drains
    straight down in young soils, runs sideways and over the ground in the
    4 Myr Kaua'i ones; Jefferson et al. on the Oregon Cascades: young lava
    spring-fed, the older range densely channelled). The clogging runs on
    the weathering clock (`climate`: fast where wet and warm, as erode's
    weathering) since lava last covered the ground: capacity decays from
    freshMmPerDay toward oldMmPerDay over clogKyr at climate 1."""
    W = np.maximum(age_kyr, 0.0) * climate
    return ic['oldMmPerDay'] + (ic['freshMmPerDay'] - ic['oldMmPerDay']) * np.exp(-W / ic['clogKyr'])


def overland_share(rain, age_kyr, climate, ic, parts=None):
    """The share of the year's rain that runs off over the ground: storms,
    not the mean (`infiltration`). Rain on wet days (wetDays a year) is a
    stretched exponential in depth d (Weibull, shape stormShape < 1: heavy
    tails, the 100-year day many times the mean), scaled to the year's rain
    in mm (the ecology's climate: rainBaseMm + relative rain x
    rainOrographicMm). What the ground can't drink in a day runs off: the
    expected excess E[(d - C)+] over the mean is exactly the regularised
    upper incomplete gamma Q(1/k, (C/s)^k). No random numbers: the whole
    distribution, every step. The water that soaks in leaves the channels
    (to the water table and the sea; baseflow below the floods' work)."""
    from scipy.special import gammaincc, gamma
    k = ic['stormShape']
    P = ic['rainBaseMm'] + np.maximum(rain, 0) * ic['rainOrographicMm']
    C = infiltration_capacity(age_kyr, climate, ic)
    if parts is None or len(parts) == 1:
        s = np.maximum(P / ic['wetDays'], 1e-6) / gamma(1 + 1 / k)
        return gammaincc(1 / k, (C / s) ** k)
    # by weather system (`rainWinds`): each brings its share of the year's rain on its own wet days (a Kona low's
    # few days a winter are far heavier than a trade shower: more of it runs off), the excess summed
    out = np.zeros_like(P)
    tot = np.maximum(sum(np.maximum(p, 0) for p, _ in parts), 1e-9)
    for p, wd in parts:
        Pi = P * np.maximum(p, 0) / tot
        si = np.maximum(Pi / (wd or ic['wetDays']), 1e-6) / gamma(1 + 1 / k)
        out += Pi * gammaincc(1 / k, (C / si) ** k)
    return out / np.maximum(P, 1e-9)


def flood_factor(h, recv, dist_m, accum, P_mm, C_mm, phi, Qb_cms, stm, fc, m, cell, parts=None, accum_many=None):
    """Floods do the cutting (`floods`): the year's water as days, not its
    mean. Each wet day's storm is one quantile of the storm law (the same
    quantile over a whole basin: a storm covers it), its excess over each
    cell's capacity gathered down the drainage as that day's discharge, plus
    the springs' steady baseflow; dry days carry the baseflow alone. A day
    cuts only where its unit stream power (rho g Q S / w, w from the mean
    flow's width) passes the bed's threshold (Lague et al. 2005, DiBiase &
    Whipple 2011: thresholds make rare floods the whole work and baseflow
    none): its erosion goes as Q^m (1 - omega_c / omega)+. Returns the
    factor on the incision coefficient (rock, loose) against the mean flow's
    Q^m: 1 where the mean flow would do the same work. Deterministic: a fixed
    set of exceedance bins (bodyExceedance down to tailExceedance a wet
    day: 1e-5 is a ~500-year day on 200 wet days)."""
    from scipy.special import gamma
    k, wd = stm['stormShape'], stm['wetDays']
    # by weather system (`rainWinds`; parts = rainfall_parts): each brings its share of the year's rain on its own
    # wet days (a Kona low's few days are far heavier than the trades' showers), a class of days of its own
    systems = [(np.maximum(P_mm, 0), wd)]
    if parts is not None and len(parts) > 1:
        tot = np.maximum(sum(np.maximum(p, 0) for p, _ in parts), 1e-9)
        systems = [(np.maximum(P_mm, 0) * np.maximum(p, 0) / tot, w_ or wd) for p, w_ in parts]
    C = np.broadcast_to(C_mm, h.shape).ravel()
    hf = h.ravel()
    S = np.where(recv >= 0, np.maximum(hf - hf[np.maximum(recv, 0)], 0) / np.maximum(dist_m, 1e-9), 0.0)
    Qb = Qb_cms.ravel() if Qb_cms is not None else np.zeros_like(hf)
    # the mean flow (exact: the storm law's runoff share) sets the channel's width
    mean = accum((phi * P_mm / 1000 * cell * cell).ravel()) / (365 * 86400) + Qb
    wdt = np.maximum(fc['widthPerSqrtCms'] * np.sqrt(mean), fc['minWidth'])
    rg = 1000 * 9.81 * S / wdt
    oc = (fc['rockOmega'], fc['looseOmega'])

    def work(Q):
        om = rg * Q
        Qm = Q ** m
        return [Qm * np.clip(1 - c / np.maximum(om, 1e-12), 0, 1) if c > 0 else Qm for c in oc]
    e = np.concatenate([[1.0], np.logspace(np.log10(fc['bodyExceedance']), np.log10(fc['tailExceedance']), fc['bins'] - 1), [0.0]])
    fws = [w_ / 365.0 for _, w_ in systems]
    if sum(fws) > 1:
        fws = [f / sum(fws) for f in fws]
    num = [(1 - sum(fws)) * x for x in work(Qb)]
    # accum_many (hydro.accumulate_spread_many): every day of every system gathered in one pass down the drainage
    # (the same numbers as one accum() a day; the days are added up in the same order)
    days = []
    for (Pi, wi), fw in zip(systems, fws):
        s = (Pi / wi / gamma(1 + 1 / k)).ravel()
        for j in range(len(e) - 1):
            p = np.sqrt(e[j] * e[j + 1]) if e[j + 1] > 0 else e[j] / 2
            d = s * (-np.log(p)) ** (1 / k)
            x = np.maximum(d - C, 0)
            if not x.any():
                continue
            if accum_many is not None:
                days.append((fw * (e[j] - e[j + 1]), x / 1000 * cell * cell))
                continue
            Qd = accum(x / 1000 * cell * cell) / 86400 + Qb
            for n_, wk in zip(num, work(Qd)):
                n_ += fw * (e[j] - e[j + 1]) * wk
    if days:
        A = accum_many(np.stack([x for _, x in days], axis=1))
        for b, (wt, _) in enumerate(days):
            Qd = A[:, b] / 86400 + Qb
            for n_, wk in zip(num, work(Qd)):
                n_ += wt * wk
    ref = np.maximum(mean, 1e-12) ** m
    return num[0] / ref, num[1] / ref, mean


@njit(cache=True)
def _walls(b, s, g, order, recv, dist_m, Q, wet, fixed, q_river, min_h, min_slope, max_run, retreat, debris_m, coarse, runout, foot_h, floor_s):
    """Valley walls and heads stepping back (`walls`; see walls_step). -> (cells that shed, m of ground shed summed)."""
    n = b.size
    z = b + s
    base = np.empty(n)
    run = np.empty(n)
    foot = np.empty(n, np.int64)
    for t in range(order.shape[0]):                 # (the sea up: a cell's receiver comes first)
        i = order[t]
        r = recv[i]
        if r < 0 or fixed[i]:
            base[i] = z[i]; run[i] = 0.0; foot[i] = -1
        elif Q[i] >= q_river:
            base[i] = z[i]; run[i] = 0.0; foot[i] = i
        else:
            base[i] = base[r]; run[i] = run[r] + dist_m[i]; foot[i] = foot[r]
    give = np.zeros(n)
    give_g = np.zeros(n)
    nc = 0
    tot = 0.0
    for i in range(n):
        k = foot[i]
        r = recv[i]
        if k < 0 or k == i or r < 0 or fixed[i]:
            continue
        H = z[i] - base[i]
        if s[k] > debris_m:
            continue                                # (the last fall's rubble still lies at the foot: the wall is buttressed)
        if foot_h > 0.0:
            # the wall's foot alone (`footMeters`): the cell that stands over the valley floor (its receiver within
            # foot_h of the river's level) is undercut toward the floor's level; the wall above it is left to steepen
            # and fall by the rock's own rule. A wall goes back parallel to itself and the floor widens flat, where
            # shedding from every wall cell at once (walls1) laid the walls back (24 deg from 29) and filled the floors.
            if z[r] - base[i] > foot_h or H < min_h:
                continue
            F = z[i] - (z[r] + floor_s * dist_m[i])
        else:
            if H < min_h or run[i] > max_run or H < min_slope * run[i]:
                continue
            F = z[i] - z[r]
        if F <= 0.0:
            continue
        d = F * min(retreat * wet[i] / dist_m[i], 1.0)
        ds = min(s[i], d)
        gs = g[i] * ds / s[i] if s[i] > 0 else 0.0
        s[i] -= ds
        g[i] -= gs
        lr = d - ds
        b[i] -= lr
        give[k] += d
        give_g[k] += gs + lr * coarse
        nc += 1
        tot += d
    for k in range(n):                              # the rubble on the valley floor, along the river below the foot
        if give[k] <= 0.0:
            continue
        m = 1
        j = k
        while m < runout and recv[j] >= 0 and not fixed[recv[j]]:
            j = recv[j]
            m += 1
        j = k
        for _ in range(m):
            s[j] += give[k] / m
            g[j] += give_g[k] / m
            if recv[j] < 0:
                break
            j = recv[j]
    return nc, tot


def walls_step(b, s, g, order, recv, dist_m, Q, rain, fixed, wc, cell):
    """Valley walls and heads stepping back, the river carrying the rubble away (`walls`; Justin 2026-12-13: valley-scale
    collapse, 'debris taken away by rivers, for larger valleys into the peaks'). Real valley walls in wet basalt stand at
    45-50 deg and go back parallel to themselves: soil avalanches strip the weathered skin every few centuries, the rock
    under it rots again (Wentworth 1943, the Ko'olau), blocks fall from the headwalls (Lamb et al. 2007, Kohala); the
    stream at the foot must carry the rubble off or it buttresses the wall. At the model's cells a 700 m wall is three
    cells at ~30 deg, under any angle a rock face fails at (align6: rockfallMetersPerKyr x100 changed nothing), so the
    face is read from the valley, not the cell: a cell is wall if it stands minHeightMeters above the river it drains to
    (the first channel of riverAreaKm2 down its path, within maxRunMeters) at more than minSlope overall. It goes back
    metersPerKyr x its rain (land mean 1) a kyr: it sheds its drop to its receiver x retreat / distance (loose first,
    then rock, coarseShare of the rock as blocks). The rubble lies on the river's bed over runoutCells below the foot;
    while more than debrisMeters of loose ground lies at the foot the walls above it stand (a small stream never clears
    it and its valley stays a slot; a river does, and its valley widens and its head climbs: the feedback). Heads are
    walls too: the ground above a river's first cell. -> (cells, m3 a cell-area shed)."""
    kyr = wc.get('kyrPerStep', 2.67) * wc.get('everySteps', 1)
    wet = np.clip(rain.ravel() / wc.get('rainRef', 1.0), 0.0, wc.get('wetMax', 2.0))
    return _walls(b, s, g, order, recv, dist_m, Q, wet, fixed, wc['riverAreaKm2'] * 1e6, wc['minHeightMeters'], wc['minSlope'],
                  wc['maxRunMeters'], wc['metersPerKyr'] * kyr, wc['debrisMeters'], wc['coarseShare'], max(1, int(round(wc['runoutMeters'] / cell))),
                  float(wc.get('footMeters') or 0.0), float(wc.get('floorSlope', 0.05)))


def heads_step(b, s, g, order, recv, dist_m, Q, seep, fixed, hd, cell, ef, eg, qch, width):
    """Valley heads eaten back by their springs (`heads`; spring sapping
    with the debris carried away: Dunne 1980, Howard 1988; Kohala's and
    Waipi'o's amphitheatre heads at the dike-held water, Kochel and Piper
    1986). A head is the highest cell of a channel (Q >= qch) where the
    water table comes out (seep, m3 a year per cell: the springs of the
    steady table, erode.water_table_springs): its main donor is no seeping
    channel cell. Its spring q is all the seepage draining to it (the
    seeping slopes above it too). The seepage rots and undermines the face
    above it, the face falls and the stream takes the rubble (loose ground
    first, the rock as blocks and fines: the deposit pass carries them).
    The face steps back v = metersPerKyr x (q / refCms)^exponent a kyr (q
    in m3/s; at most maxMetersPerKyr) up the main stream above the head:
    each cell it passes drops to the head's level plus floorSlope over the
    cell (the flat floor of an amphitheatre); cells already low are passed
    free; the walk stops at the divide, the sea or another head's channel.
    The walls around the head and the floor it left step back too, at
    sideShare x v (an amphitheatre widens as it grows: it eats the divides
    and takes its neighbours' upper courses).
    A deep valley draws the table down and takes its neighbours' water:
    the heads compete, and the winners grow (the missing hierarchy; uniform
    runoff alone gives regular spacing, Perron 2012). -> (heads, cells
    dropped, m3 a cell-area taken)."""
    z = b + s
    on = (seep > 0) & ~fixed
    ch = on & (Q >= qch)
    don = _main_donor(recv, Q)
    up = np.where(don >= 0, ch[np.maximum(don, 0)], False)
    heads = np.nonzero(ch & ~up)[0]
    qs = hydro.accumulate(order, recv, np.where(fixed, 0.0, seep))
    yrs = hd['kyrPerStep'] * 1000.0
    vmax = hd['maxMetersPerKyr'] / 1000.0
    fs, fmin, rg = hd['floorSlope'], hd['minFaceMeters'], hd['rockGravelShare']
    nd_ = 0
    vol = 0.0
    side = hd.get('sideShare', 0.0)
    qmin_head = hd.get('minCms') or 0.0
    n = z.size

    def take(k, r):
        ds = min(s[k], r)
        gs = g[k] * ds / s[k] if s[k] > 0 else 0.0
        ef[k] += ds - gs
        eg[k] += gs
        s[k] -= ds
        g[k] -= gs
        lr = r - ds
        if lr > 0:
            b[k] -= lr
            ef[k] += lr * (1 - rg)
            eg[k] += lr * rg
        z[k] -= r

    for i0 in heads:
        q = qs[i0] / 3.156e7
        if q < qmin_head:
            continue             # (a spring too small to carry its face's rubble away: the head stands)
        v = min(hd['metersPerKyr'] / 1000.0 * (q / hd['refCms']) ** hd['exponent'], vmax)
        d = v * yrs
        i = int(i0)
        path = [i]
        while d > 0:
            k = int(don[i])
            if k < 0 or fixed[k] or ch[k]:
                break            # (the divide, the sea, or another head's channel)
            step = dist_m[k]
            floor = z[i] + fs * step
            face = z[k] - floor
            if face <= fmin:
                i = k            # (already low: the floor the head left behind)
                path.append(k)
                continue
            r = face if d >= step else face * d / step
            d -= step
            take(k, r)
            vol += r
            path.append(k)
            if d < 0:
                break
            nd_ += 1
            i = k
        if side > 0:
            # the amphitheatre's walls: every neighbour of the head and of the floor it cut
            ds_ = side * v * yrs
            for c in path:
                cy, cx = divmod(c, width)
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if not (dy or dx):
                            continue
                        yy, xx = cy + dy, cx + dx
                        if yy < 0 or xx < 0 or xx >= width:
                            continue
                        k = yy * width + xx
                        if k >= n or fixed[k] or ch[k]:
                            continue
                        dd = cell * (1.4142 if dy and dx else 1.0)
                        face = z[k] - (z[c] + fs * dd)
                        if face <= fmin:
                            continue
                        r = face * min(1.0, ds_ / dd)
                        take(k, r)
                        vol += r
    wv = float(hd.get('wallMetersPerKyr') or 0.0)
    if wv > 0:
        vol += _walls_sap(b, s, g, z, ch, qs, fixed, hd, cell, ef, eg, width, wv)
    return heads.size, nd_, vol


def _walls_sap(b, s, g, z, ch, qs, fixed, hd, cell, ef, eg, width, wv):
    """The walls of a seeping valley stepping back at their foot
    (`heads.wallMetersPerKyr`): along the whole seeping channel, not only at
    its head, the wall beside the floor retreats v = wallMetersPerKyr x
    (q / refCms)^wallExponent a kyr (q the stream's spring water there; at
    most wallMaxMetersPerKyr), its rubble to the stream. Ground already down
    at the floor's level (within minFaceMeters over floorSlope) is floor and
    passes the retreat on to the wall behind it, wallRings cells out at most:
    the floor gets a width in metres that grows with time, whatever the cell
    (cell1: without this a valley is a slot at the rock's standing slope).
    -> m3 a cell-area taken."""
    H = z.size // width
    fs, fmin, rg = hd['floorSlope'], hd['minFaceMeters'], hd['rockGravelShare']
    q = qs / 3.156e7
    v = np.minimum(wv / 1000.0 * (np.maximum(q, 0.0) / hd['refCms']) ** float(hd.get('wallExponent', 0.5)),
                   float(hd.get('wallMaxMetersPerKyr', 5.0)) / 1000.0)
    F = ch & (q >= (hd.get('minCms') or 0.0))
    d = np.where(F, v * hd['kyrPerStep'] * 1000.0, 0.0).reshape(H, width)
    F = F.reshape(H, width).copy()
    z2 = z.reshape(H, width)
    free = ~(fixed | ch).reshape(H, width)
    done = np.zeros((H, width), bool)
    vol = 0.0
    acc = hd.get('_wallAcc')
    if acc is None or acc.size != z.size:
        acc = hd['_wallAcc'] = np.zeros(z.size)
    for _ in range(int(hd.get('wallRings', 6))):
        best = np.full((H, width), -np.inf)
        bd = np.zeros((H, width))      # (the retreat of the floor cell that takes this wall, m this step)
        bl = np.ones((H, width))       # (and the distance to it, m)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if not (dy or dx):
                    continue
                dd = cell * (1.4142 if dy and dx else 1.0)
                ys, yd = (slice(0, H - 1), slice(1, H)) if dy > 0 else ((slice(1, H), slice(0, H - 1)) if dy < 0 else (slice(None), slice(None)))
                xs, xd = (slice(0, width - 1), slice(1, width)) if dx > 0 else ((slice(1, width), slice(0, width - 1)) if dx < 0 else (slice(None), slice(None)))
                face = np.where(F[ys, xs], z2[yd, xd] - (z2[ys, xs] + fs * dd), -np.inf)
                m = face > best[yd, xd]
                best[yd, xd] = np.where(m, face, best[yd, xd])
                bd[yd, xd] = np.where(m, d[ys, xs], bd[yd, xd])
                bl[yd, xd] = np.where(m, dd, bl[yd, xd])
        cand = free & ~F & ~done & np.isfinite(best)
        low = cand & (best <= fmin)                              # (already floor: the retreat passes on)
        wall = cand & ~low & (bd > 0)
        if wall.any():
            k = np.nonzero(wall.ravel())[0]
            # the face crosses the cell in distance / retreat steps and the cell comes down in step with it
            # (acc: how far the face is into the cell), reaching the floor's level as the face leaves it:
            # the retreat in metres is the same whatever the cell
            dk, lk = bd.ravel()[k], bl.ravel()[k]
            r = best.ravel()[k] * np.minimum(1.0, dk / np.maximum(lk - acc[k], dk))
            acc[k] += dk
            ds = np.minimum(s[k], r)
            gs = np.where(s[k] > 0, g[k] * ds / np.maximum(s[k], 1e-12), 0.0)
            ef[k] += ds - gs
            eg[k] += gs
            s[k] -= ds
            g[k] -= gs
            lr = r - ds
            b[k] -= lr
            ef[k] += lr * (1 - rg)
            eg[k] += lr * rg
            z[k] -= r
            vol += float(r.sum())
            done |= wall
        if not low.any():
            break
        # the floor's new cells carry their floor's retreat on (the nearest floor cell's)
        dn = np.zeros((H, width))
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if not (dy or dx):
                    continue
                ys, yd = (slice(0, H - 1), slice(1, H)) if dy > 0 else ((slice(1, H), slice(0, H - 1)) if dy < 0 else (slice(None), slice(None)))
                xs, xd = (slice(0, width - 1), slice(1, width)) if dx > 0 else ((slice(1, width), slice(0, width - 1)) if dx < 0 else (slice(None), slice(None)))
                dn[yd, xd] = np.maximum(dn[yd, xd], np.where(F[ys, xs], d[ys, xs], 0.0))
        d = np.where(low, dn, d)
        F = F | low
        acc[low.ravel()] = 0.0
    if WALLS_LOG is not None:
        WALLS_LOG.append((int((ch & (q >= (hd.get('minCms') or 0.0))).sum()), int(F.sum()), vol))
    return vol


def water_table_springs(h, sea, chan, s, g, w, a, hs, P_mm, phi, Qfine, cell, gw, bc, eco_cl, dikes=None, order=None, recv=None, share=None):
    """The water table inside the run (`baseflow`): what soaks in (Budyko's
    surplus less the storms' runoff) recharges a steady Dupuit table
    (groundwater.solve) held by the sea; where it
    meets the ground the water comes out: springs (mostly valley floors and
    the coast: a bed gains water only where the table reaches it). Young permeable
    basalt carries it to the coast (the basal lens: Kona's shore springs);
    tight ground (saprolite, alluvium, dike compartments) holds it high and
    feeds the valleys cut into it (Kaua'i's and the Ko'olau's perennial
    streams). On bc['cellMeters'] cells; each coarse cell's spring water goes
    to its fine cell with the most flow (the channel). Returns the springs, m3
    a year per fine cell. With `groundwater.perched` on (and order, recv:
    the fine grid's drainage), the recharge first passes the perched layer
    (groundwater.perched): its springs go to the channels on the fine grid,
    and only what leaks down recharges the table."""
    import groundwater
    f = max(1, int(round(bc['cellMeters'] / cell)))
    cc = cell * f
    co = (lambda x: _coarsen(np.asarray(x, np.float64), f)) if f > 1 else (lambda x: np.asarray(x, np.float64))
    hc = co(h)
    seac = co(sea) > 0.5
    Pc, phic = co(P_mm), co(phi)
    T_ = eco_cl['seaLevelTemp'] - eco_cl['lapseRate'] * np.maximum(hc, 0) / 1000
    import ecology
    pet = ecology.potential_evaporation(T_, Pc, 1.0, eco_cl).astype(np.float64)
    wb = gw['budykoW']
    ph = pet / np.maximum(Pc, 1)
    aet = Pc * (1 + ph - (1 + ph ** wb) ** (1 / wb))
    R = np.maximum(Pc - aet - phic * Pc, 0) / 1000 * ~seac
    if share is not None:
        R = share * np.maximum(Pc - aet, 0) / 1000 * ~seac   # (a share of the surplus soaks in: `heads` without infiltration)
    pc = gw.get('perched') if (gw.get('perched') or {}).get('enabled') and order is not None else None
    perch_springs = None
    if pc is not None:
        # on the fine grid: the perched water follows the surface's drainage
        Tf = eco_cl['seaLevelTemp'] - eco_cl['lapseRate'] * np.maximum(h, 0) / 1000
        Pf = np.asarray(P_mm, np.float64) * np.ones(h.shape)
        petf = ecology.potential_evaporation(Tf, Pf, 1.0, eco_cl).astype(np.float64)
        phf = petf / np.maximum(Pf, 1)
        aetf = Pf * (1 + phf - (1 + phf ** wb) ** (1 / wb))
        Rf = np.maximum(Pf - aetf - np.asarray(phi) * Pf, 0) / 1000 * ~np.asarray(sea, bool)
        Rd, perch_springs, _ = groundwater.perched(Rf, w, np.asarray(chan, bool), order, recv, cell, pc, h)
        R = co(Rd) * ~seac
    if bc.get('looseInTable', True):
        T = groundwater.transmissivity(co(s), co(g), co(w), co(hs), gw, co(a), co(dikes) if dikes is not None else None)
    else:
        # the loose ground on top stands above the table where the table is held deep (`heads`): a
        # metre of gravel (30 km a year) would otherwise drain the dike compartments' water
        z0 = np.zeros_like(hc)
        T = groundwater.transmissivity(z0, z0, co(w), co(hs), gw, z0, co(dikes) if dikes is not None else None)
    # held by the sea alone: a bed gains water only where the table reaches it, so the ground is the
    # seepage face (solve: held at the ground where it would stand above it); a channel above the
    # table is not a source (it would loses water to it: not modelled, its water stays in the river)
    level = np.zeros_like(hc)   # (the sea's level: the caller passes h relative to it)
    # land at or below the sea (a coarse coast cell less than half sea, a hollow) holds the table at the
    # sea's level as the sea does: held at its own ground below the sea, the sea would pour into it as a
    # 'spring' (2026-12-08: the floods lab's springs were 7x the recharge, all from such cells)
    heldc = seac | (hc <= 0)
    R = np.where(heldc, 0.0, R)
    H, out, q = groundwater.solve(hc, T, R, heldc, level, cc, gw['iterations'], log=lambda *a_: None, full=True)
    vol = np.where(~seac, out, 0.0) * cc * cc
    if f == 1:
        return vol if perch_springs is None else vol + perch_springs
    Hf, Wf = h.shape
    ph_, pw_ = (-Hf) % f, (-Wf) % f
    Qp = np.pad(Qfine.reshape(h.shape), ((0, ph_), (0, pw_)), constant_values=-1.0)
    blk = Qp.reshape(Qp.shape[0] // f, f, Qp.shape[1] // f, f).transpose(0, 2, 1, 3).reshape(Qp.shape[0] // f, Qp.shape[1] // f, f * f)
    am = blk.argmax(2)
    I, J = np.mgrid[0:vol.shape[0], 0:vol.shape[1]]
    rr, cc_ = I * f + am // f, J * f + am % f
    res = np.zeros(Qp.shape)
    np.add.at(res, (rr.ravel(), cc_.ravel()), vol.ravel())
    res = res[:Hf, :Wf]
    return res if perch_springs is None else res + perch_springs


def flank_collapse(b, s, g, sa, a, w, sea, L, cell, fc, t=0, rift=None):
    """A flank collapse (`flankCollapse`), in place: a sector of the volcano
    slides into the sea in one event (Nuuanu and Wailau on Oahu and Molokai,
    El Golfo on El Hierro: tens to hundreds of km3), leaving an amphitheatre
    headwall that the waves then keep steep: the giant sea cliffs. A deep
    slab (depthMeters) on the plane from each point down to the sea (the
    ground smoothed over smoothMeters; its slope the drop to sea level over
    the distance to the sea) is stable while
      FS = (c / (rho g H) + cos^2 t (1 - poreRatio) tan(frictionDeg)) / (sin t cos t)
    stays above 1 (H no more than reliefShare of the relief above the sea). The worst connected area below 1 (at least minAreaKm2)
    fails, together with the ground downslope of it to the sea at its width;
    a spoon-shaped slip surface, deepest (depthShare of the sector's size)
    in its middle, takes the loose material and rock above it; the debris
    runs out past the map (real debris avalanches run 50-200 km). The slip
    surface daylights offshore (the sector is open to the sea, no rim at the
    coast). Ground that failed can't fail again for recurrenceSteps: a
    collapse needs a trigger (a dike intrusion, a great earthquake) and it
    unloads the flank; real flanks fail every few hundred thousand years.
    rift (0..1, optional): dikes being injected near each point now (the
    construction's active rifts); the pore ratio rises toward riftPoreRatio
    there: intrusions pressurize and push the flank beside a busy rift, the
    trigger of the real giant collapses (Hilina, Nuuanu, El Golfo), which
    the mean slope to the sea alone never fails on a realistic shield.
    -> (km3 removed, sector km2, FS min) or None; for a slump (below) the first is minus its largest drop, m."""
    from scipy import ndimage as nd
    h = b + s
    sm = nd.gaussian_filter(h, fc['smoothMeters'] / cell / 2)
    dsea = nd.distance_transform_edt(~sea) * cell
    land = ~sea
    th = np.arctan(np.maximum(sm - L, 0.0) / np.maximum(dsea, cell))
    # the slab can be no deeper than a share of the relief above the sea (a coastal hill
    # 300 m from the sea is steep, but no deep slide fits under it: its cohesion holds)
    H = np.clip(fc['reliefShare'] * (sm - L), 1.0, fc['depthMeters'])
    tf = np.tan(np.radians(fc['frictionDeg']))
    c = fc['cohesionMPa'] * 1e6 / (2500.0 * 9.81 * H)
    with np.errstate(divide='ignore', invalid='ignore'):
        pr = fc['poreRatio']
        if rift is not None and fc.get('riftPoreRatio', pr) > pr:
            pr = pr + (fc['riftPoreRatio'] - pr) * rift
        FS = np.where(th > 1e-3, (c + np.cos(th) ** 2 * (1 - pr) * tf) / (np.sin(th) * np.cos(th)), np.inf)
    bad = land & (FS < 1.0)
    if FS_LOG is not None and land.any():
        fy_, fx_ = np.unravel_index(np.argmin(np.where(land, FS, np.inf)), FS.shape)
        FS_LOG.append((t + 1, float(FS[fy_, fx_]), fx_ * cell / 1000, fy_ * cell / 1000, float(rift[fy_, fx_]) if rift is not None else 0.0,
                       float(np.degrees(th[fy_, fx_])), float(bad.sum() * cell * cell / 1e6), float(rift.max()) if rift is not None else 0.0))
    Y, Xg = np.mgrid[0:h.shape[0], 0:h.shape[1]]
    for t0_, cy, cx, r, *fp in _COLLAPSES:
        if t - t0_ < fc['recurrenceSteps']:
            if fc.get('recurrenceFootprint') and fp and fp[0].shape == bad.shape:
                bad &= ~fp[0]   # (the ground that slid, not a disc round its middle: a disc's edge is the next headwall's, a compass arc)
            else:
                bad &= np.hypot(Y * cell - cy, Xg * cell - cx) > r
    lab, n = nd.label(bad)
    if n == 0:
        return None
    excess = nd.sum(np.where(bad, 1.0 - FS, 0.0), lab, np.arange(1, n + 1)) * cell * cell
    area = nd.sum(bad, lab, np.arange(1, n + 1)) * cell * cell
    ok = area >= fc['minAreaKm2'] * 1e6
    if not ok.any():
        return None
    k = int(np.argmax(np.where(ok, excess, -1.0))) + 1
    src = lab == k
    # one flank slides one way: of the area, the part facing the sea the same way as
    # its weakest point (within 60 degrees; an area across a ridge would fall to both
    # coasts at once), and of that the piece joined to the weakest point
    gy, gx = np.gradient(dsea)
    nrm = np.maximum(np.hypot(gy, gx), 1e-9)
    ky, kx = np.unravel_index(np.argmin(np.where(src, FS, np.inf)), FS.shape)
    facing = (gy * gy[ky, kx] + gx * gx[ky, kx]) / (nrm * nrm[ky, kx]) >= 0.5
    sl_, _ = nd.label(src & facing)
    src = sl_ == sl_[ky, kx]
    if src.sum() * cell * cell < fc['minAreaKm2'] * 1e6:
        return None
    # downslope of it to the sea: the descent of the smoothed ground (to the
    # nearest sea, by the distance field's gradient), widened to its width
    width = np.sqrt(src.sum()) * cell
    path = src.copy()
    ys, xs = np.nonzero(src)
    for y, x in zip(ys[::max(1, len(ys) // 400)], xs[::max(1, len(xs) // 400)]):
        fy, fx = float(y), float(x)
        for _ in range(int(4 * dsea.max() / cell) + 2):
            iy, ix = int(round(fy)), int(round(fx))
            if not (0 <= iy < h.shape[0] and 0 <= ix < h.shape[1]) or sea[iy, ix]:
                break
            path[iy, ix] = True
            ny, nx = -gy[iy, ix], -gx[iy, ix]
            nn = np.hypot(ny, nx)
            if nn < 1e-9:
                break
            fy, fx = fy + ny / nn, fx + nx / nn
    sector = nd.distance_transform_edt(~path) * cell <= width / 2
    if fc.get('headFromSource'):
        # the widening is for the run to the sea; above, the scar ends where the failing ground does
        # (no farther from the sea than its own upper edge), not in the half-circle the widening draws
        sector = src | (sector & (dsea <= float(dsea[src].max())))
    # the slip surface: an amphitheatre. It cuts deepest under the upper flank (the
    # headwall's foot: Nuuanu's Ko'olau Pali, ~1 km), shallower toward the old coast
    # (toeShare of the depth there; it runs on out under the sea), and the ground beside it
    # stands as walls: the depth rises from zero at the rim on land to full over wallMeters
    # (open to the sea: no rim at the coast)
    din = nd.distance_transform_edt(sector | sea) * cell
    depth = fc['depthShare'] * np.sqrt(sector.sum()) * cell
    hs_ = np.where(sector, sm, np.nan)
    lo_, hi_ = L, max(float(np.nanmax(hs_)), L + 1.0)
    up_ = np.clip((sm - lo_) / (hi_ - lo_), 0, 1)
    # a slump (`flankCollapse.slump`): a flank only just past failing does not run away. It slips until
    # it is stable again and stops (Kilauea's Hilina slump, Kohala's Pololu, Kaua'i's Makaweli block):
    # the head drop that brings the plane's slope back to FS = 1 is (1 - FS) of the relief; where that is
    # no more than maxDropMeters the sector goes down as a block, most at its head and nothing at the
    # coast (it rotates back), and the gap its seaward slip opens under the headwall founders as a head
    # graben grabenMeters wide, grabenShare of the drop deeper: a trough along the headwall's foot that
    # the flank's streams fall into and follow (Waimea Canyon along the Makaweli fault; Kohala's valleys
    # along the Pololu faults). Nothing leaves the island; a larger deficit is the avalanche below.
    sp = fc.get('slump') or {}
    if sp.get('enabled'):
        need = float(np.percentile((1.0 - FS[src]) * np.maximum(sm[src] - L, 0.0), 90))
        if 0 < need <= sp['maxDropMeters']:
            wm = fc.get('wallMeters', 300.0)
            ramp = np.clip(din / wm, 0, 1)
            head = np.clip((up_ - 0.5) / 0.2, 0, 1)
            gr = np.clip(1.0 - (din - wm) / sp['grabenMeters'], 0, 1) * head
            amt = need
            if sp.get('scissor'):
                # a scissor fault: the block does not go down evenly along its headwall. Each part drops by its own
                # deficit (the (1 - FS) relief of the failing ground upslope of it, smoothed over a quarter of the
                # sector's width; the largest is `need`), dying out toward the end that barely failed: the head
                # graben's floor then slopes ALONG the headwall to the deep end and the water it gathers leaves by
                # one exit (Kohala's summit graben turns the summit's rain to Waipi'o and Honokane; nothing placed:
                # the asymmetry is the rift's, the wind's wet side's and the old valleys', through FS)
                loc = np.where(src, (1.0 - np.where(src, FS, 1.0)) * np.maximum(sm - L, 0.0), 0.0)
                sgm = max(width / 4 / cell, 1.0)
                num, den = nd.gaussian_filter(loc, sgm), nd.gaussian_filter(src.astype(float), sgm)
                amt = np.where(den > 1e-6, num / np.maximum(den, 1e-6), 0.0)
                amt = nd.gaussian_filter(np.where(sector, amt, 0.0), sgm)
                amt = amt * need / max(float(amt[sector].max()), 1e-9)   # (the deepest part drops by the deficit, the rest less)
            d = amt * ramp * (up_ + sp['grabenShare'] * gr) * sector
            d = nd.gaussian_filter(d, 1.0) * sector
            b -= d
            ys, xs = np.nonzero(sector)
            _COLLAPSES.append((t, ys.mean() * cell, xs.mean() * cell, np.sqrt(sector.sum() / np.pi) * cell * 1.5, nd.binary_dilation(sector, iterations=max(1, int(round(fc.get('wallMeters', 300.0) / cell))))))
            return -float(d.max()), float(sector.sum() * cell * cell / 1e6), float(FS[src].min())
    ts = fc.get('toeShare', None)
    if ts is None:   # (the old spoon: deepest in the middle)
        d = depth * np.sqrt(np.clip(din / max(din.max(), cell), 0, 1)) * sector
    else:
        d = depth * np.clip(din / fc.get('wallMeters', 300.0), 0, 1) * (ts + (1 - ts) * up_) * sector
    d = np.minimum(d, np.maximum(h - fc['floorMeters'], 0.0))
    dl = np.minimum(d, s)
    fr = np.where(s > 0, dl / np.maximum(s, 1e-12), 0.0)
    g -= g * fr
    sa -= sa * fr
    a -= a * fr
    s -= dl
    rk = d - dl
    b -= rk
    w[:] = np.maximum(w - rk, 0.0)
    ys, xs = np.nonzero(sector)
    _COLLAPSES.append((t, ys.mean() * cell, xs.mean() * cell, np.sqrt(sector.sum() / np.pi) * cell * 1.5, nd.binary_dilation(sector, iterations=max(1, int(round(fc.get('wallMeters', 300.0) / cell))))))
    return float(d.sum() * cell * cell / 1e9), float(sector.sum() * cell * cell / 1e6), float(FS[src].min())


def _level(target, outlet, fixed, K, rain, mw, cell, cfg, steps, t0, total, state, log, con=None):
    """Run `steps` steps of landscape evolution on one grid (see module doc).
    state: (rock b, loose s, coarse g, saprolite w, cumulative uplift,
    sediment delivered to the sea / lakes as fines and coarse) or None to
    start low."""
    geo, co, sl, sp = cfg['geology'], cfg['coarse'], cfg['slides'], cfg['saprolite']
    # the sea floor (`seafloor`): with it, `fixed` is only the open ocean at
    # the map's edge; the sea is wherever the ground lies below sea level,
    # joined to it, found anew every step, so the coastline moves (deltas
    # build out, cliffs retreat) and the ground under the water is ground
    # like any other, worked by the sea (_sea_bed).
    sf = cfg['seafloor']
    edge = fixed
    # uplift: a fixed rate field, set once from the drawing's broad shape
    # (low-passed over upliftSmoothMeters): the crust rises fastest under the
    # drawn mountains, upliftGain times the drawn height over the whole run.
    # Nothing pulls the land back toward the drawing: the mountains end where
    # uplift and erosion balance. The sea (fixed) deepens to its drawn depth.
    st = cfg['upliftStart']
    ramp = lambda t: st + (1 - st) * min(1.0, t / total)
    if state is None:
        # (the sea floor starts as the old volcano's flank, at its depth; built: an old submarine platform)
        start = con.floor(target.shape, cell) if con is not None else np.where(target < 0, target, target * ramp(0))
        s = np.where(fixed | (start < 0), 0.0, cfg['soilInitialMeters'])
        b = start - s
        g = np.zeros_like(target)          # the starting blanket is weathered soil: fines
        w = np.where(fixed | (start < 0), 0.0, cfg.get('saproliteInitialMeters', 0.0)) * np.ones_like(target)   # (default: no saprolite yet, fresh rock under the blanket; a lab's old cone can start weathered)
        uplift = np.zeros_like(target)
        sea_f, sea_g = np.zeros_like(target), np.zeros_like(target)
        a = np.zeros_like(target)          # fines laid down by water (alluvium, lake and fan fines)
        sa = np.zeros_like(target)         # sand sorted out by the waves (part of the fines)
        stk = timeline.Stack(target.shape)  # the layers the run lays on the rock (limestone, lava, crusts)
        last = np.zeros_like(target)       # the last step lava came over the ground (0: the start)
        carb = np.zeros_like(target)       # carbonate sand made lately (the reef's), m per cell
        terr = np.zeros_like(target)       # terrigenous sand brought lately (rivers), m per cell
    else:
        b, s, g, w, uplift, sea_f, sea_g, a, sa, stk, last, carb, terr = state
    b_hold = b.copy()                      # the open ocean's floor stays as it is
    expo = np.zeros_like(target)
    wave_y, wave_x = np.zeros_like(target), np.zeros_like(target)
    Z, X = np.mgrid[0:target.shape[0], 0:target.shape[1]].astype(np.float64) * cell  # metres south, east
    if con is not None:
        # built: the layers follow the surface the flows laid; the dense core lies under the summits and rifts
        con.grids(target.shape, cell, b, uplift)
        frame0 = rock_frame(X, Z, geo, 0.0)
        frame = (frame0[0] - con.pile(cell),) + frame0[1:]
        roof = con.roof(X, Z, cell)
    else:
        roof = intrusion_roof(target, mw, cfg)
        frame = rock_frame(X, Z, geo, bed_surface(target, cell, cfg))
    fixedf = fixed.ravel()
    m = cfg['erosionAreaExponent']
    D = cfg['creepDiffusivity']  # m^2 per step: [base, extra per unit rain]
    # plants (`vegetation`, roadmap step 6): a cover from the climate (rain
    # and warmth) and the soil it can root in, found anew each step. Roots
    # bind the soil (slides need a deeper failure), cover slows creep and the
    # rain's wash of loose material, and litter adds organic soil. Bounded
    # 0..1 so it can't run away.
    vg = cfg.get('vegetation')
    # explicit creep is stable below 0.25 per pass: split each step into passes.
    # The rate that matters is the nonlinear one: near the critical slope the
    # flux runs up to 1 / (1 - 0.95^2) ~ 10x the linear rate (`_q`), and
    # splitting only by the linear rate let a steep cell hand a neighbour
    # up to twice the drop between them in one pass at 30 m cells: it
    # overshot and the two swapped places, a checkerboard on every beach
    # face and cliff foot (`ERODE_ROUGH=1`: creep was the roughest stage).
    def rain_fields(rain):
        kd = (D[0] + D[1] * rain) / (cell * cell) * ~edge
        n = max(1, int(np.ceil(kd.max() / (1 - 0.95 ** 2) / 0.2)))
        return kd / n, n, (rain * cell * cell).ravel(), cfg['windAbrasion'] / (1 + rain) * ~edge
    # the rain falls on the island as it is: found again from the ground and
    # the sea every rainEverySteps (the wind is pushed up the slopes there now,
    # and rains out on them), not once from the drawing
    rain_every = cfg['rainEverySteps']
    # (faster under the high core, as a volcanic island builds fastest at its
    # centre: the broad height times 1 + height / upliftCoreMeters; 0: even)
    lp = np.maximum(lowpass(np.maximum(target, 0), cell, cfg['upliftSmoothMeters']), 0)
    core = cfg['upliftCoreMeters']
    rate = cfg['upliftGain'] * (1 - st) / total * lp * (1 + (lp / core if core > 0 else 0)) * ~fixed
    if con is not None:
        rate = 0.0   # built, not uplifted
    sink = LAB_SINK * ~edge if LAB_SINK else 0.0
    # a built island's late sinking (construction.lateSink): the plate under an
    # ageing island goes on sinking after the load's own flexure has relaxed
    # (the lithosphere cools and the island rides off the hotspot's swell):
    # `meters` at an even rate from `fromShare` of the run to its end. 0: none
    ls = ((cfg.get('construction') or {}).get('lateSink') or {}) if con is not None else {}
    late_sink = ls.get('meters', 0.0) / max((1.0 - ls.get('fromShare', 0.5)) * total, 1.0)
    late_from = ls.get('fromShare', 0.5) * total
    # isostasy: the crust floats, so where erosion unloads it, it rises
    # again by isostasy.share of the net lowering (density of the crust over
    # the mantle's), spread over the plate's flexure (isostasy.flexMeters);
    # under the sea by isostasy.underWaterShare (what is laid down or taken
    # there displaces water, a lighter load), so a filling bay sinks less
    # than it fills
    iso = cfg['isostasy']
    # the timeline's pieces (timeline.py), each off without its block
    vc = cfg.get('volcanism') if (cfg.get('volcanism') or {}).get('enabled') and con is None else None
    rc = cfg.get('reef') if (cfg.get('reef') or {}).get('enabled') else None
    reef_dd = None
    L_seen = None   # (the sea level the waves' exposure was last worked out at)
    mg = cfg.get('mangal') if (cfg.get('mangal') or {}).get('enabled') else None
    kc = cfg.get('karst') if (cfg.get('karst') or {}).get('enabled') else None
    ic = cfg.get('infiltration') if (cfg.get('infiltration') or {}).get('enabled') else None
    fc = cfg.get('floods') if (cfg.get('floods') or {}).get('enabled') else None
    ec = cfg.get('events') if (cfg.get('events') or {}).get('enabled') else None
    wcs = cfg.get('stormWaves') if (cfg.get('stormWaves') or {}).get('enabled') else None
    bc = cfg.get('baseflow') if (cfg.get('baseflow') or {}).get('enabled') else None
    lc = cfg.get('lips') if (cfg.get('lips') or {}).get('enabled') else None
    bk = cfg.get('breach') if (cfg.get('breach') or {}).get('enabled') else None
    falls = {}
    stm = eco_cl = None
    hd = cfg.get('heads') if (cfg.get('heads') or {}).get('enabled') else None
    head_seep = None    # (the heads' springs, m3 a year per cell: `heads`, found every everySteps)
    spring_vol = None   # (the springs' water, m3 a year per cell: `baseflow`, found every everySteps)
    if ic is not None or fc is not None or bc is not None or ec is not None or hd is not None:
        import json as _json   # (the rain in mm: the ecology's climate, the one the water table reads)
        eco_cl = _json.load(open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'ecology.json')))['climate']
        stm = dict(cfg['infiltration'])   # (the storm law: floods and springs read it even with infiltration off)
        stm.setdefault('rainBaseMm', eco_cl['rainBaseMm'])
        stm.setdefault('rainOrographicMm', eco_cl['rainOrographicMm'])
        ic = stm if ic is not None else None
    hc = cfg.get('history') if (cfg.get('history') or {}).get('enabled') else None
    volc = timeline.Volcanism(vc, Z, target > 0, total) if vc else None
    tide = cfg['seaLevel'].get('tideMeters', 0.0)
    cc = cfg.get('duricrust') if (cfg.get('duricrust') or {}).get('enabled') else None
    cm = cfg.get('cement') if (cfg.get('cement') or {}).get('enabled') else None
    mat_hard = timeline.material_values(cfg, 'hardness', 0.5)
    mat_thin = float((cfg.get('materials') or {}).get('thinMeters', 2.0))
    sol = timeline.soluble_kinds(cfg)
    cshare = np.zeros_like(target)         # the carbonate share of the sand (timeline.provenance)
    vy, vx = wind_vector(cfg)
    carry = cfg['windCarryMeters'] / cell
    # the ground is never perfectly even: water picks its way by small
    # irregularities of surface and substrate, so on even slopes channels
    # wander instead of running dead straight along the grid's eight
    # directions. Routing sees the surface plus this fixed roughness
    # (routeRoughMeters, fractal, a fixed function of position); erosion acts
    # on the real surface.
    rr = cfg['routeRough']
    rough = rr['meters'] * geology.fbm2(X, Z, rr['longestMeters'], max(rr['shortestMeters'], 2 * cell), 0.5, 91)         if rr['meters'] > 0 else 0.0
    rho = rho8_field(target.shape, cell) if cfg['routeRho8'] else None
    # slumping is quick next to a step: talusReachMeters is how far a slump's effect spreads in one
    # step, so a finer grid takes more passes (in cells, the passes were the same at every level)
    talus_passes = max(1, int(round(cfg['talusReachMeters'] / cell)))
    # rock walls go back at a rate (`rockfallMetersPerKyr`, null: at once): metres a step
    rf_m = float(cfg['rockfallMetersPerKyr']) * float((cfg.get('lips') or {}).get('kyrPerStep', 2.67))         if cfg.get('rockfallMetersPerKyr') is not None else np.inf
    ef, eg = np.zeros(target.size), np.zeros(target.size)
    slide_f, slide_g = np.zeros(target.size), np.zeros(target.size)
    # the rivers' work per metre of channel the same at every grid (`channelRefCellMeters`, null: off): a
    # channel cell is lowered by K Q^m S over the whole cell, so the volume a river takes (and drops) per
    # metre of its length scales with the cell's width: halve the cell and every river does half the work
    # while the hillslopes (a diffusion law) deliver the same. Scaling the rates by ref / cell keeps the
    # volume per metre of channel that of the reference cell (stream power, rho g Q S, knows no grid)
    cwf = float(cfg['channelRefCellMeters']) / float(cell) if cfg.get('channelRefCellMeters') else 1.0
    # or the channel's own width (`channelWidth`, off): a river lowers its bed (width W = widthPerSqrtCms x
    # sqrt(mean m3/s), runoffMetersPerYear of the routed water) by K Q^m S, so the cell (what the routing
    # sees) goes down by that x W / cell, and its load settles on a bed W wide: the volume a river takes per
    # metre is that of its own width at every grid, and big rivers work more than small (x Q^0.5).
    # `scale` x the rates is the calibration (the old rates assumed a channel as wide as the cell)
    cwd = cfg.get('channelWidth') if (cfg.get('channelWidth') or {}).get('enabled') else None
    # the rock under a loose film solved implicitly at its own rate (`incisionRockImplicit`, off): _incise
    rock_implicit = bool(cfg.get('incisionRockImplicit', False))
    # weathering on channel beds (`channelBedWeathering`, 1: as on hillslopes): soil production (Heimsath's
    # law, fastest on bare ground) ran at its maximum on every bed, 50-94% of a thalweg's lowering and the
    # same for every valley whatever its water; a working bed is kept bare by the flow and cut by plucking
    # and abrasion, its weakening already carried by saprolite (rotted rock, higher Kb)
    bed_w = float(cfg.get('channelBedWeathering', 1.0))
    # weak rock under the summits (`geology.alteration`, off): caldera fill and hydrothermal alteration
    alt_c = geo.get('alteration') if (geo.get('alteration') or {}).get('enabled') else None
    alt_f = None
    chan_f = np.zeros(target.size, np.uint8) if bed_w != 1.0 else None
    Gd = cfg['sedimentDeposition'] * cwf
    Gc = Gd * co['settling']
    abrasion = co['abrasionPerKm'] / 1000
    plume_on = sf.get('plumeMeters', 0) > 0
    mud_settled = mud_lost = mangal_m3 = 0.0
    fl_ = cfg.get('farLoad') if (cfg.get('farLoad') or {}).get('enabled') else None
    far = far_load_field(Z, X, fl_) if fl_ else None
    tm = _Stages()
    for it in range(steps):
        t = t0 + it
        tm.last = _time.perf_counter()
        if it % rain_every == 0:
            sea_now = drowned(b + s, edge, sea_level(t, total, cfg['seaLevel'])) | edge
            rain_parts = rainfall_parts(np.where(sea_now, 0.0, b + s), sea_now, cell, cfg)
            rain = rain_parts[0][0] if len(rain_parts) == 1 else sum(p for p, _ in rain_parts)
            kd, creep_passes, runoff, wind_k = rain_fields(rain)
        # chemical weathering is fastest where it is wet and warm (low)
        climate = (1 - cfg['weatheringRainShare'] + cfg['weatheringRainShare'] * rain) * \
            np.exp(-np.maximum(b + s, 0) / cfg['weatheringColdMeters'])
        desired = target * ramp(t)
        L = sea_level(t, total, cfg['seaLevel'])
        cool = timeline.cooling(L, cfg)
        if volc is not None:
            # volcanism moving south: fresh lava over the active ground (it buries the loose layer and fills
            # the valleys; the rotted rock and limestone under it are fresh rock now)
            A = volc.activity(Z, t) * ~fixed   # (on land: flows end at the shore)
            if A.max() > 0.01:
                timeline.lava(b, s, g, w, stk, a, sa, A, lowpass(b + s, cell, vc['fillMeters']), vc)
                last = np.where(A > 0.5, float(t), last)
        if con is not None:
            # construction: this step's eruptions over the ground (before the water routes, so the
            # rivers find the new flows; outside the erosion's isostasy, which reads what was lost)
            if it % con.cc['frameEverySteps'] == 0 and it > 0:
                frame = (frame0[0] - con.pile(cell),) + frame0[1:]
                roof = con.roof(X, Z, cell)
            _, sink = con.step(t, b, s, g, w, a, sa, stk, last, uplift, L, edge, cell)
            sink = sink * ~edge
            tm('construction')
        h = b + s
        fixed = drowned(h, edge, L) | edge     # the sea this step
        fixedf = fixed.ravel()
        outlet = fixed
        # the waves' exposure (and what follows the coastline: the reef's open ocean, the sand's
        # provenance) on a cadence, and whenever the sea has moved exposureSeaMeters since: a fast rise
        # (the real record's ~30 m a step at a deglaciation) would otherwise leave the new shore with the
        # exposure of a coast 100 m down, worked out when it was dry land
        fresh = it % sf['exposureEverySteps'] == 0 or L_seen is None \
            or abs(float(L) - L_seen) > sf.get('exposureSeaMeters', 2.0)
        if fresh:
            L_seen = float(L)
            expo, wave_y, wave_x = broken_exposure(fixed, float(L) - h, cell, cfg, sf)
        # rain: runoff cuts channels, loose material first (fines before
        # coarse), then rock (hard rock slower)
        tm('sea and volcanism')
        rof = runoff * (1 - timeline.infiltration(stk.top_run(sol), s, kc)).ravel() if kc else runoff   # karst swallows a share
        if ic is not None:
            # fresh lava drinks the storms; weathering clogs it (`infiltration`): only the part of
            # each storm above the ground's capacity runs off and cuts
            phi = overland_share(rain, (t - last) * ic['kyrPerStep'] + ic['startAgeKyr'], climate, ic, rain_parts)
            rof = rof * phi.ravel()
            if INFIL_LOG is not None:
                INFIL_LOG.append((t, phi))
        if stm is not None:
            P_mm = stm['rainBaseMm'] + np.maximum(rain, 0) * stm['rainOrographicMm']
            phi_f = phi if ic is not None else np.ones_like(rain)
            C_mm = infiltration_capacity((t - last) * ic['kyrPerStep'] + ic['startAgeKyr'], climate, ic) if ic is not None else 0.0
        if bc is not None and spring_vol is not None:
            # the springs give back what soaked in, where the water table meets a bed (`baseflow`)
            rof = rof + (spring_vol * 1000 / stm['rainOrographicMm']).ravel()
        f, order = hydro.route(h + rough, outlet)
        if rho is not None and cfg.get('routeRho8Stir'):   # a new draw each step (a hash of place and step): the chain of steps a valley is cut along is not the same one for ever
            rho = rho8_field(h.shape, cell, 92 + it)
        recv, dist = hydro.receivers_rho8(f, outlet, rho) if rho is not None else hydro.receivers(f, outlet)
        # tidal creeks (`seafloor.tidalPrism`): the ebb drains the intertidal
        # flats (land below high water, joined to the sea) like rain would, in
        # proportion to the water standing over them at high tide, so it
        # gathers and cuts creeks across them; where it runs, it doesn't stand
        creek = None
        tp = sf.get('tidalPrism', 0.0)
        # karst: a stream crossing limestone loses water down its ponors, up to swallowKm2PerKm (drainage
        # area's worth) per km it crosses (less on thin limestone): the streams off the volcanic rock sink at
        # the contact and the limestone keeps its plateau (Mangaia's makatea has no surface streams; its
        # caves carry them, conduits.py). (Infiltration above only takes the rain falling on the limestone.)
        swc = None
        if kc and kc.get('swallowKm2PerKm', 0) > 0:
            swc = (kc['swallowKm2PerKm'] * 1e6 * cell / 1000.0
                   * np.clip(stk.top_run(sol) / kc['fullMeters'], 0.0, 1.0) * ~fixed).ravel()
        sunk_q = {}

        # channels one thread (`flowChannelKm2`, null: off): water past that drainage goes to its one receiver
        # instead of spreading over every lower neighbour (spreading is the hillslope's sheet flow)
        fck = cfg.get('flowChannelKm2')
        if fck is not None:
            cap0 = swc if swc is not None else np.zeros(h.size)

            def _accum_ch(wt):
                A_, sk_ = hydro.accumulate_spread_ch(f, order, wt, cfg['flowSpreadExponent'], cap0, recv, fck * 1e6)
                if swc is not None:
                    sunk_q['w'] = sk_
                return A_
            accum = _accum_ch
        else:
            def _accum_sink(wt):
                A_, sk_ = hydro.accumulate_spread_sink(f, order, wt, cfg['flowSpreadExponent'], swc)
                sunk_q['w'] = sk_
                return A_
            accum = _accum_sink if swc is not None \
                else (lambda wt: hydro.accumulate_spread(f, order, wt, cfg['flowSpreadExponent']))
        if tp > 0:
            tide = cfg['seaLevel']['tideMeters']
            inter = drowned(h, fixed, L + tide) & ~fixed
            ebb = np.where(inter, tp * np.clip((L + tide - h) / tide, 0, 1), 0.0)
            Q = accum(rof + (ebb * cell * cell).ravel())
            creek = inter & (Q.reshape(h.shape) >= cfg['channelMinAreaKm2'] * 1e6)
        else:
            Q = accum(rof)
        tm('route')
        b0 = b.copy()
        h_start = b + s
        if alt_c is not None and (alt_f is None or alt_f.shape != b.shape):
            alt_f = con.altered(X, Z, alt_c) if con is not None else (LAB_ALTER if LAB_ALTER is not None and LAB_ALTER.shape == b.shape else np.zeros_like(b))
        hard = hardness(b - uplift, X, Z, roof, frame, geo)
        # the rock at the surface: fresh, or saprolite (rotted in place: the
        # rock's structure, little of its strength) where the weathering
        # front has gone deep
        rotted = 1 - np.exp(-w / sp['thinMeters'])
        if stk.thk[0].any():
            # the layers the run laid on the rock: their own hardness (materials), not the pile's under them
            hard = stk.top_property(mat_hard, mat_thin, hard)
        hs = hard * (1 - (1 - sp['strength']) * rotted)
        Kb = K * cfg['bedrockErodibility'] * rock_erodibility(hs, geo)
        if alt_f is not None:
            # caldera fill and altered rock under the summits (`geology.alteration`): erodibility x up to
            # `erodibility` wherever the river finds it, for good (a property of the pile, not the surface);
            # strength x `strength` there too (its walls stand less steep)
            Kb = Kb * (1 + (alt_c['erodibility'] - 1) * alt_f)
            hs = hs * (1 - (1 - alt_c['strength']) * alt_f)
        tm('hardness')
        accum_plain = (lambda wt: hydro.accumulate_spread_ch(f, order, wt, cfg['flowSpreadExponent'], np.zeros(h.size), recv, fck * 1e6)[0]) if fck is not None \
            else (lambda wt: hydro.accumulate_spread(f, order, wt, cfg['flowSpreadExponent']))   # (no karst sinks: their record stays the main flow's)
        if hd is not None and it % hd['everySteps'] == 0:
            if bc is not None and it % bc['everySteps'] == 0:
                head_seep = None   # (the baseflow's own solve below: the same springs)
            else:
                # the table from the share of the rain that soaks in (runoff keeps all the rain when
                # infiltration is off: the stream power's erosionK was tuned that way)
                chan_h = Q.reshape(h.shape) >= cfg['channelMinAreaKm2'] * 1e6
                head_seep = water_table_springs(h - L, fixed, chan_h, s, g, w, a, hs, P_mm, phi_f, Q, cell, cfg['groundwater'], hd, eco_cl,
                                                con.core(X, Z) if con is not None else LAB_DIKES, order, recv,
                                                None if ic is not None else hd['rechargeShare']).ravel()
                tm('heads table')
        if bc is not None and it % bc['everySteps'] == 0:
            chan = Q.reshape(h.shape) >= cfg['channelMinAreaKm2'] * 1e6
            spring_vol = water_table_springs(h - L, fixed, chan, s, g, w, a, hs, P_mm, phi_f, Q, cell, cfg['groundwater'], bc, eco_cl,
                                             con.core(X, Z) if con is not None else LAB_DIKES, order, recv)
            if INFIL_LOG is not None and hasattr(INFIL_LOG, 'springs'):
                INFIL_LOG.springs.append((t, spring_vol.copy()))
            tm('water table')
        # a flank collapse (`flankCollapse`): a sector of the volcano slides into the sea
        fcc = cfg.get('flankCollapse')
        if fcc and fcc.get('enabled') and (t + 1) % fcc['everySteps'] == 0:
            rift = con.intrusion(X, Z, t, fcc.get('riftPoreMeters', 3000.0)) if con is not None else LAB_PORE   # (labs: a rift in eruption, LAB_COLLAPSE)
            h_was = (b + s).copy() if COLLAPSE_LOG is not None else None
            res = flank_collapse(b, s, g, sa, a, w, fixed, L, cell, fcc, t, rift)
            if res is not None:
                if COLLAPSE_LOG is not None:
                    dh = np.abs(h_was - (b + s))       # (labs: where it was: the centre of what moved, km)
                    yy, xx = np.nonzero(dh > 0)
                    wt = dh[yy, xx]
                    at = ((xx * wt).sum() / wt.sum() * cell / 1e3, (yy * wt).sum() / wt.sum() * cell / 1e3) if len(wt) else (-1.0, -1.0)
                    COLLAPSE_LOG.append((t + 1,) + tuple(res) + at)
                log(f'    flank collapse at step {t + 1}: {res[0]:.1f} km3 from {res[1]:.0f} km2 (FS min {res[2]:.2f})' if res[0] >= 0 else
                    f'    slump at step {t + 1}: {res[1]:.0f} km2 dropped up to {-res[0]:.0f} m (FS min {res[2]:.2f})')
        # landslides: loose material deeper than the slope can hold fails
        # and runs out as a debris flow (to a fan, a valley floor, a river,
        # the sea)
        slide_f[:] = 0.0
        slide_g[:] = 0.0
        sf0, sg0 = sea_f.copy(), sea_g.copy()
        if vg:
            T = vg['seaLevelTemp'] - cool - vg['lapseRate'] * np.maximum(b + s, 0) / 1000
            cover = (smooth(vg['rain'][0], vg['rain'][1], rain) * smooth(vg['temp'][0], vg['temp'][1], T)
                     * smooth(vg['soil'][0], vg['soil'][1], s)) * ~fixed
        else:
            cover = np.zeros_like(b)
        coh = (sl['cohesionMeters'] + (vg['rootCohesionMeters'] if vg else 0.0) * cover).ravel()
        _DBG and it < 6 and log(f'    dbg pre-slide: b {b.sum():.4g} s {s.sum():.4g} g {g.sum():.4g} plume {sea_f.sum():.4g} smax {s.max():.4g} bmin {b.min():.4g}')
        _SPK and cell <= _SPK_CELL and _spikes('pre-slide', b + s, t, log)
        Qw = Q
        if ec is not None:
            # the step's great storm (`events`): the soil saturates under that day's rain, not one
            # design storm everywhere
            ev_mm, ev_c = storm_event(t, X, Z, P_mm, ~fixed, cell, ec, stm)
            Qw = accum_plain((ev_mm / ec['designStormMm'] * cell * cell).ravel())
            s_pre = s.sum()
        s_pre_ = s.sum() if SLIDE_LOG is not None else 0.0
        if SLIDE_LOG is not None:
            # the trace: how wet the soil gets where it is steep (m of _slide), and how many cells are past holding
            ff_ = f.ravel(); rr_ = np.where(recv >= 0, recv, np.arange(recv.size))
            sl_ = np.maximum((ff_ - ff_[rr_]) / (dist.ravel() * cell), 0.0)
            st_ = (sl_ > 0.4) & ~fixedf & (s.ravel() > 0)
            sn_ = sl_ / np.sqrt(1 + sl_ * sl_)
            m_ = np.minimum(1.0, Qw / cell / (sl['wetAreaMeters'] * np.maximum(sn_, 1e-6)))
            tp_ = cfg['talusSlope'] * (1.0 - sl['waterShare'] * m_)
            zc_ = coh / np.maximum((sl_ - tp_) / (1 + sl_ * sl_), 1e-9)
            _slide_dbg = (int(st_.sum()), float(m_[st_].mean()) if st_.any() else 0.0, int((st_ & (sl_ > tp_)).sum()), int((st_ & (sl_ > tp_) & (s.ravel() > zc_)).sum()), float(np.median(coh[st_])) if st_.any() else 0.0, float(np.median(s.ravel()[st_])) if st_.any() else 0.0)
        _slide(b, s, g, f.ravel(), order, recv, dist * cell, Q, Qw, cell, coh, sl['wetAreaMeters'],
               sl['waterShare'], cfg['talusSlope'], co['reposeSlope'], sl['runoutSlope'],
               sl['riverAreaKm2'] * 1e6, cfg['flowSpreadExponent'], fixedf, sea_f.ravel(), sea_g.ravel(), slide_f, slide_g)
        if SLIDE_LOG is not None:
            SLIDE_LOG.append((t, float(s_pre_ - s.sum()) * cell * cell) + _slide_dbg)
        if ec is not None and EVENT_LOG is not None:
            EVENT_LOG.append((t, ev_c, float(ev_mm.max()), float(s_pre - s.sum()) * cell * cell))
        tm('slide')
        wc_ = cfg.get('walls')
        if wc_ and wc_.get('enabled') and it % wc_.get('everySteps', 1) == 0:
            nw_, vw_ = walls_step(b.ravel(), s.ravel(), g.ravel(), order, recv, dist * cell, Q, rain, fixedf, wc_, cell)
            if WALLS_LOG is not None:
                WALLS_LOG.append((t, nw_, vw_ * cell * cell))
            tm('walls')
        fines0 = s - g
        Ks = (K * (1 - (vg['washReduction'] if vg else 0.0) * cover)).ravel()
        _DBG and it < 6 and log(f'    dbg pre-incise: b {b.sum():.4g} s {s.sum():.4g} g {g.sum():.4g} plume {sea_f.sum():.4g} smax {s.max():.4g} bmin {b.min():.4g}')
        _SPK and cell <= _SPK_CELL and _spikes('pre-incise', b + s, t, log)
        Kb_i = Kb.ravel()
        Ks_i = Ks
        if lc is not None:
            # the falls standing (`lips`): stream power leaves their lips alone
            lq = lc['minAreaKm2'] * 1e6
            lips_find((b + s).ravel(), recv, dist * cell, Q, fixedf, falls, lc, lq, s.ravel(), g.ravel())
        if fc is not None:
            # floods do the cutting (`floods`): the days' discharges against the bed's threshold
            Qb = accum_plain((spring_vol / (365 * 86400)).ravel()) if spring_vol is not None else None
            fr_, fls_, _ = flood_factor(h, recv, dist * cell, accum_plain, P_mm, C_mm, phi_f, Qb, stm, fc, m, cell, rain_parts,
                                        accum_many=None if fck is not None else (lambda wts: hydro.accumulate_spread_many(f, order, wts, cfg['flowSpreadExponent'])))
            Kb_i, Ks_i = Kb_i * np.maximum(fr_, 1e-9), Ks * np.maximum(fls_, 1e-9)   # (the kernel divides by the loose rate)
            if INFIL_LOG is not None and hasattr(INFIL_LOG, 'floods') and it % 10 == 0:
                INFIL_LOG.floods.append((t, fr_.reshape(h.shape).astype(np.float32)))
            tm('floods')
        if lc is not None and falls:
            Kb_i = Kb_i.copy()
            Kb_i[list(falls)] = 0.0
        Qd = Q
        if chan_f is not None:
            chan_f[:] = 0
        if cwd is not None:
            cwa = cwd['scale'] * np.maximum(cwd['widthPerSqrtCms'] * np.sqrt(cwd['runoffMetersPerYear'] * Q / 3.156e7),
                                            cwd['minWidth']) / cell
            Kb_i, Ks_i = Kb_i * cwa, Ks_i * cwa
            Qd = Q / cwa                        # the kept share G cell^2 / Q, x W / cell
        # `incisionGrain` {sigma, meters}: the rock's erodibility varies from place to place (flows, clinker, joints): x exp(sigma * n),
        # n a fixed hash of position (-1 .. 1) on patches `meters` across. A gully growing headward from the coast takes, of the
        # cells above its head, the one that cuts fastest; on even rock that is the same grid neighbour every time, so it runs
        # dead straight along one of the grid's eight directions (combs4, 12-15); with grain the choice changes from cell to cell
        ig = cfg.get('incisionGrain')
        if ig and ig.get('sigma', 0) > 0:
            lm_ = float(ig.get('layerMeters', 0) or 0)   # the grain is the pile's: flows a few tens of metres thick, a new draw in each
            if lm_ > 0:
                GRAIN['key'] = None
            if GRAIN.get('key') != (h.shape, cell, ig['sigma'], ig['meters'], ig.get('meanOne', True), str(ig.get('coarse'))):
                q_ = max(float(ig['meters']), cell)
                iy_, ix_ = np.mgrid[0:h.shape[0], 0:h.shape[1]]
                GRAIN['key'] = (h.shape, cell, ig['sigma'], ig['meters'], ig.get('meanOne', True), str(ig.get('coarse')))
                lz_ = np.floor(np.asarray(b, float).reshape(h.shape) / lm_).astype(np.int64) if lm_ > 0 else 0
                GRAIN['f'] = np.exp(ig['sigma'] * geology.hash01(((ix_ + 0.5) * cell / q_).astype(np.int64) + 7919 * lz_, ((iy_ + 0.5) * cell / q_).astype(np.int64) + 104729 * lz_, 93)).ravel()
                if ig.get('meanOne', True):          # the same rock on average (exp(sigma n) alone is sinh(sigma) / sigma times more erodible)
                    GRAIN['f'] = GRAIN['f'] * ig['sigma'] / np.sinh(ig['sigma'])
                igc_ = ig.get('coarse')                # flow fields and sectors: smooth patches kilometres across, harder and softer
                if igc_ and igc_.get('sigma', 0) > 0:
                    fc_ = np.exp(igc_['sigma'] * geology.vnoise2((ix_ + 0.5) * cell / igc_['meters'], (iy_ + 0.5) * cell / igc_['meters'], 94)).ravel()
                    GRAIN['f'] = GRAIN['f'] * fc_ / fc_.mean()
            gs_ = float(ig.get('scale', 1.0))     # channels thread the soft cells, so the rock they meet is softer than the mean: < 1 gives that back
            Kb_i, Ks_i = Kb_i * (GRAIN['f'] * gs_).reshape(np.shape(Kb_i)), Ks_i * (GRAIN['f'] * gs_).reshape(np.shape(Ks_i))
        # `incisionChamfer`: a path of grid steps is up to 8% longer than the line it stands for (most at 22.5 degrees off an
        # axis, none along one), so valleys along the grid's eight directions are the steepest and win; with Borgefors'
        # chamfer lengths (0.9619 a side step, 1.3604 a corner step) the error is +-4% and no direction is always the short one
        dist_i = np.where(dist > 1.2, 1.3604, 0.9619) if cfg.get('incisionChamfer') else dist
        _incise(b.ravel(), s.ravel(), g.ravel(), order, recv, dist_i * cell, Q, Ks_i * cwf, Kb_i * cwf, m, fixedf,
                cfg['soilThinMeters'], cfg['channelMinAreaKm2'] * 1e6,
                cfg['channelMinAreaKm2'] * 1e6 * cfg['channelHeadSlope'] ** cfg['channelSlopeExponent'] if cfg['channelHeadSlope'] > 0 else np.inf,
                float(cfg['channelSlopeExponent']), co['erodibility'], co['fromIncisedRock'], ef, eg,
                rock_implicit, chan_f, float(cfg.get('erosionSlopeExponent', 1.0)), float(cfg.get('erosionRefSlope', 0.1)),
                h.shape[1] if cfg.get('incisionFacet') else 0, float(cell))
        lt = cfg.get('lateral')
        if lt and lt.get('enabled', True):
            _lateral(b, s, g, order, recv, Q, Ks, Kb.ravel(), fixedf, cfg['channelMinAreaKm2'] * 1e6,
                     lt['refAreaKm2'] * 1e6, lt['rate'], lt['exponent'], lt['maxShare'], co['fromIncisedRock'], ef, eg)
        tm('incise')   # (stream power and the lateral cut, apart from the falls' own work below: they were one figure under 'lips')
        if lc is not None and falls:
            krel = rock_erodibility(hs, geo).ravel()
            nc, nm = lips_step(b.ravel(), s.ravel(), g.ravel(), recv, dist * cell, Q, krel, fixedf, falls, t, lc, cell, ef, eg, lq)
            if LIPS_LOG is not None:
                zz = (b + s).ravel()
                LIPS_LOG.append((t, len(falls), nc, nm, [float(zz[i] - zz[recv[i]]) for i in falls]))
            tm('lips')
        if hd is not None:
            seep_ = head_seep if head_seep is not None else (spring_vol.ravel() if spring_vol is not None else None)
            if seep_ is not None:
                nh_, ndr_, vh_ = heads_step(b.ravel(), s.ravel(), g.ravel(), order, recv, dist * cell, Q, seep_, fixedf, hd, cell, ef, eg,
                                           cfg['channelMinAreaKm2'] * 1e6, h.shape[1])
                if HEADS_LOG is not None:
                    HEADS_LOG.append((t, nh_, ndr_, vh_ * cell * cell))
            tm('heads')
        tm('incise')
        ef += slide_f
        eg += slide_g
        # ... and drops it again where the water slows (coarse first)
        # where the water stands this step (the hollows the flow fills to their spill point, deeper than
        # a lake's minimum depth: the routing roughness is shallower): lakes, found anew every step
        pond = f - (h + rough)
        room = np.where((pond > cfg['lakeNaturalMinDepthMeters']) & ~fixed, pond, 0.0)
        # land the sea has risen over (below sea level, joined to the sea
        # through ground below it): water stands there up to sea level, and
        # what the rivers bring settles in it (drowned valleys fill: estuaries,
        # marsh, coastal plains). The tide floods it twice a day up to high
        # water (`seaLevel.tideMeters` above mean sea level) and leaves its mud,
        # so the flats build up to high water, not to the mean: the intertidal
        # platform (marsh, mangal) a little above the sea.
        if L > -1e8:
            hw = L + cfg['seaLevel']['tideMeters']
            room = np.maximum(room, np.where(drowned(h, fixed, hw), hw - h, 0.0))
        if creek is not None:
            room = np.where(creek, 0.0, room)
        if bk is not None:
            # a dam of loose ground across a channel fails within the step (`breach`)
            nb, vb = breach_dams(b, s, g, room, recv, Q, fixedf, dist * cell, cfg['channelMinAreaKm2'] * 1e6, bk, ef, eg)
            if BREACH_LOG is not None:
                BREACH_LOG.append((t, nb, vb * cell * cell))
            tm('breach')
        wl = h + room                           # the water's surface where it stands
        room = room.ravel()
        # the water took fines from each cell: the laid-down share of them goes too
        a -= np.maximum(fines0 - (s - g), 0) * np.clip(a / np.maximum(fines0, 1e-9), 0, 1)
        fines0 = s - g
        _DBG and it < 6 and log(f'    dbg pre-deposit: b {b.sum():.4g} s {s.sum():.4g} g {g.sum():.4g} plume {sea_f.sum():.4g} smax {s.max():.4g} bmin {b.min():.4g}')
        _SPK and cell <= _SPK_CELL and _spikes('pre-deposit', b + s, t, log)
        _deposit(s, g, order, recv, ef, eg, Qd, cell * cell, Gd, Gc, abrasion,
                 dist * cell, fixedf, sea_f.ravel(), sea_g.ravel(), room)
        a += np.maximum((s - g) - fines0, 0)   # what the water laid down here
        tm('deposit')
        # what the rivers and slides brought to the sea this step (before the plume spreads)
        arr_f, arr_g = np.maximum(sea_f - sf0, 0), np.maximum(sea_g - sg0, 0)
        sea_g -= arr_g
        sea_f -= arr_f * sf['sandShare']
        # under standing water the laid-down mud doesn't stay where the river
        # dropped it: the plume and the delta front spread it (subaqueous
        # diffusion, `subaqueous`): fines move from high to low between cells
        # under water, never above the water, so a drowned valley fills as a
        # level platform rather than a strip along the channel; with
        # `fromSea` the sea brings back some of what the rivers gave it
        sq = cfg['subaqueous']
        # passes from a physical spread per step (`spreadMeters`), so every
        # grid spreads the mud as far: n passes at rate r reach ~cell*sqrt(2 n r)
        passes = int(np.ceil((sq['spreadMeters'] / cell) ** 2 / (2 * sq['rate']))) if sq['spreadMeters'] > 0 else 0
        if passes > 0:
            _spread_under_water(s, g, a, b, room.reshape(b.shape) > 0, wl, fixed, sq['rate'], passes,
                                sea_f if sq['fromSea'] and not plume_on else None)
        tm('spread under water')
        # what the rivers and slides brought to the sea this step lands at
        # the mouth: blocks and gravel, and the sand share of the fines, on
        # the bed there; the mud stays in the water (sea_f: the plume)
        arr_g, arr_s = _spread_mouth(b, s, g, sa, fixed, edge, float(L), arr_g, arr_f * sf['sandShare'],
                                     cell, sf.get('mouthSpreadMeters', 0), sf.get('plumeRounds', 3))
        _land_at_mouth(b, s, g, sa, fixed, edge, float(L), arr_g, arr_s, sea_f)
        terr = terr + arr_s                # the rivers' sand: terrigenous (basalt)
        tm('mouth')
        wpass = max(1, int(np.ceil((sf['bedDiffusion'][0] + sf['bedDiffusion'][1]) / (cell * cell) / 0.2)))
        _DBG and it < 6 and log(f'    dbg pre-seabed: b {b.sum():.4g} s {s.sum():.4g} g {g.sum():.4g} plume {sea_f.sum():.4g} smax {s.max():.4g} bmin {b.min():.4g}')
        _SPK and cell <= _SPK_CELL and _spikes('pre-seabed', b + s, t, log)
        # the cliff's retreat in substeps when it is faster than half a cell a step (a shore cell loses
        # at most half its width a pass): cells cut down to the sea join it and the next row is attacked
        ret = sf['cliffRetreatMeters']
        nsub = max(1, int(np.ceil(ret / (0.5 * cell))))
        sea_k = fixed
        for _k in range(nsub - 1):
            sea_k = _cliff_pass(b, s, g, sa, a, sea_f, sea_k, edge, hard, expo, float(L), float(cell), sf['waveBaseMeters'],
                                ret / nsub, sf['hardResist'], sf.get('footReachMeters', 0.0), co['fromIncisedRock'], sf['sandShare'])
        E = _sea_bed(b, s, g, sa, a, sea_f, sea_k, edge, hard, expo, float(L), float(cell),
                     sf['waveBaseMeters'], ret / nsub, sf['platformMeters'], sf['hardResist'],
                     sf['coverMeters'], co['fromIncisedRock'], sf['sandShare'], sf['resuspend'],
                     0.0 if plume_on else sf['settle'],
                     sf['onshore'], sf['runupMeters'], sf['bedDiffusion'][0], sf['bedDiffusion'][1], wpass,
                     lowpass(b + s, cell, sf.get('onshoreProfileMeters', 300)),
                     wave_y, wave_x, sf.get('longshore', 0.0), sf.get('surfMeters', 3.0), sf.get('sandWear', 0.0),
                     sf.get('footReachMeters', 0.0))
        sea_f[edge] = 0.0                  # the open ocean takes what reaches it
        tm('sea bed')
        if wcs is not None:
            # storm waves on the event clock throw blocks up to their run-up (`stormWaves`)
            rr, hmx = storm_ridges(b, s, g, sea_k, expo, wave_y, wave_x, L, cell, t, wcs, wcs['kyrPerStep'])
            if EVENT_LOG is not None and hasattr(EVENT_LOG, 'waves'):
                EVENT_LOG.waves.append((t, hmx, *rr))
            tm('storm waves')
        if hc:
            # the waves' work on bare rock at the waterline, at its level in the rock's frame
            wk, lv = timeline.waterline_work(b, s, fixed, edge, expo, float(L), uplift, hc)
            _HISTORY.add(wk, lv, cell, _FINE[0])
        if plume_on:
            # the mud in the water settles within the step, or leaves
            ps, pl = _plume(b, s, a, sea_f, fixed, edge, E, creek, float(L), cfg['seaLevel']['tideMeters'],
                            float(cell), sf['plumeMeters'], sf.get('plumeSolveMeters', 240), sf.get('plumeRounds', 3), sf.get('mudRestSlope'))
            mud_settled += ps
            mud_lost += pl
        tm('history and plume')
        # weathering: rock turns to soil (fines), fastest under thin cover,
        # slowest in hard rock; blocks and gravel break down to fines
        P = cfg['soilProduction'] * climate * np.exp(-s / cfg['soilProductionDepth']) * (1 - geo['hardWeathering'] * hs) * ~fixed
        if chan_f is not None:
            P = np.where(chan_f.reshape(P.shape) > 0, P * bed_w, P)
        b -= P
        s += P
        g -= np.minimum(g, co['breakdown'] * climate * g)
        tm('weathering')
        # rain splash / creep moves loose material downhill (blocks slowly)
        kdv = kd * (1 - (vg['creepReduction'] if vg else 0.0) * cover) * ~fixed
        _DBG and it < 6 and log(f'    dbg pre-creep: b {b.sum():.4g} s {s.sum():.4g} g {g.sum():.4g} plume {sea_f.sum():.4g} smax {s.max():.4g} bmin {b.min():.4g}')
        _SPK and cell <= _SPK_CELL and _spikes('pre-creep', b + s, t, log)
        for _ in range(creep_passes):
            # (what creeps over the shore lands on the bed: only the open ocean takes it)
            _creep(b, s, g, kdv, edge, cfg['soilCriticalSlope'] * cell, co['creep'])
        if vg:
            s = s + vg['organicMeters'] * cover   # litter and roots: organic soil (fines)
        tm('creep')
        # slumping: loose material at its angle of repose (fines and coarse
        # their own), bare rock as steep as it is strong; what falls from
        # rock lands as blocks
        share = np.where(s > 0, g / np.maximum(s, 1e-9), 0.0)
        repose = cfg['talusSlope'] + (co['reposeSlope'] - cfg['talusSlope']) * share
        rmin = cfg.get('rockMinSlope') or cfg['talusSlope']
        rock_stand = rmin + (cfg['rockMaxSlope'] - rmin) * hs ** cfg.get('rockSlopeExponent', 2)
        if lc is not None and falls:
            # a fall's face stands (`lips`): it goes back by its pool undermining it, not by slumping
            rock_stand = rock_stand.copy()
            rock_stand.ravel()[list(falls)] = 1e6
        # (under the sea too: the fronts of deltas and shelves slump at their repose)
        _DBG and it < 6 and log(f'    dbg pre-talus: b {b.sum():.4g} s {s.sum():.4g} g {g.sum():.4g} plume {sea_f.sum():.4g} smax {s.max():.4g} bmin {b.min():.4g}')
        _SPK and cell <= _SPK_CELL and _spikes('pre-talus', b + s, t, log)
        if cfg.get('talusTwoPhase'):
            # the loose layer slides off at its repose, the rock under it stays; then the rock fails only
            # where the ground stands steeper than the rock can (a dusting of soil on a cliff is not a scree slope)
            _talus(b, s, g, edge, repose * cell, talus_passes, True)
            _talus(b, s, g, edge, rock_stand * cell, talus_passes, False, rf_m, cell)
        else:
            stand = np.where(s > cfg['soilThinMeters'], repose, rock_stand)
            if lc is not None and falls:
                stand.ravel()[list(falls)] = 1e6   # (a lip under soil is still the fall's rock: not the loose repose)
            _talus(b, s, g, edge, stand * cell, talus_passes, False, rf_m, cell)
        tm('talus')
        # wind: abrade exposed crests (fines, and slowly rock), drop it downwind
        h = b + s
        crest = np.maximum(h - lowpass(h, cell, cfg['windExposureMeters']), 0)
        cut = wind_k * crest * ~fixed
        cs = np.minimum(cut, s - g)
        cb = (cut - cs) * cfg['windRockFactor']
        drop = nd.gaussian_filter(nd.shift(cs + cb, (vy * carry, vx * carry), order=1, mode='constant'), carry / 2)
        s = s - cs + np.where(edge, 0, drop)   # (what falls in the water settles on the bed)
        _DBG and it < 6 and log(f'    dbg pre-windb: b {b.sum():.4g} s {s.sum():.4g} g {g.sum():.4g} plume {sea_f.sum():.4g} smax {s.max():.4g} bmin {b.min():.4g}')
        _SPK and cell <= _SPK_CELL and _spikes('pre-windb', b + s, t, log)
        b = b - cb
        tm('wind')
        # saprolite: whatever took rock away this step took the rotted rock
        # first; the weathering front moves on into fresh rock, fastest where
        # wet and warm, slower in hard rock, and slower the deeper it already
        # is (water and air reach it less)
        w = np.maximum(w - np.maximum(b0 - b, 0), 0)
        w += sp['rate'] * climate * (1 - geo['hardWeathering'] * hard) * np.exp(-w / sp['depthMeters']) * ~fixed
        # the layer stack: what took rock off the top this step took it first
        lowered = np.maximum(b0 - b, 0)
        stk.erode(lowered)
        if kc:
            # karst: limestone above the sea dissolves in the rain (carried off in solution)
            # (the streams' water swallowed at the contact dissolves too: sunk, in cells of rain)
            sk = sunk_q['w'].reshape(b.shape) / (cell * cell) if 'w' in sunk_q else None
            dz = timeline.dissolve(stk.top_run(sol), s, fixed, rain, kc, sk)
            b = b - dz
            stk.erode(dz)
        if cc:
            # duricrust: the top of deep saprolite on old, stable, seasonally wet ground hardens in place
            # (on the pile or its own crust: not on limestone or fresh lava)
            ok = (stk.thk[0] <= 0) | (stk.mat[0] == timeline.MID['duricrust'])
            cr = np.minimum(timeline.duricrust(w, rain, lowered, cc) * ~fixed * ok, w)
            stk.deposit(timeline.MID['duricrust'], cr)
            w = w - cr
        if rc:
            # coral reef: grows in light, warm, clear water up to low water; a share breaks down to sand
            if rc.get('marginMeters') and (reef_dd is None or fresh):
                # the open ocean: the sea deeper than the reef's light reaches (on the cadence of the waves' exposure)
                reef_dd = nd.distance_transform_edt(~(fixed & (float(L) - b > rc['depthMaxMeters']))) * cell
            gr = timeline.reef_growth(b, s, float(L), fixed, edge, np.maximum(sea_f, 0), rc['seaTemp'] - cool, rc, tide,
                                      reef_dd if rc.get('marginMeters') else None)
            b = b + gr * (1 - rc['sandShare'])
            stk.deposit(timeline.MID['limestone'], gr * (1 - rc['sandShare']))
            s = s + gr * rc['sandShare']
            sa = sa + gr * rc['sandShare']
            carb = carb + gr * rc['sandShare']
        if mg and sf['enabled']:
            # mangal: in quiet, warm water between a little below mean sea level and high water
            # (joined to the sea), mangrove roots trap mud and their litter builds peat, raising
            # the ground toward high water and never above it (they keep pace with sea-level rise
            # of mm a year: Belize's Twin Cays stand on ~10 m of mangrove peat)
            hw = float(L) + tide / 2
            z = b + s
            wet = (fixed | drowned(z, fixed, hw)) & ~edge
            # (mangroves establish only in near-still water: none where the waves' energy passes calmEnergy[1])
            ce = mg.get('calmEnergy')
            calm = 1.0 - smooth(ce[0], ce[1], E) if ce else (1.0 - np.clip(E, 0.0, 1.0)) ** 2
            warm = float(timeline._smooth(mg['tempMin'], mg['tempOpt'], mg['seaTemp'] - cool))
            band = (z >= float(L) - mg['floorShare'] * tide) & (z < hw) & wet
            mgr = np.where(band, np.minimum(mg['metersPerStep'] * calm * warm, hw - z), 0.0)
            # (the mangal's ground is peat and the mud its roots hold: it stays where it grew, a layer of
            # the stack, not loose mud the sea spreads (that smothered the reef's margin beside it: reef lab))
            b = b + mgr
            stk.deposit(timeline.MID['peat'], mgr)
            mangal_m3 += mgr.sum() * cell * cell
        if cm:
            # where the sand came from (the reef's or the rivers'), mixed along the coast; recent sources count
            carb *= 1 - 1 / cm['turnoverSteps']
            terr *= 1 - 1 / cm['turnoverSteps']
            if fresh:
                near = nd.distance_transform_edt(~fixed) * cell <= cm['duneMeters']
                cshare = timeline.provenance(carb, terr, near & ~edge, cell, cm['mixMeters'])
            hh = b + s
            # beachrock: carbonate sand cemented between the tides
            zone = (hh > L - tide / 2) & (hh < L + tide / 2) & ~edge
            c1 = timeline.cement(sa, zone, cshare, cm['beachrockRate'])
            # eolianite: carbonate sand above the sea's reach cemented by rain (the low stand's dunes)
            zone = ~fixed & (hh > L + sf['runupMeters'])
            c2 = timeline.cement(sa, zone, cshare, cm['eolianiteRate'])
            for m_, c_ in ((timeline.MID['beachrock'], c1), (timeline.MID['eolianite'], c2)):
                s = s - c_
                sa = sa - c_
                b = b + c_
                stk.deposit(m_, c_)
        tm('saprolite and timeline')
        # uplift: raises the rock (and its geology) at its fixed rate;
        # everything finer is what erosion makes of it
        lost = np.where(edge, 0.0, h_start - (b + s))
        # under water what comes or goes displaces water, not air: a
        # lighter load (Airy: (rho_sed - rho_water) / (rho_mantle - rho_water))
        lost = lost * np.where(fixed, iso.get('underWaterShare', iso['share']) / max(iso['share'], 1e-9), 1.0)
        lift = (rate * volc.build_factor(Z, t) - volc.subsidence(Z, t) * ~edge if volc is not None else rate) - sink - (late_sink * ~edge if late_sink > 0 and t >= late_from else 0.0) + \
            (iso['share'] * lowpass(lost, cell, iso['flexMeters']) * ~edge if iso['share'] > 0 else 0.0)
        if far is not None:
            # the far island's load grows: the plate's bulge rises with it
            lift = lift + far * (_far_growth(t + 1, total, fl_) - _far_growth(t, total, fl_)) * ~edge
        _DBG and it < 6 and log(f'    dbg pre-lift: b {b.sum():.4g} s {s.sum():.4g} g {g.sum():.4g} plume {sea_f.sum():.4g} smax {s.max():.4g} bmin {b.min():.4g}')
        _SPK and cell <= _SPK_CELL and _spikes('pre-lift', b + s, t, log)
        b = b + lift
        uplift += lift
        # the sea floor near the shore stands no higher than the sea: when the
        # sea is low, the coast's base level falls with it and the rivers cut
        # down toward it. With `seaLevel.gradeToSurface` the sea is held at its
        # surface: rivers, creep and slumping grade the land to the water,
        # not to the drawn sea bed tens of metres below it (which cut every
        # gentle coast below the sea); the bake shapes the sea floor itself.
        b = np.where(edge, b_hold, b)
        s = np.where(edge, 0.0, np.maximum(s, 0))
        g = np.clip(g, 0.0, s)
        w = np.where(edge, 0.0, w)
        if edge.any():
            stk.thk[:, edge] = 0.0
            stk.mat[:, edge] = 0
        a = np.where(edge, 0.0, np.clip(a, 0, s - g))
        sa = np.where(edge, 0.0, np.clip(sa, 0, s - g))
        tm('uplift and hold')
        if _FRAMES.on:
            _FRAMES.step(t, cell, b, s, sa, np.where(stk.thk[0] > 0, stk.mat[0], 0), fixed, L)
        if LAB_SNAP and (t + 1) % LAB_SNAP == 0 and t + 1 < total:
            # (labs: the ground every LAB_SNAP steps, above the sea of its time: one run read as a time series)
            np.savez_compressed(f'lab-snap-{t + 1:04d}.npz', height=(b + s - L).astype(np.float32), cell=cell)
        if (it % 50 == 0 or it == steps - 1) and not (~fixed).any():
            log(f'  {cell:.0f} m step {t + 1}/{total}: no land yet (top {(b + s).max():.0f} m, sea at {L:.0f} m'
                + (f', {con.flows} flows' if con is not None else '') + ')')
        elif it % 50 == 0 or it == steps - 1:
            land = ~fixed
            log(f'  {cell:.0f} m step {t + 1}/{total}: height {h[land].mean():.0f} m '
                + (f'(top {h.max():.0f} m, {con.flows} flows, sunk {-uplift[land].mean():.0f} m), ' if con is not None else f'(drawn {desired[land].mean():.0f}), ') +
                f'uplift {uplift[land].mean():.0f} m, loose {s[land].mean():.1f} m (coarse {g[land].mean():.1f}, '
                f'p99 {np.percentile(s[land], 99):.0f}, max {s[land].max():.0f}), '
                f'saprolite {w[land].mean():.1f} m, bare rock {(s[land] < cfg["soilThinMeters"]).mean() * 100:.0f}%')
            land = ~fixed
            shore = nd.binary_dilation(fixed) & land
            log(f'    sea at {L:.0f} m: land {float(land.sum()) * cell * cell / 1e6:.0f} km2, shore {shore.sum()} cells '
                f'(sand >0.5 m on {(sa[shore] > 0.5).mean() * 100:.0f}%), mud in the water {sea_f.sum() * cell * cell / 1e9:.3f} km3'
                + (f' (since last: {mud_settled / 1e9:.3f} settled, {mud_lost / 1e9:.3f} to the ocean)' if plume_on else '')
                + f', sea bed loose {s[fixed & ~edge].mean():.1f} m, exposure p50 at the shore {np.median(expo[shore]):.2f}'
                + (f', mangal built {mangal_m3 / 1e6:.2f} Mm3' if mg else ''))
            mud_settled = mud_lost = mangal_m3 = 0.0
    tm.report(cell, steps, log)
    if steps:
        land = ~fixed
        parts = []
        for name in timeline.MATERIALS[1:]:
            th = stk.total([timeline.MID[name]])
            if th.any():
                parts.append(f'{name} {th.sum() * cell * cell / 1e9:.3f} km3 over {(th > 0.5).sum() * cell * cell / 1e6:.1f} km2 '
                             f'({(th[land] > 0.5).sum() * cell * cell / 1e6:.1f} on land)')
        if parts or volc is not None:
            log(f'  {cell:.0f} m layers: ' + '; '.join(parts) + (f'; surface age p10/50/90 '
                f'{np.percentile(total - last[land], [10, 50, 90]).round(0)} steps' if volc is not None and land.any() else '')
                + (f'; carbonate sand share at the shore p50/p90 {np.percentile(cshare[cshare > 0], [50, 90]).round(2) if (cshare > 0).any() else 0}' if cm else ''))
    if lc is not None:
        global LIPS_OUT
        zz = (b + s).ravel()
        LIPS_OUT = [dict(lip=int(i), foot=int(recv[i]), h=float(zz[i] - zz[recv[i]]), Q=float(Q[i]), cell=float(cell),
                         shape=b.shape, **st) for i, st in falls.items()]
    return (b, s, g, w, uplift, sea_f, sea_g, a, sa, stk, last, carb, terr), hard


def broken_exposure(sea, depth, cell, cfg, sf, raw_only=False):
    """_exposure with the waves breaking on shallow water (seafloor.breakDepthMeters > 0: swells break
    at ~1.3x their height): a reef crest or a bar takes them, so only water deeper than that carries
    a fetch, and the lagoon behind sees only its own. Every other cell (the shallow water and the
    land) takes the waves of the deep water nearest it, fading over breakFadeMeters (the surf zone:
    a reef flat is wave-washed for a few hundred metres; a lagoon's shore takes the lagoon's calm, a
    cliff behind a platform the open sea's). depth: water depth (m, the sea level minus the ground)."""
    bd = sf.get('breakDepthMeters', 0.0)
    if bd <= 0:
        return _exposure(sea, cell, cfg, sf, raw_only)
    deep = sea & (depth > bd)
    out = _exposure(deep, cell, cfg, sf, raw_only)
    if not deep.any():
        return out
    dd, (iy, ix) = nd.distance_transform_edt(~deep, return_indices=True)
    # (over the shallow water between: a cell beside the deep water has none in front of it)
    fade = np.exp(-np.maximum(dd - 1.0, 0.0) * cell / sf.get('breakFadeMeters', 150.0))
    rest = ~deep
    if raw_only:
        return np.where(rest, out[iy, ix] * fade, out)
    expo, vy, vx = out
    return (np.where(rest, expo[iy, ix] * fade, expo), np.where(rest, vy[iy, ix], vy), np.where(rest, vx[iy, ix], vx))


def _exposure(sea, cell, cfg, sf, raw_only=False):
    """0..1 per cell: how much wave energy reaches it (shore.exposure: the
    fetch of open water, weighted toward the prevailing wind), on a grid of
    `exposureCellMeters`, through `exposure` (none .. full); and the unit
    vector (y south, x east) toward where the waves come from (the fetches
    summed as vectors), 0 where no waves reach. raw_only: the fetch alone."""
    import shore
    f = max(1, int(round(sf['exposureCellMeters'] / cell)))
    sc = _coarsen(sea.astype(np.float64), f) > 0.5 if f > 1 else sea
    raw, vy, vx = shore.exposure(sc, cell * f, cfg['windFromDegrees'], sf['fetchMeters'], sf['windWeight'], vector=True)
    if f > 1:
        raw, vy, vx = (_resize(a, sea.shape) for a in (raw, vy, vx))
    if raw_only:
        return raw
    n = np.hypot(vy, vx)
    n = np.where(n > 1e-6, n, np.inf)
    return smooth(sf['exposure'][0], sf['exposure'][1], raw), vy / n, vx / n


_SEA_RECORDS = {}


def sea_record(rec):
    """The sea-level record (rec: seaLevel.record) as (kyr before present, m) arrays."""
    import json
    path = rec['file'] if _os.path.isabs(rec['file']) else _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), rec['file'])
    if path not in _SEA_RECORDS:
        d = json.load(open(path))
        m = np.asarray(d['meters'], np.float64)
        _SEA_RECORDS[path] = (np.arange(len(m)) * float(d['kyrStep']), m)
    return _SEA_RECORDS[path]


def sea_level(t, total, sl):
    """Sea level (m) at step t of the run. With `record` enabled: the real
    ice-age sea (a record of global sea level, e.g. Bintanja & van de Wal
    2008), the run spanning its last runKyr (step t at runKyr x (1 - t /
    total) before present), each step the record's mean over the step's
    span, times `scale`. Else one cycle: today's (0) at first, falling to
    `lowMeters` over `fallShare` of the run, low, then rising back to 0 over
    `riseShare` (an ice-age low stand and the rise since)."""
    rec = (sl or {}).get('record') or {}
    if rec.get('enabled'):
        ky, m = sea_record(rec)
        a0 = rec['runKyr'] * (1 - t / total)
        a1 = rec['runKyr'] * (1 - (t + 1) / total)
        xs = np.linspace(max(a1, 0.0), a0, 8)
        return float(np.interp(xs, ky, m).mean() * rec.get('scale', 1.0))
    if sl is None or sl.get('lowMeters', 0) == 0:
        return 0.0
    x = t / total
    f0, f1 = sl['fallShare']
    r0, r1 = sl['riseShare']
    if x <= f0 or x >= r1:
        return 0.0
    if x < f1:
        return sl['lowMeters'] * (x - f0) / (f1 - f0)
    if x <= r0:
        return float(sl['lowMeters'])
    return sl['lowMeters'] * (r1 - x) / (r1 - r0)


def _spread_under_water(s, g, a, b, wet, wl, fixed, rate, passes, sea_f=None):
    """Explicit diffusion of fines between neighbouring cells under standing
    water (rate < 0.25 a pass), each move limited to what the giver has and
    what fits under the taker's water. In place on s and a (the moved mud is
    alluvium). With sea_f (the fines the rivers have delivered to each sea
    cell), the sea gives too: its stock moves into drowned ground beside it
    (the tide and waves bring mud and sand back into estuaries and over
    drowned plains), and spreads along the sea floor (drift, currents); the
    sea never takes from the land."""
    ok = wet & ~fixed
    has_sea = sea_f is not None
    give = (ok | fixed) if has_sea else ok
    _spread_kernel(s, g, a, b, ok, give, wl, fixed, rate, passes,
                   sea_f if has_sea else np.zeros_like(s), has_sea)


@njit(cache=True, inline='always')
def _spread_pair(y, x, y1, x1, s, g, a, b, ok, give, wl, fixed, rate, sea_f, has_sea):
    """One exchange of fines between two neighbouring cells (see _spread_kernel)."""
    f0, f1 = fixed[y, x], fixed[y1, x1]
    if has_sea and f0 and f1:
        m = rate * (sea_f[y, x] - sea_f[y1, x1])
        sea_f[y, x] -= m
        sea_f[y1, x1] += m
        return
    z0 = b[y, x] + s[y, x]
    z1 = b[y1, x1] + s[y1, x1]
    if has_sea and (f0 != f1):
        # the sea's mud is in its water, not on its bed: the
        # flood tide carries it over the ground beside it that
        # it covers (up to the water there), whatever the bed
        # does; it settles there at slack water
        if f0 and ok[y1, x1]:
            f = min(rate * sea_f[y, x], max(wl[y1, x1] - z1, 0.0))
            if f > 0.0:
                sea_f[y, x] -= f
                s[y1, x1] += f
                a[y1, x1] += f
        elif f1 and ok[y, x]:
            f = min(rate * sea_f[y1, x1], max(wl[y, x] - z0, 0.0))
            if f > 0.0:
                sea_f[y1, x1] -= f
                s[y, x] += f
                a[y, x] += f
        return
    d = rate * (z0 - z1)
    if d > 0.0 and give[y, x] and ok[y1, x1]:
        st = sea_f[y, x] if f0 else s[y, x] - g[y, x]
        f = min(d, st / 4.0, max(wl[y1, x1] - z1, 0.0))
        if f <= 0.0:
            return
        if f0:
            sea_f[y, x] -= f
        else:
            s[y, x] -= f
            a[y, x] -= f
        s[y1, x1] += f
        a[y1, x1] += f
    elif d < 0.0 and ok[y, x] and give[y1, x1]:
        st = sea_f[y1, x1] if f1 else s[y1, x1] - g[y1, x1]
        f = min(-d, st / 4.0, max(wl[y, x] - z0, 0.0))
        if f <= 0.0:
            return
        if f1:
            sea_f[y1, x1] -= f
        else:
            s[y1, x1] -= f
            a[y1, x1] -= f
        s[y, x] += f
        a[y, x] += f


@njit(cache=True, parallel=True)
def _spread_kernel(s, g, a, b, ok, give, wl, fixed, rate, passes, sea_f, has_sea):
    """Each pass visits every pair of neighbours once, in four sets that share
    no cell (vertical pairs from even rows, from odd rows; horizontal pairs
    from even columns, from odd columns): within a set every exchange is
    independent, so the set runs in parallel and comes out the same on any
    number of threads, and nothing moves twice in one set. (A raster sweep
    carried what it had just moved on along the sweep in the same pass: mud
    went further down and right than up and left.)"""
    H, W = s.shape
    for _ in range(passes):
        for p in range(2):
            for yy in prange((H - 1 - p + 1) // 2):
                y = p + 2 * yy
                for x in range(W):
                    _spread_pair(y, x, y + 1, x, s, g, a, b, ok, give, wl, fixed, rate, sea_f, has_sea)
        # (horizontal pairs in different rows share no cell: each row does its even then its odd pairs)
        for y in prange(H):
            for p in range(2):
                for x in range(p, W - 1, 2):
                    _spread_pair(y, x, y, x + 1, s, g, a, b, ok, give, wl, fixed, rate, sea_f, has_sea)


@njit(cache=True)
def _nearest_room(b, s, sea, edge, L, y0, x0, qy, qx, seen):
    """Breadth-first through the sea from (y0, x0), at most qy.size cells:
    the first sea cell deeper than sea level (-1, -1 if none)."""
    H, W = b.shape
    n, head = 1, 0
    qy[0], qx[0] = y0, x0
    seen[y0, x0] = True
    ry, rx = -1, -1
    while head < n:
        y, x = qy[head], qx[head]
        head += 1
        if (y != y0 or x != x0) and b[y, x] + s[y, x] < L - 0.01 and not edge[y, x]:
            ry, rx = y, x
            break
        for dy in range(-1, 2):
            for dx in range(-1, 2):
                yy, xx = y + dy, x + dx
                if (dy or dx) and 0 <= yy < H and 0 <= xx < W and sea[yy, xx] and not seen[yy, xx] and n < qy.size:
                    seen[yy, xx] = True
                    qy[n], qx[n] = yy, xx
                    n += 1
    for k in range(n):
        seen[qy[k], qx[k]] = False
    return ry, rx


@njit(cache=True)
def _land_at_mouth(b, s, g, sa, sea, edge, L, arr_g, arr_s, plume):
    """The bed load a river brings to the sea (arr_g blocks and gravel, arr_s
    sand; m over a cell) settles from the mouth outward: each cell fills up
    to sea level (gravel first, then sand), and what doesn't fit goes on to
    the deepest water beside it (the delta's top builds out at sea level,
    its front steps down into deeper water). Reaching the open ocean, it is
    gone. In place."""
    H, W = b.shape
    qy, qx = np.empty(4000, np.int64), np.empty(4000, np.int64)
    seen = np.zeros((H, W), np.bool_)
    for y0 in range(H):
        for x0 in range(W):
            lg, ls = arr_g[y0, x0], arr_s[y0, x0]
            if lg + ls <= 0.0:
                continue
            y, x = y0, x0
            for _ in range(4 * (H + W)):
                if edge[y, x]:
                    break
                z = b[y, x] + s[y, x]
                room = max(L - z, 0.0)
                dg = min(lg, room)
                ds = min(ls, room - dg)
                s[y, x] += dg + ds
                g[y, x] += dg
                sa[y, x] += ds
                lg -= dg
                ls -= ds
                if lg + ls <= 1e-9:
                    break
                ty, tx, best = -1, -1, z + room
                for dy in range(-1, 2):
                    for dx in range(-1, 2):
                        yy, xx = y + dy, x + dx
                        if (dy or dx) and 0 <= yy < H and 0 <= xx < W and sea[yy, xx]:
                            zz = b[yy, xx] + s[yy, xx]
                            if zz < best:
                                best, ty, tx = zz, yy, xx
                if ty < 0:
                    # the water here is full to the surface: it goes on through the
                    # water to the nearest place deeper than that (or, finding none
                    # near, into suspension: plume)
                    ty, tx = _nearest_room(b, s, sea, edge, L, y, x, qy, qx, seen)
                    if ty < 0:
                        plume[y, x] += lg + ls
                        break
                y, x = ty, tx


def _spread_mouth(b, s, g, sa, sea, edge, L, arr_g, arr_s, cell, reach, rounds):
    """The bed load a river brings to the sea (arr_g blocks and gravel, arr_s
    sand; m over a cell) doesn't drop in the mouth's one cell: the jet slows
    over a few channel widths and lays a mouth bar there. Spread over the
    water near the mouth (a Gaussian of `reach`, normalised to the water it
    falls on, so nothing is lost or made), each cell filling up to sea level
    (gravel first); what doesn't fit spreads again from where it is
    (`rounds`). What reaches the open ocean is gone. Returns what is left
    (for _land_at_mouth, which carries it on to deeper water). In place.
    (Dropping it all in one cell and pushing the rest cell by cell to the
    deepest neighbour built one-cell fingers at sea level out into deep
    water every step: the rough, stepped shallows.)"""
    if reach <= 0:
        return arr_g, arr_s
    sig = reach / cell
    wet = sea.astype(np.float64)
    norm = nd.gaussian_filter(wet, sig, mode='constant')
    keep = sea & ~edge
    for _ in range(rounds):
        if arr_g.sum() + arr_s.sum() <= 0.0:
            break
        spread = lambda q: wet * nd.gaussian_filter(np.where(norm > 1e-9, q / np.maximum(norm, 1e-9), 0.0), sig, mode='constant')
        # (a source with no water within reach keeps its load for _land_at_mouth)
        stuck = norm <= 1e-9
        dg, ds = spread(np.where(stuck, 0.0, arr_g)), spread(np.where(stuck, 0.0, arr_s))
        dg, ds = np.where(keep, dg, 0.0), np.where(keep, ds, 0.0)   # into the open ocean: gone
        room = np.where(keep, np.maximum(L - (b + s), 0.0), 0.0)
        pg = np.minimum(dg, room)
        ps = np.minimum(ds, room - pg)
        s += pg + ps
        g += pg
        sa += ps
        arr_g = np.where(stuck, arr_g, 0.0) + (dg - pg)
        arr_s = np.where(stuck, arr_s, 0.0) + (ds - ps)
    return arr_g, arr_s


def _plume(b, s, a, plume, sea, edge, E, creek, L, tide, cell, reach, solve_meters, rounds, rest_slope=None):
    """The mud in the water, settled within the step (in place on s, a; plume
    emptied). Suspended mud doesn't wait for the next step (centuries): within
    days a river's plume spreads kilometres along the coast, and the tide
    carries it over the flats, and it settles where the water is quiet, or
    leaves for the open ocean. As a steady state of spreading and settling,
    reach^2 lap(c) - k c + source = 0 on the water (the sea, and the ground
    below high water joined to it), with c = 0 in the open ocean (`edge`);
    k: how quiet the water is, (1 - wave energy at the bed)^2, times the
    share of the tide that the ground is under water (1 in the sea); 0 in
    the tidal creeks (the water passes through them but doesn't stand).
    reach: how far mud travels in quiet water before it settles. Solved on
    blocks of `solve_meters` (the reach is kilometres); each block's mud
    settles on its cells by k, never above high water; what doesn't fit
    spreads again (`rounds`), the rest goes to the ocean. rest_slope: fresh
    mud doesn't rest on a steep bed (it fails as it lands and runs on down
    as a turbidity current: prodelta muds lie at under a degree or two, and
    an island's submarine flank at 8-15 degrees is swept clean, its mud in
    the deep moat): k falls to 0 as the bed's slope reaches rest_slope
    (1 - (S / rest_slope)^2; None: mud settles on any slope). Returns
    (settled, lost) in m3."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.linalg import spsolve
    H, W = b.shape
    hw = L + tide
    z = b + s
    water = (sea | drowned(z, sea, hw)) & ~edge
    k = np.where(sea, 1.0, np.clip((hw - z) / max(tide, 1e-6), 0.0, 1.0)) * (1.0 - np.clip(E, 0.0, 1.0)) ** 2
    k = np.where(water, k, 0.0)
    if rest_slope:
        gy_, gx_ = np.gradient(z, cell)
        k = k * np.clip(1.0 - (gy_ * gy_ + gx_ * gx_) / (rest_slope * rest_slope), 0.0, 1.0)
    if creek is not None:
        k = np.where(creek, 0.0, k)
    room = np.where(water, np.maximum(hw - z, 0.0), 0.0)
    src = np.where(water, plume, 0.0)
    # mud left on ground that is no longer water (rare: a cell built up this step) settles where it is
    stray = np.where(water | edge, 0.0, plume)
    s += stray
    a += stray
    plume[:] = 0.0
    total = src.sum()
    f = max(1, int(round(solve_meters / cell)))
    Hc, Wc = -(-H // f), -(-W // f)
    pad = lambda x, v: np.pad(x, ((0, Hc * f - H), (0, Wc * f - W)), constant_values=v)
    blk = lambda x: x.reshape(Hc, f, Wc, f).sum(axis=(1, 3))
    n = blk(pad(water.astype(np.float64), 0.0))
    ocean = blk(pad(edge.astype(np.float64), 0.0)) > 0.5 * f * f
    g0 = (reach / (f * cell)) ** 2
    settled = 0.0
    for _ in range(rounds):
        S = blk(pad(src, 0.0))
        if S.sum() <= 0.0:
            break
        K = blk(pad(k, 0.0))                      # sum of k over the block's cells
        dom = (n > 0) & ~ocean
        idx = -np.ones((Hc, Wc), np.int64)
        idx[dom] = np.arange(dom.sum())
        N = int(dom.sum())
        diag = K[dom].copy()
        rows, cols, vals = [], [], []
        for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            ys, xs = np.nonzero(dom)
            yy, xx = ys + dy, xs + dx
            inb = (yy >= 0) & (yy < Hc) & (xx >= 0) & (xx < Wc)
            ys, xs, yy, xx = ys[inb], xs[inb], yy[inb], xx[inb]
            i = idx[ys, xs]
            # into the ocean: open boundary (c = 0 there)
            oc = ocean[yy, xx]
            np.add.at(diag, i[oc], g0 * n[ys[oc], xs[oc]])
            nb = dom[yy, xx]
            g = g0 * np.minimum(n[ys[nb], xs[nb]], n[yy[nb], xx[nb]])
            np.add.at(diag, i[nb], g)
            rows.append(i[nb]); cols.append(idx[yy[nb], xx[nb]]); vals.append(-g)
        rows.append(np.arange(N)); cols.append(np.arange(N)); vals.append(diag)
        A = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(N, N)).tocsr()
        # a block with no settling and no way out would be singular: a tiny leak to keep it well posed
        A = A + coo_matrix((np.full(N, 1e-9), (np.arange(N), np.arange(N))), shape=(N, N)).tocsr()
        c = np.zeros((Hc, Wc))
        c[dom] = spsolve(A, S[dom])
        cf = np.repeat(np.repeat(c, f, 0), f, 1)[:H, :W]
        dep = k * cf
        put = np.minimum(dep, room)
        s += put
        a += put
        room -= put
        settled += put.sum()
        over = dep - put
        k = np.where(room > 1e-6, k, 0.0)
        src = over                                 # what didn't fit spreads again from where it was
    return settled * cell * cell, max(total - settled, 0.0) * cell * cell


@njit(cache=True, inline='always')
def _bed_pair(y, x, y1, x1, b, s, g, sa, a, sea, edge, E, profile, L, cell, runup, k0, kw, onshore, passes):
    """The bed's moves between two neighbouring cells, one pass (see _sea_bed, 3)."""
    z0 = b[y, x] + s[y, x]
    z1 = b[y1, x1] + s[y1, x1]
    w0 = sea[y, x] or (E[y, x] > 0.0 and z0 < L + runup)
    w1 = sea[y1, x1] or (E[y1, x1] > 0.0 and z1 < L + runup)
    if not (w0 and w1):
        return
    ee = 0.5 * (E[y, x] + E[y1, x1])
    k = (k0 + kw * ee) / (cell * cell) / passes
    # downslope: from the higher to the lower, with the mix it has
    if z0 > z1:
        hy, hx, ly, lx, dz = y, x, y1, x1, z0 - z1
    else:
        hy, hx, ly, lx, dz = y1, x1, y, x, z1 - z0
    m = min(k * dz, 0.25 * s[hy, hx])
    if m > 0.0:
        fr = m / s[hy, hx]
        mg, ms = g[hy, hx] * fr, sa[hy, hx] * fr
        mm = m - mg - ms
        s[hy, hx] -= m
        g[hy, hx] -= mg
        sa[hy, hx] -= ms
        a[hy, hx] = max(a[hy, hx] - mm, 0.0)
        if not edge[ly, lx]:
            s[ly, lx] += m
            g[ly, lx] += mg
            sa[ly, lx] += ms
            a[ly, lx] += mm
    # onshore: sand and gravel from the seaward cell to the shoreward one
    if profile[y, x] < profile[y1, x1]:
        oy, ox, ny, nx = y, x, y1, x1
    else:
        oy, ox, ny, nx = y1, x1, y, x
    el = E[oy, ox]
    zn = b[ny, nx] + s[ny, nx]
    cs = g[oy, ox] + sa[oy, ox]
    if el <= 0.0 or cs <= 0.0 or zn >= L + runup or edge[ny, nx]:
        return
    up = min(onshore * el / passes * cs, L + runup - zn, 0.25 * cs)
    mg, ms = up * g[oy, ox] / cs, up * sa[oy, ox] / cs
    s[oy, ox] -= up
    g[oy, ox] -= mg
    sa[oy, ox] -= ms
    s[ny, nx] += up
    g[ny, nx] += mg
    sa[ny, nx] += ms


@njit(cache=True, parallel=True)
def _bed_moves(b, s, g, sa, a, sea, edge, E, profile, L, cell, runup, k0, kw, onshore, passes):
    """_sea_bed's step 3, `passes` times: every pair of neighbours once a
    pass, in four sets that share no cell (as _spread_kernel): parallel, the
    same on any number of threads, and nothing carried along the sweep."""
    H, W = s.shape
    for _ in range(passes):
        for p in range(2):
            for yy in prange((H - p) // 2):
                y = p + 2 * yy
                for x in range(W):
                    _bed_pair(y, x, y + 1, x, b, s, g, sa, a, sea, edge, E, profile, L, cell, runup, k0, kw, onshore, passes)
        # (horizontal pairs in different rows share no cell: each row does its even then its odd pairs)
        for y in prange(H):
            for p in range(2):
                for x in range(p, W - 1, 2):
                    _bed_pair(y, x, y, x + 1, b, s, g, sa, a, sea, edge, E, profile, L, cell, runup, k0, kw, onshore, passes)


@njit(cache=True)
def _retreat_at(y, x, b, s, g, sa, a, plume, sea, edge, L, cell, retreat, e, res, coarse_share, sand_share):
    """The waves undercut one shore cell (land beside the sea, wave energy e,
    the rock's resistance res) and it falls: the face carried back `retreat` m
    (at most half the cell's width), what falls shared among the sea cells at
    its foot. Part of _sea_bed, and repeated by _cliff_pass (substeps)."""
    H, W = b.shape
    z = b[y, x] + s[y, x]
    f = min(0.5, retreat / cell * e * res)
    # the face is carried back `retreat` m a step: the cell loses the face's
    # height times that share of its width, the face being the highest ground
    # at the edge (itself or the land beside it; as its own height, the cell
    # sank by a share of what was left of it, ever slower: ramps, not cliffs)
    face = z
    for dy in range(-1, 2):
        for dx in range(-1, 2):
            yy, xx = y + dy, x + dx
            if 0 <= yy < H and 0 <= xx < W and not sea[yy, xx]:
                face = max(face, b[yy, xx] + s[yy, xx])
    dz = min(max(z - (L - 0.5), 0.0), f * max(face - (L - 0.5), 0.0))
    if dz <= 0.0:
        return
    # the loose ground goes first (with what it is made of), then rock
    dl = min(dz, s[y, x])
    fr = dl / s[y, x] if s[y, x] > 0.0 else 0.0
    lg = g[y, x] * fr
    lsand = sa[y, x] * fr
    lf = dl - lg
    s[y, x] -= dl
    g[y, x] -= lg
    sa[y, x] -= lsand
    a[y, x] = max(a[y, x] - (lf - lsand), 0.0)
    rk = dz - dl
    b[y, x] -= rk
    lg += rk * coarse_share
    lf += rk * (1.0 - coarse_share)
    lsand += rk * (1.0 - coarse_share) * sand_share
    # it falls along its foot: shared among the sea cells beside it
    # by how deep the water is over each (an apron of blocks; all of
    # it into the one deepest cell heaped a pile there every step)
    wsum = 0.0
    for dy in range(-1, 2):
        for dx in range(-1, 2):
            yy, xx = y + dy, x + dx
            if (dy or dx) and 0 <= yy < H and 0 <= xx < W and sea[yy, xx]:
                wsum += max(L - b[yy, xx] - s[yy, xx], 0.0) + 0.01
    if wsum <= 0.0:
        return
    for dy in range(-1, 2):
        for dx in range(-1, 2):
            yy, xx = y + dy, x + dx
            if (dy or dx) and 0 <= yy < H and 0 <= xx < W and sea[yy, xx] and not edge[yy, xx]:
                w = (max(L - b[yy, xx] - s[yy, xx], 0.0) + 0.01) / wsum
                s[yy, xx] += (lg + lsand) * w
                g[yy, xx] += lg * w
                sa[yy, xx] += lsand * w
                plume[yy, xx] += (lf - lsand) * w



@njit(cache=True)
def _cliff_pass(b, s, g, sa, a, plume, sea, edge, hard, expo, L, cell, wb, retreat, hard_resist, reach, coarse_share, sand_share):
    """One substep of the waves' attack on the coast alone (the shore cells,
    their energy as _sea_bed works it out, each cut by _retreat_at), for a
    retreat faster than half a cell a step: repeated with the sea grown by
    the cells cut down to it. Returns the sea after it."""
    H, W = b.shape
    # (as _sea_bed's opening: the land's processes take fines without asking which, so
    # the sand can exceed the fines left; unclamped, _retreat_at read it as a share > 1
    # and sent negative mud to the plume: NaNs on a full bake, office 2026-12-07)
    for y in range(H):
        for x in range(W):
            s[y, x] = max(s[y, x], 0.0)
            g[y, x] = min(max(g[y, x], 0.0), s[y, x])
            sa[y, x] = min(max(sa[y, x], 0.0), s[y, x] - g[y, x])
            a[y, x] = min(max(a[y, x], 0.0), s[y, x] - g[y, x])
    E = np.zeros((H, W))
    for y in range(H):
        for x in range(W):
            if sea[y, x] or edge[y, x]:
                continue
            dmax = -1.0
            ex = expo[y, x]   # (and the water's beside it: a cell cut into this step was inland when the exposure was found)
            for dy in range(-1, 2):
                for dx in range(-1, 2):
                    yy, xx = y + dy, x + dx
                    if (dy or dx) and 0 <= yy < H and 0 <= xx < W and sea[yy, xx]:
                        dmax = max(dmax, L - b[yy, xx] - s[yy, xx])
                        ex = max(ex, expo[yy, xx])
            if dmax >= 0.0:
                E[y, x] = ex * (1.0 - np.exp(-(dmax + reach) / wb))
    out = sea.copy()
    for y in range(H):
        for x in range(W):
            e = E[y, x]
            if e <= 0.0:
                continue
            _retreat_at(y, x, b, s, g, sa, a, plume, sea, edge, L, cell, retreat, e, 1.0 - hard_resist * hard[y, x],
                        coarse_share, sand_share)
            if b[y, x] + s[y, x] < L:
                out[y, x] = True
    return out


@njit(cache=True)
def _sea_bed(b, s, g, sa, a, plume, sea, edge, hard, expo, L, cell, wb, retreat, platform, hard_resist, thin,
             coarse_share, sand_share, resus, settle, onshore, runup, k0, kw, passes, profile,
             wave_y, wave_x, longshore, surf, wear=0.0, reach=0.0):
    """The sea's work on the ground under and at the edge of the water, one
    step, in place (see `seafloor` in _level). b rock, s loose (g of it
    coarse, sa of it sand, a of it laid-down mud), plume: mud in suspension
    per sea cell. sea: under the sea this step; edge: the open ocean (a sink).
    expo: 0..1 how open each cell is to the waves. profile: the bed smoothed
    over a few hundred metres (which way is shoreward)."""
    H, W = b.shape
    E = np.zeros((H, W))
    # (the land's processes take fines without asking which: the sand is at most the fines left)
    for y in range(H):
        for x in range(W):
            s[y, x] = max(s[y, x], 0.0)
            g[y, x] = min(max(g[y, x], 0.0), s[y, x])
            sa[y, x] = min(max(sa[y, x], 0.0), s[y, x] - g[y, x])
            a[y, x] = min(max(a[y, x], 0.0), s[y, x] - g[y, x])
    # wave energy: at the bed under water it fades with depth below the
    # wave base; at the coast it is the energy of the waves arriving, which
    # break early where the water at the foot is shallow (a beach, a platform)
    for y in range(H):
        for x in range(W):
            z = b[y, x] + s[y, x]
            if sea[y, x]:
                E[y, x] = expo[y, x] * np.exp(-max(L - z, 0.0) / wb)
            else:
                dmax = -1.0
                for dy in range(-1, 2):
                    for dx in range(-1, 2):
                        yy, xx = y + dy, x + dx
                        if (dy or dx) and 0 <= yy < H and 0 <= xx < W and sea[yy, xx]:
                            dmax = max(dmax, L - b[yy, xx] - s[yy, xx])
                if dmax >= 0.0:
                    # (the waves reach the foot at high tide and on a storm's surge: `reach` m more
                    # water than the mean sea leaves there; a platform or an apron of fallen blocks
                    # a few decimetres deep at mean sea level doesn't shelter the cliff from them)
                    E[y, x] = expo[y, x] * (1.0 - np.exp(-(dmax + reach) / wb))
    # 1. rock: abraded under shallow water where the loose cover is thin (a
    # platform is cut), and at the coast the waves undercut the land and it
    # falls (the cliff retreats `retreat` m a step at full energy in soft
    # rock): what they take is blocks, sand and mud
    for y in range(H):
        for x in range(W):
            e = E[y, x]
            if e <= 0.0 or edge[y, x]:
                continue
            res = 1.0 - hard_resist * hard[y, x]
            if sea[y, x]:
                if s[y, x] >= thin:
                    continue
                dz = platform * e * res * (1.0 - s[y, x] / thin)
                b[y, x] -= dz
                ty, tx = y, x
                lg, lf = dz * coarse_share, dz * (1.0 - coarse_share)
                lsand = lf * sand_share
            else:
                _retreat_at(y, x, b, s, g, sa, a, plume, sea, edge, L, cell, retreat, e, res, coarse_share, sand_share)
                continue
            if edge[y, x]:
                continue
            s[y, x] += lg + lsand
            g[y, x] += lg
            sa[y, x] += lsand
            plume[y, x] += lf - lsand
    # 2. sorting: the waves stir the mud up (the bed's fines that aren't
    # sand) into the water, under the sea and on the wet foreshore; it
    # settles again only where the water is quiet (deep, or sheltered)
    for y in range(H):
        for x in range(W):
            if edge[y, x]:
                continue
            e = E[y, x]
            z = b[y, x] + s[y, x]
            if e > 0.0 and (sea[y, x] or z < L + runup) and wear > 0.0:
                # the surf grinds sand to silt (basalt sand is soft: a black-sand beach on an
                # open coast lasts decades; on the most exposed shores sand never stays, and the
                # rock is bare to the waves): `wear` of the sand a step at full energy becomes mud
                wsa = min(1.0, wear * e) * sa[y, x]
                sa[y, x] -= wsa
            if e > 0.0 and (sea[y, x] or z < L + runup):
                mud = max(s[y, x] - g[y, x] - sa[y, x], 0.0)
                r = min(1.0, resus * e) * mud
                if r > 0.0:
                    ty, tx = y, x
                    if not sea[y, x]:
                        ty, tx, best = -1, -1, 1e18
                        for dy in range(-1, 2):
                            for dx in range(-1, 2):
                                yy, xx = y + dy, x + dx
                                if (dy or dx) and 0 <= yy < H and 0 <= xx < W and sea[yy, xx]:
                                    zz = b[yy, xx] + s[yy, xx]
                                    if zz < best:
                                        best, ty, tx = zz, yy, xx
                    if ty >= 0:
                        s[y, x] -= r
                        a[y, x] = max(a[y, x] - r, 0.0)
                        plume[ty, tx] += r
            if sea[y, x]:
                q = 1.0 - e
                d = min(1.0, settle * q * q) * plume[y, x]
                plume[y, x] -= d
                s[y, x] += d
                a[y, x] += d
    # 3. the bed moves: downslope under gravity and wave stirring (faster
    # where the waves reach the bed: k0 + kw * energy, m2 a step; shelves,
    # delta fronts), and in the surf zone the swash carries sand and gravel
    # shoreward, up to the run-up above sea level (beaches, berms). Shoreward
    # is up the profile (the bed smoothed over hundreds of metres), not toward
    # whichever neighbour stands higher: the swash runs up the beach, it does
    # not climb every bump (taking sand from both sides of a bump onto it held
    # every one-cell bump against the diffusion: the shallows were a
    # checkerboard, a third of their cells metres off their neighbours).
    # What reaches the open ocean is gone.
    _bed_moves(b, s, g, sa, a, sea, edge, E, profile, L, cell, runup, k0, kw, onshore, passes)
    # 4. longshore drift: waves meeting the shore at an angle drive a current
    # along it where they break (water shallower than `surf`, and the swash on
    # the beach face), and it carries the sand and gravel they stir, at a rate
    # like the CERC formula's: energy * sin(2 * angle) (`longshore`: the share
    # of a cell's sand and gravel moved a step at full energy and 45 degrees),
    # toward the down-drift side. The shore's direction is the profile's (the
    # bed smoothed over a few hundred metres); the waves come from where the
    # open water is (wave_y, wave_x). A headland standing above the run-up
    # stops it (the sand piles up against its up-drift side); where the coast
    # turns away (a headland's end, a bay's mouth) it carries on into deeper
    # water and builds it up until that is surf zone too: a spit grows, a bar
    # closes a bay. All the moves are found first, then made, so the order of
    # the sweep doesn't show. What reaches the open ocean is gone.
    if longshore > 0.0:
        my = np.zeros((H, W))
        mx = np.zeros((H, W))
        gf = np.zeros((H, W))
        zone = np.zeros((H, W), np.bool_)
        for y in range(H):
            for x in range(W):
                z = b[y, x] + s[y, x]
                zone[y, x] = E[y, x] > 0.0 and not edge[y, x] and ((sea[y, x] and L - z < surf) or (not sea[y, x] and z < L + runup))
        for y in range(1, H - 1):
            for x in range(1, W - 1):
                e = E[y, x]
                if not zone[y, x]:
                    continue
                cs = g[y, x] + sa[y, x]
                if cs <= 0.0:
                    continue
                py = 0.5 * (profile[y + 1, x] - profile[y - 1, x])
                px = 0.5 * (profile[y, x + 1] - profile[y, x - 1])
                pn = np.sqrt(py * py + px * px)
                wn = np.sqrt(wave_y[y, x] ** 2 + wave_x[y, x] ** 2)
                if pn < 1e-9 or wn < 1e-9:
                    continue
                ny_, nx_ = -py / pn, -px / pn                      # seaward
                dy_, dx_ = -wave_y[y, x] / wn, -wave_x[y, x] / wn  # the way the waves travel
                dn = dy_ * ny_ + dx_ * nx_
                if dn >= 0.0:
                    continue                                       # running off the shore, not onto it
                ty, tx = dy_ - dn * ny_, dx_ - dn * nx_            # along the shore, |t| = sin(angle)
                st_ = np.sqrt(ty * ty + tx * tx)
                if st_ < 1e-9:
                    continue
                # the current runs along a stretch of surf zone, building from nothing at its up-drift
                # end: a cell carries drift only where the surf zone goes on up-drift of it (a lone
                # surf cell in a delta's pond or channel has no longshore current; moving its sand
                # anyway, with nothing coming in, dug it into a pit)
                uy = y - (1 if ty > 0 else -1) if abs(ty) >= abs(tx) else y
                ux = x - (1 if tx > 0 else -1) if abs(tx) > abs(ty) else x
                if not zone[uy, ux]:
                    continue
                m = min(longshore * e * 2.0 * (-dn) * st_ * cs, 0.25 * cs)
                sh = abs(ty) + abs(tx)
                my[y, x] = m * ty / sh
                mx[y, x] = m * tx / sh
                gf[y, x] = g[y, x] / cs
        for y in range(1, H - 1):
            for x in range(1, W - 1):
                for k in range(2):
                    mv = my[y, x] if k == 0 else mx[y, x]
                    if mv == 0.0:
                        continue
                    yy = y + (1 if mv > 0 else -1) * (1 - k)
                    xx = x + (1 if mv > 0 else -1) * k
                    if not sea[yy, xx] and b[yy, xx] + s[yy, xx] >= L + runup:
                        continue                                   # a headland: it stays up-drift
                    amt = abs(mv)
                    s[y, x] -= amt
                    g[y, x] -= amt * gf[y, x]
                    sa[y, x] -= amt * (1.0 - gf[y, x])
                    if edge[yy, xx]:
                        continue
                    s[yy, xx] += amt
                    g[yy, xx] += amt * gf[y, x]
                    sa[yy, xx] += amt * (1.0 - gf[y, x])
    return E


def far_load_field(Z, X, fl):
    """The plate's bend under a heavy island off the map (`farLoad`): an
    elastic plate under a point load sags around it and bulges up beyond
    (the Kelvin function kei(r / alpha): zero at 3.9 alpha, the bulge's
    crest at 4.9 alpha, 1.4% of the sag). The Hawaiian arch (alpha ~70-80
    km) lifted O'ahu's reefs; Rarotonga's load lifted Mangaia's makatea.
    The load stands distanceMeters from the map's centre toward
    azimuthDegrees (0 north, 90 east). Returns the ground's rise (m) once
    the load is complete, scaled so the crest rises bulgeMeters (the
    fudge: real arches lift islands tens of metres)."""
    from scipy.special import kei
    zc, xc = Z.mean(), X.mean()
    az = np.radians(fl['azimuthDegrees'])
    lz, lx = zc - np.cos(az) * fl['distanceMeters'], xc + np.sin(az) * fl['distanceMeters']
    r = np.hypot(Z - lz, X - lx) / fl['alphaMeters']
    return fl['bulgeMeters'] * (-kei(r) / kei(0.0)) / 0.014281


def _far_growth(t, total, fl):
    """Share of the far island's load in place at step t (smooth over growthShare of the run)."""
    a, b = fl['growthShare']
    x = min(max((t / max(total, 1) - a) / max(b - a, 1e-9), 0.0), 1.0)
    return x * x * (3 - 2 * x)


def drowned(h, fixed, L):
    """Land below sea level L joined to the sea through ground below it."""
    below = (h < L) & ~fixed
    lab, n = nd.label(below | fixed, structure=np.ones((3, 3)))
    if n == 0:
        return below
    sea_labels = np.unique(lab[fixed])
    return below & np.isin(lab, sea_labels[sea_labels > 0])


def evolve(target, outlet, fixed, K, rain, mw, cell, cfg, log=print):
    """The landscape, grown rather than drawn. The island starts low under a
    heavy soil blanket; uplift raises the rock at a fixed rate from the
    drawing's broad heights (`target`, low-passed), while rain, rivers, creep,
    slumping and wind wear it down, so every slope, valley, ridge and wall is
    erosional, and hard rock stands up as peaks and walls.
    Coarse to fine (cfg['evolution']: grid metres and steps per level); the
    last level is this grid (`cell`).
    target: drawn shape + noise. outlet: sea. fixed: cells held at the drawing (the sea;
    lakes settle afterwards), as it rises. K: incision coefficient per cell. rain:
    relative rainfall. mw: how much each cell is mountain (0..1), where the
    hard intrusion lies.
    Returns a dict: height (surface), soil (loose depth over the rock),
    coarse (how much of it is blocks and gravel, m), hard (hardness of the
    rock at the surface), saprolite (how deep the rock under the loose
    layer is rotted, m), uplift (cumulative: the rock now at elevation b
    was at b - uplift when the island started, which is where its geology
    is fixed), seaFines / seaCoarse (sediment delivered to the sea and
    lakes over the run, m over a cell, where it arrived)."""
    _COLLAPSES.clear()
    _HISTORY.clear()
    _FINE[0] = float(cell)
    _HISTORY.bin_m = float((cfg.get('history') or {}).get('binMeters', 1.0))
    levels = cfg['evolution']
    total = sum(l['steps'] for l in levels)
    _FRAMES.start(target.shape, cell, cfg.get('frames'), total)
    state, t0 = None, 0
    # construction (`construction`, construct.py): the volcano is built; the drawing only seeds its first summits
    cc = cfg.get('construction')
    con = None
    if cc and cc.get('enabled'):
        # (no drawing: the summits are settings, `world.summitsKm`, in the order they are born)
        wk = None if cfg.get('drawing') else cfg['world']['summitsKm']
        summits = [(s_[0] * 1000.0, s_[1] * 1000.0) for s_ in wk] if wk else construct.seeds(target, cell, cc)
        con = construct.Construction(cc, summits, total, [s_[2] if len(s_) > 2 else 1.0 for s_ in wk] if wk else None,
                                     [s_[3] if len(s_) > 3 else None for s_ in wk] if wk else None)
        log('construction: ' + ', '.join(f"summit ({v['x'] / 1000:.1f}, {v['z'] / 1000:.1f}) km born at step {v['birth']:.0f}"
                                         for v in con.v))
    for lv in levels:
        f = max(1, int(round(lv['meters'] / cell)))
        c = cell * f
        if f == 1:
            grids = (target, outlet, fixed, K, rain, mw)
        else:
            grids = tuple(_coarsen(a, f) for a in (target, outlet, fixed, K, rain, mw))
            grids = (grids[0], grids[1] > 0.5, grids[2] > 0.5) + grids[3:]
        tg, out, fx, k, rn, w = grids
        if state is not None:
            # carry the land over to the finer grid: smoothed a little (in
            # coarse cells) and resampled cubically, so the coarse grid's own
            # staircase (cliff edges along its rows and columns, which hard
            # rock then never wears away) doesn't come along
            sm = cfg['levelSmoothCells']
            state = tuple(a.resize(tg.shape, lambda x, sh: _resize(x, sh, order=1)) if isinstance(a, timeline.Stack)
                          else _resize(nd.gaussian_filter(a, sm) if sm > 0 else a, tg.shape, order=3) for a in state)
            b_, s_, g_, w_ = state[0], np.maximum(state[1], 0), state[2], state[3]
            state = (b_, s_, np.clip(g_, 0, s_), np.maximum(w_, 0)) + state[4:7] + (np.clip(state[7], 0, s_ - np.clip(g_, 0, s_)),
                                                                             np.clip(state[8], 0, s_ - np.clip(g_, 0, s_)),
                                                                             state[9], state[10], np.maximum(state[11], 0), np.maximum(state[12], 0))
        state, hard = _level(tg, out, fx, k, rn, w, c, cfg, lv['steps'], t0, total, state, log, con)
        t0 += lv['steps']
    b, s, g, w, up, sea_f, sea_g, a, sa, stk, last, carb, terr = state
    if b.shape != target.shape:  # the levels stopped short of this grid (a quick bake)
        b, s, g, w, hard, up, sea_f, sea_g, a, sa, last, carb, terr = (_resize(x, target.shape) for x in (b, s, g, w, hard, up, sea_f, sea_g, a, sa, last, carb, terr))
        stk = stk.resize(target.shape, lambda x, sh: _resize(x, sh))
    cm = cfg.get('cement') if (cfg.get('cement') or {}).get('enabled') else None
    seaL = drowned(b + s, outlet, 0.0) | outlet
    cshare = timeline.provenance(carb, terr, nd.distance_transform_edt(~seaL) * cell <= cm['duneMeters'], cell, cm['mixMeters']) \
        if cm else np.zeros_like(b)
    s = np.maximum(s, 0)
    return {'height': b + s, 'soil': s, 'coarse': np.clip(g, 0, s), 'saprolite': np.maximum(w, 0), 'hard': hard, 'uplift': up,
            'seaFines': sea_f, 'seaCoarse': sea_g, 'alluvium': np.clip(a, 0, s - np.clip(g, 0, s)),
            'sand': np.clip(sa, 0, s - np.clip(g, 0, s)),
            'lime': stk.total([timeline.MID['limestone']]), 'surfaceAge': total - last, 'carbonateShare': cshare,
            'stack': stk, **(construction_out(con, b.shape, cell) if con is not None else {})}


def construction_out(con, shape, cell):
    """The built volcano's record for the steps after the evolution: the pile
    the layers follow and the dense core's roof (rock frame), on this grid."""
    con.grids(shape, cell, None, None)
    Z, X = np.mgrid[0:shape[0], 0:shape[1]].astype(np.float64) * cell
    return {'pile': con.pile(cell), 'roof': con.roof(X, Z, cell), 'dikes': con.core(X, Z), 'volcanoes': con.v, 'flows': con.flows}


def rho8_field(shape, cell, octave=92):
    """Fixed per-cell values 0 .. 1 for Rho8 routing: a hash of the cell centre's position in metres (a
    fixed function of the world, not of the grid's indices)."""
    iy, ix = np.mgrid[0:shape[0], 0:shape[1]]
    return (geology.hash01(((ix + 0.5) * cell).astype(np.int64), ((iy + 0.5) * cell).astype(np.int64), octave) + 1) / 2


def rivers(h, outlet, lakes, rain, cell, min_area, rho8=False, stub_meters=90.0):
    """River network of `h`: cells draining >= min_area (m^2 of average
    rainfall), not in lakes or the sea. Returns a list of (cells (y, x) int
    array, drainage per cell), each traced from a head (no upstream river cell)
    down to the sea, a lake, or the river it joins (that junction included)."""
    f, order = hydro.route(h, outlet)
    recv, dist = hydro.receivers_rho8(f, outlet, rho8_field(h.shape, cell)) if rho8 else hydro.receivers(f, outlet)
    A = hydro.accumulate(order, recv, (rain * cell * cell).ravel())
    H, W = h.shape
    water = (outlet | lakes).ravel()
    river = (A >= min_area) & ~water
    has_up = np.zeros(H * W, bool)
    src = np.nonzero(river)[0]
    r = recv[src]
    has_up[r[r >= 0]] = True
    heads = src[~has_up[src]]
    heads = heads[np.argsort(-A[heads], kind='stable')]
    taken = np.zeros(H * W, bool)
    lake_next = nd.binary_dilation(lakes, structure=np.ones((3, 3))).ravel() & ~lakes.ravel()
    out = []
    for hd in heads:
        path = []
        i = hd
        while i >= 0 and not water[i]:
            path.append(i)
            if taken[i]:
                break
            taken[i] = True
            i = recv[i]
        if i >= 0 and water[i]:
            path.append(i)  # end in the lake / sea
        if len(path) * cell < stub_meters and not (lake_next[hd]):
            continue  # (a short stub, unless it is a lake's outlet: a lagoon draining to the sea)
        p = np.array(path)
        out.append((np.c_[p // W, p % W], A[p]))
    return out, A.reshape(H, W)
