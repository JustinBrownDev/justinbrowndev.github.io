"""Wood, forage, the sea and the landmasses, read off a bake for the dnd-sim.

    python resources.py [--out out] [--to out/landtype]

Rules and the plant types' descriptions: landtype.json 'resources'. Reads
volume.npz, ecology.npz, sediment.npz, island.meta.json. Writes into --to:
  resources30.npz  30 m cells (row = z / 30, col = x / 30), NaN in the sea:
      npp            t dry matter / ha / yr the climate allows (Miami model)
      wood_biomass   t dry / ha standing (trees and shrubs)
      wood_growth    t dry / ha / yr
      forage_grass, forage_scrub, forage_browse   kg dry matter / ha / yr
      landmass       uint16 id (resources.json 'landmasses'); 0 sea or a speck
  sea60.npz        60 m cells: depth (m, NaN on land), bed (uint8: 0 land,
                   1 rock, 2 reef, 3 sand, 4 gravel, 5 mud)
  resources.json   totals, the shelf by depth band, the landmasses, the plant
                   types (what each is, its uses, its cover in km2)
"""
import argparse
import json
import os
import warnings

import numpy as np
from scipy import ndimage as nd

import timeline

HERE = os.path.dirname(os.path.abspath(__file__))


def block(a, k, how='mean'):
    H, W = a.shape
    a = a[:H - H % k, :W - W % k]
    if how == 'pick':
        return a[::k, ::k]
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        return np.nanmean(a.astype(np.float32).reshape(a.shape[0] // k, k, a.shape[1] // k, k), (1, 3))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(HERE, 'out'))
    ap.add_argument('--to')
    args = ap.parse_args()
    to = args.to or os.path.join(args.out, 'landtype')
    os.makedirs(to, exist_ok=True)
    rc = json.load(open(os.path.join(HERE, 'landtype.json')))['resources']
    step = json.load(open(os.path.join(args.out, 'island.meta.json')))['metersPerSample']
    ha, km2 = step * step / 1e4, step * step / 1e6
    d = np.load(os.path.join(args.out, 'volume.npz'))
    height, sea = d['height'].astype(np.float32), d['sea'].astype(bool)
    land = ~sea
    H, W = height.shape
    ep = os.path.join(args.out, 'ecology.npz')
    if not os.path.exists(ep):
        ep = os.path.join(args.out, 'ecology', 'ecology.npz')
    e = np.load(ep)
    types = [str(t) for t in e['types']]
    cov = lambda t: e['cover_' + t].astype(np.float32) / 255
    summary = {'cellMeters': step, 'landKm2': round(float(land.sum() * km2), 1)}

    # ---- what the climate allows
    T, P = e['field_temp'].astype(np.float32), np.clip(e['field_rain'].astype(np.float32), 0, 20000)
    npp = np.minimum(rc['nppMax'] / (1 + np.exp(1.315 - 0.119 * T)), rc['nppMax'] * (1 - np.exp(-0.000664 * P)))

    # ---- wood
    wc, fc = rc['wood'], rc['forage']
    get = lambda table, t: table.get(t, table['_other'])
    layer_of = {}
    for L in ('tree', 'shrub', 'ground'):
        dom = e[L + '_dominant']
        for i in np.unique(dom[dom < 255]):
            layer_of.setdefault(types[int(i)], L)
    trees = [t for t in types if layer_of.get(t) == 'tree' or t in wc['tonnesPerMeter']]
    shrubs = [t for t in types if t not in trees and (layer_of.get(t) == 'shrub' or (t in fc['edible'] and t not in fc['ground']))]
    th, sh = e['tree_height'].astype(np.float32) / 4, e['shrub_height'].astype(np.float32) / 4
    tcover = sum(cov(t) for t in trees)
    per_m = sum(cov(t) * get(wc['tonnesPerMeter'], t) for t in trees)   # t/ha per metre of height, by the mix
    biomass = per_m * th + e['shrub_cover'].astype(np.float32) / 255 * sh * wc['shrubTonnesPerMeter']
    growth = wc['growthShare'] * npp * np.clip(tcover, 0, 1)
    # ---- forage
    f_grass = 1000 * fc['grassShare'] * npp * np.clip(sum(cov(t) for t in fc['ground'] if t in types), 0, 1)
    f_scrub = 1000 * fc['scrubShare'] * npp * np.clip(sum(cov(t) * get(fc['edible'], t) for t in shrubs), 0, 1)
    f_browse = 1000 * fc['browseShare'] * npp * np.clip(sum(cov(t) * get(fc['edible'], t) for t in trees), 0, 1)
    tot = lambda a: float(a[land].sum() * ha)
    summary['wood'] = {'standingMt': round(tot(biomass) / 1e6, 2), 'growthKtPerYear': round(tot(growth) / 1e3, 1),
                       'meanTonnesPerHa': round(float(biomass[land].mean()), 1), 'p90TonnesPerHa': round(float(np.percentile(biomass[land], 90)), 1),
                       'forestKm2Over100TonnesPerHa': round(float((biomass[land] >= 100).sum() * km2), 1)}
    summary['forageKtPerYear'] = {'grass': round(tot(f_grass) / 1e6, 1), 'scrub': round(tot(f_scrub) / 1e6, 1), 'browse': round(tot(f_browse) / 1e6, 1)}
    summary['nppTonnesPerHa'] = [round(float(v), 1) for v in np.percentile(npp[land], [10, 50, 90])]
    plants = []
    for t in types:
        info = rc['plants'].get(t, {'is': 'not described (a type newer than landtype.json)', 'uses': ''})
        plants.append({'type': t, 'layer': layer_of.get(t, '?'), 'km2': round(float(cov(t)[land].sum() * km2), 1), **info})
    summary['plants'] = plants

    # ---- landmasses
    lab, n = nd.label(land, structure=np.ones((3, 3)))
    sizes = np.bincount(lab.ravel())
    order = [i for i in np.argsort(-sizes) if i != 0 and sizes[i] >= rc['landmass']['minCells']]
    remap = np.zeros(n + 1, np.uint16)
    remap[order] = np.arange(1, len(order) + 1)
    lm = remap[lab]
    far = nd.distance_transform_edt(lm != 1) * step if order else None
    objs = nd.find_objects(lm)
    masses = []
    for i, sl in enumerate(objs, start=1):
        if sl is None:
            continue
        m = lm[sl] == i
        zz, xx = np.nonzero(m)
        masses.append({'id': i, 'km2': round(float(m.sum() * km2), 4),
                       'x': round(float((xx.mean() + sl[1].start) * step / 1000), 2), 'z': round(float((zz.mean() + sl[0].start) * step / 1000), 2),
                       'topMeters': round(float(height[sl][m].max()), 1),
                       'kmFromMain': 0.0 if i == 1 else round(float(far[sl][m].min() / 1000), 2)})
    summary['landmasses'] = masses
    summary['specksLeftOut'] = int(n - len(order))

    # ---- the sea
    sc = rc['sea']
    depth = np.where(sea, -height, np.nan)
    bands = sc['bands']
    summary['shelfKm2'] = {f'{a}-{b} m': round(float(((depth >= a) & (depth < b)).sum() * km2), 1) for a, b in zip(bands[:-1], bands[1:])}
    lime = np.zeros((H, W), np.float32)
    if 'stackMat' in d.files:
        for k in range(d['stackMat'].shape[0]):
            lime += np.where(d['stackMat'][k] == timeline.MID['limestone'], d['stackThk'][k].astype(np.float32), 0)
    reef = sea & (lime >= sc['reefMinMeters']) & (depth <= sc['reefMaxDepth'])
    bed = np.where(sea, 1, 0).astype(np.uint8)
    sp = os.path.join(args.out, 'sediment.npz')
    if os.path.exists(sp):
        s = np.load(sp)
        up = lambda a: nd.zoom(a.astype(np.float32), (H / a.shape[0], W / a.shape[1]), order=0)[:H, :W]
        fines, coarse = up(s['fines']), up(s['coarse'])
        soft = sea & (fines + coarse >= sc['bedMinMeters'])
        bed[soft & (coarse >= fines)] = 4
        bed[soft & (coarse < fines)] = 5
    bed[sea & (d['sand'] >= sc['sandMinMeters'])] = 3
    bed[reef] = 2
    names = ['land', 'rock', 'reef', 'sand', 'gravel', 'mud']
    shelf = sea & (depth < bands[-1])
    summary['bedKm2Above%dm' % bands[-1]] = {names[i]: round(float(((bed == i) & shelf).sum() * km2), 1) for i in range(1, 6)}
    summary['reefKm2'] = round(float(reef.sum() * km2), 1)

    f16 = lambda a: block(np.where(land, a, np.nan), 2).astype(np.float16)
    np.savez_compressed(os.path.join(to, 'resources30.npz'), cellMeters=2 * step, npp=f16(npp), wood_biomass=f16(biomass), wood_growth=f16(growth),
                        forage_grass=f16(f_grass), forage_scrub=f16(f_scrub), forage_browse=f16(f_browse), landmass=block(lm, 2, 'pick'))
    np.savez_compressed(os.path.join(to, 'sea60.npz'), cellMeters=4 * step, depth=block(depth, 4).astype(np.float16), bed=block(bed, 4, 'pick'),
                        bedNames=np.array(names))
    json.dump(summary, open(os.path.join(to, 'resources.json'), 'w'), indent=1)

    print(f"land {summary['landKm2']} km2; npp p10/50/90 {summary['nppTonnesPerHa']} t/ha/yr; temp p10/50/90 {np.percentile(T[land], [10, 50, 90]).round(1)} C; rain {np.percentile(P[land], [10, 50, 90]).round(0)} mm")
    print('wood:', summary['wood'], '| tree types', trees, '| shrubs', shrubs)
    print('forage kt/yr:', summary['forageKtPerYear'])
    print('plants km2: ' + ', '.join(f"{p_['type']} {p_['km2']}" for p_ in plants))
    print('shelf km2:', summary['shelfKm2'], '| reef', summary['reefKm2'], '| bed', summary['bedKm2Above%dm' % bands[-1]])
    print(f"landmasses: {len(masses)} (specks left out {summary['specksLeftOut']}); the first 8: " +
          '; '.join(f"#{m['id']} {m['km2']} km2 at ({m['x']}, {m['z']}) {m['kmFromMain']} km off" for m in masses[:8]))


if __name__ == '__main__':
    main()
