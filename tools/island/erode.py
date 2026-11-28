"""Terrain shaping for the island bake: fixed noise, rain, erosion, rivers.

There is no seed and nothing random: the noise is one fixed function of
position, so the island is the same every bake.

  noise(): fractal value noise (a hash of the lattice point, fixed constants).
  rainfall(): where it rains. Moist air arrives on the prevailing wind, rains
     out where it is forced uphill (orographic lift) and a little everywhere,
     and recharges over the sea: wet windward slopes, a dry rain shadow.
  evolve(): landscape evolution, coarse to fine: the island starts low and is
     uplifted toward the drawing's broad heights while these act on it, with
     two layers, bedrock and the soil on top of it:
     - rain-fed channel incision (stream power), E = K * Q^m * S, where Q is
       the rain draining through a cell; soil goes first, then bedrock, whose
       strength comes from a 3D geology (hardness()): hard crystalline cores
       under the mountains, dipping sedimentary beds elsewhere, both cut by
       joint sets. Hard rock erodes and weathers slowly, so it is exhumed;
     - the eroded sediment travels downstream and settles where the water
       slows (erosion-deposition): floodplains, fans, valley fills;
     - weathering turns rock into soil, fastest under thin soil, in wet and
       warm (low) ground, and in soft rock;
     - soil creep moves soil (only soil: bare rock doesn't creep) downhill,
       faster and faster towards a critical slope, so steep faces go bare;
     - slumping (talus): soil-covered slopes steeper than the angle of
       repose collapse; bare rock stands as steep as it is strong (cliffs);
       what falls lands as loose soil (scree);
     - wind: exposed crests are abraded (more where it is dry) and the
       material is dropped downwind;
     - anchoring: the broad shape (low-pass) is pulled back toward the drawn
       target each step: uplift. It carries the rock (and its geology) up,
       so where erosion is deepest, deeper rock is exhumed.
  rivers(): the river network of the eroded terrain: every cell that drains
     more than a threshold (rain-weighted area), traced downhill from its heads.
"""
import numpy as np
from numba import njit
from scipy import ndimage as nd

import hydro

DY, DX, DD = hydro.DY, hydro.DX, hydro.DD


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
    """Relative rainfall (land mean = 1) on the grid of `h`."""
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
    lift = np.maximum(hc - hu, 0) / ccell              # how steeply the air is pushed up
    frac = np.clip(cfg['rainBase'] * ccell / 1000 + cfg['rainLift'] * lift, 0, 1)
    q = np.ones(hc.shape)                              # moisture carried by the air
    rain = np.zeros(hc.shape)
    for _ in range(int(np.hypot(*hc.shape)) + 2):      # long enough to cross the map
        qu = nd.map_coordinates(q, up, order=1, mode='nearest')
        rain = qu * frac
        q = np.where(sc, 1.0, qu - rain)
    rain = np.maximum(nd.gaussian_filter(rain, 1.0), 0)
    rain = nd.zoom(rain, f, order=1)[:H, :W]
    rain = rain / max(rain[~sea].mean(), 1e-9)
    return np.maximum(rain, cfg['rainMinimum'])


@njit(cache=True)
def _incise(b, s, order, recv, dist, Q, Ks, Kb, m, fixed, soil_thin, q_channel, out_e):
    """Rain-fed channel incision (stream power), implicit, lowest cell first.
    Soil goes first (at the soil rate); then bedrock at its own, slower rate.
    Only where enough water gathers to make a channel (Q >= q_channel);
    above that, hillslopes are shaped by creep and slumping.
    out_e: metres removed per cell."""
    for t in range(order.shape[0]):
        i = order[t]
        r = recv[i]
        out_e[i] = 0.0
        if r < 0 or fixed[i] or Q[i] < q_channel:
            continue
        hi, hr = b[i] + s[i], b[r] + s[r]
        if hi <= hr:
            continue
        soil = s[i] > soil_thin
        K = Ks[i] if soil else Kb[i]
        F = K * Q[i] ** m / dist[i]
        e = hi - (hi + F * hr) / (1.0 + F)
        if soil:
            es = min(e, s[i])
            eb = (e - es) * Kb[i] / Ks[i]
        else:
            es = s[i]
            eb = max(e - es, 0.0)
        s[i] -= es
        b[i] -= eb
        out_e[i] = es + eb


