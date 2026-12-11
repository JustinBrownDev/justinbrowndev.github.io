"""Checks and metrics for a baked island (reads tools/island/out, writes nothing
the runtime uses). Fast: run it after every bake.

  python tools/island/check.py [--out DIR]

Prints, and writes to <out>/metrics.json (and appends to <out>/metrics-history.jsonl):

  shape    land area, highest point, hypsometry.
  drama    by height band: area, slope p50/p90, share steeper than 30 and 45
           degrees, local relief (highest minus lowest within reliefMeters).
  lowland  how flat the low ground is (share under flatSlope).
  loose    the loose material over the rock: depth percentiles, area deeper
           than looseDeepMeters, bare share, median depth on noses vs in
           hollows, how much of it is coarse (blocks and gravel) on steep vs
           flat ground, the sediment delivered to the sea and lakes, and
           the saprolite (rotted rock) under it: gentle low ground vs steep.
  spine    the saddle between each pair of consecutive spine landmarks: the
           highest level at which you can still walk from one to the next
           without going lower (a minimax path).
  rivers   invariants: water surface never rises downstream, width never
           shrinks downstream, every river ends in the sea, a lake, or another
           river; a lake a river flows into has a river flowing out.
  relief.png  hillshaded height map with contours, rivers and the spine landmarks.
  lakes.png   every lake close up (hillshade, contours, water, rivers).
  build    hashes of the inputs (settings, drawing, bake code) and the outputs,
           so a re-bake with the same inputs must give the same outputs.

Invariant failures are listed under 'failures' and give a non-zero exit code.
Settings: island.json 'checks' (spine landmarks: the bake's 'spine').
"""
import argparse, glob, hashlib, json, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))


def sha(paths, extra=b''):
    """One hash of files' contents. An .npz counts by its arrays (names, dtypes,
    shapes, bytes), not its zip bytes, which carry the time it was written."""
    h = hashlib.sha256(extra)
    for p in paths:
        h.update(os.path.basename(p).encode())
        if p.endswith('.npz'):
            with np.load(p, allow_pickle=False) as d:
                for k in sorted(d.files):
                    a = d[k]
                    h.update(f'{k}|{a.dtype}|{a.shape}'.encode())
                    h.update(np.ascontiguousarray(a).tobytes())
        else:
            h.update(open(p, 'rb').read())
    return h.hexdigest()[:16]


def load16(path, lo, hi):
    return lo + np.asarray(Image.open(path)).astype(np.float64) / 65535 * (hi - lo)


def pct(a, q):
    return [round(float(x), 3) for x in np.percentile(a, q)] if a.size else None


def saddle(h, land, a, b):
    """Highest level L such that a and b are connected through land >= L."""
    lo, hi = float(h[land].min()), float(min(h[a], h[b]))
    for _ in range(24):
        mid = (lo + hi) / 2
        lab, _ = nd.label(land & (h >= mid))
        if lab[a] and lab[a] == lab[b]:
            lo = mid
        else:
            hi = mid
    return lo


