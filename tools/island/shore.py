"""Shores by process (roadmap step 7): beaches from what the rivers bring
and what the waves do with it.

  exposure(): how open each stretch of coast is to the waves: the fetch
     (open water before land) in eight directions, weighted toward the
     prevailing wind (waves come mostly with it). Headlands facing the wind
     are exposed; bays and the lee are sheltered.
  beaches(): the sand and gravel on the shore.
     - supply: the sediment the rivers delivered to the sea over the
       evolution (erode: seaFines / seaCoarse, where it arrived), its sand
       share (`sandShare` of the fines; the coarse load wears to gravel),
       spread along the coast by longshore drift (`driftMeters`), of which
       the shore keeps `retainShare` (the rest goes to deeper water);
     - the waves sort it: where the coast is exposed the sand is carried
       off (to deeper water) and only gravel and boulders stay (`exposure`
       sand .. gravel); sheltered stretches keep their sand; the most
       sheltered ground, where the tide stands still, keeps mud instead
       (the alluvium: salt marsh and mangal);
     - it is laid as a beach on low, gentle ground along the shore: a berm
       up to `bermMeters` thick at the water's edge, thinning inland over
       `widthMeters` (more sand, wider beach), never on steep ground
       (`maxSlope`: cliffs keep their foot bare or bouldery).
Nothing random. Returns sand and gravel depth (m) on the full grid.
"""
import numpy as np
from scipy import ndimage as nd

DIRS = [(0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1)]   # (dy, dx): east, south-east, ...


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def exposure(sea, cell, wind_from_deg, reach_m, wind_weight, vector=False):
    """0..1 per cell: fetch toward the open sea, mean over eight directions,
    weighted toward where the wind comes from. sea: bool on a grid of `cell` m.
    With vector: also (vy, vx), the same weighted fetches summed as vectors
    toward each direction: where the waves at each cell come from (south and
    east positive; not normalised)."""
    H, W = sea.shape
    n = int(reach_m / cell) + 1
    total, wsum = np.zeros((H, W)), 0.0
    vy, vx = np.zeros((H, W)), np.zeros((H, W))
    # the wind blows from wind_from_deg (0 north, 90 east, clockwise); waves arrive from there
    wf = np.radians(wind_from_deg)
    from_vec = np.array([-np.cos(wf), np.sin(wf)])   # (dy south, dx east) toward where the wind comes from
    for dy, dx in DIRS:
        step = cell * np.hypot(dy, dx)
        # open water seen looking in direction (dy, dx): march it in from the far side
        d = np.where(sea, reach_m, 0.0)
        for _ in range(n):
            sh = np.full((H, W), float(reach_m))
            ys = slice(max(dy, 0), H + min(dy, 0)); yd = slice(max(-dy, 0), H + min(-dy, 0))
            xs = slice(max(dx, 0), W + min(dx, 0)); xd = slice(max(-dx, 0), W + min(-dx, 0))
            sh[yd, xd] = d[ys, xs]
            d = np.where(sea, np.minimum(sh + step, reach_m), 0.0)
        # what a coast cell faces in this direction: its neighbour's open water
        look = np.zeros((H, W))
        look[yd, xd] = d[ys, xs]
        u = np.array([dy, dx]) / np.hypot(dy, dx)
        w = (1 - wind_weight) + wind_weight * max(float(u @ from_vec), 0.0)
        total += w * look / reach_m
        vy += w * look / reach_m * u[0]
        vx += w * look / reach_m * u[1]
        wsum += w
    if vector:
        return total / wsum, vy / wsum, vx / wsum
    return total / wsum


def beaches(height, sea, sea_f, sea_g, step, scell, wind_from_deg, sc, log=print):
    """Sand and gravel depth (m) on the full grid (height, sea: H x W at
    `step` m; sea_f, sea_g: the sediment record on its own grid of `scell` m)."""
    H, W = height.shape
    # 1. supply along the coast: what the rivers delivered, spread by drift
    zf = (H / sea_f.shape[0], W / sea_f.shape[1])
    sand_in = nd.zoom(np.nan_to_num(sea_f) * sc['sandShare'], zf, order=1)[:H, :W]
    grav_in = nd.zoom(np.nan_to_num(sea_g), zf, order=1)[:H, :W]
    sig = sc['driftMeters'] / step
    land = ~sea
    near = nd.distance_transform_edt(sea) * step <= sc['bandMeters']      # sea within reach of the shore
    norm = nd.gaussian_filter(near.astype(float), sig) + 1e-9
    sand = nd.gaussian_filter(np.where(near, sand_in, 0.0), sig) / norm
    grav = nd.gaussian_filter(np.where(near, grav_in, 0.0), sig) / norm
    # 2. the waves: exposure on a coarse grid
    f = max(1, int(round(sc['exposureCellMeters'] / step)))
    sea_c = sea[::f, ::f]
    ex = exposure(sea_c, step * f, wind_from_deg, sc['fetchMeters'], sc['windWeight'])
    ex = nd.zoom(nd.grey_dilation(ex, size=3), (H / ex.shape[0], W / ex.shape[1]), order=1)[:H, :W]
    e0, e1 = sc['exposure']
    keep_sand = 1 - smooth(e0, e1, ex)
    mud = 1 - smooth(sc['mudExposure'][0], sc['mudExposure'][1], ex)     # too still for sand: mud
    # the shore keeps `retainShare` of what reaches it (the rest goes on to
    # deeper water), up to a full berm: beaches saturate near the river
    # mouths and thin away from them along the drift
    rs = sc['retainShare']
    s_shore = np.minimum(sand * rs, sc['bermMeters']) * keep_sand * (1 - mud)
    g_shore = np.minimum(grav * rs, sc['bermMeters']) * smooth(e0, e1, ex)
    # 3. laid on the land along the shore: thick at the water, thinning inland
    dist = nd.distance_transform_edt(land) * step
    # each land cell takes the shore values of the nearest sea cell
    _, (sy, sx) = nd.distance_transform_edt(~sea | ~near, return_indices=True)
    s0, g0 = s_shore[sy, sx], g_shore[sy, sx]
    gy, gx = np.gradient(nd.gaussian_filter(height, 1.0), step)
    gentle = 1 - smooth(sc['maxSlope'] * 0.5, sc['maxSlope'], np.hypot(gx, gy))
    width = sc['widthMeters'] * (0.3 + 0.7 * np.clip(s0 / max(sc['bermMeters'], 1e-6), 0, 1))
    fall = np.exp(-dist / np.maximum(width, 1.0)) * land * gentle * (height < sc['maxHeightMeters'])
    sand_d = s0 * fall
    grav_d = g0 * np.exp(-dist / (sc['widthMeters'] * 0.3)) * land * (height < sc['maxHeightMeters'])
    coast = land & (dist < 2 * step)
    log(f'shore: {coast.sum() * step / 1000:.0f} km of shore cells; sand on {(sand_d[coast] > 0.3).mean() * 100:.0f}%, '
        f'gravel {(grav_d[coast] > 0.3).mean() * 100:.0f}%, mud (sheltered) {(mud[coast] > 0.5).mean() * 100:.0f}%; '
        f'exposure p10/50/90 {np.percentile(ex[coast], [10, 50, 90]).round(2)}')
    return sand_d, grav_d, ex


