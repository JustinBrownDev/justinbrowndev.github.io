"""The island's rock: what lies at any point (x east, z south, elevation b).

One fixed function of position (no seed, nothing random), the same in the
bake's 2D landscape evolution (arrays) and its 3D volume (hardness_at(),
one point at a time; check.py verifies they agree). Everything is irregular the way rock is: no sine waves, no
regular spacings. Irregularity comes from a fixed integer hash.

  fold():    how far the beds are pushed up or down (folding), fractal noise.
  strata():  the layered rock of a volcanic island: formations of
             irregular thickness (jittered boundaries around a mean
             `bedMeters`), each its own hardness (piles of lava flows hard,
             ash and cinder soft), blended over `bedSoftMeters` at each
             boundary; inside them single lava flows (`flowMeters`, jittered),
             each a hard core between a rubbly, weak top and base (clinker:
             `clinkerMeters`, `clinkerWeakness`), so walls step in ledges.
             The layers lie along the old volcano's surface (`pile`, passed
             in through `folded`: they dip away from the peaks, the way lava
             flowed), plus an optional regional tilt (`dipEast`, `dipSouth`)
             and folding.
  dikes():   hard vertical sheets of rock that fed the eruptions, roughly
             parallel to the rift (`dikeAngle`), at jittered spacings, in
             segments, each its own width: walls where the rock around them
             weathers back. Carried with the joints in one vertical-sheet
             field (rock_frame): positive = open joint (weak), negative =
             dike (hard).
  joints():  vertical fractures: sets of roughly parallel planes at jittered
             spacings, warped, and broken into segments along their length
             (a joint runs a while, then stops); 0 .. 1 (on an open joint).
             Each plane its own width (a few master joints, many hairlines),
             and each block between them its own weakness, so a face steps
             in and out block by block instead of being engraved with a grid.
  sheets():  sheeting joints in the crystalline cores: near-horizontal,
             jittered and undulating, also in segments; 0 .. 1.
  faults():  a few long vertical fractures cutting the island into big
             blocks: a weak zone along each, and each block's beds moved
             up or down (throw) and tilted (its beds dip their own way).
             Off by default (width, throw and tilt 0).

The rock's shape (how it weathers back into cliffs, ledges, overhangs) is
not here: it is the 3D volume (volume.py), built from hardness_at() below,
the same rock one point at a time.

Every function takes numpy arrays (or floats) and broadcasts.
"""
import numpy as np

M32 = np.uint64(0xFFFFFFFF)


def _hash01_np(ix, iy, salt):
    """Reference (numpy) version of hash01: same bits."""
    ix = np.asarray(ix, np.int64).astype(np.uint64) & M32
    iy = np.asarray(iy, np.int64).astype(np.uint64) & M32
    h = ((ix * np.uint64(0x9E3779B1)) & M32) ^ ((iy * np.uint64(0x85EBCA77)) & M32) \
        ^ ((np.uint64(salt) * np.uint64(0xC2B2AE3D)) & M32)
    h ^= h >> np.uint64(15)
    h = (h * np.uint64(0x2C1B3C6D)) & M32
    h ^= h >> np.uint64(12)
    h = (h * np.uint64(0x297A2D39)) & M32
    h ^= h >> np.uint64(15)
    return h.astype(np.float64) / 2 ** 31 - 1.0


def _hash01_scalar(ix, iy, salt):
    M = np.uint64(0xFFFFFFFF)
    x = np.uint64(ix) & M
    y = np.uint64(iy) & M
    h = ((x * np.uint64(0x9E3779B1)) & M) ^ ((y * np.uint64(0x85EBCA77)) & M) ^ ((np.uint64(salt) * np.uint64(0xC2B2AE3D)) & M)
    h ^= h >> np.uint64(15)
    h = (h * np.uint64(0x2C1B3C6D)) & M
    h ^= h >> np.uint64(12)
    h = (h * np.uint64(0x297A2D39)) & M
    h ^= h >> np.uint64(15)
    return np.float64(h) / 2147483648.0 - 1.0


try:   # compiled, and over all cores for big arrays (half the 2D bake's time was this hash in numpy)
    from numba import vectorize
    _SIG = ['float64(int64, int64, int64)']
    _hash_par = vectorize(_SIG, target='parallel')(_hash01_scalar)
    _hash_one = vectorize(_SIG)(_hash01_scalar)
except Exception:   # no numba: the numpy version
    _hash_par = _hash_one = None


