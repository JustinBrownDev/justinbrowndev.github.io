"""Bake the island's ecology: what grows where (model: ecology.py).

Input : tools/island/out/ (from bake-heightmap.py: volume.npz, settings.json,
        island.meta.json) + tools/island/ecology.json.
Output: tools/island/out/ecology/
  ecology.npz   per cell (the landform's grid, or --cell):
                  cover_<type>  uint8 0..255  cover of each plant type
                  <layer>_cover uint8, <layer>_height uint8 (0.25 m steps),
                  <layer>_dominant uint8 (index into `types`, 255 none)
                  field_<name>  float16  every climate / water / ground field
                  types, layers, cellMeters
  view.png      top-down: the ground, then ground layer, shrubs, trees by
                cover, in each type's colour, hillshaded (half resolution)
  fields.png    the climate, water and ground fields, one panel each
  covers.png    cover of every plant type, one panel each
  zonation.png  cover by altitude, wet side and dry side
  metrics.json  areas of every type, closed and open forest, by side

Usage: python tools/island/bake-ecology.py [--src DIR] [--cell M] [--set key.path=json ...]
  --cell 30 runs on a coarser grid (4x faster) for tuning.
"""
import argparse, json, os, struct, time
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd

import ecology
import surface

HERE = os.path.dirname(os.path.abspath(__file__))


def hex_rgb(s):
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


def set_path(cfg, path, value):
    keys = path.split('.')
    d = cfg
    for k in keys[:-1]:
        d = d[int(k)] if isinstance(d, list) else d[k]
    k = keys[-1]
    if isinstance(d, list):
        d[int(k)] = value
    else:
        d[k] = value


def ramp(t):
    stops = np.array([[20, 30, 70], [30, 110, 140], [120, 190, 90], [250, 230, 90]], np.float32)
    t = np.clip(t, 0, 1) * (len(stops) - 1)
    i = np.minimum(t.astype(int), len(stops) - 2)
    f = (t - i)[..., None]
    return stops[i] * (1 - f) + stops[i + 1] * f


def panel(a, land, label, f, lo=None, hi=None):
    a = a[::f, ::f].astype(np.float32)
    m = land[::f, ::f]
    vals = a[m] if m.any() else a.ravel()
    lo = np.percentile(vals, 1) if lo is None else lo
    hi = np.percentile(vals, 99) if hi is None else hi
    rgb = ramp((a - lo) / max(hi - lo, 1e-9))
    rgb[~m] = (12, 18, 30)
    im = Image.fromarray(rgb.astype(np.uint8))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, im.width, 14], fill=(0, 0, 0))
    d.text((3, 2), f'{label}  {lo:.3g}..{hi:.3g}', fill=(255, 255, 255))
    return im


