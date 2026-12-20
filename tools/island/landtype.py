"""The map of land type, read off a bake: what rock is at the rockhead and
what lies on it, per cell of the bake's grid.

    python landtype.py [--out out] [--to out/landtype]

Nothing is simulated here. Each class is a reading of what the bake laid
down (settings and the classes' meaning: landtype.json):
  rock   the first layer of the stack (timeline.MATERIALS) at least
         rockMinMeters thick, else the pile at the rockhead: the intrusion
         (crystalline core) or the beds (massive flows / rubbly flows and ash)
  cover  mangrove peat (the stack's), tidal flat (ecology), sand by its
         carbonate share, alluvium (in a river's reach), colluvium, talus, waterlogged ground (groundwater),
         residual clay (deep saprolite), soil, bare rock
Reads volume.npz, island.meta.json and, when they are there, ecology.npz
(tidal, slope) and groundwater.npz (depth). Writes into --to:
  landtype.png    8-bit, palette = the legend's colours; value = cover * 16
                  + rock on land, 250 lake, 255 sea. Pixel (col j, row i) is
                  the cell at x = j * cell, z = i * cell (x east, z south)
  coverdepth.png  8-bit, metres of loose cover over the rockhead (soil +
                  saprolite) in depthStepMeters steps, 255 = that or more
  legend.json     the classes, how to decode, km2 of each class present
  map.png         the picture: shaded, a 10 km grid, the key
  map-rock.png    the same with the cover taken off: the rock alone
"""
import argparse
import json
import os

import numpy as np
from PIL import Image, ImageDraw

import erode
import geology
import timeline

HERE = os.path.dirname(os.path.abspath(__file__))


def rgb(h):
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def classify(out, cfg):
    meta = json.load(open(os.path.join(out, 'island.meta.json')))
    step, geo = meta['metersPerSample'], meta['geology']
    d = np.load(os.path.join(out, 'volume.npz'))
    f = lambda k: d[k].astype(np.float32)
    height, loose, sea = f('height'), f('soil'), d['sea'].astype(bool)
    H, W = height.shape
    water = d['water']
    lake = ~np.isnan(water) & (water > height) & ~sea
    RID = {r['key']: r['id'] for r in cfg['rock']}
    CID = {c['key']: c['id'] for c in cfg['cover']}

    # ---- rock: the stack from the top (peat is ground, not rock), else the pile at the rockhead
    rock = np.zeros((H, W), np.uint8)
    peat = np.zeros((H, W), np.float32)
    if 'stackMat' in d.files:
        mats, thks = d['stackMat'], d['stackThk']
        top = np.ones((H, W), bool)   # nothing but peat above this layer
        for k in range(mats.shape[0]):
            m, t = mats[k], thks[k].astype(np.float32)
            is_peat = (m == timeline.MID['peat']) & (t > 0)
            peat += np.where(top & is_peat, t, 0)
            top &= is_peat | (t <= 0)
            for name in timeline.MATERIALS[1:]:
                if name != 'peat':
                    rock[(rock == 0) & (m == timeline.MID[name]) & (t >= cfg['rockMinMeters'])] = RID[name]
    E = height - loose
    up, roof = d['uplift'], d['roof']
    pile = d['pile'] if 'pile' in d.files else np.zeros((H, W), np.float32)
    xs = np.arange(W, dtype=np.float64)[None, :] * step
    for y0 in range(0, H, 128):
        sl = slice(y0, min(H, y0 + 128))
        todo = rock[sl] == 0
        if not todo.any():
            continue
        zs = np.arange(sl.start, sl.stop, dtype=np.float64)[:, None] * step
        X, Z = np.broadcast_to(xs, todo.shape), np.broadcast_to(zs, todo.shape)
        b = (E[sl] - up[sl]).astype(np.float64)
        folded = erode.rock_frame(X, Z, geo, pile[sl].astype(np.float64))[0]
        ig = erode.intrusion(b, roof[sl], geo)
        hard = geology.strata(b, X, Z, geo, folded) >= cfg['hardBed']
        r = np.where(ig >= cfg['coreShare'], RID['core'], np.where(hard, RID['basalt'], RID['rubble']))
        rock[sl] = np.where(todo, r, rock[sl])

    # ---- cover: later lines win
    sap, coarse, sand, alluvium = f('saprolite'), f('coarse'), f('sand'), f('alluvium')
    cover = np.where(loose >= cfg['soilMinMeters'], CID['soil'], CID['bare']).astype(np.uint8)
    cover[(sap >= cfg['residualMinMeters']) & (cover == CID['soil'])] = CID['residual']
    slope = tidal = None
    ep, gp = os.path.join(out, 'ecology.npz'), os.path.join(out, 'groundwater.npz')
    if not os.path.exists(ep):
        ep = os.path.join(out, 'ecology', 'ecology.npz')
    if os.path.exists(ep):
        e = np.load(ep)
        slope, tidal = e['field_slope'].astype(np.float32), e['field_tidal'].astype(np.float32)
    if slope is None:
        gz, gx = np.gradient(height, step)
        slope = np.hypot(gx, gz)
    if os.path.exists(gp):
        wl = cfg['waterlogged']
        cover[(np.load(gp)['depth'] <= wl['tableMeters']) & (slope <= wl['maxSlope'])] = CID['waterlogged']
    cover[(coarse >= cfg['talusMinMeters']) | ((loose >= cfg['talusMinMeters']) & (coarse >= cfg['talusShare'] * loose))] = CID['talus']
    hand = None
    if os.path.exists(ep):
        hand = e['field_hand'].astype(np.float32)
    reach = (slope <= cfg['alluviumFlatSlope']) | ((hand <= cfg['alluviumHandMeters']) if hand is not None else False)
    cover[(loose >= cfg['colluviumMinMeters']) & (cover != CID['talus'])] = CID['colluvium']
    cover[(alluvium >= cfg['alluviumMinMeters']) & reach] = CID['alluvium']
    is_sand = sand >= cfg['sandMinMeters']
    carb = d['carbonateShare'] >= cfg['carbonateSandShare'] if 'carbonateShare' in d.files else np.zeros((H, W), bool)
    cover[is_sand & carb] = CID['sandCarbonate']
    cover[is_sand & ~carb] = CID['sandVolcanic']
    if tidal is not None:
        cover[tidal >= cfg['tidalShare']] = CID['tidal']
    cover[peat >= cfg['peatMinMeters']] = CID['peat']

    lt = cover.astype(np.uint8) * 16 + rock
    lt[lake] = 250
    lt[sea] = 255
    depth = np.clip(np.round((loose + sap) / cfg['depthStepMeters']), 0, 255).astype(np.uint8)
    depth[sea] = 255
    return lt, depth, height, step, sea | lake