def hash01(ix, iy, salt):
    """Fixed integer hash of (ix, iy, salt) -> [-1, 1). (Same bits as JS
    with Math.imul: only the low 32 bits of each product matter.)"""
    if _hash_par is None:
        return _hash01_np(ix, iy, salt)
    ix, iy = np.asarray(ix, np.int64), np.asarray(iy, np.int64)
    n = max(ix.size, iy.size)
    return (_hash_par if n >= 65536 else _hash_one)(ix, iy, np.int64(salt))


def _fade(t):
    return t * t * t * (t * (t * 6 - 15) + 10)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def vnoise1(u, salt):
    """1D value noise, [-1, 1], unit lattice."""
    i = np.floor(u)
    t = _fade(u - i)
    i = i.astype(np.int64)
    return hash01(i, 0, salt) * (1 - t) + hash01(i + 1, 0, salt) * t


def vnoise2(x, z, salt):
    """2D value noise, [-1, 1], unit lattice."""
    ix, iz = np.floor(x), np.floor(z)
    tx, tz = _fade(x - ix), _fade(z - iz)
    ix, iz = ix.astype(np.int64), iz.astype(np.int64)
    a = hash01(ix, iz, salt) * (1 - tx) + hash01(ix + 1, iz, salt) * tx
    b = hash01(ix, iz + 1, salt) * (1 - tx) + hash01(ix + 1, iz + 1, salt) * tx
    return a * (1 - tz) + b * tz


def fbm2(x, z, longest, shortest, falloff, salt):
    """Fractal value noise, roughly unit amplitude: octaves from `longest`
    down to `shortest` wavelength (m), amplitude (wavelength/longest)^falloff."""
    out, total, lam, o = 0.0, 0.0, float(longest), 0
    while lam >= shortest:
        a = (lam / longest) ** falloff
        out = out + a * vnoise2(x / lam + 0.37 * o, z / lam + 0.71 * o, salt * 16 + o)
        total += a * a
        lam /= 2
        o += 1
    return out / np.sqrt(total) / 0.6


def fold(x, z, geo):
    return geo['foldMeters'] * fbm2(x, z, geo['foldWavelength'], geo['foldShortestMeters'], 1.0, 1)


def _planes(u, jitter, salt):
    """Planes near integer positions i + jitter/2 * hash(i), along u (in
    spacings). Returns (index of the nearest plane, distance to it in spacings)."""
    i0 = np.floor(u).astype(np.int64)
    best_i, best_d = i0, np.full(np.shape(u), np.inf)
    for k in (-1, 0, 1, 2):
        i = i0 + k
        d = np.abs(u - (i + 0.5 * jitter * hash01(i, 0, salt)))
        closer = d < best_d
        best_i, best_d = np.where(closer, i, best_i), np.where(closer, d, best_d)
    return best_i, best_d


def _bed_tone(k, hard_share):
    """Hardness of bed k: hard beds (share hard_share) 0.6..1, soft 0..0.4."""
    v, w = (hash01(k, 0, 3) + 1) / 2, (hash01(k, 0, 4) + 1) / 2
    return np.where(v < hard_share, 0.6 + 0.4 * w, 0.4 * w)


def strata(b, x, z, geo, folded=None):
    """Hardness of the layered rock at elevation b, position (x, z): 0 .. 1.
    `folded` (fold(x, z, geo)) may be passed in when x, z don't change."""
    if folded is None:
        folded = fold(x, z, geo)
    if geo.get('bedLobeMeters', 0) > 0:
        return strata_lobes(b, x, z, folded, geo)
    base = b + geo['dipEast'] * x + geo['dipSouth'] * z + folded
    d = base / geo['bedMeters']
    jit, hs = geo['bedJitter'], geo['hardShare']
    lo = lambda k: k + 0.5 * jit * hash01(k, 0, 2)   # bed k spans [lo(k), lo(k+1))
    k = np.floor(d).astype(np.int64)
    k = k - (d < lo(k)) + (d >= lo(k + 1))
    soft = geo['bedSoftMeters'] / geo['bedMeters']
    tone = _bed_tone(k, hs)
    below, above = d - lo(k), lo(k + 1) - d                 # (in bed spacings)
    # towards each boundary, blend to the midpoint with the neighbouring bed
    tone = tone + (0.5 * (_bed_tone(k - 1, hs) + tone) - tone) * (1 - smooth(0, soft, below))
    tone = tone + (0.5 * (_bed_tone(k + 1, hs) + tone) - tone) * (1 - smooth(0, soft, above))
    if geo['flowMeters'] > 0:   # single flows: hard cores, rubbly tops and bases
        _, dd = _planes(base / geo['flowMeters'], geo['flowJitter'], 40)
        tone = tone * (1 - geo['clinkerWeakness'] * np.exp(-(dd * geo['flowMeters'] / geo['clinkerMeters']) ** 2))
    return tone


