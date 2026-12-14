"""canvas0: a cheap toolbox for the island's starting ground. Closed forms and one-pass operators, no time stepping.
Every tool is a function of position (and of a fixed hash): no random numbers, nothing placed by hand
beyond the composition already agreed (summits, shares, ages).   usage: canvas.py ISLAND_TOOLS OUT.png"""
import os, sys, time, heapq
import numpy as np
from numba import njit
from scipy import ndimage as nd
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, '.')
import geology
from bands import measure, SC

C = float(os.environ.get('CANVAS_CELL', 240.0))      # (120: four times the cells, the same tools)
SHAPE = (int(120e3 / C), int(100e3 / C))
Z, X = (np.mgrid[0:SHAPE[0], 0:SHAPE[1]].astype(np.float64) + 0.5) * C
FLOOR = -4000.0
#        x km, z km, share, age of its last lava (kyr), subaerial slope (deg)
VOL = [('N', 55, 25, 2.2, 3400, 5.0), ('E', 69, 43, 0.8, 1800, 7.0), ('M', 55, 55, 0.9, 1700, 7.0), ('S', 41, 71, 1.8, 1250, 11.0),
       ('W', 35, 50, 1.1, 1450, 7.0), ('W2', 19, 67, 1.1, 1350, 7.0), ('L', 35, 95, 1.1, 1300, 7.0)]
TIMES = {}
STALL = float(os.environ.get('CANVAS_STALL', 2.0e5))
FLUTE = float(os.environ.get('CANVAS_FLUTE', 6.0e4))
FLUTEKS = float(os.environ.get('CANVAS_FLUTEKS', 110.0))
KEEP = float(sys.argv[3]) if len(sys.argv) > 3 else 0.7


def timed(name):
    def deco(f):
        def g(*a, **k):
            t = time.perf_counter(); r = f(*a, **k); TIMES[name] = TIMES.get(name, 0.0) + time.perf_counter() - t; return r
        return g
    return deco


def hash01(a, b, salt):
    """Fixed hash of integer arrays -> [0, 1)."""
    h = (np.asarray(a, np.uint64) * np.uint64(0x9E3779B97F4A7C15)) ^ (np.asarray(b, np.uint64) * np.uint64(0xBF58476D1CE4E5B9)) ^ np.uint64(salt * 0x94D049BB133111EB % (1 << 64))
    h ^= h >> np.uint64(31); h *= np.uint64(0xD6E8FEB86659FD93); h ^= h >> np.uint64(29)
    return (h >> np.uint64(11)).astype(np.float64) / float(1 << 53)


# ---- 1. the pile: lava at its angle of rest from a summit and two rifts (a sandcastle poured along a line) ----
def skeleton(x, z, az, length, n=24):
    """Summit + two rifts as points with a head start: lava poured at a rift point starts lower than at the summit."""
    pts = [(x, z, 0.0)]
    for a in (az, az + np.pi + 0.35):
        for k in range(1, n + 1):
            d = length * k / n
            pts.append((x + d * np.cos(a), z + d * np.sin(a), d))
    return np.array(pts)


def pile_distance(sk, ridge=0.8):
    """Distance to the skeleton, a rift point at d along it counting as ridge * d farther (the rift's crest descends)."""
    f = max(1, int(round(480.0 / C)))                # (the pile is smooth: reckoned at ~480 m, brought up bilinear)
    Xs, Zs = X[::f, ::f], Z[::f, ::f]
    D = np.full(Xs.shape, 1e30)
    for px, pz, d in sk:
        np.minimum(D, np.hypot(Xs - px, Zs - pz) + ridge * d, out=D)
    if f > 1:
        yy, xx = np.mgrid[0:SHAPE[0], 0:SHAPE[1]] / float(f)
        D = nd.map_coordinates(D, [yy, xx], order=1, mode='nearest')
    return D


def profile(D, H, tan_air, tan_sea):
    """Height at distance D from the skeleton: tan_air above the sea, steeper below (lava quenches: the shore's slope break)."""
    d0 = H / tan_air
    return np.where(D < d0, H - tan_air * D, -tan_sea * (D - d0))


