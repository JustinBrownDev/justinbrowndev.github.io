"""Checks and metrics for a baked island (reads tools/island/out, writes nothing
the runtime uses). Fast: run it after every bake.

  python tools/island/check.py [--out DIR]

Prints, and writes to <out>/metrics.json (and appends to <out>/metrics-history.jsonl):

  shape    land area, highest point, hypsometry.
  drama    by height band: area, slope p50/p90, share steeper than 30 and 45
           degrees, local relief (highest minus lowest within reliefMeters).
  lowland  how flat the low ground is (share under flatSlope).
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
    h = hashlib.sha256(extra)
    for p in paths:
        h.update(os.path.basename(p).encode())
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
    """The browser's rock (home/geology.js) must match the bake's
    (geology.py): compare strata() at fixed sample points. Returns the
    largest difference, or None when node isn't available."""
    import subprocess
    import geology
    k = np.arange(4000, dtype=np.float64)
    pts = np.stack([np.mod(k * 7.31, 3000) - 200, np.mod(k * 913.7, 61000), np.mod(k * 1571.3, 47000)], 1)
    py = geology.strata(pts[:, 0], pts[:, 1], pts[:, 2], geo)
    mod = os.path.join(HERE, '..', '..', 'home', 'geology.js').replace(os.sep, '/')
    js = ("import { strata } from 'file:///" + mod + "';"
          "let s='';process.stdin.on('data',d=>s+=d).on('end',()=>{const {geo,pts}=JSON.parse(s);"
          "console.log(JSON.stringify(pts.map(p=>strata(p[0],p[1],p[2],geo))));});")
    try:
        r = subprocess.run(['node', '--input-type=module', '-e', js], capture_output=True, text=True,
                           input=json.dumps({'geo': geo, 'pts': pts.tolist()}), timeout=60)
    except FileNotFoundError:
        return None
    if r.returncode:
        raise RuntimeError(r.stderr)
    return float(np.abs(np.array(json.loads(r.stdout)) - py).max())


def main():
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

    # ---- the browser's rock matches the bake's ----
    gd = geology_agrees(used['geology'])
    M['geologyMaxDiff'] = gd
    print('geology browser vs bake: ' + ('node not found, not checked' if gd is None else f'max difference {gd:.2e}'))
    if gd is not None and gd > 1e-9:
        fail(f'home/geology.js disagrees with geology.py by {gd:.2e}')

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
    lab, nlakes = nd.label(lake)
    touch = max(1, int(round(ck['lakeTouchMeters'] / step)))
    lake_near = nd.binary_dilation(lake, iterations=touch)
    lab_near = nd.grey_dilation(lab, size=2 * touch + 1)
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
        fail(f'{len(no_outlet)} lakes are fed by a river but have no outlet river')

    relief_map(h, step, ck, pts, rivers, os.path.join(args.out, 'relief.png'))
    lake_sheet(h, wq > 0, step, ck, meta['lakes'], rivers, os.path.join(args.out, 'lakes.png'))

    # ---- build identity ----
    # bake settings only: the 'checks' block doesn't change the island
    bake_cfg = json.dumps({k: v for k, v in used.items() if k != 'checks'}, sort_keys=True).encode()
    inputs = [os.path.join(HERE, cfg['drawing'])] + \
        sorted(p for p in glob.glob(os.path.join(HERE, '*.py')) if not p.endswith('check.py'))
    outputs = [os.path.join(args.out, n) for n in ('height.png', 'water.png', 'soil.png', 'moisture.png',
                                                   'biomeA.png', 'rivers.json', 'outcrops.npz')]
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
    for f in M['failures']:
        print('FAIL:', f)
    sys.exit(1 if M['failures'] else 0)


if __name__ == '__main__':
    main()