def dikes(x, z, geo, footprint=0.0):
    """Dikes at (x, z): 0 .. 1 (inside one). footprint (m): the size of what
    one sample stands for (a grid's cell): the sheet as a sampler that wide
    sees it, its profile spread by the footprint with the rock in it
    conserved, so wider and weaker. A sheet narrower than the grid, sampled
    at single points, is caught where a point happens to fall on it and
    missed between: beads along its line (the volume's dike walls came out
    as rows of teeth: volume.dikeFootprintVoxels, diag/dikewall.py)."""
    if geo['dikeSpacing'] <= 0:
        return 0.0 * x
    a = np.radians(geo['dikeAngle'])
    sp = geo['dikeSpacing']
    warp = fbm2(x, z, 4 * sp, sp / 4, 0.8, 45) * geo['dikeWarpMeters']
    u = (x * np.cos(a) + z * np.sin(a) + warp) / sp
    v = -x * np.sin(a) + z * np.cos(a)
    i, d = _planes(u, geo['dikeJitter'], 46)
    open_ = _segments(v, i, geo['dikeSegmentMeters'], geo['dikeContinuity'], 47)
    wid = geo['dikeWidth'] * np.exp(geo['dikeWidthSpread'] * hash01(i, 0, 48))
    if footprint > 0:
        seen = np.sqrt(wid * wid + footprint * footprint)
        return open_ * (wid / seen) * np.exp(-(d * sp / seen) ** 2)
    return open_ * np.exp(-(d * sp / wid) ** 2)


def vertical_sheets(vj, dk):
    """One field for vertical sheets: open joints (vj, weak, > 0) and dikes
    (dk, hard, < 0); a dike seals the joints it crosses."""
    return vj * (1 - dk) - dk


def _segments(s, i, length, continuity, salt):
    """Whether a fracture plane i is open at position s along it (0 .. 1):
    each plane its own stretch of 1D noise, open over about `continuity`."""
    n = vnoise1(s / length + 97.13 * hash01(i, 0, salt), salt + 1)
    return smooth(-0.15, 0.15, n + 2 * continuity - 1)


def joints(x, z, geo, width=None, weights=None):
    """Vertical joints at (x, z): 0 .. 1 (on an open joint). width: how
    wide a joint is (m; default geo['jointWidth']); weights: per joint set
    (default 1). Each plane has its own width (`jointWidthSpread`: a few wide
    master joints, many hairlines). Returns (joint weakness, block id): the
    id of the joint-bounded column each point is in (a float holding an
    integer); erode.hardness() weakens each block by its own share of up to
    `jointBlockWeakness` per lava flow (block_weakness()), so a face steps
    in and out block by block and flow by flow, the way columnar joints are
    confined to the flow they cooled in. (Weakening a block through the
    whole column made the landscape a grid of block-shaped mesas and pits:
    city blocks with the joints as streets.)"""
    sp = geo['jointSpacing']
    width = geo['jointWidth'] if width is None else width
    scale = geo.get('jointWidthScale', [1] * len(sp))
    spread, bw = geo.get('jointWidthSpread', 0), geo.get('jointBlockWeakness', 0)
    warp = fbm2(x, z, 4 * max(sp), min(sp), 0.8, 5) * geo['jointWarpMeters']
    out, block = 0.0 * x, np.zeros(np.shape(x), np.int64)
    for k, (spacing, angle) in enumerate(zip(sp, geo['jointAngles'])):
        a = np.radians(angle)
        u = (x * np.cos(a) + z * np.sin(a) + warp * (1 if k == 0 else -1)) / spacing
        v = -x * np.sin(a) + z * np.cos(a)
        i, d = _planes(u, geo['jointJitter'], 10 + 2 * k)
        open_ = _segments(v, i, geo['jointSegmentMeters'], geo['jointContinuity'], 20 + 2 * k)
        w = 1.0 if weights is None else weights[k]
        wid = width * scale[k] * np.exp(spread * hash01(i, 0, 30 + 2 * k))
        out = np.maximum(out, w * open_ * np.exp(-(d * spacing / wid) ** 2))
        blk = i - (u < i + 0.5 * geo['jointJitter'] * hash01(i, 0, 10 + 2 * k))
        block = ((hash01(block, blk, 70 + k) + 1) * 2 ** 30).astype(np.int64)   # the block's id
    return out, block.astype(np.float64)