@timed('1 pile (7 volcanoes, sized by volume)')
def pile(vol_km3=5250.0, tan_sea=np.tan(np.radians(14)), keep=KEEP):
    """Each volcano a pile whose volume above the old sea floor is its share (keep: what the plate's sag leaves standing);
    the island is the highest of them. Rifts run along the contours of what is already there (the older piles), else north-south."""
    h = np.full(SHAPE, FLOOR); parts = []
    for nm, x, z, share, age, deg in sorted(VOL, key=lambda v: -v[4]):
        iy, ix = int(z * 1000 / C), int(x * 1000 / C)
        gy, gx = np.gradient(nd.gaussian_filter(h, 8000 / C), C)
        g = np.hypot(gy[iy, ix], gx[iy, ix])
        az = np.arctan2(gy[iy, ix], gx[iy, ix]) + np.pi / 2 if g > 0.02 else np.pi / 2
        D = nd.gaussian_filter(pile_distance(skeleton(x * 1000.0, z * 1000.0, az, 14000.0)), 1200.0 / C)
        ta = np.tan(np.radians(deg)); V = vol_km3 * share * keep * 1e9
        lo, hi = -3000.0, 9000.0
        for _ in range(30):
            H = 0.5 * (lo + hi)
            v = np.maximum((profile(D, H, ta, tan_sea) if H > 0 else H - tan_sea * D) - h, 0).sum() * C * C
            lo, hi = (H, hi) if v < V else (lo, H)
        p = profile(D, H, ta, tan_sea) if H > 0 else H - tan_sea * D
        h = np.maximum(h, p); parts.append((nm, x, z, age, p, az))
    age = np.zeros(SHAPE); top = np.full(SHAPE, -1e30)
    for nm, x, z, a, p, az in parts:          # the surface's age: the youngest pile that reaches it
        on = p >= h - 1.0
        age = np.where(on, a, age)
    return h, age, parts


# ---- 2. the lava's own fabric: a fractal stretched down the fall line (tongues, without running one flow) ----
@timed('2 flow fabric (fractal along the fall line)')
def fabric(h, meters=6.0):
    gy, gx = np.gradient(nd.gaussian_filter(h, 3), C)
    n = np.maximum(np.hypot(gy, gx), 1e-9)
    ux, uz = gx / n, gy / n
    # coordinates along and across the slope, from the broad ground: long down it, short across it
    along = X * ux + Z * uz; across = -X * uz + Z * ux
    f = geology.fbm2(across, along / 8.0, 1600.0, 2 * C, 0.6, 901)
    return h + meters * f * (h > -200)


# ---- 3. cones: scattered about summits and rifts by a hash, each a small pile at 30 degrees ----
@timed('3 cinder cones (hash along summits and rifts)')
def cones(h, parts, per=40):
    h = h.copy(); k = 0
    for i, (nm, x, z, age, p, az) in enumerate(parts):
        for e in range(per):
            u = hash01(np.array([i]), np.array([e]), 3)[0], hash01(np.array([i]), np.array([e]), 4)[0], hash01(np.array([i]), np.array([e]), 5)[0]
            a = az + (np.pi + 0.35 if u[0] > 0.5 else 0.0)
            d = 16000.0 * u[1] ** 1.5; off = (u[2] - 0.5) * 3000.0
            cx, cz = x * 1000 + d * np.cos(a) - off * np.sin(a), z * 1000 + d * np.sin(a) + off * np.cos(a)
            hc = 40.0 + 140.0 * hash01(np.array([i]), np.array([e]), 6)[0] ** 2
            iy, ix = int(cz / C), int(cx / C); r = int(hc / 0.58 / C) + 2
            if not (r <= iy < SHAPE[0] - r and r <= ix < SHAPE[1] - r) or h[iy, ix] < 50:
                continue
            sl = np.s_[iy - r:iy + r + 1, ix - r:ix + r + 1]
            h[sl] = np.maximum(h[sl], h[iy, ix] + hc - 0.58 * np.hypot(X[sl] - cx, Z[sl] - cz)); k += 1
    return h


# ---- 4. calderas: the summit block founders (a smooth-walled plug) ----
@timed('4 calderas')
def calderas(h, parts, radius=2600.0, depth=260.0, wall=500.0):
    h = h.copy()
    for nm, x, z, age, p, az in parts:
        d = np.hypot(X - x * 1000, Z - z * 1000)
        q = np.clip((radius - d) / wall + 0.5, 0, 1)
        h -= depth * q * q * (3 - 2 * q) * (h > 300)
    return h


