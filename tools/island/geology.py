"""The island's rock: what lies at any point (x east, z south, elevation b).

One fixed function of position (no seed, nothing random), the same in the
bake (here) and in the browser (home/geology.js, checked against this by
check.py). Everything is irregular the way rock is: no sine waves, no
regular spacings. Irregularity comes from a fixed integer hash.

  fold():    how far the beds are pushed up or down (folding), fractal noise.
  strata():  the layered rock: beds of irregular thickness (jittered
             boundaries around a mean `bedMeters`), each with its own
             hardness; 0 soft .. 1 hard, blended over `bedSoftMeters` at
             each boundary.
  joints():  vertical fractures: sets of roughly parallel planes at jittered
             spacings, warped, and broken into segments along their length
             (a joint runs a while, then stops); 0 .. 1 (on an open joint).
  sheets():  sheeting joints in the crystalline cores: near-horizontal,
             jittered and undulating, also in segments; 0 .. 1.

Every function takes numpy arrays (or floats) and broadcasts.
"""
import numpy as np

M32 = np.uint64(0xFFFFFFFF)


def hash01(ix, iy, salt):
    """Fixed integer hash of (ix, iy, salt) -> [-1, 1). (Same bits as JS
    with Math.imul: only the low 32 bits of each product matter.)"""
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
    d = (b + geo['dipEast'] * x + geo['dipSouth'] * z + folded) / geo['bedMeters']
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
    return tone


def _segments(s, i, length, continuity, salt):
    """Whether a fracture plane i is open at position s along it (0 .. 1):
    each plane its own stretch of 1D noise, open over about `continuity`."""
    n = vnoise1(s / length + 97.13 * hash01(i, 0, salt), salt + 1)
    return smooth(-0.15, 0.15, n + 2 * continuity - 1)


def joints(x, z, geo):
    """Vertical joints at (x, z): 0 .. 1 (on an open joint)."""
    sp = geo['jointSpacing']
    warp = fbm2(x, z, 4 * max(sp), min(sp), 0.8, 5) * geo['jointWarpMeters']
    out = 0.0
    for k, (spacing, angle) in enumerate(zip(sp, geo['jointAngles'])):
        a = np.radians(angle)
        u = (x * np.cos(a) + z * np.sin(a) + warp * (1 if k == 0 else -1)) / spacing
        v = -x * np.sin(a) + z * np.cos(a)
        i, d = _planes(u, geo['jointJitter'], 10 + 2 * k)
        open_ = _segments(v, i, geo['jointSegmentMeters'], geo['jointContinuity'], 20 + 2 * k)
        out = np.maximum(out, open_ * np.exp(-(d * spacing / geo['jointWidth']) ** 2))
    return out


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