def dunes(height, sea, sand, rain_rel, step, wind_from_deg, dc, log=print):
    """Wind-blown sand (roadmap step 7): the onshore wind lifts dry beach sand
    and carries it inland, dropping it where it is slowed: by plants (where it
    rains enough for them to hold the ground, `rain`), by ground rising into
    the wind (climbing dunes, `climbSettle`), or a little everywhere
    (`settle`); sand blown onto water is lost. Mass-conserving on land: what a
    beach loses (`blowShare` of its dry surface sand: at most `activeMeters`
    deep, within `beachMeters` of the sea) a dune field gains,
    so dunes appear where the coast is dry, sandy and faces the wind, and run
    inland as far as the ground lets them. Low waterlogged flats
    (`wetMeters` above the sea, off the beach) count as covered. Returns the change in sand depth
    (m, full grid: negative on the beaches it is taken from)."""
    H, W = height.shape
    f = max(1, int(round(dc['cellMeters'] / step)))
    cell = step * f
    co = lambda a: nd.zoom(a, 1 / f, order=1) if f > 1 else a
    up = lambda a: nd.zoom(a, (H / a.shape[0], W / a.shape[1]), order=1)[:H, :W] if f > 1 else a
    cover = smooth(dc['rain'][0], dc['rain'][1], rain_rel)        # plants hold sand where it is wet enough
    # ... or where the ground is waterlogged whatever the rain: low flats off
    # the beach (marsh, mangal, wet slacks) are vegetated and trap the sand at
    # their edge as a foredune instead of being buried
    wl = dc.get('wetMeters')
    if wl:
        cover = np.maximum(cover, (1 - smooth(wl[0], wl[1], height - sand)) * (sand < 0.3) * ~sea)
    # the wind works the dry surface of the active beach only: the sand
    # within `beachMeters` of the sea, down to `activeMeters` (what lies
    # deeper, or further inland under the old strand plain, stays put)
    avail = sand * ~sea
    if dc.get('beachMeters'):
        avail = avail * (nd.distance_transform_edt(~sea) * step <= dc['beachMeters'])
    if dc.get('activeMeters'):
        avail = np.minimum(avail, dc['activeMeters'])
    blown = avail * (1 - cover) * dc['blowShare']
    h, sea_c, cov = co(height), co(sea.astype(float)) > 0.5, co(cover)
    flux = co(blown) * ~sea_c
    wf = np.radians(wind_from_deg)
    down = np.array([np.cos(wf), -np.sin(wf)])                   # (dy south, dx east) the wind blows toward
    gy, gx = np.gradient(h, cell)
    climb = np.maximum(gy * down[0] + gx * down[1], 0)          # ground rising into the wind
    rate = np.clip(dc['settle'] + dc['coverSettle'] * cov + dc['climbSettle'] * climb, 0, 1)
    dep = np.zeros_like(flux)
    lost = 0.0
    for _ in range(int(dc['reachMeters'] / cell)):
        d = flux * rate
        dep += d
        flux = nd.shift(flux - d, down, order=1, mode='constant')
        lost += flux[sea_c].sum()
        flux[sea_c] = 0
    total = co(blown).sum()
    # back to the full grid, mass kept: what settled is the share of the blown sand not lost or still flying
    g = up(dep)
    gain = g * (blown.sum() * dep.sum() / max(dep.sum() + flux.sum() + lost, 1e-9) / max(g.sum(), 1e-9))
    change = gain * ~sea - blown
    land = ~sea
    log(f'dunes: {blown.sum() * step * step / 1e6:.2f} Mm3 blown off the beaches, '
        f'{(lost / max(total, 1e-9)) * 100:.0f}% lost to water, {(flux.sum() / max(total, 1e-9)) * 100:.0f}% beyond reach; '
        f'dune sand > 1 m on {((gain > 1) & land).sum() * step * step / 1e6:.1f} km2, max {gain.max():.1f} m')
    return change