# ---- 5. a flank collapse: a spoon-shaped scar cut where the flank is steep, high and unbuttressed ----
@timed('5 flank collapse (spoon scar, direction by rule)')
def collapse(h, x, z, width=np.radians(55), depth=1300.0, length=30000.0, head=1500.0):
    """Direction: of 72 rays from the summit, the one whose ground falls farthest within 30 km (the tallest free face).
    The scar: a chute from just behind the summit at floor_deg, widening seaward, walls at wall_deg."""
    best, ba = -1e30, 0.0
    for k in range(72):
        a = 2 * np.pi * k / 72
        r = np.arange(2000.0, 30000.0, C)
        yy = np.clip(((z * 1000 + r * np.sin(a)) / C).astype(int), 0, SHAPE[0] - 1); xx = np.clip(((x * 1000 + r * np.cos(a)) / C).astype(int), 0, SHAPE[1] - 1)
        drop = h[int(z * 1000 / C), int(x * 1000 / C)] - h[yy, xx].mean()
        if drop > best:
            best, ba = drop, a
    dx, dz = X - (x * 1000 - head * np.cos(ba)), Z - (z * 1000 - head * np.sin(ba))
    along = dx * np.cos(ba) + dz * np.sin(ba); across = -dx * np.sin(ba) + dz * np.cos(ba)
    half = 2500.0 + np.tan(width / 2) * np.maximum(along, 0)
    u = np.clip(along / length, 0, 1)
    # deepest a fifth of the way down, a steep headwall, thinning to nothing at the toe; a parabola across
    prof = np.where(u < 0.2, np.sin(np.pi / 2 * u / 0.2) ** 0.5, np.cos(np.pi / 2 * (u - 0.2) / 0.8) ** 2)
    depth_ = depth * prof * np.clip(1 - (across / half) ** 2, 0, 1) * (along > 0)
    cut = h - depth_
    return cut, np.degrees(ba)


# ---- 6. valleys: the stream-power law's exact answer for a given age, on a drainage net grown from the coast ----
@njit(cache=True)
def _net(h, jit, land):
    """Drainage grown inland from the shore: always the next-cheapest cell (its height + a fixed hash), draining to the
    cell that reached it. Every cell drains to the sea (no pits). jit 0: by height alone (near-radial on a cone);
    larger: the net wanders and branches, and a few trees take most of the land."""
    Hh, W = h.shape
    recv = np.full(Hh * W, -1, np.int64); order = np.empty(Hh * W, np.int64); n = 0
    seen = np.zeros(Hh * W, np.bool_)
    dy = (-1, -1, -1, 0, 0, 1, 1, 1); dx = (-1, 0, 1, -1, 1, -1, 0, 1)
    heap = [(0.0, 0)]; heap.pop()
    for y in range(Hh):
        for x in range(W):
            if not land[y, x]:
                continue
            for k in range(8):
                yy, xx = y + dy[k], x + dx[k]
                if 0 <= yy < Hh and 0 <= xx < W and not land[yy, xx]:
                    c = y * W + x
                    if not seen[c]:
                        seen[c] = True; heapq.heappush(heap, (h[y, x] + jit[y, x], c))
                    break
    while len(heap) > 0:
        _, c = heapq.heappop(heap)
        order[n] = c; n += 1
        y, x = c // W, c % W
        for k in range(8):
            yy, xx = y + dy[k], x + dx[k]
            if 0 <= yy < Hh and 0 <= xx < W and land[yy, xx]:
                m = yy * W + xx
                if not seen[m]:
                    seen[m] = True; recv[m] = c
                    heapq.heappush(heap, (max(h[yy, xx], h[y, x]) + jit[yy, xx], m))
    return recv, order[:n]


@njit(cache=True)
def _area(recv, order, rain, cell, shape0, shape1):
    """Rain-weighted area down the net, and for each cell the area of the whole basin it belongs to (at its mouth)."""
    A = np.zeros(shape0 * shape1); bo = np.zeros(shape0 * shape1)
    for c in order:
        A[c] = rain.flat[c] * cell * cell
    for i in range(len(order) - 1, -1, -1):
        c = order[i]; r = recv[c]
        if r >= 0:
            A[r] += A[c]
    for c in order:
        r = recv[c]
        bo[c] = A[c] if r < 0 else bo[r]
    return A, bo