def montage(ims, cols):
    w, h = ims[0].size
    rows = -(-len(ims) // cols)
    out = Image.new('RGB', (w * cols, h * rows), (0, 0, 0))
    for i, im in enumerate(ims):
        out.paste(im, ((i % cols) * w, (i // cols) * h))
    return out


def main():
    import procutil
    procutil.background()   # below-normal priority, line-buffered logs
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default=os.path.join(HERE, 'out'))
    ap.add_argument('--out', default=None)
    ap.add_argument('--cell', type=float, default=None)
    ap.add_argument('--set', action='append', default=[])
    args = ap.parse_args()
    out_dir = args.out or os.path.join(args.src, 'ecology')
    os.makedirs(out_dir, exist_ok=True)
    cfg = json.load(open(os.path.join(HERE, 'ecology.json')))
    for s in args.set:
        k, v = s.split('=', 1)
        set_path(cfg, k, json.loads(v))
    settings = json.load(open(os.path.join(args.src, 'settings.json')))
    meta = json.load(open(os.path.join(args.src, 'island.meta.json')))
    t0 = time.time()
    log = lambda m: print(f'[{time.time() - t0:6.1f}s] {m}', flush=True)

    z = np.load(os.path.join(args.src, 'volume.npz'))
    cell = float(meta['metersPerSample'])
    f = 1
    if args.cell and args.cell > cell:
        f = int(round(args.cell / cell))
    take = lambda a: a[::f, ::f]
    inp = {'height': take(z['height']), 'soil': take(z['soil']), 'coarse': take(z['coarse']),
           'saprolite': take(z['saprolite']) if 'saprolite' in z.files else None,
           'water': take(z['water']), 'sea': take(z['sea'])}
    gpath_w = os.path.join(args.src, 'groundwater.npz')
    if os.path.exists(gpath_w):   # the water table (groundwater.py): depth to it, and where it seeps out
        gwz = np.load(gpath_w)
        inp['table'], inp['seep'] = take(gwz['depth']), take(gwz['seep'])
    cell *= f
    if inp['saprolite'] is None:
        log('no saprolite in this bake: the soil store counts fines and coarse only')
    log(f'grid {inp["height"].shape[1]}x{inp["height"].shape[0]} @ {cell:g} m')

    # ---- the 3D surface (the volume's mesh): its light, on a grid for the 2D ecology and plants
    cell0 = float(meta['metersPerSample'])
    gpath = os.path.join(args.src, 'ground.bin')
    meshes, LT = None, surface.light_setup(cfg)
    lightgrid = None
    ground = None
    if os.path.exists(gpath):
        meshes, gsize = surface.load_ground(gpath)
        # the volume's ground at every vertex (the hand-off: the same answer the colours use), and on the
        # grid for the 2D ecology: loose depth, coarse depth, bareness of the top surface
        ground = surface.load_ground_state(os.path.join(args.src, 'ground-state.npz'), meshes)
        Hg, A = surface.raster_top_values(meshes, [np.c_[g['loose'], g['coarse'], g['rock']] for g in ground],
                                          z['height'].shape, cell0)
        sea_full = z['sea'].astype(bool)
        inp['soil'] = take(np.where(sea_full, 0, np.maximum(A[..., 0], 0))).astype(np.float32)
        inp['coarse'] = take(np.clip(A[..., 1], 0, np.maximum(A[..., 0], 0))).astype(np.float32)
        inp['rock'] = take(np.clip(A[..., 2], 0, 1)).astype(np.float32)
        log(f'surface: {len(meshes)} meshes, {sum(len(m["pos"]) for m in meshes) / 1e6:.2f} M vertices, '
            f'top and its ground rasterised')
        gf = max(1, int(round(cfg['lighting']['gridMeters'] / cell0)))
        sky2, sun2, year2 = surface.grid_light(Hg, cell0, gf, LT)
        lightgrid = (sky2, sun2, cell0 * gf)
        H, W = inp['height'].shape
        yr = nd.zoom(year2, gf / f, order=1)
        yr = np.pad(yr, ((0, max(0, H - yr.shape[0])), (0, max(0, W - yr.shape[1]))), mode='edge')[:H, :W]
        inp['radiation'] = yr.astype(np.float32)
        log('surface: light on the grid (sky, sun, sun through the year)')
    else:
        log('no ground.bin: 2D ecology only (no 3D surface, no baked light)')

    res = ecology.simulate(inp, cfg, settings, cell, log)
    fields, cover, layers, land = res['fields'], res['cover'], res['layers'], res['land']
    names = [p['name'] for p in cfg['pfts']]

    # ---- write data
    q8 = lambda a: np.clip(np.round(a * 255), 0, 255).astype(np.uint8)
    data = {f'cover_{n}': q8(cover[n]) for n in names}
    for L, d in layers.items():
        data[f'{L}_cover'] = q8(d['cover'])
        data[f'{L}_height'] = np.clip(np.round(d['height'] * 4), 0, 255).astype(np.uint8)
        data[f'{L}_dominant'] = d['dominant']
    for k, a in fields.items():
        data[f'field_{k}'] = a.astype(np.float16)
    # written aside and renamed, so build-tiles.py (run by the landform pipeline) never reads half a file
    tmp = os.path.join(out_dir, 'ecology.tmp.npz')
    np.savez_compressed(tmp, types=np.array(names), layers=np.array(cfg['layers']), cellMeters=cell,
                        colors=np.array([p['color'] for p in cfg['pfts']]), **data)
    os.replace(tmp, os.path.join(out_dir, 'ecology.npz'))
    log('ecology.npz')

    # ---- the plants and the light at every vertex of the 3D surface
    if meshes:
        P = np.concatenate([m['pos'] for m in meshes])
        N = np.concatenate([surface.vertex_normals(m['pos'], m['tri']) for m in meshes])
        sky, sun, year = surface.light(Hg, cell0, P, N, LT)
        log('surface: light at the vertices')
        gv = {k: np.concatenate([g[k] for g in ground]) for k in ('loose', 'coarse', 'rock')}
        plants, trees = surface.vertex_ecology(res, cfg, cell, P, N, gv, year, log)
        per = np.stack([q8(plants), q8(trees), q8(np.clip(sky, 0, 1)), q8(sun)], axis=1)
        tmp = os.path.join(out_dir, 'surface.tmp.bin')
        with open(tmp, 'wb') as fh:
            fh.write(struct.pack('<4sII', b'ISE1', gsize, len(meshes)))
            for m in meshes:
                fh.write(struct.pack('<II', m['index'], len(m['pos'])))
            fh.write(per.tobytes())
        os.replace(tmp, os.path.join(out_dir, 'surface.bin'))
        sl, ss = lightgrid[0], lightgrid[1]
        np.savez_compressed(os.path.join(out_dir, 'light.npz'), sky=q8(np.clip(sl, 0, 1)), sun=q8(ss), cellMeters=lightgrid[2],
                            sunDir=np.array(LT["sun_dir"]), sunAzimuth=cfg['lighting']['sunAzimuth'],
                            sunElevation=cfg['lighting']['sunElevation'])
        log(f'surface.bin, light.npz (vertices: plants {plants.mean():.2f}, trees {trees.mean():.2f}, sky {sky.mean():.2f}, sun {sun.mean():.2f})')

    # ---- view: what you would see from above
    h = inp['height']
    vc = cfg['viewColors']
    rock = fields['rock'][..., None]
    cs = np.clip(fields['coarse'], 0, 1)[..., None]
    base = hex_rgb(vc['soil']) * (1 - cs) + hex_rgb(vc['scree']) * cs
    rgb = base * (1 - rock) + hex_rgb(vc['rock']) * rock
    for L in cfg['layers']:
        tot = np.zeros(h.shape, np.float32)
        col = np.zeros(h.shape + (3,), np.float32)
        for p in cfg['pfts']:
            if p['layer'] != L:
                continue
            c = cover[p['name']]
            tot += c
            col += c[..., None] * hex_rgb(p['color'])
        col /= np.maximum(tot, 1e-6)[..., None]
        tot = np.minimum(tot, 1)
        rgb = rgb * (1 - tot[..., None]) + col * tot[..., None]
    gy, gx = np.gradient(h, cell)
    nrm = np.dstack([-gx, -gy, np.ones_like(h)])
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    lt = np.array([-1, -1, 1.2]); lt /= np.linalg.norm(lt)
    rgb *= (np.clip(nrm @ lt, 0, 1) * 0.75 + 0.35)[..., None]
    rgb[inp['sea']] = (30, 90, 150)
    rgb[res['lake']] = (45, 127, 192)
    s = max(1, int(round(2 / f)))
    Image.fromarray(np.clip(rgb[::s, ::s], 0, 255).astype(np.uint8)).save(os.path.join(out_dir, 'view.png'))
    log('view.png')

    # ---- panels
    pf = max(1, int(round(8 / f)))
    fixed = {'water': (0, 2), 'drought': (0, 1), 'fog': (0, 1), 'salt': (0, 1), 'wind': (0, 1), 'flood': (0, 1),
             'rock': (0, 1), 'disturb': (0, 1), 'wet': (0, 1), 'hand': (0, 30), 'coarse': (0, 1), 'fines': (0, 3)}
    order = ['temp', 'rain', 'fog', 'rad', 'pet', 'water', 'drought', 'salt', 'wind', 'wet', 'hand', 'flood',
             'awc', 'fines', 'coarse', 'rock', 'slope', 'disturb']
    montage([panel(fields[k], land, k, pf, *fixed.get(k, (None, None))) for k in order], 6).save(os.path.join(out_dir, 'fields.png'))
    montage([panel(cover[n], land, n, pf, 0, 1) for n in names], 6).save(os.path.join(out_dir, 'covers.png'))
    log('fields.png, covers.png')

    # ---- zonation: mean cover of each type by altitude band, wet and dry side
    rain_rel = fields['rain'] / max(float(fields['rain'][land].mean()), 1e-6)
    band = 100
    nb = int(np.ceil(max(h[land].max(), 1) / band))
    bi = np.clip((np.maximum(h, 0) // band).astype(int), 0, nb - 1)
    BW, RH, LW = 420, 9, 50
    img = Image.new('RGB', (2 * (BW + LW) + 20, nb * RH + 40 + 18 * ((len(names) + 3) // 4)), (250, 250, 248))
    d = ImageDraw.Draw(img)
    zon = {}
    for si, (side, m) in enumerate((('wet', land & (rain_rel >= 1)), ('dry', land & (rain_rel < 1)))):
        x0 = si * (BW + LW + 10) + LW
        d.text((x0, 2), f'{side} side (rain {"above" if side == "wet" else "below"} the land mean); cover summed over 3 layers, full width = 2',
               fill=(0, 0, 0))
        cnt = np.bincount(bi[m], minlength=nb).astype(np.float64)
        zon[side] = {}
        for n in names:
            zon[side][n] = (np.bincount(bi[m], weights=cover[n][m], minlength=nb) / np.maximum(cnt, 1)).round(3).tolist()
        for b in range(nb):
            y = 20 + (nb - 1 - b) * RH
            if b % 5 == 0:
                d.text((x0 - LW + 2, y - 2), f'{b * band}m', fill=(80, 80, 80))
            if cnt[b] < 20:
                continue
            x = x0
            for p in cfg['pfts']:
                w = zon[side][p['name']][b] * BW / 2
                if w > 0.2:
                    d.rectangle([x, y, x + w, y + RH - 2], fill=tuple(int(v) for v in hex_rgb(p['color'])))
                x += w
    ly = 26 + nb * RH
    for i, p in enumerate(cfg['pfts']):
        x, y = 10 + (i % 4) * 230, ly + (i // 4) * 18
        d.rectangle([x, y, x + 12, y + 12], fill=tuple(int(v) for v in hex_rgb(p['color'])))
        d.text((x + 16, y), f'{p["name"]} ({p["layer"]})', fill=(0, 0, 0))
    img.save(os.path.join(out_dir, 'zonation.png'))

    # ---- metrics
    km2 = cell * cell / 1e6
    tc = layers['tree']['cover']
    metrics = {
        'landKm2': round(float(land.sum() * km2), 1),
        'coverKm2': {n: round(float(cover[n][land].sum() * km2), 1) for n in names},
        'layerCoverMean': {L: round(float(layers[L]['cover'][land].mean()), 3) for L in cfg['layers']},
        'closedForestKm2': round(float((land & (tc >= 0.6)).sum() * km2), 1),
        'openWoodlandKm2': round(float((land & (tc >= 0.2) & (tc < 0.6)).sum() * km2), 1),
        'fogBeltKm2': round(float((land & (fields['fog'] > 0.2)).sum() * km2), 1),
        'meanRainMm': {'wet': round(float(fields['rain'][land & (rain_rel >= 1)].mean())),
                       'dry': round(float(fields['rain'][land & (rain_rel < 1)].mean()))},
        'zonationBandMeters': band,
        'zonation': zon,
    }
    json.dump(metrics, open(os.path.join(out_dir, 'metrics.json'), 'w'), indent=1)
    print(f'land {metrics["landKm2"]} km2; closed forest {metrics["closedForestKm2"]} km2, open woodland '
          f'{metrics["openWoodlandKm2"]} km2; cloud belt {metrics["fogBeltKm2"]} km2; rain wet/dry '
          f'{metrics["meanRainMm"]["wet"]}/{metrics["meanRainMm"]["dry"]} mm')
    print('cover km2: ' + ', '.join(f'{n} {v}' for n, v in sorted(metrics['coverKm2'].items(), key=lambda kv: -kv[1])))
    log(f'done -> {out_dir}')   # (not relpath: a bake on another drive, S:, has none)


if __name__ == '__main__':
    main()