@njit(cache=True)
def _deposit(s, order, recv, e, Q, area, G, fixed):
    """Sediment: what the channels eroded (e, metres over a cell) travels
    downstream, highest cell first; each cell keeps the share G * area / Q of
    the load passing through (erosion-deposition, as in Davy & Lague / Yuan et
    al.): little where much water flows, so big rivers carry it on, and it
    settles where flow spreads and slows (floodplains, fans). Sediment
    reaching the sea or a lake is gone."""
    load = np.zeros(s.size)
    sf = s.ravel()
    for t in range(order.shape[0] - 1, -1, -1):
        i = order[t]
        if fixed[i]:
            continue
        L = load[i] + e[i]
        d = L * min(1.0, G * area / Q[i])
        sf[i] += d
        r = recv[i]
        if r >= 0:
            load[r] += L - d


@njit(cache=True)
def _q(drop, crit):
    if drop <= 0:
        return 0.0
    r = min(drop / crit, 0.95)
    return drop / (1.0 - r * r)


@njit(cache=True)
def _creep(b, s, kd, fixed, crit):
    """Soil creep: soil (only soil; bare rock doesn't creep) moves to lower
    neighbours, nonlinearly (Roering): in proportion to the drop, and
    increasingly fast as the slope approaches the critical slope `crit` (drop
    per cell), so steep faces shed their soil."""
    H, W = b.shape
    ds = np.zeros((H, W))
    for y in range(H):
        for x in range(W):
            if fixed[y, x] or s[y, x] <= 0:
                continue
            h = b[y, x] + s[y, x]
            out = 0.0
            for k in (1, 3, 4, 6):
                ny, nx = y + DY[k], x + DX[k]
                if 0 <= ny < H and 0 <= nx < W:
                    out += _q(h - b[ny, nx] - s[ny, nx], crit)
            out *= kd[y, x]
            if out <= 0:
                continue
            f = kd[y, x] * min(1.0, s[y, x] / out)
            for k in (1, 3, 4, 6):
                ny, nx = y + DY[k], x + DX[k]
                if 0 <= ny < H and 0 <= nx < W:
                    q = _q(h - b[ny, nx] - s[ny, nx], crit) * f
                    ds[y, x] -= q
                    if not fixed[ny, nx]:
                        ds[ny, nx] += q
    s += ds


@njit(cache=True)
def _talus(b, s, fixed, max_drop, iters):
    """Slumping: any cell more than max_drop[y, x] (per cell of distance) above
    its lowest neighbour sheds half the excess, soil first then rock; it lands
    as loose soil (scree) on the neighbour. Loose soil only holds the angle of
    repose; strong bare rock can stand far steeper (cliffs)."""
    H, W = b.shape
    for _ in range(iters):
        for y in range(H):
            for x in range(W):
                if fixed[y, x]:
                    continue
                h = b[y, x] + s[y, x]
                best, by, bx = 0.0, -1, -1
                for k in range(8):
                    ny, nx = y + DY[k], x + DX[k]
                    if ny < 0 or nx < 0 or ny >= H or nx >= W:
                        continue
                    d = h - b[ny, nx] - s[ny, nx] - max_drop[y, x] * DD[k]
                    if d > best:
                        best, by, bx = d, ny, nx
                if by >= 0:
                    mv = best * 0.5
                    fs = min(mv, s[y, x])
                    s[y, x] -= fs
                    b[y, x] -= mv - fs
                    if not fixed[by, bx]:
                        s[by, bx] += mv


def strata(b, X, Z, geo):
    """How hard the bedrock is at elevation b, position (X, Z): beds of fixed
    thickness, gently dipping and folded, alternating soft and hard.
    Returns 0 (soft bed) .. 1 (hard bed). Same formula as the browser uses
    to colour exposed rock (manifest 'geology')."""
    fold = geo['foldMeters'] * np.sin(X / geo['foldWavelength']) * np.cos(Z / (geo['foldWavelength'] * 0.73))
    depth = b + geo['dipEast'] * X + geo['dipSouth'] * Z + fold
    # two interleaved bed thicknesses, so the layering isn't a regular stripe
    w = 0.6 * np.sin(2 * np.pi * depth / geo['bedMeters']) + 0.4 * np.sin(2 * np.pi * depth / (geo['bedMeters'] * 0.382) + 1.3)
    return np.clip((w - (1 - 2 * geo['hardShare'])) * 3, 0, 1)