def flow_index(base, geo):
    """Which lava flow (index, as in strata()) lies at layer coordinate
    `base` (b + dips + folded): flows span [p(k), p(k+1))."""
    F, jit = geo['flowMeters'], geo['flowJitter']
    u = base / F
    p = lambda k: k + 0.5 * jit * hash01(k, 0, 40)
    k = np.floor(u).astype(np.int64)
    return k - (u < p(k)) + (u >= p(k + 1))


def joint_open(block, flow, geo):
    """Whether the joints around a block are open within one lava flow:
    0 .. 1. Joints form as each flow cools, so one that is open in a flow is
    often closed in the next (`jointFlowContinuity`: the share open); a
    slot then steps from flow to flow instead of running as one straight
    trench through the whole pile. 1 where block < 0 (no blocks known)."""
    c = geo.get('jointFlowContinuity', 1.0)
    n = hash01(np.maximum(block, 0).astype(np.int64), flow, 83)
    return np.where(block < 0, 1.0, smooth(-0.15, 0.15, n + 2 * c - 1))


def block_weakness(block, flow, geo):
    """Weakness of a joint block within one lava flow: 0 .. jointBlockWeakness
    (none where block < 0: 'intact', no block weakness)."""
    bw = geo.get('jointBlockWeakness', 0)
    w = bw * (hash01(np.maximum(block, 0).astype(np.int64), flow, 79) + 1) / 2
    return np.where(block < 0, 0.0, w)


def faults(x, z, geo):
    """Faults: a few long vertical fractures that cut the whole island into
    big blocks (spacing `faultSpacing` per family, at `faultAngles`,
    jittered, warped by `faultWarpMeters`). Each has a broken, weak zone
    (`faultWidthMeters`), and each block between them has moved up or down
    by up to `faultThrowMeters`, so its beds lie at their own height, and
    tilted by up to `faultTiltSlope`, so its beds dip their own way.
    Returns (weakness 0..1, vertical offset of the beds m)."""
    sp = geo.get('faultSpacing', [3000, 3000])
    width, throw = geo.get('faultWidthMeters', 0), geo.get('faultThrowMeters', 0)
    tilt = geo.get('faultTiltSlope', 0)
    weak, shift = 0.0 * x, 0.0 * x
    if width <= 0 and throw <= 0 and tilt <= 0:
        return weak, shift
    warp = fbm2(x, z, 4 * max(sp), min(sp) / 4, 0.8, 40) * geo['faultWarpMeters']
    jit = geo['faultJitter']
    for f, (spacing, angle) in enumerate(zip(sp, geo['faultAngles'])):
        a = np.radians(angle)
        u = (x * np.cos(a) + z * np.sin(a) + warp * (1 if f == 0 else -1)) / spacing
        p = lambda k: k + 0.5 * jit * hash01(k, 0, 50 + 2 * f)
        k = np.floor(u).astype(np.int64)
        k = k - (u < p(k)) + (u >= p(k + 1))          # the block u lies in: [p(k), p(k+1))
        d = np.minimum(u - p(k), p(k + 1) - u) * spacing
        if width > 0:
            weak = np.maximum(weak, np.exp(-(d / width) ** 2))
        shift = shift + throw * hash01(k, f, 51 + 2 * f)
        if tilt > 0:   # the block rotated about its middle: its beds dip across it
            shift = shift + tilt * hash01(k, f, 52 + 2 * f) * (u - (p(k) + p(k + 1)) / 2) * spacing
    return weak, shift


def sheets_frame(x, z, geo):
    """The x, z-only part of sheets(): (undulation m, openness 0..1)."""
    und = fbm2(x, z, 8 * geo['sheetMeters'], geo['sheetMeters'], 1.0, 6) * geo['sheetUndulationMeters']
    L = geo['sheetSegmentMeters']
    n = vnoise2(x / L, z / L, 7)
    return und, smooth(-0.15, 0.15, n + 2 * geo['sheetContinuity'] - 1)


def sheets(b, und, openness, geo):
    """Sheeting joints at elevation b (with sheets_frame()'s und, openness): 0 .. 1."""
    _, d = _planes((b + und) / geo['sheetMeters'], geo['sheetJitter'], 30)
    return openness * np.exp(-(d * geo['sheetMeters'] / geo['jointWidth']) ** 2)