@njit(cache=True)
def _cut(h, recv, order, A, age, cell, K, m, ks, theta, amin, stall, amax, base, h0, climb):
    """Up the net from the sea: tau, the time the wave of cutting takes to arrive (celerity K A^m; K a field: weak
    rock passes it faster), and the graded bed it leaves behind (slope ks A^-theta; ks a field: weak rock grades
    gentler). Where tau < the ground's age the bed is graded; above that front the old surface stands (a knickpoint,
    a hanging valley). Channels only (A > amin)."""
    Hh, W = h.shape; hf = h.ravel()
    tau = np.zeros(Hh * W); bed = hf.copy(); chan = np.zeros(Hh * W, np.bool_)
    for c in order:
        r = recv[c]
        if A[c] < amin:
            continue
        if r < 0:
            tau[c] = 0.0; bed[c] = min(hf[c], 1.0); chan[c] = True; continue
        if h0 is not None and h0.flat[r] > h0.flat[c] + climb:
            # (the net crossed a rise here: the first ground stood higher downstream. No valley is cut through it: the
            # wave stops, and what lies upstream keeps its ground: a valley ends where it meets uncut ground, no trench on)
            tau[c] = 1e30; continue
        if hf[c] <= base.flat[c]:
            # (ground at or under the level the valleys join: no cut; the bed is the ground, and grades up from it)
            tau[c] = tau[r]; chan[c] = True; continue
        if A[c] > amax:
            chan[c] = True; continue          # (a stream too large for this round: its bed stays, smaller ones grade to it)
        d = cell * (1.4142135623730951 if (c // W != r // W and c % W != r % W) else 1.0)
        # (a stream under `stall` does not carry the wave on: its falls stand, its valley hangs: Lamb et al. 2007)
        tau[c] = tau[r] + (d / (K.flat[c] * A[c] ** m) if A[c] >= stall else 1e30)
        if chan[r] and tau[c] <= age.flat[c] * 1000.0:
            bed[c] = min(hf[c], bed[r] + ks.flat[c] * A[c] ** (-theta) * d); chan[c] = bed[c] < hf[c] - 1.0 or r < 0
        # (a channel cell the wave has not reached keeps its height and passes no cut upstream)
    return tau, bed, chan


@njit(cache=True)
def _walls(h, bed, chan, cell, tw):
    """Valley sides: the ground no higher than a wall at tan_wall rising from any channel bed (a lower envelope of
    cones; 16 directions so the walls favour no direction of the grid)."""
    Hh, W = h.shape
    out = h.copy()
    dy = (-1, -1, -1, 0, 0, 1, 1, 1, -2, -2, -1, -1, 1, 1, 2, 2); dx = (-1, 0, 1, -1, 1, -1, 0, 1, -1, 1, -2, 2, -2, 2, -1, 1)
    heap = [(0.0, 0)]; heap.pop()
    for c in range(Hh * W):
        if chan[c]:
            out.flat[c] = bed[c]; heapq.heappush(heap, (bed[c], c))
    while len(heap) > 0:
        z, c = heapq.heappop(heap)
        if z > out.flat[c] + 1e-9:
            continue
        y, x = c // W, c % W
        for k in range(16):
            yy, xx = y + dy[k], x + dx[k]
            if 0 <= yy < Hh and 0 <= xx < W:
                zz = z + tw[yy, xx] * cell * np.sqrt(dy[k] * dy[k] + dx[k] * dx[k])
                if zz < out[yy, xx] - 1e-9:
                    out[yy, xx] = zz; heapq.heappush(heap, (zz, yy * W + xx))
    return out


@njit(cache=True)
def _join(h, land, eps, cell):
    """No ground lower than the ground it must drain across: from the shore inland, always the lowest next, each cell
    is raised to at least its outlet's height plus a gentle grade (eps). A valley cut deeper than the uncut ground
    between it and the sea is brought back up to meet that ground: a graded floor running out onto it, no trench
    behind it."""
    Hh, W = h.shape
    out = h.copy(); seen = np.zeros(Hh * W, np.bool_)
    dy = (-1, -1, -1, 0, 0, 1, 1, 1); dx = (-1, 0, 1, -1, 1, -1, 0, 1)
    heap = [(0.0, 0)]; heap.pop()
    for y in range(Hh):
        for x in range(W):
            if land[y, x]:
                for k in range(8):
                    yy, xx = y + dy[k], x + dx[k]
                    if yy < 0 or yy >= Hh or xx < 0 or xx >= W or not land[yy, xx]:
                        seen[y * W + x] = True; heapq.heappush(heap, (h[y, x], y * W + x)); break
    while len(heap) > 0:
        z, c = heapq.heappop(heap)
        y, x = c // W, c % W
        for k in range(8):
            yy, xx = y + dy[k], x + dx[k]
            if 0 <= yy < Hh and 0 <= xx < W and land[yy, xx]:
                m = yy * W + xx
                if not seen[m]:
                    seen[m] = True
                    zz = max(h[yy, xx], z + eps * cell * np.sqrt(dy[k] * dy[k] + dx[k] * dx[k]))
                    out[yy, xx] = zz; heapq.heappush(heap, (zz, m))
    return out


def sstep(x):
    x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)


def rainfall(h, wind_from_deg=270.0):
    """The year's rain, mean 1 over the land, by rule: most at mid height (the cloud layer, ~1,100 m), little above the
    inversion (~2,100 m), more on the slopes that face the wind. A stand-in for erode.rainfall, for the net's areas."""
    hs = nd.gaussian_filter(h, 2000.0 / C)
    gy, gx = np.gradient(hs, C)
    a = np.radians(wind_from_deg)                    # the wind comes FROM this bearing (270 = from the west)
    wx, wz = -np.sin(a), np.cos(a)                   # the way it blows (x east, z south)
    up = np.clip((gx * wx + gz_(gy) * wz) / np.maximum(np.hypot(gx, gy), 1e-9), -1, 1)
    r = 0.35 + 1.65 * np.exp(-((hs - 1100.0) / 800.0) ** 2) * (0.6 + 0.4 * up)
    land = h > 0
    return r / max(r[land].mean(), 1e-9)


def gz_(gy):
    return gy


@timed('6 valleys (net from the coast + graded beds by age + walls)')
def own_top(h, parts, slope_deg=7.0, smooth=3000.0):
    """Each cell's own volcano's top (m): the volcano whose cone (its top, falling at slope_deg) stands highest over the
    cell, smoothed across the seams. For a line set as a share of each dome's own height (a small old volcano is
    primed at its own scale, not left whole under the tall one's line)."""
    best = np.full(SHAPE, -1e30); top = np.zeros(SHAPE)
    for p in parts:
        x, z = p[1] * 1000.0, p[2] * 1000.0
        r = np.hypot(X - x, Z - z)
        t = float(h[r < 3000.0].max())
        e = t - np.tan(np.radians(slope_deg)) * r
        top = np.where(e > best, t, top); best = np.maximum(best, e)
    return nd.gaussian_filter(top, smooth / C)


def valleys(h, age, wander=120.0, carve=0.2, carve_giant=None, giant_km2=(40.0, 90.0), rounds=2, low=None, low_keep=0.15, cap=None, trunk_km2=(3.0, 15.0), small=0.3, floor_m=500.0, base=0.0, head_km2=0.6, join=0.0, climb=1e30, through=True, lowpass=0.0,
            core=None, kcore=0.0, rain=None, K=6e-6, ks=130.0, wall_deg=(30.0, 42.0), amin=4e5, stall=STALL,
            flutes=False, flute_m2=FLUTE, flute_ks=FLUTEKS):
    """wander (m, a number or a field): how far the net may climb against the ground to keep growing (0: the fall line,
    a comb of parallel valleys; more: branching trees, unequal basins). K (1/yr, A in m2, m 0.5): the wave of cutting
    climbs at K sqrt(A): 30 m/kyr at 25 km2 (Kohala's headwalls 47-60, Ka'ula'ula 33). ks: a graded bed's slope is
    ks / sqrt(A): 0.04 at 10 km2. stall (m2): smaller streams' falls stand. rounds: the age is spent in that many
    equal parts, the net drawn afresh on the cut ground each time: a valley that got ahead drains more of the next
    net (capture), runs faster still, and takes the interior: runaway in a handful of passes.
    carve: the share of the ground's age the canvas spends (the bake has the rest). carve_giant: the share spent in
    the giants' basins (a basin's area at its mouth, rain-weighted: none under giant_km2[0], full over giant_km2[1]):
    the canvas takes the island-splitting cuts, which the bake is slowest to find, and leaves the small ones.
    low = (z0, z1): outside the giants' basins the cut is turned down to low_keep on ground lower than z0 (full above
    z1): the low coast is left to the bake. core (0..1 field) with kcore: weak rock: the wave runs (1 + kcore core)
    times faster through it and the bed grades gentler by its root (amphitheatres in the altered summits).
    flutes: a last round near the fall line with small channel heads and no stall: a small stream's graded bed is steep,
    so it only cuts ground steeper than that: valley walls, scars, cliffs.
    base (m): no valley is cut under this height: the level of the low ground the valleys run out onto. A bed is the
    ground itself up to there and grades up from it, so a valley meets the coastal ground level, never trenched under it.
    climb (m): the net may wander over small rises, but no valley is cut through a rise higher than this in the first
    ground (a trunk does not trench a lane through a neighbour's untouched flank to reach the sea). through False: the
    trunks' corridors and floors only where there is a cut (they fade out onto the ground instead of running on to the sea).
    join (a slope): at the end, every cell is raised to at least its outlet's height plus this grade (_join): no valley
    is left deeper than the ground between it and the sea."""
    yy, xx = np.mgrid[0:SHAPE[0], 0:SHAPE[1]]
    jit = wander * (hash01(yy, xx, 77) + geology.fbm2(X, Z, 6000.0, 2 * C, 0.5, 78))
    rain = np.ones(SHAPE) if rain is None else rain
    weak = 1.0 + kcore * (core if core is not None else 0.0) + np.zeros(SHAPE)
    Kf, ksf = K * weak, ks / np.sqrt(weak)
    cg = carve if carve_giant is None else carve_giant
    out = h
    bf = np.ascontiguousarray(np.broadcast_to(np.asarray(base, float), SHAPE))     # (a height, or a field: own_top's share)
    # (walls between wall_deg's two angles, by a fixed fractal 1.5 km and finer: ribs and buttresses, not one even ramp)
    tw = np.tan(np.radians(wall_deg[0] + (wall_deg[1] - wall_deg[0]) * np.clip(0.5 + 0.5 * geology.fbm2(X, Z, 1500.0, 2 * C, 0.4, 79), 0, 1)))
    g = np.zeros(SHAPE)
    for r in range(rounds):
        land = out > 0
        recv, order = _net(out, jit if r == 0 else 0.25 * jit, land)
        A, bo = _area(recv, order, rain, C, SHAPE[0], SHAPE[1])
        g = sstep((bo.reshape(SHAPE) / 1e6 - giant_km2[0]) / (giant_km2[1] - giant_km2[0]))
        tau, bed, chan = _cut(out, recv, order, A, age * (carve + (cg - carve) * g) * (r + 1.0) / rounds, C, Kf, 0.5, ksf, 0.5, amin, stall, 1e30, bf, h, climb)
        out = np.where(land, _walls(out, bed, chan, C, tw), out)
    if flutes:
        land = out > 0
        recv, order = _net(out, 0.3 * np.minimum(jit, 60.0), land)
        A2, bo2 = _area(recv, order, rain, C, SHAPE[0], SHAPE[1])
        tau, bed, chan = _cut(out, recv, order, A2, np.full(SHAPE, 1e9), C, Kf, 0.5, np.full(SHAPE, flute_ks), 0.5, flute_m2, 0.0, amin, bf, h, 1e30)
        out = np.where(land, _walls(out, bed, chan, C, tw), out)
    if low is not None and cap is None:
        keep = np.maximum(nd.gaussian_filter(g, 2), low_keep + (1 - low_keep) * sstep((h - low[0]) / (low[1] - low[0])))
        out = h - (h - out) * keep
    if cap is not None:
        # the cut is kept whole only in a corridor along the giants' trunks (streams over trunk_km2[1]: `cap` m either
        # side, fading out by twice that; their larger branches, over trunk_km2[0]: half as wide), from the highest
        # reach the wave got to, down through the low coast to the sea. Everything else keeps `small` of its cut on
        # high ground and low_keep on the low coast: the bake's to make.
        Ar = A.reshape(SHAPE) / 1e6; gi = g > 0.5
        keep = np.zeros(SHAPE)
        for a_min, w in ((trunk_km2[1], cap), (trunk_km2[0], 0.5 * cap), (head_km2, 0.3 * cap)):     # (the heads keep their branches)
            t = gi & (Ar >= a_min) & ((h - out > 5.0) | (through and a_min >= trunk_km2[1]))     # (the trunk itself: all the way to the sea)
            if t.any():
                d = nd.distance_transform_edt(~t) * C
                keep = np.maximum(keep, 1.0 - sstep((d - w) / w))
        lo = low if low is not None else (250.0, 650.0)
        rest = low_keep + (small - low_keep) * sstep((h - lo[0]) / (lo[1] - lo[0]))
        keep = np.maximum(keep, rest)
        out = h - (h - out) * keep
        # the trunks' floors: a flat strip at the bed's level, wider downstream (floor_m at 50 km2, as its root): the
        # valley is carried level to the coast, and the bake finds a graded floor to work on
        t = gi & (Ar >= trunk_km2[1]) & (through | (h - out > 5.0))
        if floor_m > 0 and t.any():
            d, (iy, ix) = nd.distance_transform_edt(~t, return_indices=True)
            d = d * C
            wf = floor_m * np.sqrt(np.clip(Ar[iy, ix] / 50.0, 0.05, 1.5))
            fz = out[iy, ix] + 0.03 * d
            out = np.where((d <= wf) & (out > fz) & (h > 0), fz, out)
        g = keep
    if lowpass > 0:
        # (the cut alone is low-passed, a Gaussian of `lowpass` m: the valleys keep their volume and place, the small
        # stuff under that scale is left for the long model to make)
        out = h - nd.gaussian_filter(h - out, lowpass / C)
    filled = 0.0
    if join > 0:
        o2 = _join(out, out > 0, join, C)
        filled = float((o2 - out).sum() * C * C / 1e9); out = o2
    return out, {'A': A.reshape(SHAPE), 'giant': g, 'filled_km3': filled}


def wander_field(h, age, parts, kind, w0=140.0, floor=30.0, coast=6000.0):
    """Where the net wanders and where it combs, by rule (m). 'slope': full on gentle ground, none on steep (the fall
    line rules a steep plane: parallel drainage). 'core': full in the weak core (each summit's altered, dike-shattered
    rock, 6 km; older = further rotted), a quarter on the flanks' fresh dipping flows. 'both': their product.
    'coast': comb along the shore turning to wander inland (the outer flank is the lava's own even dip slope; inland the
    streams meet the core, the caldera fill, each other): gentle x the larger of (distance inland over `coast`) and core.
    floor: never less (an irregular comb, and no run of the grid's own directions)."""
    gy, gx = np.gradient(nd.gaussian_filter(h, 1500.0 / C), C)
    s = np.hypot(gy, gx)
    gentle = np.clip((0.30 - s) / (0.30 - 0.08), 0.1, 1.0)
    core = np.zeros(SHAPE)
    for nm, x, z, a, p, az in parts:
        core = np.maximum(core, np.exp(-((X - x * 1000) ** 2 + (Z - z * 1000) ** 2) / 6000.0 ** 2) * min(a / 1300.0, 1.5))
    if kind == 'coast':
        inland = np.clip((nd.distance_transform_edt(h > 0) * C - 1000.0) / coast, 0, 1)
        return floor + w0 * gentle * np.maximum(inland, core)
    core = 0.25 + core
    return floor + w0 * {'slope': gentle, 'core': core, 'both': gentle * core}[kind]


# ---- 7. sinking: the plate's sag after the building (old valleys' mouths drown: bays) ----
@timed('7 sinking (bays)')
def sink(h, meters):
    return h - meters


# ---- 8. flat floors: sediment fills each drowned mouth back to a gentle graded plain ----
@timed('8 valley floors (fill to a graded plain)')
def floors(h, slope=0.004, reach=6000.0, open_m=1500.0):
    """Sediment fills the drowned valleys back to a gentle plain rising at `slope` from the OPEN sea: every thread of
    sea too narrow to be open water (under ~2 x open_m across: the trunks' drowned floors are filled level, for the bake), and the ground beside it that lies under the plain within
    `reach` where it is enclosed (a valley mouth, not the open shelf)."""
    sea = h <= 0
    it = max(2, int(round(open_m / C)))
    open_sea = nd.binary_dilation(nd.binary_erosion(sea, iterations=it, border_value=1), iterations=it) & sea     # (the map's edge is sea)
    lab, k = nd.label(open_sea)
    if k > 1:
        open_sea = lab == (np.bincount(lab.ravel())[1:].argmax() + 1)        # (the ocean, not a pond inside the land)
    d = nd.distance_transform_edt(~open_sea) * C
    encl = nd.uniform_filter((h > 0).astype(float), int(3000 / C) | 1) > 0.55
    plain = 1.0 + slope * d
    fill = (sea & ~open_sea) | ((h < plain) & (d < reach) & encl)
    return np.where(fill, np.maximum(plain, h), h)


def shade(ax, h, title):
    from matplotlib.colors import LightSource
    import matplotlib.pyplot as plt
    ls = LightSource(315, 35)
    rgb = ls.shade(np.maximum(h, -50.0), cmap=plt.cm.gist_earth, vert_exag=2.0, dx=C, dy=C, blend_mode='soft', vmin=-800, vmax=4400)
    rgb[h <= 0] = [0.80, 0.87, 0.93, 1]
    ax.imshow(rgb, extent=[0, SHAPE[1] * C / 1e3, SHAPE[0] * C / 1e3, 0], interpolation='bilinear')
    ax.set_xticks(np.arange(0, 101, 10)); ax.set_yticks(np.arange(0, 121, 10)); ax.grid(color='k', alpha=0.18, lw=0.5); ax.tick_params(labelsize=7)
    ax.set_title(title, fontsize=11)


if __name__ == '__main__':
    # warm the compiled parts so the timings are the tools' own
    _h = np.maximum(1000 - 0.1 * np.hypot(X - 5e4, Z - 6e4), -100.0)
    valleys(_h, np.full(SHAPE, 100.0), flutes=True, low=(250.0, 650.0), climb=15.0); TIMES.clear()
    h0, age, parts = pile()
    h1 = calderas(cones(fabric(h0), parts), parts)
    s_ = [p for p in parts if p[0] == 'S'][0]
    h2, az = collapse(h1, s_[1], s_[2])
    age2 = np.where(h2 < h1 - 5, 600.0, age)                       # the scar is younger than the flank it cut
    SINK = float(os.environ.get('CANVAS_SINK', 150.0))
    W = wander_field(h2, age2, parts, 'coast', w0=float(os.environ.get('CANVAS_W0', 140.0)))
    core = np.zeros(SHAPE)
    for nm, x, z, a, p, az_ in parts:
        core = np.maximum(core, np.exp(-((X - x * 1000) ** 2 + (Z - z * 1000) ** 2) / 6000.0 ** 2) * min(a / 1300.0, 1.5))
    rain = rainfall(h2)
    base = dict(wander=W, flutes=True, rain=rain, core=core, kcore=3.0, low=(250.0, 650.0), carve=0.06, carve_giant=0.9, rounds=4)
    gx_ = dict(base, cap=1000.0, small=0.15, giant_km2=(20.0, 50.0), carve_giant=1.0, kcore=6.0, join=0.004, climb=15.0, through=False, floor_m=0.0)
    k_ = dict(gx_, base=SINK + 750.0, low=(SINK + 750.0, SINK + 1150.0), lowpass=250.0)
    ot = own_top(h2, parts) - SINK                                      # each cell's own dome's final height
    own = lambda sh: dict(k_, base=SINK + sh * ot, low=(SINK + sh * ot, SINK + sh * ot + 400.0))
    V = [('M: no cut under 750 m (canvas12-M)', k_),
         ('Q: no cut under 0.18 of each dome own height', own(0.18)),
         ('R: under 0.25 of its own height', own(0.25)),
         ('P: no valleys at all (the control)', dict(k_, carve=0.0, carve_giant=0.0, flutes=False))]
    tag = os.path.basename(sys.argv[2])[:-4]
    stages = []
    for t, kw in V:
        hv, info = valleys(h2, age2, **kw)
        print(t[:40], 'filled back km3:', round(info['filled_km3'], 1))
        ground = hv                                 # (before the sinking: what a lab starts from; it sinks in the run)
        hv = floors(sink(hv, SINK))
        stages.append((f'{tag}-{t}', hv))
        np.savez_compressed(sys.argv[2][:-4] + '-' + t[0] + '.npz', height=hv.astype(np.float32), cell=C, ground=ground.astype(np.float32),
                            core=core.astype(np.float32), sink=SINK)
    for k, v in TIMES.items():
        print(f'{v * 1000:8.0f} ms  {k}')
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(2, 2, figsize=(15, 17.5))
    for a, (t, hh) in zip(ax.flat, stages):
        shade(a, hh, t)
    fig.suptitle(f'{tag}: pile + fabric + cones + calderas + collapse, then valleys with the wander by rule; sinking {SINK:.0f} m + floors (grid 10 km, {C:.0f} m cells)', fontsize=15)
    fig.tight_layout(); fig.savefig(sys.argv[2], dpi=80)