def joints(X, Z, cell, geo):
    """Vertical joint sets (systematic fractures): two sets of parallel planes
    at fixed spacing, roughly perpendicular, gently warped (fixed noise).
    Returns 0 (between joints) .. 1 (on a joint)."""
    warp = noise(X.shape, cell, 4 * geo['jointSpacing'][1], geo['jointSpacing'][0], 0.8) * geo['jointWarpMeters']
    out = np.zeros(X.shape)
    for k, (spacing, angle) in enumerate(zip(geo['jointSpacing'], geo['jointAngles'])):
        a = np.radians(angle)
        u = (X * np.cos(a) + Z * np.sin(a) + warp * (1 if k == 0 else -1)) / spacing
        d = np.abs(u - np.round(u)) * spacing          # metres to the nearest plane of this set
        out = np.maximum(out, np.exp(-(d / geo['jointWidth']) ** 2))
    return out


def hardness(b, X, Z, roof, vjoints, geo):
    """How strong the bedrock is at elevation b, position (X, Z): 0 .. 1.
    Below `roof` (the top of the intrusion under the mountains) it is hard
    crystalline rock with horizontal sheeting joints; above it, the dipping
    sedimentary beds (strata()). Joints weaken both."""
    sed = geo['sedimentHardness'][0] + (geo['sedimentHardness'][1] - geo['sedimentHardness'][0]) * strata(b, X, Z, geo)
    ig = np.clip((roof - b) / geo['intrusionContactMeters'] + 0.5, 0, 1)
    u = b / geo['sheetMeters']
    sheet = np.exp(-((np.abs(u - np.round(u)) * geo['sheetMeters']) / geo['jointWidth']) ** 2)
    j = np.maximum(vjoints, sheet * ig)
    return (sed * (1 - ig) + geo['intrusionHardness'] * ig) * (1 - geo['jointWeakness'] * j)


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


def _level(target, outlet, fixed, K, rain, mw, cell, cfg, steps, t0, total, state, log):
    """Run `steps` steps of landscape evolution on one grid (see module doc).
    state: (rock b, soil s, cumulative uplift) or None to start low."""
    geo = cfg['geology']
    ramp = lambda t: cfg['upliftStart'] + (1 - cfg['upliftStart']) * min(1.0, t / (cfg['upliftRampShare'] * total))
    if state is None:
        start = target * ramp(0)
        s = np.where(fixed, 0.0, cfg['soilInitialMeters'])
        b = start - s
        uplift = np.zeros_like(target)
    else:
        b, s, uplift = state
    # the intrusion's roof, fixed in the rock (rock frame = b - uplift):
    # a set depth below where the surface started, under the mountains only
    roof = target * cfg['upliftStart'] - geo['intrusionRoofDepth'] - (1 - np.clip(mw * 2, 0, 1)) * 5000
    Z, X = np.mgrid[0:target.shape[0], 0:target.shape[1]].astype(np.float64) * cell  # metres south, east
    vj = joints(X, Z, cell, geo)
    fixedf = fixed.ravel()
    m = cfg['erosionAreaExponent']
    D = cfg['creepDiffusivity']  # m^2 per step: [base, extra per unit rain]
    kd = (D[0] + D[1] * rain) / (cell * cell) * ~fixed
    # explicit creep is stable below 0.25 per pass: split each step into passes
    creep_passes = max(1, int(np.ceil(kd.max() / 0.2)))
    kd = kd / creep_passes
    pull = cfg['erosionAnchorPull']
    runoff = (rain * cell * cell).ravel()
    vy, vx = wind_vector(cfg)
    carry = cfg['windCarryMeters'] / cell
    wind_k = cfg['windAbrasion'] / (1 + rain) * ~fixed
    e = np.zeros(target.size)
    for it in range(steps):
        t = t0 + it
        # chemical weathering is fastest where it is wet and warm (low)
        climate = (1 - cfg['weatheringRainShare'] + cfg['weatheringRainShare'] * rain) *             np.exp(-np.maximum(b + s, 0) / cfg['weatheringColdMeters'])
        desired = target * ramp(t)
        h = b + s
        # rain: runoff cuts channels, soil first, then rock (hard rock slower)
        f, order = hydro.route(h, outlet)
        recv, dist = hydro.receivers(f, outlet)
        Q = hydro.accumulate_spread(f, order, runoff, cfg['flowSpreadExponent'])
        hard = hardness(b - uplift, X, Z, roof, vj, geo)
        Kb = K * cfg['bedrockErodibility'] * (1 - (1 - geo['hardErodibility']) * hard)
        bf, sf = b.ravel(), s.ravel()
        _incise(bf, sf, order, recv, dist * cell, Q, K.ravel(), Kb.ravel(), m, fixedf,
                cfg['soilThinMeters'], cfg['channelMinAreaKm2'] * 1e6, e)
        # ... and drops it again where the water slows
        _deposit(s, order, recv, e, Q, cell * cell, cfg['sedimentDeposition'], fixedf)
        # weathering: rock turns to soil, fastest under thin soil, slowest in hard rock
        P = cfg['soilProduction'] * climate * np.exp(-s / cfg['soilProductionDepth']) * (1 - geo['hardWeathering'] * hard) * ~fixed
        b -= P
        s += P
        # rain splash / creep moves soil downhill
        for _ in range(creep_passes):
            _creep(b, s, kd, fixed, cfg['soilCriticalSlope'] * cell)
        # slumping: soil at the angle of repose, bare rock as steep as it is strong
        stand = np.where(s > cfg['soilThinMeters'], cfg['talusSlope'],
                         cfg['talusSlope'] + (cfg['rockMaxSlope'] - cfg['talusSlope']) * hard ** 2)
        _talus(b, s, fixed, stand * cell, cfg['talusIterations'])
        # wind: abrade exposed crests (soil, and slowly rock), drop it downwind
        h = b + s
        crest = np.maximum(h - lowpass(h, cell, cfg['windExposureMeters']), 0)
        cut = wind_k * crest
        cs = np.minimum(cut, s)
        cb = (cut - cs) * cfg['windRockFactor']
        drop = nd.gaussian_filter(nd.shift(cs + cb, (vy * carry, vx * carry), order=1, mode='constant'), carry / 2)
        s = s - cs + np.where(fixed, 0, drop)
        b = b - cb
        # uplift: raises the rock (and its geology) toward the drawing's broad
        # heights; everything finer is what erosion makes of it
        lift = pull * lowpass(np.where(fixed, 0, desired - b - s), cell, cfg['erosionAnchorMeters'])
        b = b + lift
        uplift += lift
        b = np.where(fixed, desired, b)
        s = np.where(fixed, 0.0, np.maximum(s, 0))
        if it % 50 == 0 or it == steps - 1:
            land = ~fixed
            log(f'  {cell:.0f} m step {t + 1}/{total}: height {h[land].mean():.0f} m (drawn {desired[land].mean():.0f}), '
                f'uplift {uplift[land].mean():.0f} m, soil {s[land].mean():.1f} m, bare rock {(s[land] < cfg["soilThinMeters"]).mean() * 100:.0f}%')
    return b, s, uplift, hard