# ---- The same rock, one point at a time (compiled; for the 3D volume) ----
# rock_params() packs the settings; hardness_at() is erode.hardness() at one
# point, given the x, z-only parts (erode.rock_frame()) at that column.
# check.py verifies they agree with the array versions above.
import numba as _nb

_M32 = np.uint64(0xFFFFFFFF)


@_nb.njit(cache=True)
def hash01_at(ix, iy, salt):
    h = ((np.uint64(ix) & _M32) * np.uint64(0x9E3779B1)) & _M32
    h ^= ((np.uint64(iy) & _M32) * np.uint64(0x85EBCA77)) & _M32
    h ^= ((np.uint64(salt) & _M32) * np.uint64(0xC2B2AE3D)) & _M32
    h ^= h >> np.uint64(15)
    h = (h * np.uint64(0x2C1B3C6D)) & _M32
    h ^= h >> np.uint64(12)
    h = (h * np.uint64(0x297A2D39)) & _M32
    h ^= h >> np.uint64(15)
    return np.float64(h) / 2147483648.0 - 1.0


@_nb.njit(cache=True)
def _bed_tone_at(k, hs):
    v, w = (hash01_at(k, 0, 3) + 1) / 2, (hash01_at(k, 0, 4) + 1) / 2
    return 0.6 + 0.4 * w if v < hs else 0.4 * w


