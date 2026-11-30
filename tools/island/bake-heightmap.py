"""Bake the island drawing into height, water and biome maps.

Input : tools/island/island.json (settings) + the hand-drawn map it points to.
Output (in <out>, default tools/island/out):
  height.png   16-bit: metres = minHeight + v/65535 * (maxHeight - minHeight)
  water.png    16-bit water surface, same scale; 0 = no water here (the sea is a plane at 0 m)
  biomeA.png   8-bit strongest biome (index into meta 'biomes'; 255 = sea)
  biomeB.png   8-bit second biome     weightB.png  its weight, v / 255
  biomeC.png   8-bit third biome      weightC.png  its weight, v / 255
               (biomeA's weight is the rest)
  moisture.png 8-bit ground moisture 0..1 (rain, where water gathers, riparian)
  soil.png     8-bit soil depth over the bedrock, v * 0.02 m (0 = bare rock)
  outcrops.npz bedrock blocks breaking through the soil (see outcrops.py)
  island.meta.json, preview.png
World position of sample (col, row) = (col, row) * metersPerSample: x east, z south.

Every number that is a design choice lives in island.json. There is no
randomness: the same drawing always bakes to the same island.

  1. Colours. Each drawing pixel is matched to the nearest palette colour; a
     majority filter and a speck filter remove anti-aliasing seams. Thin blue
     strokes on land are ignored (rivers are wherever the water goes);
     thick blue is lake.
  2. Smooth edges. Every colour region is blurred (edgeSmoothMeters) and
     upsampled, so biome borders are smooth blends instead of drawing pixels.
     Each sample keeps its three strongest biomes and their weights. Yellow
     fades from sand (near the sea) to rocky grassland (near the mountains).
     Shorelines come from a smooth signed distance to the water's edge.
  3. Height. Biomes have tiers (sand < sand-grass < jungle < forest < sparse
     woods < grassland < rock < peak) and a top height. Every boundary where
     a biome meets a lower one is pinned to the lower biome's top (the coast to
     0 m) and the land between is the smoothest surface through those pins (a
     Laplace solve). Patches with nothing higher around them rise into a
     summit dome (no steeper than summitMaxSlope). Lakes fill to their spill
     point; a second solve pins them flat there so land slopes to every shore.
     The tectonic spine (spine_ridge): a continuous ridge along the cheapest
     path through the drawn highlands between the 'spine' landmarks, never
     lower than its floor, so the east side is one range with passes where
     erosion breaches it; its core is hard basement rock.
  4. The landscape is grown, not drawn (erode.py, hydro.py): the island
     starts low under a heavy soil blanket and is uplifted toward the
     drawing's broad heights while weathering wears it down, coarse to fine.
     Lakes don't hold the land while it evolves; afterwards (settle_lakes)
     each drawn lake digs a bowl on a gentle, low valley floor near where it
     is drawn (none on a mountainside: a river instead), and every closed
     hollow fills to its spill point, so surface, outlet and river agree
     with the land. No dams.
     The rock has a 3D geology: hard crystalline cores under the drawn
     mountains, dipping sedimentary beds elsewhere, cut by joint sets. Each biome
     adds its own amount of fixed noise (no seed: same island every bake).
     Rain comes in on the prevailing wind and falls where the air is pushed
     uphill (wet windward side, dry rain shadow). Then a landscape-evolution
     loop: rain-fed river incision, soil creep, slumping past the angle of
     repose, wind abrasion of exposed crests, and anchoring of the broad shape
     to the drawing. The land is layered bedrock (hard beds erode slower)
     under soil weathered from it; soil is what creep and rain move, so it
     gathers in hollows and on benches and is stripped from ridges, steep
     faces and gullies (soil.png). The bedrock is big jointed blocks
     (outcrops.py): hidden under soil, breaking through where it is thin;
     water is routed around their tops (outcrops.npz).
     Rivers are every place that drains more than a threshold of rain, traced
     downhill; they widen with the water they carry and their water surface
     only ever falls.
  5. Light smoothing. Coast, lake and river banks are shaped by smooth
     distance to the water's edge, so the line where water meets ground is a
     smooth curve; water surfaces extend a little under the banks.

Usage: python tools/island/bake-heightmap.py [--out DIR] [--quick]
  --quick skips the finest evolution level (for tuning; writes to out/quick,
  check it with: python tools/island/check.py --out tools/island/out/quick)
"""
import argparse, json, os
import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.spatial import ConvexHull

import erode
import geology
import hydro
import outcrops

HERE = os.path.dirname(os.path.abspath(__file__))
SOIL_METERS_PER_STEP = 0.02  # soil.png encoding


