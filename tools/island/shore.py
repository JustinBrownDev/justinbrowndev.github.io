"""Shores by process (roadmap step 7): beaches from what the rivers bring
and what the waves do with it.

  exposure(): how open each stretch of coast is to the waves: the fetch
     (open water before land) in eight directions, weighted toward the
     prevailing wind (waves come mostly with it). Headlands facing the wind
     are exposed; bays and the lee are sheltered.
  dunes(): the onshore wind lifts dry beach sand and carries it inland.
(The beaches themselves are the evolution's: erode._sea_bed.)
Nothing random.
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
        # open water seen looking in direction (dy, dx): the count of sea cells to the first land that way
        # (none before the map's edge: the full reach), one sweep along the direction; the distance is
        # the same running sum the march made (step added cell by cell, capped at the reach), so the
        # result is bit for bit the old n marches of the whole grid
        ys = slice(max(dy, 0), H + min(dy, 0)); yd = slice(max(-dy, 0), H + min(-dy, 0))
        xs = slice(max(dx, 0), W + min(dx, 0)); xd = slice(max(-dx, 0), W + min(-dx, 0))
        table = np.empty(n + 2)
        table[0] = 0.0
        for k in range(1, n + 1):
            table[k] = min(table[k - 1] + step, reach_m)
        table[n + 1] = reach_m
        cnt = np.full((H, W), n + 1, np.int64)          # (n + 1: no land within n cells)
        if dy:
            for y in (range(H - 1, -1, -1) if dy > 0 else range(H)):
                prev = np.full(W, n + 1, np.int64)
                if 0 <= y + dy < H:
                    prev[xd] = cnt[y + dy, xs]
                cnt[y] = np.where(sea[y], np.minimum(prev + 1, n + 1), 0)
        else:
            for x in (range(W - 1, -1, -1) if dx > 0 else range(W)):
                prev = cnt[:, x + dx] if 0 <= x + dx < W else np.full(H, n + 1, np.int64)
                cnt[:, x] = np.where(sea[:, x], np.minimum(prev + 1, n + 1), 0)
        d = table[cnt]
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