def palette(cfg):
    """Colour per value: a special cover its own; bare rock the rock's; soil the rock's, lightened toward a soil green."""
    pal = np.zeros((256, 3), np.uint8)
    names = {}
    for c in cfg['cover']:
        for r in cfg['rock']:
            v = c['id'] * 16 + r['id']
            if c['key'] == 'bare':
                col, nm = rgb(r['color']), r['name'] + ', bare'
            elif c['key'] == 'soil':
                col, nm = [round(0.5 * a + 0.5 * b) for a, b in zip(rgb(r['color']), (150, 170, 110))], 'soil on ' + r['name']
            else:
                col, nm = rgb(c['color']), c['name'] + ' on ' + r['name']
            pal[v], names[v] = col, nm
    for w in cfg['water']:
        pal[w['id']], names[w['id']] = rgb(w['color']), w['name']
    return pal, names


def picture(lt, height, step, wet, pal, cfg, path, wide=1500, rock_only=False):
    k = max(1, int(np.ceil(lt.shape[1] / wide)))
    a, h, w = lt[::k, ::k], height[::k, ::k].astype(np.float64), wet[::k, ::k]
    gz, gx = np.gradient(h, step * k)
    shade = np.clip(0.8 + 0.45 * (-gx * 0.7 - gz * 0.7) / np.sqrt(1 + gx * gx + gz * gz), 0.35, 1.2)
    img = pal[a].astype(np.float64) * np.where(w, 1.0, shade)[..., None]
    key_w = 330
    im = Image.new('RGB', (a.shape[1] + key_w, a.shape[0]), (255, 255, 255))
    im.paste(Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)), (0, 0))
    dr = ImageDraw.Draw(im)
    px = 10000 / (step * k)   # a 10 km grid, labelled in km (x east, z south)
    for i in range(1, int(a.shape[1] / px) + 1):
        dr.line([(i * px, 0), (i * px, a.shape[0])], fill=(255, 255, 255), width=1)
        dr.text((i * px + 3, 3), str(i * 10), fill=(255, 255, 255))
    for i in range(1, int(a.shape[0] / px) + 1):
        dr.line([(0, i * px), (a.shape[1], i * px)], fill=(255, 255, 255), width=1)
        dr.text((3, i * px + 3), str(i * 10), fill=(255, 255, 255))
    x, y = a.shape[1] + 12, 10

    def row(col, text):
        nonlocal y
        dr.rectangle([x, y, x + 22, y + 12], fill=tuple(int(c) for c in col), outline=(0, 0, 0))
        dr.text((x + 30, y), text, fill=(0, 0, 0))
        y += 18

    def head(text):
        nonlocal y
        y += 6
        dr.text((x, y), text, fill=(0, 0, 0))
        y += 16

    head('ROCK at the rockhead, the cover taken off' if rock_only else 'ROCK at the surface (bare)')
    for r in cfg['rock']:
        row(rgb(r['color']), r['name'])
    if not rock_only:
        head('the same under SOIL (lighter, greener)')
        for r in cfg['rock']:
            row(pal[16 + r['id']], 'soil on ' + r['name'])
        head('COVER (whatever the rock under it)')
        for c in cfg['cover'][2:]:
            row(rgb(c['color']), c['name'])
    for w_ in cfg['water']:
        row(rgb(w_['color']), w_['name'])
    y += 8
    dr.text((x, y), 'grid 10 km: x east, z south', fill=(0, 0, 0))
    im.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(HERE, 'out'))
    ap.add_argument('--to')
    args = ap.parse_args()
    to = args.to or os.path.join(args.out, 'landtype')
    os.makedirs(to, exist_ok=True)
    cfg = json.load(open(os.path.join(HERE, 'landtype.json')))
    lt, depth, height, step, wet = classify(args.out, cfg)
    pal, names = palette(cfg)
    im = Image.fromarray(lt, 'P')
    im.putpalette(pal.ravel().tolist())
    im.save(os.path.join(to, 'landtype.png'), optimize=True)
    Image.fromarray(depth).save(os.path.join(to, 'coverdepth.png'), optimize=True)
    km2 = step * step / 1e6
    n = np.bincount(lt.ravel(), minlength=256)
    land = float(n[:250].sum() * km2)
    classes = [{'value': int(v), 'name': names[v], 'km2': round(float(n[v] * km2), 2), 'color': '%02x%02x%02x' % tuple(pal[v])}
               for v in np.argsort(-n) if n[v] and v in names]
    by = lambda items, of: [{'id': it['id'], 'key': it['key'], 'name': it['name'], 'is': it['is'],
                             'km2': round(float(n[:250][of(np.arange(250)) == it['id']].sum() * km2), 2)} for it in items]
    legend = {
        'cellMeters': step, 'samples': [int(lt.shape[1]), int(lt.shape[0])],
        'axes': 'landtype.png pixel (col j, row i) is the cell at x = j * cellMeters, z = i * cellMeters; x east, z south',
        'decode': 'value < 250: cover = value // 16, rock = value % 16; 250 lake; 255 sea',
        'coverdepth': f'coverdepth.png: metres of loose cover over sound rock (soil + saprolite) = value * {cfg["depthStepMeters"]}; 255 = {255 * cfg["depthStepMeters"]:.1f} m or more, and the sea',
        'landKm2': round(land, 1),
        'rock': by(cfg['rock'], lambda v: v % 16), 'cover': by(cfg['cover'], lambda v: v // 16),
        'classes': classes,
        'settings': {k: v for k, v in cfg.items() if k not in ('rock', 'cover', 'water', '_doc')},
    }
    json.dump(legend, open(os.path.join(to, 'legend.json'), 'w'), indent=1)
    picture(lt, height, step, wet, pal, cfg, os.path.join(to, 'map.png'))
    picture(np.where(lt < 250, lt % 16, lt), height, step, wet, pal, cfg, os.path.join(to, 'map-rock.png'), rock_only=True)
    print(f'land {land:.0f} km2 at {step} m')
    for part in ('rock', 'cover'):
        print(part + ': ' + ', '.join(f"{it['name']} {it['km2']:.1f}" for it in legend[part]))


if __name__ == '__main__':
    main()
