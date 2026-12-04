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
  hardness.png 8-bit hardness of the (intact) rock at the surface, v / 255 (0 soft .. 1 hard)
  volume.npz   what bake-volume.py builds the 3D rock from: height, soil
               (loose material over the rock), coarse (how much of the soil
               is blocks and gravel), saprolite (how deep the rock under it
               is rotted), rain (relative, land mean 1, erode.rainfall on the
               final land), uplift, intrusion roof, the surface the layers
               lie along (pile), water surface,
               sea (float32, full grid)
  sediment.npz what the rivers delivered to the sea and lakes over the
               evolution (fines, coarse: m over a cell of the erosion grid,
               cellMeters), where it arrived: the supply for beaches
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
     mountains, a volcanic pile of lava flows and ash elsewhere (layers along
     the old volcano's surface, dikes), cut by joint sets. Each biome
     adds its own amount of fixed noise (no seed: same island every bake).
     Rain comes in on the prevailing wind and falls where the air is pushed
     uphill (wet windward side, dry rain shadow). Then a landscape-evolution
     loop: rain-fed river incision, soil creep, slumping past the angle of
     repose, wind abrasion of exposed crests, and anchoring of the broad shape
     to the drawing. The land is layered bedrock (hard beds erode slower)
     under soil weathered from it; soil is what creep and rain move, so it
     gathers in hollows and on benches and is stripped from ridges, steep
     faces and gullies (soil.png). The rock's own shape (cliffs, ledges,
     overhangs, outcrops through thin soil) is not in this height: it is
     the 3D volume bake-volume.py builds on top of it (volume.npz).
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
    Lakes are found during the evolution (erode: water that stands in a
    hollow drops its load there, and the hollow's outlet is cut down like
    any channel), so what stands at the end is the evolution's own lakes:
    step 2. With lakesFromDrawing (off by default: placement, not
    simulation) the drawn lakes also dig bowls first:
    1. Drawn lakes are low-ground intent: each digs a smooth bowl
       (lakeBasinDepthMeters deep, lakeBasinRadiusShare of the drawn lake's
       radius, fading over lakeBasinReliefMeters of height off the site's
       level, so it takes the valley floor's shape) on the best gentle valley floor within lakeSearchMeters:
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
    for i in range(1, n + 1 if cfg['lakesFromDrawing'] else 1):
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
        # the bowl follows the land: ground standing above (or below) the site is dug less, as if the lake
        # flooded the valley floor (a plain radial bowl cut a perfect circle into gorge walls)
        r = np.hypot(np.hypot(Y - sy, X - sx) / rb, (h - h[sy, sx]) / cfg['lakeBasinReliefMeters'])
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
    # Water balance (lakeBalance): a hollow fills only as far as its
    # catchment's water lets it. Inflow: the yearly surplus (rain minus
    # evaporation, the climate the groundwater and the ecology use) of all
    # the ground draining into it; loss: open water evaporating from the
    # lake's surface. If the full lake evaporates more than comes in, its
    # level settles lower, where the two balance; too shallow there for open
    # water, it is marsh ground, not a lake.
    lb = cfg.get('lakeBalance')
    if lb:
        import groundwater
        eco = json.load(open(os.path.join(HERE, 'ecology.json')))
        rain_rel = erode.rainfall(np.where(sea, 0.0, h), sea, cell, cfg)
        P, pet = groundwater.climate(h, rain_rel, eco['climate'])
        phi = pet / np.maximum(P, 1)
        w_ = cfg['groundwater']['budykoW']
        surplus = np.maximum(P - P * (1 + phi - (1 + phi ** w_) ** (1 / w_)), 0) / 1000   # m a year
        fr, order_ = hydro.route(h, sea)
        recv_, _ = hydro.receivers(fr, sea)
        inflow = hydro.accumulate(order_, recv_, (surplus * cell * cell).ravel()).reshape(H, W)
    for c in range(1, nc + 1):
        m = comps == c
        if (m.sum() * cell * cell / 1e6 < cfg['lakeNaturalMinKm2'] or (filled - h)[m].max() < cfg['lakeNaturalMinDepthMeters']
                or filled[m].max() < cfg['lakeNaturalMinLevelMeters']):  # below that: a sea inlet, not a lake
            continue
        lvl = float(filled[m].max())
        if lb:
            q = float(inflow[m].max())                                # m3 a year arriving
            e = float(pet[m].mean()) * lb['evaporationShare'] / 1000  # m a year off open water
            hs = np.sort(h[m])
            area = np.arange(1, len(hs) + 1) * cell * cell            # lake area with its level just above hs[i]
            if e * area[-1] > q:                                       # can't fill to the spill point
                i = int(np.searchsorted(e * area, q))
                lvl = float(hs[min(i, len(hs) - 1)])
                # but the sea seeps in: under the island the ground is soaked with seawater up to
                # sea level (the fresh water floats on it, rising inland), so a hollow reaching
                # below sea level holds water at least to there, whatever the rain gives it
                # (only a desert's evaporation holds one lower: Lake Assal)
                lvl = max(lvl, min(float(filled[m].max()), 0.0))
                if lvl - hs[0] < lb['marshMeters']:
                    print(f'basin: {m.sum() * cell * cell / 1e6:.2f} km2 hollow, inflow {q / 1e6:.2f} Mm3/yr vs '
                          f'evaporation {e * area[-1] / 1e6:.2f}: marsh, not a lake')
                    continue
                m = m & (h < lvl)
        lab = len(levels)
        out[m] = lab
        levels.append(lvl)
        print(f'basin {lab}: {m.sum() * cell * cell / 1e6:.2f} km2 at {levels[-1]:.0f} m, {(lvl - h)[m].max():.1f} m deep'
              + (' (below its spill point: evaporation balances inflow)' if lvl < filled[m].max() - 0.01 else ''))
    return out, np.array(levels)


def snap_courses(courses, height, step, cfg):
    """Rivers in their valley floors. A course is traced cell to cell on the
    erosion grid and smoothed, which in a narrow valley puts it partway up a
    side (leaving the real valley floor beside it as a dry trough lower than
    the river). So each course is pulled toward the lowest ground across it
    (within riverSnapMeters along its normal) and smoothed again
    (riverSnapSmoothMeters), a few times over; its head stays, and its end
    rejoins the river it flows into (courses come largest first) or stays at
    the lake or sea. Points are (row, col) in samples, 0.25 apart."""
    from scipy.spatial import cKDTree
    R = cfg['riverSnapMeters'] / step
    sig = cfg['riverSnapSmoothMeters'] / (0.25 * step)
    offs = np.linspace(-R, R, int(4 * R) + 1)
    done_pts, out = [], []
    for pts, width, src in courses:
        p = pts.astype(np.float64).copy()
        head, end = p[0].copy(), p[-1].copy()
        if done_pts:   # the river it joins (if any) has moved: find it again
            tree = cKDTree(np.vstack(done_pts))
            dd, jj = tree.query(end)
            if dd <= R + 2:
                end = tree.data[jj].copy()
        for _ in range(cfg['riverSnapIterations']):
            t = np.gradient(p, axis=0)
            t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
            n = np.c_[-t[:, 1], t[:, 0]]
            Y = p[:, 0:1] + n[:, 0:1] * offs[None, :]
            X = p[:, 1:2] + n[:, 1:2] * offs[None, :]
            g = nd.map_coordinates(height, [Y.ravel(), X.ravel()], order=1, mode='nearest').reshape(Y.shape)
            g = g + 1e-3 * np.abs(offs)[None, :]            # ties: stay put
            p = p + n * (0.5 * offs[np.argmin(g, axis=1)])[:, None]
            p = nd.gaussian_filter1d(p, sig, axis=0, mode='nearest')
            # the ends stay pinned, eased in over the first and last stretch
            i = np.arange(len(p))
            ramp = np.clip(np.minimum(i, i[::-1]) / max(2 * sig, 1), 0, 1)[:, None]
            anchor = np.where((i < len(p) / 2)[:, None], head, end)
            p = anchor + (p - anchor) * (ramp * ramp * (3 - 2 * ramp))
        p = hydro.resample(p, 0.25)
        w = np.interp(np.linspace(0, 1, len(p)), np.linspace(0, 1, len(width)), width)
        out.append((p, w, src))
        done_pts.append(p)
    return out


def no_lake_spawn(height, step, cfg):
    """Where to stand when the island has no lake: at spawnNear, looking
    toward the highest ground."""
    iy, ix = np.unravel_index(np.argmax(height), height.shape)
    sx, sz = cfg['spawnNear']
    return {'lookout': [float(sx), float(sz)], 'lookAt': [float(ix * step), float(iy * step)], 'surface': 0.0}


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
    import procutil
    procutil.background()   # below-normal priority, line-buffered logs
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
    # The sea floor (`seafloor`): the drawn sea starts as the old volcano's
    # submarine flank, falling away from the drawn coast at `flankSlope` to
    # `maxDepthMeters`; from there it is ground the evolution works like any
    # other (the coast is where it ends up above sea level). Only the open
    # ocean along the map's edge (`edgeMeters`) is held.
    sfc = cfg.get('seafloor')
    dyn_sea = bool(sfc) and sfc.get('enabled', True)
    def ocean_edge(shape, cellm):
        e = np.ones(shape, bool)
        e[1:-1, 1:-1] = False
        return nd.distance_transform_edt(~e) * cellm < sfc['edgeMeters']
    if dyn_sea:
        sd_e = sd_sea[::ke, ::ke][:Ey, :Ex]
        target = np.where(sea_e, np.maximum(np.minimum(sd_e, 0) * sfc['flankSlope'], -sfc['maxDepthMeters']), target)
        edge_e = ocean_edge((Ey, Ex), ecell)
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
    if dyn_sea:
        ev = erode.evolve(target, edge_e, edge_e, K, rain, mw, ecell, cfg)
    else:
        ev = erode.evolve(target, sea_e, sea_e, K, rain, mw, ecell, cfg)
    he, soil_e, up_e = ev['height'], ev['soil'], ev['uplift']
    # the evolution's own grid as it left it (for diagnosing the 2D model apart from the full-resolution steps)
    np.savez_compressed(os.path.join(args.out, 'evolution.npz'), cellMeters=ecell,
                        **{k: np.asarray(v, np.float32) for k, v in ev.items() if isinstance(v, np.ndarray) and v.shape == he.shape})
    # the waves' work on bare rock at every waterline of the run (timeline.History), per evolution cell and level
    # in the rock's frame: the volume's notches and caves
    hist = erode._HISTORY.aggregate(ecell, float((cfg.get('history') or {}).get('binMeters', 1.0)))
    np.savez_compressed(os.path.join(args.out, 'history.npz'), cellMeters=ecell, **hist)
    if len(hist['work']):
        print(f"history: {len(hist['work'])} records, waterline levels (rock frame) p10/50/90 "
              f"{np.percentile(hist['level'], [10, 50, 90]).round(1)} m, work {hist['work'].sum():.0f}")
    if dyn_sea:
        drawn_sea_e = sea_e
        sea_e = erode.drowned(he, edge_e, 0.0) | edge_e     # the sea as the evolution left it
        print(f'coast: {(sea_e & ~drawn_sea_e).sum() * ecell * ecell / 1e6:.1f} km2 of drawn land now sea, '
              f'{(~sea_e & drawn_sea_e).sum() * ecell * ecell / 1e6:.1f} km2 of drawn sea now land')
    lab_e, level = settle_lakes(he, soil_e, lab_e, nl, sea_e, ecell, cfg)
    coarse_e = np.minimum(ev['coarse'], soil_e)   # (the lake bowls dug some away)
    sap_e = ev['saprolite']
    nl = len(level) - 1
    lakes_e = lab_e > 0
    # Full resolution: the soil surface, and the soil depth over the rock.
    height = nd.zoom(he, (H / Ey, W / Ex), order=3)[:H, :W]
    if cfg['smoothMeters'] > 0:
        height = nd.gaussian_filter(height, cfg['smoothMeters'] / step)
    soil = np.maximum(nd.zoom(soil_e, (H / Ey, W / Ex), order=1)[:H, :W], 0)
    coarse = np.clip(nd.zoom(coarse_e, (H / Ey, W / Ex), order=1)[:H, :W], 0, soil)
    saprolite = np.maximum(nd.zoom(sap_e, (H / Ey, W / Ex), order=1)[:H, :W], 0)
    # the fines the water laid down (alluvium, fan and lake fines): a tighter material for the groundwater
    alluvium = np.clip(nd.zoom(np.minimum(ev['alluvium'], soil_e - coarse_e), (H / Ey, W / Ex), order=1)[:H, :W], 0, soil - coarse)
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
    # The rock at the surface, at full resolution: its own frame (where it was
    # before uplift, which is where its geology is fixed), the hardness of the
    # intact rock between its joints (the joints show as chutes, not as a
    # weakness everywhere) and how much of it is crystalline intrusion.
    full = lambda a: nd.zoom(a, (H / Ey, W / Ex), order=1)[:H, :W]
    up_f, roof_f = full(up_e), full(erode.intrusion_roof(target, mw, cfg))
    pile_f = full(erode.bed_surface(target, ecell, cfg))
    hardness = np.zeros((H, W), np.float32)
    xs = np.arange(W, dtype=np.float64)[None, :] * step
    for y0 in range(0, H, 128):
        sl = slice(y0, min(H, y0 + 128))
        zs = np.arange(sl.start, sl.stop, dtype=np.float64)[:, None] * step
        X, Z = np.broadcast_to(xs, (sl.stop - sl.start, W)), np.broadcast_to(zs, (sl.stop - sl.start, W))
        frame = erode.rock_frame(X, Z, geo, pile_f[sl])
        rb = height[sl] - soil[sl] - up_f[sl]
        hardness[sl] = erode.hardness(rb, X, Z, roof_f[sl], erode.intact(frame), geo)  # (no open joints; dikes kept)
    he_route = np.where(lakes_e, np.nan_to_num(level)[lab_e], he)
    net, _ = erode.rivers(he_route, sea_e, lakes_e, rain, ecell, cfg['riverMinDrainageKm2'] * 1e6, cfg['routeRho8'])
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
    river_courses = snap_courses(river_courses, height, step, cfg)

    # ---------------- 5. full-resolution height, water ----------------
    # Every shore is shaped by a smooth signed distance (not by which samples
    # are wet), so the line where water meets ground is a smooth curve.
    bank = lambda sd, slope: sd * slope * (1 + np.maximum(sd, 0) / cfg['bankSteepenMeters'])
    # Ground the evolution left below the sea and joined to it is sea: the
    # drowned valley mouths the rivers did not fill (estuaries, rias). The
    # coast follows them; their floors are kept, not lifted to the shore.
    import shore
    if dyn_sea:
        # the sea, the coast and the beaches are the evolution's: the sea is
        # the ground below sea level joined to the open ocean, the sand is what
        # the waves sorted out and carried ashore
        sea = erode.drowned(height, ocean_edge((H, W), step), 0.0) | ocean_edge((H, W), step)
        sand = np.clip(nd.zoom(ev['sand'], (H / Ey, W / Ex), order=1)[:H, :W], 0, soil - coarse)
        # the drawing's biomes where the coast moved: drawn sea now land takes
        # the nearest drawn land's, drawn land now sea is sea
        gone = bio_a == 255
        _, (iy, ix) = nd.distance_transform_edt(gone, return_indices=True)
        newland = gone & ~sea
        top_i[:, newland] = top_i[:, iy[newland], ix[newland]]
        top_w[:, newland] = top_w[:, iy[newland], ix[newland]]
        bio_a = np.where(sea, 255, np.where(newland, top_i[0], bio_a)).astype(np.int16)
        print(f'shore: sand >0.5 m on {(sand[nd.binary_dilation(sea, iterations=2) & ~sea] > 0.5).mean() * 100:.0f}% of the coast, '
              f'{(sand > 0.5).sum() * step * step / 1e6:.1f} km2 of sand deeper than 0.5 m')
        if cfg.get('dunes'):
            rain_sh = np.maximum(nd.zoom(erode.rainfall(np.where(sea_e, 0.0, he), sea_e, ecell, cfg), (H / he.shape[0], W / he.shape[1]), order=1)[:H, :W], 0)
            dd = shore.dunes(height, sea, sand, rain_sh, step, cfg['windFromDegrees'], cfg['dunes'], log=print)
            dd = np.maximum(dd, -sand)
            sand, height, soil = sand + dd, height + dd, soil + dd
    else:
        ria = erode.drowned(height, sea, 0.0)
        pre = height
        height = np.where(sd_sea > 0,
                          np.minimum(np.maximum(height, sd_sea * cfg['coastMinSlope']), bank(sd_sea, cfg['coastMaxSlope'])),
                          -np.minimum(-sd_sea * cfg['seaShelfSlope'], cfg['seaMaxDepth']))
        height = np.where(ria, np.maximum(pre, -cfg['seaMaxDepth']), height)
        sea = sea | ria
        print(f'rias: {ria.sum() * step * step / 1e6:.1f} km2 of drowned valley mouths open to the sea')
        # beaches by process (shore.py): the rivers' sediment, spread by drift,
        # sorted by the waves; laid on the shore as loose material
        sand, gravel, _ = shore.beaches(height, sea, ev['seaFines'], ev['seaCoarse'], step, ecell,
                                        cfg['windFromDegrees'], cfg['shore'], log=print)
        if cfg.get('dunes'):
            rain_sh = np.maximum(nd.zoom(erode.rainfall(np.where(sea_e, 0.0, he), sea_e, ecell, cfg), (H / he.shape[0], W / he.shape[1]), order=1)[:H, :W], 0)
            sand = np.maximum(sand + shore.dunes(height + sand + gravel, sea, sand, rain_sh, step, cfg['windFromDegrees'], cfg['dunes'], log=print), 0)
        height = height + sand + gravel
        soil = soil + sand + gravel
        coarse = coarse + gravel
    water = np.zeros((H, W), np.float32)  # surface height; 0 = none
    has_water = np.zeros((H, W), bool)

    def describe_lake(m, s):
        filled = nd.binary_fill_holes(m)
        # Lookout: a spot a little back from the shore, as close as possible to
        # the lake's island (or its middle), for looking across the water.
        island = filled & ~m
        cy, cx = np.argwhere(island if island.any() else filled).mean(0)
        band = nd.binary_dilation(filled, iterations=6) & ~nd.binary_dilation(filled, iterations=3) & ~sea
        by, bx = np.nonzero(band)
        j = np.argmin((by - cy) ** 2 + (bx - cx) ** 2)
        return {
            'surface': s,
            'hasIsland': bool(island.any()),
            'lookAt': [float(cx * step), float(cy * step)],
            'lookout': [float(bx[j] * step), float(by[j] * step)],
            'areaM2': float(m.sum() * step * step),
        }

    surf_of = np.full(nl + 1, np.nan)
    for i in range(1, nl + 1):
        if np.isnan(level[i]) or not (ll == i).any():
            continue  # becomes plain ground (its biome already took the land around it)
        surf_of[i] = float(level[i]) - cfg['lakeBelowShore']  # settled: the land holds it there (see settle_lakes)
    real = (ll > 0) & ~np.isnan(surf_of[ll])
    if real.any():
        _, (ly, lx) = nd.distance_transform_edt(~real, return_indices=True)
        S = surf_of[ll[ly, lx]].astype(np.float32)
        if cfg['lakesFromDrawing']:
            # a drawn lake's bowl: a shallow shelf near the shore, then the drowned valley's own
            # floor. Distance to the shore from the lake's own contour (where the ground rises out
            # of its water), not signed()'s near field, which is the drawing's shoreline: near every
            # shore the drawing's water outline carved the ground outside the emergent lake down
            # to its floor and left dry holes inside it.
            gy, gx = np.gradient(height, step)
            near = np.clip((height - S) / np.maximum(np.hypot(gy, gx), 1e-3), -4 * step, 4 * step)
            far = (nd.distance_transform_edt(~real) - nd.distance_transform_edt(real)) * step
            tb = np.clip((np.abs(far) - 2 * step) / (2 * step), 0, 1)
            tb = tb * tb * (3 - 2 * tb)
            sd_lake = near * (1 - tb) + far * tb
            bed = np.minimum(height, np.maximum(S - cfg['lakeDepth'], S + sd_lake * cfg['lakeShoreSlope']))
            height = np.where(sd_lake <= 0, bed, np.minimum(height, S + bank(sd_lake, cfg['lakeBankSlope'])))
        # (an emergent lake keeps the ground the evolution left it: its water stands where that
        # ground is below its surface)
        water = np.where(real, S, water); has_water |= real

    # Meanders (meander.py): on gentle floodplain reaches the courses migrate
    # by their curvature; loops cut off at the neck are oxbow lakes
    import meander
    if os.environ.get('MEANDER_DUMP'):   # the meander stage's inputs, for working on meander.py alone
        import pickle
        with open(os.path.join(args.out, 'meander-in.pkl'), 'wb') as f:
            pickle.dump({'courses': river_courses, 'height': height, 'sea': sea, 'step': step}, f)
    river_courses, oxbows = meander.run(river_courses, height, step, cfg.get('meander'), sea=sea, log=print)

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
        # past the bank the cut rises at the angle loose ground rests at until it
        # meets the hillside (a bench cut into a valley side ends in a talus
        # slope, not in a wall where the carving stopped); far enough out for
        # the steepest valley side it can meet
        back = cfg['riverBackMeters']
        reach_cells = (HALF.max() + clear + cfg['riverBankMeters'] + back) / step + 2
        cy, cx = np.nonzero(nd.distance_transform_edt(~line) <= reach_cells)
        d, j = cKDTree(P).query(np.c_[cy, cx])
        d = d * step
        surf, half = SURF[j], HALF[j]
        under = surf - cfg['riverClearance']
        rbed = surf - cfg['riverDepth']
        out_ = np.maximum(d - half - clear, 0)
        target = np.where(d < half, rbed + (under - rbed) * (d / np.maximum(half, 1e-3)) ** 2,
                          under + np.minimum(out_, cfg['riverBankMeters']) * cfg['riverBankSlope']
                          + np.maximum(out_ - cfg['riverBankMeters'], 0) * cfg['talusSlope'])
        ok = (d < half + clear + cfg['riverBankMeters'] + back) & ~sea[cy, cx] & ~has_water[cy, cx]
        height[cy[ok], cx[ok]] = np.minimum(height[cy[ok], cx[ok]], target[ok])
        in_river = np.zeros((H, W), bool)
        in_river[cy[d < half], cx[d < half]] = True
        wet_ch = d < half + clear   # (the water's surface over the channel, for the lakes below)
        river_top = (cy[wet_ch], cx[wet_ch], surf[wet_ch])

    if oxbows:
        print(f'oxbow lakes: {meander.carve_oxbows(height, water, has_water, sea, oxbows, step, cfg["meander"])} carved')

    # Lakes on the ground as it finally lies (hydro.settle_levels). Each lake's
    # extent was taken from the ground right after the evolution; since then the
    # coast was shaped, beaches laid and channels cut through rims, and water
    # can't stand higher than its rim: each lake falls to the spill level of its
    # hollow and covers the ground below that level. Over a channel the rim is
    # the river's water surface, and the sea's is 0 m.
    if real.any():
        top = np.where(sea, 0.0, height)
        if river_courses:
            ry, rx, rs = river_top
            top[ry, rx] = np.maximum(top[ry, rx], rs)
        before = real.sum()
        ll, surf_of = hydro.settle_levels(top, sea, np.where(real, ll, 0), surf_of)
        water = np.where(real, 0.0, water); has_water &= ~real
        real = ll > 0
        water = np.where(real, surf_of[ll], water).astype(np.float32); has_water |= real
        print(f'lakes on the final ground: {before * step * step / 1e6:.2f} -> {real.sum() * step * step / 1e6:.2f} km2, '
              f'{np.isfinite(surf_of[1:]).sum()} lakes')
    lake_info = [describe_lake(ll == i, float(surf_of[i])) for i in range(1, len(surf_of))
                 if np.isfinite(surf_of[i]) and (ll == i).any()]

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
    Image.fromarray(np.round(np.clip(hardness, 0, 1) * 255).astype(np.uint8)).save(os.path.join(args.out, 'hardness.png'))
    json.dump(rivers_out, open(os.path.join(args.out, 'rivers.json'), 'w'), separators=(',', ':'))
    f32 = lambda a: np.asarray(a, np.float32)
    # rain on the land as it ended up (relative, land mean 1; the evolution
    # used the same model on the land as it grew), for what grows
    rain_now = erode.rainfall(np.where(sea_e, 0.0, he), sea_e, ecell, cfg)
    rain_f = np.maximum(nd.zoom(rain_now, (H / Ey, W / Ex), order=1)[:H, :W], 0)
    np.savez(os.path.join(args.out, 'sediment.npz'), fines=f32(ev['seaFines']), coarse=f32(ev['seaCoarse']),
             cellMeters=ecell)
    lime_f = np.maximum(full(ev['lime']), 0) if 'lime' in ev else np.zeros_like(height)
    age_f = full(ev['surfaceAge']) if 'surfaceAge' in ev else np.zeros_like(height)
    cshare_f = np.clip(full(ev['carbonateShare']), 0, 1) if 'carbonateShare' in ev else np.zeros_like(height)
    if 'stack' in ev:
        st_f = ev['stack'].resize((H, W), lambda x, sh: full(x))
        stack_kw = dict(stackMat=st_f.mat, stackThk=st_f.thk.astype(np.float16))
    else:
        stack_kw = {}
    np.savez(os.path.join(args.out, 'volume.npz'), height=f32(height), soil=f32(soil), coarse=f32(coarse), saprolite=f32(saprolite), alluvium=f32(alluvium), sand=f32(sand), rain=f32(rain_f), uplift=f32(up_f), pile=f32(pile_f),
             lime=f32(lime_f), surfaceAge=f32(age_f), carbonateShare=f32(cshare_f), **stack_kw,
             roof=f32(roof_f), water=f32(np.where(has_water, water, np.nan)), sea=sea)
    meta = {
        'samples': [W, H], 'metersPerSample': step,
        'sizeMeters': [W * step, H * step],
        'minHeight': lo, 'maxHeight': hi,
        'biomes': biomes, 'biomeSea': 255,
        'lakes': lake_info,
        # spawn: the lookout of the lake nearest spawnNear (island.json)
        'spawn': min(lake_info, key=lambda l: np.hypot(l['lookAt'][0] - cfg['spawnNear'][0],
                                                      l['lookAt'][1] - cfg['spawnNear'][1])) if lake_info else no_lake_spawn(height, step, cfg),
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
    # the water table under it (groundwater.py: groundwater.npz)
    import groundwater
    groundwater.run(args.out, cfg)


if __name__ == '__main__':
    main()
