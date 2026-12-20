"""The soil's native base status (fert) and yearly renewal (renew), read off
a bake, with the land type, on a 30 m grid for the dnd-sim's snapshot.

    python fertility.py [--out out] [--to out/landtype]

Run landtype.py first (it reads --to/landtype.png and coverdepth.png).
Settings and the reasoning: landtype.json 'fertility'. Writes into --to:
  land30.npz  float16 / uint8 arrays, 30 m cells (2 x 2 of the bake's; row =
              z / 30, col = x / 30), NaN in the sea:
      lt_rock, lt_cover  the land type (landtype.json ids; 250 lake, 255 sea)
      coverdepth         m of loose cover over sound rock
      fert, renew        0..1
      rot_depth          m of rotted rock (saprolite)
      surface_age        steps of the run since lava last covered the cell
      alluvium_share     alluvium's share of the rooting ground, 0..1
      hand, slope        the ecology's fields renew was read with (m above the nearest drainage; rise / run)
  fert.png    the picture: fert, a 10 km grid
"""
import argparse
import warnings
import json
import os

import numpy as np
from PIL import Image, ImageDraw

Image.MAX_IMAGE_PIXELS = None
HERE = os.path.dirname(os.path.abspath(__file__))


def mean2(a):
    H, W = a.shape
    a = a[:H - H % 2, :W - W % 2].astype(np.float32)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        return np.nanmean(a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2), (1, 3))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(HERE, 'out'))
    ap.add_argument('--to')
    args = ap.parse_args()
    to = args.to or os.path.join(args.out, 'landtype')
    cfg = json.load(open(os.path.join(HERE, 'landtype.json')))
    fc = cfg['fertility']
    RID = {r['key']: r['id'] for r in cfg['rock']}
    CID = {c['key']: c['id'] for c in cfg['cover']}
    step = json.load(open(os.path.join(args.out, 'island.meta.json')))['metersPerSample']
    lt = np.asarray(Image.open(os.path.join(to, 'landtype.png')))
    depth = np.asarray(Image.open(os.path.join(to, 'coverdepth.png'))).astype(np.float32) * cfg['depthStepMeters']
    land = lt < 250
    rock, cover = lt % 16, lt // 16
    d = np.load(os.path.join(args.out, 'volume.npz'))
    f = lambda k: d[k].astype(np.float32)
    loose, rot, alluvium, coarse, sand = f('soil'), f('saprolite'), f('alluvium'), f('coarse'), f('sand')
    ep = os.path.join(args.out, 'ecology.npz')
    if not os.path.exists(ep):
        ep = os.path.join(args.out, 'ecology', 'ecology.npz')
    e = np.load(ep)
    slope, hand = e['field_slope'].astype(np.float32), e['field_hand'].astype(np.float32)

    fresh = np.exp(-(loose + rot) / fc['rootMeters'])   # unrotted rock in the roots' reach
    fert = fc['spent'] + (fc['fresh'] - fc['spent']) * fresh
    fert[rock == RID['duricrust']] = fc['crust']
    carb_rock = np.isin(rock, [RID['limestone'], RID['eolianite'], RID['beachrock']])
    fert[carb_rock] = fc['carbonate']
    share = lambda a: np.clip(a / fc['coverFullMeters'], 0, 1)   # laid material lies on top
    al, ta, sa = share(alluvium) * (cover == CID['alluvium']), share(coarse), share(sand)   # (water-laid fines high on a slope are hillwash of the ground above: not counted)
    over = np.maximum(al + ta + sa, 1)
    al, ta, sa = al / over, ta / over, sa / over
    sand_fert = np.where(cover == CID['sandCarbonate'], fc['carbonate'], fc['sandVolcanic'])
    fert = fert * (1 - al - ta - sa).clip(0, 1) + fc['alluvium'] * al + fc['talus'] * ta + sand_fert * sa
    fert[cover == CID['tidal']] = fc['tidal']
    fert[cover == CID['peat']] = fc['peat']
    s0, s1 = fc['slope']
    t = np.clip((slope - s0) / (s1 - s0), 0, 1)
    h0, h1 = fc['floodHandMeters']
    flood = al * np.clip((h1 - hand) / (h1 - h0), 0, 1)   # alluvium still in the river's reach
    renew = np.maximum(fc['floodRenew'] * flood, fc['slopeRenew'] * fresh * t * t * (3 - 2 * t))

    nan = lambda a: np.where(land, a, np.nan)
    f16 = lambda a: mean2(nan(a)).astype(np.float16)
    arrays = dict(
        lt_rock=np.where(land, rock, lt)[::2, ::2][:lt.shape[0] // 2, :lt.shape[1] // 2].astype(np.uint8),
        lt_cover=np.where(land, cover, lt)[::2, ::2][:lt.shape[0] // 2, :lt.shape[1] // 2].astype(np.uint8),
        coverdepth=f16(depth), fert=f16(fert), renew=f16(renew), rot_depth=f16(rot),
        surface_age=f16(f('surfaceAge')) if 'surfaceAge' in d.files else None,
        alluvium_share=f16(al), hand=f16(hand), slope=f16(slope))
    arrays = {k: v for k, v in arrays.items() if v is not None}
    np.savez_compressed(os.path.join(to, 'land30.npz'), cellMeters=2 * step, **arrays)

    # the picture: spent red-brown -> middling yellow -> rich green
    k = max(1, int(np.ceil(lt.shape[1] / 1500)))
    v = np.clip(fert[::k, ::k], 0, 1)[..., None]
    lo, mid, hi = np.array([120, 50, 30.]), np.array([225, 200, 110.]), np.array([40, 120, 50.])
    img = np.where(v < 0.5, lo + (mid - lo) * v * 2, mid + (hi - mid) * (v - 0.5) * 2)
    img = np.where(land[::k, ::k][..., None], img, np.array([32, 64, 92.]))
    im = Image.fromarray(img.astype(np.uint8))
    dr = ImageDraw.Draw(im)
    px = 10000 / (step * k)
    for i in range(1, int(im.width / px) + 1):
        dr.line([(i * px, 0), (i * px, im.height)], fill=(255, 255, 255))
        dr.text((i * px + 3, 3), str(i * 10), fill=(255, 255, 255))
    for i in range(1, int(im.height / px) + 1):
        dr.line([(0, i * px), (im.width, i * px)], fill=(255, 255, 255))
        dr.text((3, i * px + 3), str(i * 10), fill=(255, 255, 255))
    dr.text((8, im.height - 16), 'fert: native base status, red-brown 0 (spent) - yellow 0.5 - green 1 (rich); grid 10 km', fill=(255, 255, 255))
    im.save(os.path.join(to, 'fert.png'))

    km2 = step * step / 1e6
    fl, rl = fert[land], renew[land]
    print(f'land {land.sum() * km2:.0f} km2; fert p10/50/90 {np.percentile(fl, [10, 50, 90]).round(2)}, mean {fl.mean():.2f}')
    print('fert km2: ' + ', '.join(f'{a:.1f}-{b:.1f}: {((fl >= a) & (fl < b + (b == 1))).sum() * km2:.0f}' for a, b in ((0, .2), (.2, .4), (.4, .6), (.6, .8), (.8, 1))))
    print(f'renew: > 0.1 on {(rl > 0.1).sum() * km2:.0f} km2, > 0.5 on {(rl > 0.5).sum() * km2:.0f} km2')
    am = (cover == CID['alluvium']) & land
    if am.any():
        print(f'alluvium class: hand p10/50/90 {np.percentile(hand[am], [10, 50, 90]).round(1)} m, alluvium p50 {np.median(alluvium[am]):.2f} m, loose p50 {np.median(loose[am]):.2f} m')
    for c in cfg['cover']:
        m = (cover == c['id']) & land
        if m.sum() * km2 >= 0.05:
            print(f"  {c['name']}: {m.sum() * km2:.0f} km2, fert {fert[m].mean():.2f}, renew {renew[m].mean():.2f}")


if __name__ == '__main__':
    main()