def relief_map(h, step, ck, spine_pts, rivers, path):
    """Hypsometric tint + hillshade + contours (every reliefContourMeters), rivers
    in blue, spine landmarks as white squares. For judging landforms by eye."""
    f = max(1, int(round(ck['reliefMapMeters'] / step)))
    g = h[::f, ::f]
    c = step * f
    gy, gx = np.gradient(g, c)
    n = np.dstack([-gx, -gy, np.ones_like(g)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    light = np.array([-1, -1, 1.5]); light /= np.linalg.norm(light)
    shade = np.clip(n @ light, 0, 1) * 0.7 + 0.3
    stops = [(-80, (30, 70, 140)), (0, (60, 140, 200)), (0.1, (80, 140, 70)), (150, (130, 170, 90)),
             (400, (200, 190, 120)), (800, (170, 120, 80)), (1400, (150, 150, 150)), (2100, (255, 255, 255))]
    xs = [a for a, _ in stops]
    rgb = np.stack([np.interp(g, xs, [col[i] for _, col in stops]) for i in range(3)], -1) * shade[..., None]
    k = np.floor(g / ck['reliefContourMeters'])
    rgb[((k != np.roll(k, 1, 0)) | (k != np.roll(k, 1, 1))) & (g > 0)] *= 0.55
    for rv in rivers:
        p = np.array(rv)
        rgb[np.clip((p[:, 1] / c).astype(int), 0, g.shape[0] - 1), np.clip((p[:, 0] / c).astype(int), 0, g.shape[1] - 1)] = (40, 90, 230)
    for y, x in spine_pts:
        rgb[max(0, y // f - 3):y // f + 4, max(0, x // f - 3):x // f + 4] = 255
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).save(path)


def lake_sheet(h, water, step, ck, lakes, rivers, path):
    """Every lake close up, side by side: hillshade, contours every
    lakeSheetContourMeters, water blue, rivers cyan."""
    r = int(ck['lakeSheetMeters'] / 2 / step)
    tiles = []
    for lk in lakes:
        cx, cy = int(lk['lookAt'][0] / step), int(lk['lookAt'][1] / step)
        y0, x0 = max(0, cy - r), max(0, cx - r)
        sub = np.pad(h[y0:cy + r, x0:cx + r], ((0, 2 * r - min(2 * r, h.shape[0] - y0)), (0, 2 * r - min(2 * r, h.shape[1] - x0))), mode='edge')
        wat = np.pad(water[y0:cy + r, x0:cx + r], ((0, 2 * r - min(2 * r, h.shape[0] - y0)), (0, 2 * r - min(2 * r, h.shape[1] - x0))))
        gy, gx = np.gradient(sub, step)
        n = np.dstack([-gx, -gy, np.ones_like(sub)])
        n /= np.linalg.norm(n, axis=2, keepdims=True)
        light = np.array([-1, -1, 1.5]); light /= np.linalg.norm(light)
        img = np.repeat((np.clip(n @ light, 0, 1) * 200 + 30)[..., None], 3, -1)
        k = np.floor(sub / ck['lakeSheetContourMeters'])
        img[(k != np.roll(k, 1, 0)) | (k != np.roll(k, 1, 1))] = (190, 70, 60)
        img[wat] = (60, 120, 220)
        for rv in rivers:
            p = np.array(rv)
            yy, xx = (p[:, 1] / step).astype(int) - y0, (p[:, 0] / step).astype(int) - x0
            ok = (yy >= 0) & (yy < 2 * r) & (xx >= 0) & (xx < 2 * r)
            img[yy[ok], xx[ok]] = (0, 210, 255)
        img[:2], img[:, :2] = 255, 255
        tiles.append(img)
    if tiles:
        cols = 4
        while len(tiles) % cols:
            tiles.append(np.full_like(tiles[0], 255))
        rows = [np.concatenate(tiles[i:i + cols], 1) for i in range(0, len(tiles), cols)]
        Image.fromarray(np.concatenate(rows, 0).astype(np.uint8)).save(path)


def geology_agrees(geo):
    """The rock one point at a time (geology.hardness_at, compiled, which
    the 3D volume is built from) must match the array version
    (erode.hardness) at fixed sample points. Returns the largest difference."""
    import erode, geology
    k = np.arange(4000, dtype=np.float64)
    b, x, z = np.mod(k * 7.31, 3000) - 200, np.mod(k * 913.7, 61000), np.mod(k * 1571.3, 47000)
    roof = np.mod(k * 31.1, 2000) - 1000
    fr = erode.rock_frame(x, z, geo)
    ref = erode.hardness(b, x, z, roof, fr, geo)
    P = geology.rock_params(geo)
    pt = np.array([geology.hardness_at(b[i], b[i], x[i], z[i], fr[0][i], fr[1][i], fr[2][i], fr[3][i], fr[4][i], roof[i], P)
                   for i in range(len(k))])
    return float(np.abs(pt - ref).max())


def surface_metrics(out, step, h, soil, water, lake, land, ck, wind_from):
    """The volume's surface and ground (ground.bin, ground-state.npz): what
    the 2026-12-02 audit measured, so each roadmap step is judged by numbers.
      bareBySlope       area share of bare rock (ground-state rock > 0.5) per
                        surface slope band (degrees)
      meshMinus2D       the mesh's top minus the 2D height, median and p10,
                        per 2D loose-depth band (m): the volume and the 2D bake
                        agreeing, whatever the soil
      planarShare       share of planarMeters windows on steep ground (mean
                        slope over 20 deg) whose height is within
                        planarResidual (of their relief) of one plane
      channelsPerKm2    km of channel (draining over channelKm2) per km2, by
                        height band, on the mesh's top: gullies on the faces
      flatLakes         lakes over 0.5 km2: area, median depth, median slope of
                        the ground around them
      shore             the land within 150 m of the sea, windward vs lee:
                        median loose depth, coarse share, bare share
    Returns the dict, or None without a volume."""
    import surface, hydro
    gpath, spath = os.path.join(out, 'ground.bin'), os.path.join(out, 'ground-state.npz')
    if not (os.path.exists(gpath) and os.path.exists(spath)):
        return None
    meshes, _ = surface.load_ground(gpath)
    try:
        state = surface.load_ground_state(spath, meshes)
    except ValueError as e:
        print('surface metrics skipped:', e)
        return None
    S = {}
    # bare by slope (area-weighted per vertex)
    bands = ck['surfaceSlopeBands']
    acc = np.zeros((len(bands) - 1, 2))
    for m, g in zip(meshes, state):
        p, t = m['pos'].astype(np.float64), m['tri']
        n = surface.vertex_normals(m['pos'], t)
        fa = 0.5 * np.linalg.norm(np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]), axis=1)
        a = np.zeros(len(p))
        for k in range(3):
            a += np.bincount(t[:, k], fa / 3, len(p))
        deg = np.degrees(np.arccos(np.clip(n[:, 1], -1, 1)))
        a *= p[:, 1] > 1
        b = np.digitize(deg, bands) - 1
        ok = (b >= 0) & (b < len(bands) - 1)
        np.add.at(acc[:, 0], b[ok], a[ok])
        np.add.at(acc[:, 1], b[ok], (a * (g['rock'] > 0.5))[ok])
    S['bareBySlope'] = {f'{bands[i]}-{bands[i + 1]}': round(float(acc[i, 1] / max(acc[i, 0], 1e-9)), 3) for i in range(len(bands) - 1)}
    # the mesh's top against the 2D height
    top = surface.raster_top(meshes, h.shape, step)
    d = top - h
    sb = ck['meshSoilBands']
    S['meshMinus2D'] = {}
    for a0, a1 in zip(sb[:-1], sb[1:]):
        m = land & (soil >= a0) & (soil < a1)
        if m.any():
            S['meshMinus2D'][f'{a0}-{a1}'] = [round(float(np.median(d[m])), 2), round(float(np.percentile(d[m], 10)), 2)]
    # near-planar windows on steep ground (the mesh's top)
    w = max(3, int(round(ck['planarMeters'] / step)))
    gy, gx = np.gradient(top, step)
    deg = np.degrees(np.arctan(np.hypot(gx, gy)))
    yy, xx = np.mgrid[0:w, 0:w]
    A = np.c_[xx.ravel(), yy.ravel(), np.ones(w * w)]
    Pinv = np.linalg.pinv(A)
    res = []
    for i in range(0, h.shape[0] - w, w):
        for j in range(0, h.shape[1] - w, w):
            if land[i:i + w, j:j + w].mean() < 0.98 or deg[i:i + w, j:j + w].mean() < 20:
                continue
            blk = top[i:i + w, j:j + w].ravel()
            r = blk - A @ (Pinv @ blk)
            res.append(r.std() / max(blk.max() - blk.min(), 1e-6))
    S['planarShare'] = round(float(np.mean(np.array(res) < ck['planarResidual'])), 3) if res else None
    S['planarWindows'] = len(res)
    # channels by height band on the mesh's top
    outlet = ~land & ~lake
    f, order = hydro.route(np.where(outlet, np.minimum(top, 0), top), outlet)
    recv, _ = hydro.receivers(f, outlet)
    area = hydro.accumulate(order, recv, np.full(h.size, step * step / 1e6)).reshape(h.shape)
    chan = land & (area >= ck['channelKm2'])
    hb = ck['heightBands']
    S['channelsPerKm2'] = {}
    for b0, b1 in zip(hb[:-1], hb[1:]):
        m = land & (top >= b0) & (top < b1)
        if m.sum() * step * step / 1e6 > 1:
            S['channelsPerKm2'][f'{b0}-{b1}'] = round(float((chan & m).sum() * step / 1000 / (m.sum() * step * step / 1e6)), 2)
    # lakes in flat basins
    lab, n = nd.label(lake)
    S['flatLakes'] = []
    if n:
        sizes = nd.sum(lake, lab, range(1, n + 1)) * step * step / 1e6
        for k in np.nonzero(sizes > 0.5)[0]:
            mk = lab == k + 1
            ring = nd.binary_dilation(mk, iterations=int(600 / step)) & ~mk & land
            S['flatLakes'].append({'km2': round(float(sizes[k]), 2), 'depthP50': round(float(np.median((water - top)[mk])), 1),
                                   'groundSlopeDeg': round(float(np.median(deg[ring])), 1) if ring.any() else None})
    # the shore, windward vs lee
    _, A2 = surface.raster_top_values(meshes, [np.c_[g['loose'], g['coarse'], g['rock']] for g in state], h.shape, step)
    sea = ~land & ~lake & (h <= 0)
    dist = nd.distance_transform_edt(~sea) * step
    band = land & (dist < 150)
    dy, dx = np.gradient(nd.distance_transform_edt(~sea))
    to = np.radians(wind_from + 180)
    vy, vx = -np.cos(to), np.sin(to)            # (rows run south, columns east)
    seaward = -(dy * vy + dx * vx)               # > 0: the sea lies upwind (windward coast)
    S['shore'] = {}
    for nm, m in (('windward', band & (seaward > 0.3)), ('lee', band & (seaward < -0.3))):
        if m.any():
            L_ = np.maximum(A2[..., 0][m], 0)
            S['shore'][nm] = {'looseP50': round(float(np.median(L_)), 2),
                              'coarseShare': round(float(np.median(A2[..., 1][m] / np.maximum(L_, 1e-3))), 3),
                              'bare': round(float((A2[..., 2][m] > 0.5).mean()), 3)}
    return S


def timeline_metrics(out, step, h, land, used, fail):
    """The timeline's pieces (timeline.py): the layers the run laid on the
    rock, the surface's age north to south, where the beach sand came from,
    and the waves' work at the run's waterlines (by height today)."""
    vp = os.path.join(out, 'volume.npz')
    if not os.path.exists(vp):
        return None
    d = np.load(vp)
    M = {}
    a_km2 = step * step / 1e6
    if 'stackMat' in d:
        import timeline
        mats, thk = d['stackMat'], d['stackThk'].astype(np.float32)
        sea = h <= 0
        M['layers'] = {}
        for n in timeline.MATERIALS[1:]:
            t = np.where(mats == timeline.MID[n], thk, 0).sum(axis=0)
            M['layers'][n] = {'km3': round(float(t.sum() * step * step / 1e9), 4),
                              'landKm2': round(float(((t > 0.5) & land).sum() * a_km2), 2),
                              'seaKm2': round(float(((t > 0.5) & sea).sum() * a_km2), 2)}
    if 'surfaceAge' in d and (used.get('volcanism') or {}).get('enabled'):
        age = d['surfaceAge']
        rows = np.nonzero(land.any(axis=1))[0]
        if len(rows):
            r0, r1 = rows.min(), rows.max()
            third = (r1 - r0) // 3
            north = land.copy(); north[r0 + third:] = False
            south = land.copy(); south[:r1 - third] = False
            an, as_ = float(np.mean(age[north])), float(np.mean(age[south]))
            M['surfaceAge'] = {'northMean': round(an, 1), 'southMean': round(as_, 1),
                               'p10p50p90': [round(float(x), 1) for x in np.percentile(age[land], [10, 50, 90])]}
            if not an > as_:
                fail(f'volcanism moving south, but the north ({an:.0f} steps) is not older than the south ({as_:.0f})')
    if 'carbonateShare' in d:
        cs = d['carbonateShare']
        shore = land & nd.binary_dilation(h <= 0)
        if shore.any():
            M['beachCarbonate'] = {'p50p90': [round(float(x), 2) for x in np.percentile(cs[shore], [50, 90])],
                                   'whiteShoreShare': round(float((cs[shore] > 0.5).mean()), 3)}
    hp = os.path.join(out, 'history.npz')
    if os.path.exists(hp):
        hs = np.load(hp)
        if len(hs['work']):
            up = d['uplift']
            H, W = up.shape
            r = np.clip(np.round(hs['z'] / step).astype(np.int64), 0, H - 1)
            c = np.clip(np.round(hs['x'] / step).astype(np.int64), 0, W - 1)
            y = hs['level'] + up[r, c]
            w = hs['work']
            tot = float(w.sum())
            M['history'] = {'records': int(len(w)), 'work': round(tot, 1),
                            'workShareByHeightToday': {k: round(float(w[m].sum() / tot), 3) for k, m in (
                                ('below-20', y < -20), ('-20..-5', (y >= -20) & (y < -5)), ('-5..5', (y >= -5) & (y < 5)),
                                ('5..20', (y >= 5) & (y < 20)), ('above20', y >= 20))}}
    return M


def main():
    import procutil
    procutil.background()   # below-normal priority, line-buffered logs
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(HERE, 'out'))
    args = ap.parse_args()
    cfg = json.load(open(os.path.join(HERE, 'island.json')))
    ck = cfg['checks']
    used = os.path.join(args.out, 'settings.json')  # what the bake actually used (overrides, --quick)
    used = json.load(open(used)) if os.path.exists(used) else cfg
    meta = json.load(open(os.path.join(args.out, 'island.meta.json')))
    step = meta['metersPerSample']
    lo, hi = meta['minHeight'], meta['maxHeight']
    h = load16(os.path.join(args.out, 'height.png'), lo, hi)
    wq = np.asarray(Image.open(os.path.join(args.out, 'water.png')))
    water = np.where(wq > 0, load16(os.path.join(args.out, 'water.png'), lo, hi), np.nan)
    lake = (wq > 0) & (water > h)
    land = (h > 0) & ~lake
    rivers = json.load(open(os.path.join(args.out, 'rivers.json')))
    M = {'failures': []}
    fail = M['failures'].append

    # ---- the volume's rock matches the 2D bake's ----
    gd = geology_agrees(used['geology'])
    M['geologyMaxDiff'] = gd
    print(f'geology point vs array: max difference {gd:.2e}')
    if gd > 1e-9:
        fail(f'geology.hardness_at disagrees with erode.hardness by {gd:.2e}')

    # ---- shape ----
    cell_km2 = step * step / 1e6
    M['shape'] = {
        'landKm2': round(float(land.sum() * cell_km2), 1),
        'maxHeight': round(float(h.max()), 1),
        'heightP50P90P99': pct(h[land], [50, 90, 99]),
    }

    # ---- drama: slope and local relief by height band ----
    gy, gx = np.gradient(h, step)
    slope = np.hypot(gx, gy)
    r = max(1, int(round(ck['reliefMeters'] / step)))
    relief = nd.maximum_filter(h, 2 * r + 1) - nd.minimum_filter(h, 2 * r + 1)
    bands = ck['heightBands']
    M['drama'] = []
    for b0, b1 in zip(bands[:-1], bands[1:]):
        m = land & (h >= b0) & (h < b1)
        if not m.any():
            continue
        s = slope[m]
        M['drama'].append({
            'band': [b0, b1], 'km2': round(float(m.sum() * cell_km2), 1),
            'slopeP50P90': pct(s, [50, 90]),
            'over30deg': round(float((s > np.tan(np.radians(30))).mean()), 4),
            'over45deg': round(float((s > np.tan(np.radians(45))).mean()), 4),
            'reliefP50P90': pct(relief[m], [50, 90]),
        })

    # ---- loose material: how deep, how coarse, where; what reached the sea ----
    vol = np.load(os.path.join(args.out, 'volume.npz'))
    soil = vol['soil'].astype(np.float64)
    coarse = vol['coarse'].astype(np.float64) if 'coarse' in vol else np.zeros_like(soil)
    curv = nd.laplace(nd.gaussian_filter(h, 2))
    hill = land & (slope > 0.15) & (h > 150)
    lo_c, hi_c = (np.percentile(curv[hill], [20, 80]) if hill.any() else (0, 0))
    covered = land & (soil > ck['looseBareMeters'])
    share = coarse / np.maximum(soil, 1e-9)
    M['loose'] = {
        'depthP50P90P99Max': pct(soil[land], [50, 90, 99, 100]),
        'deepKm2': {str(d): round(float((land & (soil > d)).sum() * cell_km2), 1) for d in ck['looseDeepMeters']},
        'bareShare': round(float((soil[land] <= ck['looseBareMeters']).mean()), 3),
        'noseHollowMedian': [round(float(np.median(soil[hill & (curv < lo_c)])), 2) if hill.any() else None,
                             round(float(np.median(soil[hill & (curv > hi_c)])), 2) if hill.any() else None],
        'coarseShareP50P90': pct(share[covered], [50, 90]),
        'coarseShareSteepFlat': [round(float(np.median(share[covered & (slope > 0.6)])), 3) if (covered & (slope > 0.6)).any() else None,
                                 round(float(np.median(share[covered & (slope < ck['flatSlope'])])), 3) if (covered & (slope < ck['flatSlope'])).any() else None],
    }
    if 'saprolite' in vol:
        sap = vol['saprolite'].astype(np.float64)
        wet_low = land & (h < 300) & (slope < 0.15)
        steep = land & (slope > 0.6)
        M['loose']['saproliteP50P90Max'] = pct(sap[land], [50, 90, 100])
        M['loose']['saproliteGentleLowSteep'] = [round(float(np.median(sap[wet_low])), 2) if wet_low.any() else None,
                                                 round(float(np.median(sap[steep])), 2) if steep.any() else None]
    sed_path = os.path.join(args.out, 'sediment.npz')
    if os.path.exists(sed_path):
        sd = np.load(sed_path)
        c2 = float(sd['cellMeters']) ** 2
        M['loose']['toSeaKm3'] = [round(float(sd['fines'].sum() * c2 / 1e9), 3), round(float(sd['coarse'].sum() * c2 / 1e9), 3)]

    # ---- drawn intent: how high each drawn biome ended up, vs its top ----
    bio = np.asarray(Image.open(os.path.join(args.out, 'biomeA.png')))
    M['biomes'] = []
    for i, n in enumerate(meta['biomes']):
        m = land & (bio == i)
        if m.any():
            M['biomes'].append({'biome': n, 'top': cfg['biomes'][n]['top'], 'km2': round(float(m.sum() * cell_km2), 1),
                                'heightP50P90Max': pct(h[m], [50, 90, 100])})

    # ---- lowland flatness ----
    low = land & (h < ck['lowlandBelow'])
    M['lowland'] = {
        'km2': round(float(low.sum() * cell_km2), 1),
        'flatShare': round(float((slope[low] < ck['flatSlope']).mean()), 4) if low.any() else None,
        'slopeP50P90': pct(slope[low], [50, 90]),
    }

    # ---- spine: saddles between consecutive landmarks ----
    sp = used.get('spine', cfg['spine'])  # the landmarks the bake used
    snap = int(round(sp['snapMeters'] / step))
    pts = []
    for x, z in sp['landmarks']:
        cy, cx = int(round(z / step)), int(round(x / step))
        y0, x0 = max(0, cy - snap), max(0, cx - snap)
        win = np.where(land[y0:cy + snap + 1, x0:cx + snap + 1], h[y0:cy + snap + 1, x0:cx + snap + 1], -np.inf)
        j = np.unravel_index(win.argmax(), win.shape)
        pts.append((y0 + j[0], x0 + j[1]))
    M['spine'] = []
    for a, b in zip(pts[:-1], pts[1:]):
        level = saddle(h, land, a, b)
        M['spine'].append({
            'from': [round(a[1] * step), round(a[0] * step), round(float(h[a]))],
            'to': [round(b[1] * step), round(b[0] * step), round(float(h[b]))],
            'saddle': round(level, 1),
            'saddleShareOfLowerPeak': round(level / float(min(h[a], h[b])), 3),
        })

    # ---- rivers ----
    tol = ck['riverRiseTolerance']
    ends = {'sea': 0, 'lake': 0, 'river': 0, 'other': 0}
    rises = narrows = 0
    total_km = 0.0
    lab, nlakes = nd.label(lake)
    # slivers at the water's edge aren't lakes
    small = np.bincount(lab.ravel()) < ck['lakeMinCells']
    small[0] = False
    lake = lake & ~small[lab]
    # one lake = one water surface: pieces at the same level that ground
    # pokes through between (a few cells apart) are the same lake
    lab, nlakes = nd.label(lake)
    joined, _ = nd.label(nd.binary_dilation(lake, iterations=2))
    lvl = np.round(np.nan_to_num(water) / 0.5)
    key = np.where(lake, joined.astype(np.int64) * 100000 + lvl.astype(np.int64), -1)
    _, inv = np.unique(key, return_inverse=True)
    lab = np.where(lake, inv.reshape(lake.shape), 0)
    _, lab = np.unique(lab, return_inverse=True); lab = lab.reshape(lake.shape); nlakes = int(lab.max())
    touch = max(1, int(round(ck['lakeTouchMeters'] / step)))
    # each spot near water belongs to the nearest lake (not the highest label)
    dist, (ny, nx) = nd.distance_transform_edt(~lake, return_indices=True)
    lake_near = dist <= touch
    lab_near = np.where(lake_near, lab[ny, nx], 0)
    river_cells = set()
    for rv in rivers:
        for x, z, s, w in rv[:-1]:
            river_cells.add((int(round(z / step)), int(round(x / step))))
    outlet = np.zeros(nlakes + 1, bool)
    inflow = np.zeros(nlakes + 1, bool)
    bad = []
    for k, rv in enumerate(rivers):
        p = np.array(rv)
        total_km += float(np.hypot(*np.diff(p[:, :2], axis=0).T).sum()) / 1000
        if (np.diff(p[:, 2]) > tol).any():
            rises += 1; bad.append(k)
        if (np.diff(p[:, 3]) < -1e-6).any():
            narrows += 1
        ey, ex = int(round(p[-1, 1] / step)), int(round(p[-1, 0] / step))
        ey, ex = min(max(ey, 0), h.shape[0] - 1), min(max(ex, 0), h.shape[1] - 1)
        if h[ey, ex] <= 0.5:
            ends['sea'] += 1
        elif lake_near[ey, ex]:
            ends['lake'] += 1
            inflow[lab_near[ey, ex]] = True
        elif any((ey + dy, ex + dx) in river_cells for dy in (-2, -1, 0, 1, 2) for dx in (-2, -1, 0, 1, 2)):
            ends['river'] += 1
        else:
            ends['other'] += 1
        sy, sx = int(round(p[0, 1] / step)), int(round(p[0, 0] / step))
        if 0 <= sy < h.shape[0] and 0 <= sx < h.shape[1] and lab_near[sy, sx]:
            outlet[lab_near[sy, sx]] = True
    # A lake a river flows into must have a river flowing out. (A lake whose
    # catchment is below the river threshold drains by a creek too small to draw.)
    no_outlet = [i for i in range(1, nlakes + 1) if inflow[i] and not outlet[i]]
    quiet = [i for i in range(1, nlakes + 1) if not inflow[i] and not outlet[i]]
    M['rivers'] = {
        'count': len(rivers), 'lengthKm': round(total_km, 1),
        'ends': ends, 'surfaceRises': rises, 'widthNarrows': narrows,
        'lakes': int(nlakes), 'lakesWithoutOutlet': len(no_outlet), 'lakesWithoutRivers': len(quiet),
    }
    if rises:
        fail(f'{rises} rivers have a surface that rises downstream (first: #{bad[0]})')
    if narrows:
        fail(f'{narrows} rivers narrow downstream')
    if ends['other']:
        fail(f"{ends['other']} rivers end on dry land")
    if no_outlet:
        at = [tuple(int(v * step) for v in np.argwhere(lab == i).mean(0)[::-1]) for i in no_outlet]
        fail(f'{len(no_outlet)} lakes are fed by a river but have no outlet river (x, z: {at})')

    relief_map(h, step, ck, pts, rivers, os.path.join(args.out, 'relief.png'))
    lake_sheet(h, wq > 0, step, ck, meta['lakes'], rivers, os.path.join(args.out, 'lakes.png'))

    # ---- the volume's surface and ground (when baked) ----
    sm = surface_metrics(args.out, step, h, soil, water, lake, land, ck, used['windFromDegrees'])
    if sm is not None:
        M['surface'] = sm

    # ---- the timeline: layers, surface age, beach sand, the run's waterlines ----
    tm = timeline_metrics(args.out, step, h, land, used, fail)
    if tm:
        M['timeline'] = tm
        print('timeline:', json.dumps(tm)[:1500])

    # ---- build identity ----
    # bake settings only: the 'checks' block doesn't change the island
    bake_cfg = json.dumps({k: v for k, v in used.items() if k != 'checks'}, sort_keys=True).encode()
    # (the code and data every pass reads: the bake's modules, the ecology's types, the flora corpus)
    inputs = ([os.path.join(HERE, cfg['drawing'])] if cfg.get('drawing') else []) + [os.path.join(HERE, 'ecology.json')] + \
        sorted(p for p in glob.glob(os.path.join(HERE, '*.py')) if not p.endswith('check.py')) + \
        sorted(p for p in glob.glob(os.path.join(HERE, 'flora', '**', '*'), recursive=True)
               if os.path.isfile(p) and p.endswith(('.json', '.mjs', '.js', '.py')))
    # every pass's outputs (2D, volume, ecology: in out/ecology when promoted, beside the bake in an experiment)
    names = ('height.png', 'water.png', 'soil.png', 'moisture.png', 'biomeA.png', 'rivers.json', 'volume.npz',
             'evolution.npz', 'history.npz', 'groundwater.npz', 'ground-state.npz', 'ground.bin')
    eco_dir = os.path.join(args.out, 'ecology') if os.path.isdir(os.path.join(args.out, 'ecology')) else args.out
    outputs = [os.path.join(args.out, n) for n in names] + [os.path.join(eco_dir, n) for n in ('ecology.npz', 'light.npz', 'surface.bin')]
    outputs = [p for p in outputs if os.path.exists(p)]   # (quick bakes have no volume or ecology)
    M['build'] = {'inputs': sha(inputs, bake_cfg), 'outputs': sha(outputs)}

    # ---- compare with the last run, report ----
    hist_path = os.path.join(args.out, 'metrics-history.jsonl')
    prev = None
    if os.path.exists(hist_path):
        lines = open(hist_path).read().strip().splitlines()
        prev = json.loads(lines[-1]) if lines else None
    if prev and prev['build']['inputs'] == M['build']['inputs'] and prev['build']['outputs'] != M['build']['outputs']:
        fail('same inputs as the last checked bake but different outputs: the bake is not deterministic')
    if not (prev and prev['build'] == M['build']):
        open(hist_path, 'a').write(json.dumps(M) + '\n')
    json.dump(M, open(os.path.join(args.out, 'metrics.json'), 'w'), indent=1)

    print(f"land {M['shape']['landKm2']} km2, top {M['shape']['maxHeight']} m, height p50/90/99 {M['shape']['heightP50P90P99']}")
    print('band (m)        km2   slope p50/p90   >30deg  >45deg   relief p50/p90 (m)')
    for d in M['drama']:
        print(f"{d['band'][0]:>5}-{d['band'][1]:<6} {d['km2']:>7}   {d['slopeP50P90'][0]:.2f}/{d['slopeP50P90'][1]:.2f}"
              f"     {d['over30deg']*100:5.1f}%  {d['over45deg']*100:5.1f}%   {d['reliefP50P90'][0]:.0f}/{d['reliefP50P90'][1]:.0f}")
    print('drawn biome      top    km2   height p50/p90/max')
    for b in M['biomes']:
        print(f"{b['biome']:<12} {b['top']:>6} {b['km2']:>7}   {b['heightP50P90Max'][0]:.0f}/{b['heightP50P90Max'][1]:.0f}/{b['heightP50P90Max'][2]:.0f}")
    lo_ = M['loose']
    print(f"loose material p50/p90/p99/max {lo_['depthP50P90P99Max']} m, deeper than {list(lo_['deepKm2'])} m: "
          f"{list(lo_['deepKm2'].values())} km2, bare {lo_['bareShare']*100:.0f}%, nose/hollow median {lo_['noseHollowMedian']} m")
    print(f"  coarse share p50/p90 {lo_['coarseShareP50P90']}, steep/flat median {lo_['coarseShareSteepFlat']}"
          + (f", to the sea and lakes: fines {lo_['toSeaKm3'][0]} km3, coarse {lo_['toSeaKm3'][1]} km3" if 'toSeaKm3' in lo_ else ''))
    if 'saproliteP50P90Max' in lo_:
        print(f"  saprolite p50/p90/max {lo_['saproliteP50P90Max']} m, median on gentle low ground / steep ground {lo_['saproliteGentleLowSteep']} m")
    lw = M['lowland']
    print(f"lowland <{ck['lowlandBelow']} m: {lw['km2']} km2, {lw['flatShare']*100:.0f}% flatter than {ck['flatSlope']}, slope p50/p90 {lw['slopeP50P90']}")
    for s in M['spine']:
        print(f"spine {s['from']} -> {s['to']}: saddle {s['saddle']} m ({s['saddleShareOfLowerPeak']*100:.0f}% of the lower peak)")
    rv = M['rivers']
    print(f"rivers {rv['count']} ({rv['lengthKm']} km), ends {rv['ends']}, lakes {rv['lakes']} ({rv['lakesWithoutOutlet']} fed without outlet, {rv['lakesWithoutRivers']} with no rivers)")
    print(f"build inputs {M['build']['inputs']} outputs {M['build']['outputs']}")
    if prev and prev['build'] != M['build']:
        print('vs previous: top {:+.0f} m, land {:+.1f} km2, rivers {:+d}'.format(
            M['shape']['maxHeight'] - prev['shape']['maxHeight'], M['shape']['landKm2'] - prev['shape']['landKm2'],
            M['rivers']['count'] - prev['rivers']['count']))
    if 'surface' in M:
        sf = M['surface']
        print('surface: bare by slope', sf['bareBySlope'])
        print('  mesh minus 2D by loose depth (median, p10)', sf['meshMinus2D'])
        print(f"  near-planar steep windows {sf['planarShare']} of {sf['planarWindows']}; channels km/km2 by height {sf['channelsPerKm2']}")
        print('  flat lakes', sf['flatLakes'])
        print('  shore', sf['shore'])
    for f in M['failures']:
        print('FAIL:', f)
    sys.exit(1 if M['failures'] else 0)


if __name__ == '__main__':
    main()