@_nb.njit(cache=True)
def _smooth_at(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def rock_params(geo):
    """The settings hardness_at() needs, as one array."""
    return np.array([geo['bedMeters'], geo['bedJitter'], geo['hardShare'], geo['bedSoftMeters'],
                     geo['dipEast'], geo['dipSouth'], geo['sedimentHardness'][0], geo['sedimentHardness'][1],
                     geo['intrusionHardness'], geo['intrusionContactMeters'], geo['sheetMeters'],
                     geo['sheetJitter'], geo['jointWidth'], geo['jointWeakness'],
                     geo['flowMeters'], geo['flowJitter'], geo['clinkerMeters'], geo['clinkerWeakness'],
                     geo['dikeHardness'], geo.get('jointBlockWeakness', 0),
                     geo.get('jointFlowContinuity', 1.0), geo.get('bedLobeMeters', 0.0)], np.float64)


@_nb.njit(cache=True)
def lobe_at(k, x, z, L):
    """The lobe of bed k at (x, z) (bedLobeMeters L > 0): a bed is not one
    sheet across the island but a patchwork of lobes (the flows of one
    period went down some sectors and not others), irregular cells about L
    across (nearest of jittered sites), each bed's own (its frame turned and
    shifted by a hash of k, so lobe margins in one bed don't line up with
    the next's). -> the lobe's site (lattice indices, unique to the bed)."""
    a = np.pi * hash01_at(k, 0, 61)
    ca, sa = np.cos(a), np.sin(a)
    u = (x * ca + z * sa) / L + 4096.0 * hash01_at(k, 0, 62)
    v = (-x * sa + z * ca) / L + 4096.0 * hash01_at(k, 0, 63)
    iu, iv = np.int64(np.floor(u)), np.int64(np.floor(v))
    best, bu, bv = np.inf, iu, iv
    for du in range(-1, 2):
        for dv in range(-1, 2):
            pu, pv = iu + du, iv + dv
            cu = pu + 0.5 + 0.45 * hash01_at(pu, pv, 64)
            cv = pv + 0.5 + 0.45 * hash01_at(pu, pv, 65)
            dd = (u - cu) ** 2 + (v - cv) ** 2
            if dd < best:
                best, bu, bv = dd, pu, pv
    return bu, bv


@_nb.njit(cache=True)
def _tone_at(k, x, z, hs, L):
    """Bed k's hardness tone at (x, z): the bed's own (L <= 0) or its lobe's."""
    if L <= 0:
        return _bed_tone_at(k, hs)
    bu, bv = lobe_at(k, x, z, L)
    v, w = (hash01_at(bu, bv, 3) + 1) / 2, (hash01_at(bu, bv, 4) + 1) / 2
    return 0.6 + 0.4 * w if v < hs else 0.4 * w


@_nb.njit(cache=True)
def strata_at(b, x, z, folded, P):
    B, jit, hs = P[0], P[1], P[2]
    base = b + P[4] * x + P[5] * z + folded
    d = base / B
    k0 = np.int64(np.floor(d))
    k = k0
    if d < k0 + 0.5 * jit * hash01_at(k0, 0, 2):
        k = k0 - 1
    elif d >= k0 + 1 + 0.5 * jit * hash01_at(k0 + 1, 0, 2):
        k = k0 + 1
    soft = P[3] / B
    L = P[21]
    tone = _tone_at(k, x, z, hs, L)
    below = d - (k + 0.5 * jit * hash01_at(k, 0, 2))
    above = (k + 1 + 0.5 * jit * hash01_at(k + 1, 0, 2)) - d
    tone = tone + (0.5 * (_tone_at(k - 1, x, z, hs, L) + tone) - tone) * (1 - _smooth_at(0.0, soft, below))
    tone = tone + (0.5 * (_tone_at(k + 1, x, z, hs, L) + tone) - tone) * (1 - _smooth_at(0.0, soft, above))
    if P[14] > 0:
        u = base / P[14]
        i0 = np.int64(np.floor(u))
        best = np.inf
        for kk in range(-1, 3):
            i = i0 + kk
            dd = abs(u - (i + 0.5 * P[15] * hash01_at(i, 0, 40)))
            if dd < best:
                best = dd
        tone = tone * (1 - P[17] * np.exp(-(best * P[14] / P[16]) ** 2))
    return tone


@_nb.njit(cache=True, parallel=True)
def _strata_grid(b, x, z, folded, P, out):
    for i in _nb.prange(b.size):
        out[i] = strata_at(b[i], x[i], z[i], folded[i], P)


def strata_lobes(b, x, z, folded, geo):
    """strata() with lobed beds (bedLobeMeters > 0): strata_at() over arrays."""
    arrs = np.broadcast_arrays(b, x, z, folded)
    shape = arrs[0].shape
    b, x, z, folded = (np.ascontiguousarray(a, dtype=np.float64).ravel() for a in arrs)
    out = np.empty(b.size)
    _strata_grid(b, x, z, folded, rock_params(geo), out)
    return out.reshape(shape)


@_nb.njit(cache=True)
def bed_at(b, x, z, folded, P):
    """Which bed (its index k, as in strata()) lies at one point."""
    B, jit = P[0], P[1]
    d = (b + P[4] * x + P[5] * z + folded) / B
    k = np.int64(np.floor(d))
    if d < k + 0.5 * jit * hash01_at(k, 0, 2):
        return k - 1
    if d >= k + 1 + 0.5 * jit * hash01_at(k + 1, 0, 2):
        return k + 1
    return k


@_nb.njit(cache=True)
def hardness_at(b, sb, x, z, folded, vj, und, opn, blk, roof, P):
    """erode.hardness() at one point (b: rock-frame elevation). sb is what
    the sheeting joints are measured along: b in the 2D evolution (there
    the surface is the only reference), the depth below the rock's
    starting surface in the volume, since sheeting joints open parallel to
    the surface the rock was unloaded from (exfoliation). blk: the joint
    block's id (< 0: no block weakness)."""
    sed = P[6] + (P[7] - P[6]) * strata_at(b, x, z, folded, P)
    bwk = 0.0
    jo = 1.0
    if blk >= 0:
        u = (b + P[4] * x + P[5] * z + folded) / P[14]
        kf = np.int64(np.floor(u))
        if u < kf + 0.5 * P[15] * hash01_at(kf, 0, 40):
            kf -= 1
        elif u >= kf + 1 + 0.5 * P[15] * hash01_at(kf + 1, 0, 40):
            kf += 1
        bwk = P[19] * (hash01_at(np.int64(blk), kf, 79) + 1) / 2
        jo = _smooth_at(-0.15, 0.15, hash01_at(np.int64(blk), kf, 83) + 2 * P[20] - 1)
    ig = min(1.0, max(0.0, (roof - b) / P[9] + 0.5))
    u = (sb + und) / P[10]
    i0 = np.int64(np.floor(u))
    best = np.inf
    for kk in range(-1, 3):
        i = i0 + kk
        dd = abs(u - (i + 0.5 * P[11] * hash01_at(i, 0, 30)))
        if dd < best:
            best = dd
    sh = opn * np.exp(-(best * P[10] / P[12]) ** 2)
    j = max(max(max(vj, 0.0) * jo, sh * ig), bwk)
    H = (sed * (1 - ig) + P[8] * ig) * (1 - P[13] * j)
    dk = max(-vj, 0.0)
    return H + (P[18] - H) * dk