def evolve(target, outlet, fixed, K, rain, mw, cell, cfg, log=print):
    """The landscape, grown rather than drawn. The island starts low under a
    heavy soil blanket; uplift raises the rock toward the drawing's broad
    heights (`target`, low-passed) over the run, while rain, rivers, creep,
    slumping and wind wear it down, so every slope, valley, ridge and wall is
    erosional, and hard rock stands up as peaks and walls.
    Coarse to fine (cfg['evolution']: grid metres and steps per level); the
    last level is this grid (`cell`).
    target: drawn shape + noise. outlet: sea. fixed: sea and lakes (held at
    the drawing, as it rises). K: incision coefficient per cell. rain:
    relative rainfall. mw: how much each cell is mountain (0..1), where the
    hard intrusion lies.
    Returns (surface height, soil depth, hardness of the rock at the surface)."""
    levels = cfg['evolution']
    total = sum(l['steps'] for l in levels)
    state, t0 = None, 0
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
            state = tuple(_resize(a, tg.shape) for a in state)
        b, s, up, hard = _level(tg, out, fx, k, rn, w, c, cfg, lv['steps'], t0, total, state, log)
        state, t0 = (b, s, up), t0 + lv['steps']
    b, s, up = state
    return b + s, s, hard


def rivers(h, outlet, lakes, rain, cell, min_area):
    """River network of `h`: cells draining >= min_area (m^2 of average
    rainfall), not in lakes or the sea. Returns a list of (cells (y, x) int
    array, drainage per cell), each traced from a head (no upstream river cell)
    down to the sea, a lake, or the river it joins (that junction included)."""
    f, order = hydro.route(h, outlet)
    recv, dist = hydro.receivers(f, outlet)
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
        if len(path) < 3:
            continue
        p = np.array(path)
        out.append((np.c_[p // W, p % W], A[p]))
    return out, A.reshape(H, W)