def hex_rgb(h):
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def membrane(free, fixed_val, rhs=None):
    """Solve -lap(h) = rhs on `free` cells, h = fixed_val elsewhere (4-neighbour, grid edges are walls)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.linalg import spsolve
    H, W = free.shape
    ids = -np.ones(free.shape, np.int64)
    n = int(free.sum())
    ids[free] = np.arange(n)
    rows, cols, vals = [], [], []
    b = np.zeros(n) if rhs is None else rhs[free].astype(np.float64).copy()
    diag = np.zeros(n)
    fy, fx = np.nonzero(free)
    me = ids[fy, fx]
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        ny, nx = fy + dy, fx + dx
        ok = (ny >= 0) & (ny < H) & (nx >= 0) & (nx < W)
        diag[ok] += 1
        ny, nx, m = ny[ok], nx[ok], me[ok]
        other = ids[ny, nx]
        un = other >= 0
        rows.append(m[un]); cols.append(other[un]); vals.append(-np.ones(un.sum()))
        np.add.at(b, m[~un], fixed_val[ny[~un], nx[~un]])
    rows.append(np.arange(n)); cols.append(np.arange(n)); vals.append(diag)
    A = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n)).tocsr()
    out = fixed_val.astype(np.float64).copy()
    out[free] = spsolve(A, b)
    return out


def solve_height(tier, top, cell, summit_max_slope, fixed=None, fixed_val=None):
    """`fixed` cells (lakes) are pinned to `fixed_val` and never lifted into summits."""
    """Height (m) on a grid of biome tiers (0 = water) and their top heights."""
    land = tier > 0
    pin = np.zeros(tier.shape, bool)
    val = np.zeros(tier.shape)
    # A cell touching a lower-tier neighbour is pinned to that neighbour's top (sea = 0).
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nt = np.roll(tier, (dy, dx), (0, 1))
        ntop = np.where(nt == 0, 0.0, np.roll(top, (dy, dx), (0, 1)))
        hit = land & (nt < tier)
        val = np.where(hit & pin, np.maximum(val, ntop), np.where(hit, ntop, val))
        pin |= hit
    if fixed is not None:
        pin |= fixed
        val = np.where(fixed, fixed_val, val)
    base = membrane(land & ~pin, val)

    # Summits: connected same-tier patches with no higher-tier neighbour.
    rise = np.zeros(tier.shape)
    for t in np.unique(tier[land]):
        comps, _ = nd.label(tier == t)
        touches_higher = np.unique(comps[nd.binary_dilation(tier > t) & (comps > 0)])
        summit = (comps > 0) & ~np.isin(comps, touches_higher)
        if not summit.any():
            continue
        if fixed is not None:
            summit &= ~fixed
        dome = membrane(summit, np.zeros(tier.shape), rhs=np.ones(tier.shape))
        sc, nsc = nd.label(summit)
        idx = np.arange(1, nsc + 1)
        gmax = np.asarray(nd.maximum(dome, sc, idx))
        radius = np.asarray(nd.maximum(nd.distance_transform_edt(summit), sc, idx)) * cell
        rim = np.asarray(nd.maximum(base, sc, idx))
        want = np.clip(np.minimum(float(top[summit][0]) - rim, summit_max_slope * radius), 0, None)
        scale = np.zeros(nsc + 1)
        scale[1:] = np.where(gmax > 0, want / np.maximum(gmax, 1e-9), 0)
        rise += dome * scale[sc]
    return (base + rise).astype(np.float32)


def spine_ridge(target, tier, land, cell, sp):
    """The tectonic spine. Its axis is the cheapest path between consecutive
    landmarks (snapped to the highest drawn ground near each), where crossing
    a lower drawn tier costs tierCostBase times more per tier, so it follows
    the drawn highlands and crosses gaps where they are narrowest. Along the
    axis the crest is the drawn height (smoothed along the axis) but never
    below floorMeters; across it the ridge falls off over halfWidthMeters.
    Returns (ridge height, ridge weight 0..1), on land only."""
    from skimage.graph import route_through_array
    cost = np.where(tier > 0, sp['tierCostBase'] ** (tier.max() - tier).astype(float), 1e9)
    snap = int(round(sp['snapMeters'] / cell))
    pts = []
    for x, z in sp['landmarks']:
        cy, cx = int(round(z / cell)), int(round(x / cell))
        y0, x0 = max(0, cy - snap), max(0, cx - snap)
        win = np.where(land[y0:cy + snap + 1, x0:cx + snap + 1], target[y0:cy + snap + 1, x0:cx + snap + 1], -np.inf)
        j = np.unravel_index(win.argmax(), win.shape)
        pts.append((y0 + j[0], x0 + j[1]))
    path = []
    for a, b in zip(pts[:-1], pts[1:]):
        p, _ = route_through_array(cost, a, b, fully_connected=True, geometric=True)
        path += p if not path else p[1:]
    path = hydro.resample(hydro.chaikin(np.array(path, float), 3), 1.0)
    crest = nd.gaussian_filter1d(nd.map_coordinates(target, path.T, order=1),
                                 sp['crestSmoothMeters'] / cell, mode='nearest')
    crest = np.maximum(crest, sp['floorMeters'])
    iy = np.clip(np.round(path[:, 0]).astype(int), 0, target.shape[0] - 1)
    ix = np.clip(np.round(path[:, 1]).astype(int), 0, target.shape[1] - 1)
    on = np.zeros(target.shape, bool)
    at = np.zeros(target.shape)
    on[iy, ix] = True
    np.maximum.at(at, (iy, ix), crest)
    d, (ny, nx) = nd.distance_transform_edt(~on, return_indices=True)
    w = np.exp(-(d * cell / sp['halfWidthMeters']) ** 2) * land
    return at[ny, nx] * w, w


def settle_lakes(h, soil, drawn, n, sea, cell, cfg):
    """Lakes where the land can hold them; no dams.
    1. Drawn lakes are low-ground intent: each digs a smooth bowl
       (lakeBasinDepthMeters deep, lakeBasinRadiusShare of the drawn lake's
       radius) on the best gentle valley floor within lakeSearchMeters:
       where at least lakeSiteMinDrainageKm2 drains through (water gathers
       there), slope (smoothed over lakeSiteSmoothMeters) under lakeSiteMaxSlope,
       preferring gentle, low (lakeAltitudeWeight per m) and near
       (lakeDistanceWeight per m) ground. A drawn lake with no such site (on
       a mountainside) is no lake: its valley carries a river.
    2. Closed hollows (the bowls, and any the evolution left (deeper than
       lakeNaturalMinDepthMeters, larger than lakeNaturalMinKm2, standing at
       least lakeNaturalMinLevelMeters above the sea) fill too.
    Changes h (and soil) in place. Returns (lake labels, water level per
    label: index 0 unused)."""
    from skimage.morphology import reconstruction
    H, W = h.shape
    out = np.zeros((H, W), np.int32)
    levels = [np.nan]
    R = cfg['lakeSearchMeters'] / cell
    # Drawn lakes: dig a bowl on the nearest low, gentle valley floor.
    gy, gx = np.gradient(erode.lowpass(h, cell, cfg['lakeSiteSmoothMeters']), cell)
    slope = np.hypot(gx, gy)
    # where water gathers: drainage area (km2) through each cell
    f, order = hydro.route(h, sea)
    recv, _ = hydro.receivers(f, sea)
    area = hydro.accumulate(order, recv, np.full(H * W, cell * cell / 1e6)).reshape(H, W)
    Y, X = np.mgrid[0:H, 0:W]
    for i in range(1, n + 1):
        foot = drawn == i
        if not foot.any():
            continue
        fy, fx = np.nonzero(foot)
        cy, cx = fy.mean(), fx.mean()
        rb = np.sqrt(foot.sum() / np.pi) * cfg['lakeBasinRadiusShare']  # bowl radius, cells
        near = ((Y - cy) ** 2 + (X - cx) ** 2 <= R * R) & ~nd.binary_dilation(sea, iterations=int(rb) + 2)             & (slope < cfg['lakeSiteMaxSlope']) & (area >= cfg['lakeSiteMinDrainageKm2'])
        if not near.any():
            print(f'lake {i}: drawn {foot.sum() * cell * cell / 1e6:.2f} km2, no gentle valley floor nearby: a river instead')
            continue
        score = np.where(near, slope / cfg['lakeSiteMaxSlope'] + cfg['lakeAltitudeWeight'] * h
                         + cfg['lakeDistanceWeight'] * np.hypot(Y - cy, X - cx) * cell, np.inf)
        sy, sx = np.unravel_index(score.argmin(), score.shape)
        r = np.hypot(Y - sy, X - sx) / rb
        bowl = cfg['lakeBasinDepthMeters'] * np.clip(1 - r * r, 0, 1) ** 2
        h -= bowl
        soil[:] = np.maximum(soil - bowl, 0)
        print(f'lake {i}: drawn {foot.sum() * cell * cell / 1e6:.2f} km2, bowl at {h[sy, sx]:.0f} m '
              f'{np.hypot(sy - cy, sx - cx) * cell:.0f} m from its drawn spot (slope {slope[sy, sx]:.3f})')
    # Closed hollows (the bowls, and any the evolution left) fill with water
    seed = np.where(sea, h, h.max())
    seed[0, :], seed[-1, :], seed[:, 0], seed[:, -1] = h[0, :], h[-1, :], h[:, 0], h[:, -1]
    filled = reconstruction(seed, h, method='erosion')
    hollow = (filled - h > 0.01) & ~sea & (out == 0)
    comps, nc = nd.label(hollow, structure=np.ones((3, 3)))
    for c in range(1, nc + 1):
        m = comps == c
        if (m.sum() * cell * cell / 1e6 < cfg['lakeNaturalMinKm2'] or (filled - h)[m].max() < cfg['lakeNaturalMinDepthMeters']
                or filled[m].max() < cfg['lakeNaturalMinLevelMeters']):  # below that: a sea inlet, not a lake
            continue
        lab = len(levels)
        out[m] = lab
        levels.append(float(filled[m].max()))
        print(f'basin {lab}: {m.sum() * cell * cell / 1e6:.2f} km2 at {levels[-1]:.0f} m, {(filled - h)[m].max():.1f} m deep')
    return out, np.array(levels)


def border_connected(mask):
    lab, _ = nd.label(mask)
    edge = set(np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]])) - {0}
    return np.isin(lab, list(edge))


def fill_from_nearest(values, holes, sources_excluded=None):
    """Replace `holes` with the value of the nearest cell that is neither a hole nor excluded."""
    bad = holes if sources_excluded is None else holes | sources_excluded
    _, (iy, ix) = nd.distance_transform_edt(bad, return_indices=True)
    return np.where(holes, values[iy, ix], values)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=None)
    ap.add_argument('--quick', action='store_true',
                    help='skip the finest evolution level (about 2.5x faster); writes to out/quick')
    ap.add_argument('--set', action='append', default=[], metavar='KEY=JSON',
                    help='override a setting for this bake (dots reach into objects: geology.jointWeakness=0.4)')
    args = ap.parse_args()
    cfg = json.load(open(os.path.join(HERE, 'island.json')))
    if args.out is None:
        args.out = os.path.join(HERE, 'out', 'quick') if args.quick else os.path.join(HERE, 'out')
    if args.quick:
        cfg['evolution'] = cfg['evolution'][:-1]
    for kv in args.set:
        key, val = kv.split('=', 1)
        *path, last = key.split('.')
        d = cfg
        for p in path:
            d = d[p]
        if last not in d:
            raise SystemExit(f'--set: no setting {key}')
        d[last] = json.loads(val)
    os.makedirs(args.out, exist_ok=True)
    # the settings this bake actually used (check.py hashes these)
    json.dump(cfg, open(os.path.join(args.out, 'settings.json'), 'w'), indent=1)

    # ---------------- 1. colours (drawing resolution) ----------------
    img = np.asarray(Image.open(os.path.join(HERE, cfg['drawing'])).convert('RGB')).astype(np.float32)
    names = list(cfg['palette'])
    WATER = names.index('water')
    cols, idx = [], []
    for i, n in enumerate(names):
        for h in cfg['palette'][n]:
            cols.append(hex_rgb(h)); idx.append(i)
    cols = np.array(cols, np.float32); idx = np.array(idx)
    raw = idx[((img[:, :, None, :] - cols[None, None]) ** 2).sum(-1).argmin(-1)]
    k = cfg['cleanupPx']
    cls = np.stack([nd.uniform_filter((raw == i).astype(np.float32), k) for i in range(len(names))]).argmax(0)
    sea_d = border_connected(cls == WATER)

    # scale: longest land extent = tipToTipMeters
    ys, xs = np.nonzero(~sea_d)
    pts = np.c_[xs, ys].astype(float)
    hull = pts[ConvexHull(pts).vertices]
    m_per_px = cfg['tipToTipMeters'] / max(np.hypot(*(hull - p).T).max() for p in hull)

    # Thin blue strokes on land are old river sketches: they become land. Thick blue on land is lake.
    water_raw = raw == WATER
    thick = nd.binary_opening(water_raw, structure=np.ones((3, 3)))
    near_sea = nd.binary_dilation(sea_d, iterations=2)
    hints = water_raw & ~thick & ~near_sea
    hl, hn = nd.label(hints, structure=np.ones((3, 3)))
    if hn:
        hs = np.bincount(hl.ravel()); keep = hs >= cfg['riverHintMinPixels']; keep[0] = False
        hints = keep[hl]
    # Land water that is not thick lake becomes the land around it.
    thin_water = (cls == WATER) & ~sea_d & ~nd.binary_opening((cls == WATER) & ~sea_d, structure=np.ones((3, 3)))
    cls = fill_from_nearest(cls, thin_water | ((cls == WATER) & hints), sources_excluded=(cls == WATER))
    # Specks: small single-colour patches on land take the colour around them.
    min_px = cfg['minPatchSquareMeters'] / (m_per_px * m_per_px)
    speck = np.zeros(cls.shape, bool)
    for i in range(len(names)):
        comps, n = nd.label((cls == i) & ~sea_d)
        if n:
            sizes = np.bincount(comps.ravel()); small = sizes < min_px; small[0] = False
            speck |= small[comps]
    cls = fill_from_nearest(cls, speck, sources_excluded=sea_d)

    # crop to land + margin
    margin = int(cfg['seaMarginMeters'] / m_per_px)
    y0, y1 = max(0, ys.min() - margin), min(cls.shape[0], ys.max() + margin)
    x0, x1 = max(0, xs.min() - margin), min(cls.shape[1], xs.max() + margin)
    cls, sea_d = cls[y0:y1, x0:x1], sea_d[y0:y1, x0:x1]
    hd, wd = cls.shape

    # ---------------- 2. smooth edges (full resolution) ----------------
    step = cfg['metersPerSample']
    scale = m_per_px / step
    H, W = int(round(hd * scale)), int(round(wd * scale))
    sigma = cfg['edgeSmoothMeters'] / m_per_px
    up = lambda m: nd.zoom(nd.gaussian_filter(m.astype(np.float32), sigma), (H / hd, W / wd), order=1)
    biomes = list(cfg['biomes'])
    B = {n: i for i, n in enumerate(biomes)}
    # Yellow is sand near the sea and rocky grassland near the mountains, with
    # a soft change between them.
    yellow = (cls == names.index('yellow')).astype(np.float32)
    mtn = (cls == names.index('rock')) | (cls == names.index('peak'))
    d_sea = nd.distance_transform_edt(~sea_d) * m_per_px
    d_mtn = nd.distance_transform_edt(~mtn) * m_per_px if mtn.any() else np.full(cls.shape, np.inf)
    sandness = np.clip(0.5 + (d_mtn - cfg['yellowIsSandWhenSeaCloserThanMountainBy'] * d_sea)
                       / cfg['sandGrassBlendMeters'], 0, 1)
    soft = {'sand': yellow * sandness, 'grassland': yellow * (1 - sandness)}
    for n in biomes:
        if n not in soft:
            soft[n] = (cls == names.index(n)).astype(np.float32)
    # Each sample keeps its three strongest biomes (weights).
    top_i = np.zeros((3, H, W), np.uint8)
    top_w = np.full((3, H, W), -1, np.float32)
    for n in biomes:
        w = up(soft[n])
        i = B[n]
        g0 = w > top_w[0]
        g1 = ~g0 & (w > top_w[1])
        g2 = ~g0 & ~g1 & (w > top_w[2])
        top_i[2] = np.where(g0 | g1, top_i[1], np.where(g2, i, top_i[2]))
        top_w[2] = np.where(g0 | g1, top_w[1], np.where(g2, w, top_w[2]))
        top_i[1] = np.where(g0, top_i[0], np.where(g1, i, top_i[1]))
        top_w[1] = np.where(g0, top_w[0], np.where(g1, w, top_w[1]))
        top_i[0] = np.where(g0, i, top_i[0])
        top_w[0] = np.where(g0, w, top_w[0])
    top_w = np.clip(top_w, 0, None)
    # Water vs land: phi > 0 is water. Its zero line is the smooth shoreline.
    phi = up(cls == WATER) - top_w[0]
    is_water = phi > 0
    sea = border_connected(is_water)
    lakes = is_water & ~sea
    # Signed distance to the shoreline (m, + on land): exact-ish near the
    # shore (phi / |grad phi|, smooth, not stair-stepped), plain distance further out.
    gy, gx = np.gradient(phi, step)
    near_sd = np.clip(-phi / np.maximum(nd.gaussian_filter(np.hypot(gy, gx), 2), 1e-6), -4 * step, 4 * step)
    def signed(mask):
        far = (nd.distance_transform_edt(~mask) - nd.distance_transform_edt(mask)) * step
        t = np.clip((np.abs(far) - 2 * step) / (2 * step), 0, 1)
        t = t * t * (3 - 2 * t)
        return near_sd * (1 - t) + far * t
    sd_sea = signed(sea)
    # Biome weights; deep under lakes (no land weight) take the nearest land's.
    tot = top_w.sum(0)
    weak = tot < 0.05
    if weak.any():
        _, (wy, wx) = nd.distance_transform_edt(weak, return_indices=True)
        top_i, top_w, tot = top_i[:, wy, wx], top_w[:, wy, wx], tot[wy, wx]
    top_w = top_w / np.maximum(tot, 1e-6)
    bio_a = np.where(sea, 255, top_i[0]).astype(np.int16)
    land_or_lake = ~sea

    # ---------------- 3. height (solve grid) ----------------
    tier = np.zeros((H, W), np.int16)
    top = np.zeros((H, W), np.float32)
    for n, b in cfg['biomes'].items():
        m = (bio_a == B[n]) & land_or_lake
        tier[m] = b['tier']; top[m] = b['top']
    k = max(1, int(round(cfg['solveMetersPerSample'] / step)))
    ct, ctop = tier[::k, ::k], top[::k, ::k]
    hc = solve_height(ct, ctop, step * k, cfg['summitMaxSlope'])
    ll, nl = nd.label(lakes)
    cll = ll[::k, ::k]
    level = np.full(nl + 1, np.nan)
    for i in range(1, nl + 1):
        m = cll == i
        if not m.any():
            continue  # too small to survive the solve grid
        f = nd.binary_fill_holes(m)
        rim = nd.binary_dilation(f) & ~f & (ct > 0)
        level[i] = hc[rim].min() if rim.any() else hc[m].min()  # fills to its spill point
    lake_c = cll > 0
    if lake_c.any():
        hc = solve_height(ct, ctop, step * k, cfg['summitMaxSlope'], fixed=lake_c, fixed_val=np.nan_to_num(level)[cll])

    # ---------------- 4. noise + erosion, rivers (erosion grid) ----------------
    ke = max(1, int(round(cfg['erosionMetersPerSample'] / step)))
    ecell = step * ke
    Ey, Ex = tier[::ke, ::ke].shape
    base = nd.zoom(hc, (Ey / hc.shape[0], Ex / hc.shape[1]), order=3)[:Ey, :Ex]
    sea_e = sea[::ke, ::ke]
    lab_e = ll[::ke, ::ke]
    lakes_e = (lab_e > 0) & ~np.isnan(level[lab_e])
    # Roughness: each biome's noise amplitude, blended like its colour.
    rough_of = np.array([cfg['biomes'][n]['roughness'] for n in biomes] + [0.0])
    tie, twe = top_i[:, ::ke, ::ke].astype(int), top_w[:, ::ke, ::ke]
    tie = np.where(tie == 255, len(biomes), tie)
    rough = sum(rough_of[tie[j]] * twe[j] for j in range(3))
    target = base + rough * erode.noise((Ey, Ex), ecell, cfg['noiseLongestMeters'],
                                        cfg['noiseShortestMeters'], cfg['noiseFalloff'])
    # Tectonic spine: a continuous uplifted ridge along the axis through the
    # drawn highlands, lower (but unbroken) where the drawing has gaps;
    # erosion breaches those low stretches into passes.
    spine_w = np.zeros((Ey, Ex))
    if cfg['spine']['landmarks']:
        ridge, spine_w = spine_ridge(target, tier[::ke, ::ke][:Ey, :Ex], ~sea_e & ~lakes_e, ecell, cfg['spine'])
        target = np.maximum(target, ridge)
    target = np.where(sea_e, 0.0, target)  # (drawn lakes don't shape the uplift: they settle afterwards)
    K = np.full((Ey, Ex), cfg['erosionK'])
    rain = erode.rainfall(target, sea_e, ecell, cfg)
    # Where the hard intrusion lies: under the drawn mountains.
    geo = cfg['geology']
    mb = [B[n] for n in geo['intrusionBiomes']]
    mw = sum(np.isin(top_i[j, ::ke, ::ke], mb) * top_w[j, ::ke, ::ke] for j in range(3))[:Ey, :Ex]
    mw = erode.lowpass(mw.astype(np.float64), ecell, geo['intrusionSmoothMeters'])
    # ... and along the spine: the uplifted ridge is basement rock too
    mw = np.maximum(mw, spine_w)
    # Lakes don't hold the land while it evolves: valleys form through them
    # like anywhere else. Afterwards each drawn lake settles into that land.
    he, soil_e, hard_e = erode.evolve(target, sea_e, sea_e, K, rain, mw, ecell, cfg)
    lab_e, level = settle_lakes(he, soil_e, lab_e, nl, sea_e, ecell, cfg)
    nl = len(level) - 1
    lakes_e = lab_e > 0
    # Full resolution: the soil surface, and the soil depth over the rock.
    height = nd.zoom(he, (H / Ey, W / Ex), order=3)[:H, :W]
    if cfg['smoothMeters'] > 0:
        height = nd.gaussian_filter(height, cfg['smoothMeters'] / step)
    soil = np.maximum(nd.zoom(soil_e, (H / Ey, W / Ex), order=1)[:H, :W], 0)
    # Each lake at full resolution: the ground below its water level, around
    # where it settled (the shoreline is the contour where the land rises out).
    ll = np.zeros((H, W), np.int32)
    core_all = np.repeat(np.repeat(lab_e, ke, 0), ke, 1)[:H, :W]
    for i in range(1, nl + 1):
        core = core_all == i
        if np.isnan(level[i]) or not core.any():
            continue
        ys, xs = np.nonzero(core)
        y0, y1 = max(0, ys.min() - 2 * ke), min(H, ys.max() + 2 * ke + 1)
        x0, x1 = max(0, xs.min() - 2 * ke), min(W, xs.max() + 2 * ke + 1)
        below = height[y0:y1, x0:x1] < level[i]
        comps, _ = nd.label(below)
        keep = np.unique(comps[core[y0:y1, x0:x1] & below])
        ll[y0:y1, x0:x1][np.isin(comps, keep[keep > 0])] = i
    lakes = ll > 0
    # Bare rock shows its joints: grooves along the same fracture sets.
    bare = 1 - np.clip(soil / cfg['soilThinMeters'], 0, 1)
    xs = np.arange(W, dtype=np.float64)[None, :] * step
    for y0 in range(0, H, 256):
        zs = np.arange(y0, min(H, y0 + 256), dtype=np.float64)[:, None] * step
        height[y0:y0 + 256] -= cfg['jointGrooveMeters'] * bare[y0:y0 + 256] * geology.joints(xs, zs, geo)
    # Bedrock outcrops: big blocks whose tops break through thin soil. Water
    # is routed over the ground with their tops on it, so it goes around rock.
    blocks = outcrops.place(height, soil, ~sea & ~lakes, step, cfg)
    ground_placed = height.copy()
    tops = outcrops.stamp(height, blocks, step)
    pad = lambda a: np.pad(a, ((0, Ey * ke - H), (0, Ex * ke - W)), mode='edge') if (Ey * ke >= H and Ex * ke >= W) else a[:Ey * ke, :Ex * ke]
    rock_e = (pad(tops) - pad(height)).reshape(Ey, ke, Ex, ke).max((1, 3))
    he_route = np.where(lakes_e, np.nan_to_num(level)[lab_e], he + np.where(sea_e, 0, rock_e))
    net, _ = erode.rivers(he_route, sea_e, lakes_e, rain, ecell, cfg['riverMinDrainageKm2'] * 1e6)
    river_courses = []
    for cells, area in net:
        width = np.clip(cfg['riverWidthPerSqrtKm2'] * np.sqrt(area / 1e6), cfg['riverMinWidth'], cfg['riverMaxWidth'])
        width = np.maximum.accumulate(width)  # never narrows downstream
        # A lake's outlet river starts in the lake, so the water is continuous.
        hy, hx = cells[0]
        nb = lab_e[max(hy - 1, 0):hy + 2, max(hx - 1, 0):hx + 2]
        src = 0
        if (nb > 0).any():
            jy, jx = np.argwhere(nb > 0)[0]
            src = int(nb[jy, jx])
            cells = np.vstack([[max(hy - 1, 0) + jy, max(hx - 1, 0) + jx], cells])
            width = np.r_[width[0], width]
        res = hydro.resample(hydro.chaikin(cells * ke, 3), 0.25)
        t = np.linspace(0, 1, len(res))
        river_courses.append((res, np.interp(t, np.linspace(0, 1, len(width)), width), src))

    # ---------------- 5. full-resolution height, water ----------------
    # Every shore is shaped by a smooth signed distance (not by which samples
    # are wet), so the line where water meets ground is a smooth curve.
    bank = lambda sd, slope: sd * slope * (1 + np.maximum(sd, 0) / cfg['bankSteepenMeters'])
    height = np.where(sd_sea > 0,
                      np.minimum(np.maximum(height, sd_sea * cfg['coastMinSlope']), bank(sd_sea, cfg['coastMaxSlope'])),
                      -np.minimum(-sd_sea * cfg['seaShelfSlope'], cfg['seaMaxDepth']))
    water = np.zeros((H, W), np.float32)  # surface height; 0 = none
    has_water = np.zeros((H, W), bool)

    lake_info = []
    lookout_bands = []
    surf_of = np.full(nl + 1, np.nan)
    for i in range(1, nl + 1):
        m = ll == i
        if np.isnan(level[i]) or not m.any():
            continue  # becomes plain ground (its biome already took the land around it)
        filled = nd.binary_fill_holes(m)
        s = float(level[i]) - cfg['lakeBelowShore']  # settled: the land holds it there (see settle_lakes)
        surf_of[i] = s
        # Lookout: a spot a little back from the shore, as close as possible to
        # the lake's island (or its middle), for looking across the water.
        island = filled & ~m
        cy, cx = np.argwhere(island if island.any() else filled).mean(0)
        band = nd.binary_dilation(filled, iterations=6) & ~nd.binary_dilation(filled, iterations=3) & ~sea
        by, bx = np.nonzero(band)
        lookout_bands.append((by, bx, cy, cx))
        j = np.argmin((by - cy) ** 2 + (bx - cx) ** 2)
        lake_info.append({
            'surface': s,
            'hasIsland': bool(island.any()),
            'lookAt': [float(cx * step), float(cy * step)],
            'lookout': [float(bx[j] * step), float(by[j] * step)],
            'areaM2': float(m.sum() * step * step),
        })
    real = (ll > 0) & ~np.isnan(surf_of[ll])
    if real.any():
        sd_lake = signed(real)
        _, (ly, lx) = nd.distance_transform_edt(~real, return_indices=True)
        S = surf_of[ll[ly, lx]].astype(np.float32)
        # shallow shelf near the shore, then the drowned valley's own floor
        bed = np.minimum(height, np.maximum(S - cfg['lakeDepth'], S + sd_lake * cfg['lakeShoreSlope']))
        height = np.where(sd_lake <= 0, bed, np.minimum(height, S + bank(sd_lake, cfg['lakeBankSlope'])))
        water = np.where(real, S, water); has_water |= real

    # Rivers: water surface follows the ground but never rises downstream.
    # The water itself is drawn at runtime as a smooth ribbon along the course
    # (rivers.json); here the channel is carved so the ground stays below the
    # ribbon across its whole width (plus riverClearMeters for the mesh grid).
    # Distances are to the smooth course itself (not to rounded cells).
    rivers_out = []
    if river_courses:
        from scipy.spatial import cKDTree
        P, SURF, HALF = [], [], []
        for pts, width, src in river_courses:
            g = nd.map_coordinates(height, pts.T, order=1)
            if src and not np.isnan(surf_of[src]):  # in its lake, the river is the lake's surface
                inl = ll[np.clip(np.round(pts[:, 0]).astype(int), 0, H - 1), np.clip(np.round(pts[:, 1]).astype(int), 0, W - 1)] == src
                g = np.where(inl, surf_of[src] + cfg['riverSurfaceBelowGround'], g)
            sf = np.maximum(np.minimum.accumulate(g) - cfg['riverSurfaceBelowGround'], 0.0)
            sf = nd.gaussian_filter1d(sf, cfg['riverSurfaceSmoothMeters'] / (0.25 * step), mode='nearest')
            P.append(pts); SURF.append(sf); HALF.append(width / 2)
            keep = np.r_[np.arange(0, len(pts) - 1, 4), len(pts) - 1]  # one point per sample
            rivers_out.append(np.round(np.c_[pts[keep, 1] * step, pts[keep, 0] * step, sf[keep], width[keep] / 2], 2).tolist())
        P, SURF, HALF = np.vstack(P), np.concatenate(SURF), np.concatenate(HALF)
        line = np.zeros((H, W), bool)
        line[np.clip(np.round(P[:, 0]).astype(int), 0, H - 1), np.clip(np.round(P[:, 1]).astype(int), 0, W - 1)] = True
        clear = cfg['riverClearMeters']
        reach_cells = (HALF.max() + clear + cfg['riverBankMeters']) / step + 2
        cy, cx = np.nonzero(nd.distance_transform_edt(~line) <= reach_cells)
        d, j = cKDTree(P).query(np.c_[cy, cx])
        d = d * step
        surf, half = SURF[j], HALF[j]
        under = surf - cfg['riverClearance']
        rbed = surf - cfg['riverDepth']
        target = np.where(d < half, rbed + (under - rbed) * (d / np.maximum(half, 1e-3)) ** 2,
                          under + np.maximum(d - half - clear, 0) * cfg['riverBankSlope'])
        ok = (d < half + clear + cfg['riverBankMeters']) & ~sea[cy, cx] & ~has_water[cy, cx]
        height[cy[ok], cx[ok]] = np.minimum(height[cy[ok], cx[ok]], target[ok])
        in_river = np.zeros((H, W), bool)
        in_river[cy[d < half], cx[d < half]] = True

    # Extend water a little under the banks (where it is hidden by ground), so
    # the visible shoreline is the smooth line where water meets terrain.
    if has_water.any():
        dd, (wy, wx) = nd.distance_transform_edt(~has_water, return_indices=True)
        near = (dd > 0) & (dd <= cfg['waterUnderBankCells'])
        ext = water[wy, wx]
        hidden = near & (height >= ext) & ~sea
        water = np.where(hidden, ext, water); has_water |= hidden

    # Moisture (0..1): how wet the ground is, for what grows there. Rain that
    # gathers without making a river shows up here: the topographic wetness
    # index ln(a / tan(slope)), a = rain-weighted upslope area per metre of
    # contour, is high in hollows and gullies and low on spurs and ridges.
    # Plus a riparian band along rivers and lakes.
    fe, oe = hydro.route(he_route, sea_e)
    ae = hydro.accumulate_spread(fe, oe, (rain * ecell * ecell).ravel(), cfg['flowSpreadExponent']).reshape(he.shape) / ecell
    gy, gx = np.gradient(he_route, ecell)
    twi = np.log(ae / np.maximum(np.hypot(gx, gy), 0.005))
    print('wetness index p10/50/90 on land:', np.round(np.percentile(twi[~(sea_e | lakes_e)], [10, 50, 90]), 1))
    wet = np.clip((twi - cfg['wetnessDryIndex']) / (cfg['wetnessWetIndex'] - cfg['wetnessDryIndex']), 0, 1)
    wet = nd.zoom(wet, (H / Ey, W / Ex), order=1)[:H, :W]
    water_edge = real | (line if river_courses else False)
    near_water = np.exp(-nd.distance_transform_edt(~water_edge) * step / cfg['riparianMeters'])
    moisture = np.where(sea, 0, np.maximum(wet, near_water))

    # Outcrops were placed before shores and channels were shaped: sink each by
    # however much the ground under it was lowered, and drop any standing in
    # open water.
    at = np.array([blocks['z'] / step, blocks['x'] / step])
    blocks['cy'] = blocks['cy'] + nd.map_coordinates(height - ground_placed, at, order=1)
    open_water = (has_water & (water > height)) | sea | (in_river if river_courses else False)
    to_water = nd.map_coordinates(nd.distance_transform_edt(~open_water) * step, at, order=1)
    keep = to_water > blocks['r'] * np.sqrt(blocks['sx'] * blocks['sz']) * 0.8
    blocks = {k: v[keep] for k, v in blocks.items()}
    # Lookouts stand on open ground, not on (or under) an outcrop.
    rocky = nd.binary_dilation(outcrops.stamp(height, blocks, step) > height + 0.05, iterations=2)
    for info, (by, bx, cy, cx) in zip(lake_info, lookout_bands):
        free = ~rocky[by, bx]
        if free.any():
            by, bx = by[free], bx[free]
        j = np.argmin((by - cy) ** 2 + (bx - cx) ** 2)
        info['lookout'] = [float(bx[j] * step), float(by[j] * step)]

    # ---------------- write ----------------
    lo, hi = float(height.min()), float(height.max())
    qh = lambda a: np.clip(np.round((a - lo) / (hi - lo) * 65535), 0, 65535).astype(np.uint16)
    Image.fromarray(qh(height)).save(os.path.join(args.out, 'height.png'))
    qw = np.where(has_water, np.maximum(qh(water), 1), 0).astype(np.uint16)
    Image.fromarray(qw).save(os.path.join(args.out, 'water.png'))
    for n, a in (('biomeA', bio_a), ('biomeB', top_i[1]), ('biomeC', top_i[2])):
        Image.fromarray(a.astype(np.uint8)).save(os.path.join(args.out, n + '.png'))
    q8 = lambda a: np.where(sea, 0, np.round(a * 255)).clip(0, 255).astype(np.uint8)
    Image.fromarray(q8(top_w[1])).save(os.path.join(args.out, 'weightB.png'))
    Image.fromarray(q8(top_w[2])).save(os.path.join(args.out, 'weightC.png'))
    Image.fromarray(np.round(moisture * 255).astype(np.uint8)).save(os.path.join(args.out, 'moisture.png'))
    Image.fromarray(np.clip(np.round(soil / SOIL_METERS_PER_STEP), 0, 255).astype(np.uint8)).save(os.path.join(args.out, 'soil.png'))
    json.dump(rivers_out, open(os.path.join(args.out, 'rivers.json'), 'w'), separators=(',', ':'))
    np.savez(os.path.join(args.out, 'outcrops.npz'), **blocks)
    meta = {
        'samples': [W, H], 'metersPerSample': step,
        'sizeMeters': [W * step, H * step],
        'minHeight': lo, 'maxHeight': hi,
        'biomes': biomes, 'biomeSea': 255,
        'lakes': lake_info,
        # spawn: the lookout of the lake nearest spawnNear (island.json)
        'spawn': min(lake_info, key=lambda l: np.hypot(l['lookAt'][0] - cfg['spawnNear'][0],
                                                      l['lookAt'][1] - cfg['spawnNear'][1])) if lake_info else None,
        'rivers': len(river_courses),
        'drawingMetersPerPixel': m_per_px,
        'soilMetersPerStep': SOIL_METERS_PER_STEP,
        'geology': cfg['geology'],
        'windFromDegrees': cfg['windFromDegrees'],
    }
    json.dump(meta, open(os.path.join(args.out, 'island.meta.json'), 'w'), indent=2)

    # ---------------- preview ----------------
    show = {'sand': 'f2e6a0', 'sandgrass': 'c9d96a', 'jungle': '4d7a2a', 'forest': '2f8f45', 'dense': '3fae55',
            'sparse': '8fcf8f', 'grassland': 'c8c07a', 'rock': '8c8c88', 'peak': 'f4f6f8'}
    lut = np.zeros((256, 3), np.float32)
    for n, h in show.items():
        lut[B[n]] = hex_rgb(h)
    rgb = sum(lut[top_i[k]] * top_w[k][..., None] for k in range(3))
    gy, gx = np.gradient(height, step)
    nrm = np.dstack([-gx, -gy, np.ones_like(height)])
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    light = np.array([-1, -1, 1.2]); light /= np.linalg.norm(light)
    rgb *= np.clip(nrm @ light, 0, 1)[..., None] * 0.75 + 0.35
    deep = np.clip(-height / cfg['seaMaxDepth'], 0, 1)[..., None]
    rgb = np.where(sea[..., None], np.array(hex_rgb('3fb6e8')) * (1 - deep) + np.array(hex_rgb('124a80')) * deep, rgb)
    rgb = np.where((has_water & (water > height))[..., None], np.array(hex_rgb('2d7fc0'), np.float32), rgb)
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).save(os.path.join(args.out, 'preview.png'))

    print(f'{W}x{H} samples @ {step} m = {W*step/1000:.1f} x {H*step/1000:.1f} km; drawing {m_per_px:.1f} m/px; '
          f'height {lo:.0f}..{hi:.0f} m; lakes {len(lake_info)}; rivers {len(river_courses)}')


if __name__ == '__main__':
    main()
