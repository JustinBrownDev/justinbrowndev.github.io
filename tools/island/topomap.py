"""A general topographic map of a bake: what is on the ground and how high.

    python topomap.py [--out out] [--png out/landtype/topo.png] [--cells 3]

Ground cover from the ecology (the dominant plants where they close over the
ground, else rock or sand), hill shading, contours every 100 m (bold every
500 m), spot heights on the summits, rivers, lakes, the sea tinted by depth,
a 10 km grid (x east, z south) and the key. --cells: bake cells per pixel.
"""
import argparse
import json
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))

KEY = [  # name, colour, the ecology types it takes
    ('laurel cloud forest', (46, 105, 62), ('laurel',)),
    ('pine forest', (88, 128, 96), ('pine',)),
    ('tree heath', (120, 140, 70), ('heath',)),
    ('open warm woodland', (165, 170, 95), ('thermophile',)),
    ('palm and willow groves', (60, 160, 120), ('palm', 'willow')),
    ('mangrove', (70, 110, 110), ('mangrove',)),
    ('scrub', (190, 170, 120), ('spurge', 'saltscrub', 'cistus', 'broom')),
    ('grass and meadow', (214, 214, 140), ('grass', 'herb', 'reed')),
    ('fern and bracken', (150, 190, 110), ('fern',)),
    ('bare rock', (176, 168, 160), ()),
    ('sand', (240, 226, 170), ()),
]


def font(size):
    for p in ('DejaVuSans.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 'arial.ttf'):
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            pass
    try:
        return ImageFont.load_default(size)
    except TypeError:
        return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(HERE, 'out'))
    ap.add_argument('--png')
    ap.add_argument('--cells', type=int, default=3)
    args = ap.parse_args()
    png = args.png or os.path.join(args.out, 'landtype', 'topo.png')
    os.makedirs(os.path.dirname(png), exist_ok=True)
    k = args.cells
    step = json.load(open(os.path.join(args.out, 'island.meta.json')))['metersPerSample']
    m = step * k   # metres a pixel
    d = np.load(os.path.join(args.out, 'volume.npz'))
    H, W = d['height'].shape
    H, W = H - H % k, W - W % k
    mean = lambda a: a[:H, :W].astype(np.float32).reshape(H // k, k, W // k, k).mean((1, 3))
    pick = lambda a: a[:H:k, :W:k]
    h = mean(d['height'])
    sea = pick(d['sea']).astype(bool)
    water = pick(d['water'])
    lake = ~np.isnan(water) & (water > pick(d['height'])) & ~sea
    ep = os.path.join(args.out, 'ecology.npz')
    if not os.path.exists(ep):
        ep = os.path.join(args.out, 'ecology', 'ecology.npz')
    e = np.load(ep)
    types = [str(t) for t in e['types']]
    cls_of = np.full(256, 9, np.uint8)
    for i, (_, _, ts) in enumerate(KEY):
        for t in ts:
            if t in types:
                cls_of[types.index(t)] = i
    tc, sc, gc = (pick(e[L + '_cover']).astype(np.float32) / 255 for L in ('tree', 'shrub', 'ground'))
    cls = np.where(tc >= 0.4, cls_of[pick(e['tree_dominant'])],
                   np.where(sc >= 0.3, cls_of[pick(e['shrub_dominant'])],
                            np.where(gc >= 0.3, cls_of[pick(e['ground_dominant'])], 9))).astype(np.uint8)
    cls[(pick(d['sand']) >= 0.5) & (tc < 0.4)] = 10

    col = np.array([c for _, c, _ in KEY], np.float32)[cls]
    hs = nd.gaussian_filter(h, 1.0)
    gz, gx = np.gradient(hs, m)
    shade = np.clip(0.92 + 0.5 * (-gx * 0.7 - gz * 0.7) / np.sqrt(1 + gx * gx + gz * gz), 0.45, 1.25)
    img = col * shade[..., None]
    # contours: where the 100 m band changes to the east or south
    band = np.floor(hs / 100)
    edge = np.zeros(h.shape, bool)
    edge[:, :-1] |= band[:, :-1] != band[:, 1:]
    edge[:-1, :] |= band[:-1, :] != band[1:, :]
    b5 = np.floor(hs / 500)
    bold = np.zeros(h.shape, bool)
    bold[:, :-1] |= b5[:, :-1] != b5[:, 1:]
    bold[:-1, :] |= b5[:-1, :] != b5[1:, :]
    bold = nd.binary_dilation(bold)
    land = ~sea & ~lake
    img = np.where((edge & land)[..., None], img * 0.72 + np.array([90, 60, 30.]) * 0.28, img)
    img = np.where((bold & land)[..., None], img * 0.35 + np.array([90, 55, 25.]) * 0.65, img)
    dep = np.clip(-h / 300, 0, 1)[..., None]
    img = np.where(sea[..., None], np.array([190, 222, 238.]) * (1 - dep) + np.array([70, 120, 175.]) * dep, img)
    for lv in (30, 100, 200):   # depth lines
        s = sea & (nd.binary_dilation(h < -lv) ^ (h < -lv))
        img = np.where(s[..., None], img * 0.75 + np.array([40, 80, 140.]) * 0.25, img)
    img = np.where(lake[..., None], np.array([90, 150, 215.]), img)

    key_w = 430
    im = Image.new('RGB', (h.shape[1] + key_w, h.shape[0]), (255, 255, 255))
    im.paste(Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)), (0, 0))
    dr = ImageDraw.Draw(im)
    rp = os.path.join(args.out, 'rivers.json')
    if os.path.exists(rp):
        for pts in json.load(open(rp)):
            if len(pts) > 1:
                wmax = max(p[3] for p in pts)
                dr.line([(p[0] / m, p[1] / m) for p in pts], fill=(40, 110, 200), width=max(1, min(4, int(round(2 * wmax / m + 0.6)))))
    f_s, f_m, f_l = font(15), font(19), font(26)
    px = 10000 / m
    for i in range(1, int(h.shape[1] / px) + 1):
        dr.line([(i * px, 0), (i * px, h.shape[0])], fill=(60, 60, 60), width=1)
        dr.text((i * px + 4, 4), str(i * 10), fill=(30, 30, 30), font=f_s)
    for i in range(1, int(h.shape[0] / px) + 1):
        dr.line([(0, i * px), (h.shape[1], i * px)], fill=(60, 60, 60), width=1)
        dr.text((4, i * px + 4), str(i * 10), fill=(30, 30, 30), font=f_s)
    # spot heights: the highest point of each 6 km neighbourhood, over 150 m
    r = int(3000 / m)
    top = (h == nd.maximum_filter(h, size=2 * r + 1)) & land & (h >= 150)
    for z, x in zip(*np.nonzero(top)):
        dr.polygon([(x, z - 6), (x - 5, z + 4), (x + 5, z + 4)], fill=(30, 30, 30))
        t = str(int(round(float(h[z, x]))))
        dr.text((x + 8, z - 9), t, fill=(255, 255, 255), font=f_m, stroke_width=3, stroke_fill=(255, 255, 255))
        dr.text((x + 8, z - 9), t, fill=(20, 20, 20), font=f_m)

    x0, y = h.shape[1] + 18, 16
    dr.text((x0, y), 'The island', fill=(0, 0, 0), font=f_l)
    y += 44
    dr.text((x0, y), 'On the ground', fill=(0, 0, 0), font=f_m)
    y += 32
    land_n = max(1, int(land.sum()))
    for i, (name, c, _) in enumerate(KEY):
        dr.rectangle([x0, y, x0 + 34, y + 20], fill=c, outline=(0, 0, 0))
        dr.text((x0 + 46, y), f'{name}  {100 * ((cls == i) & land).sum() / land_n:.0f}%', fill=(0, 0, 0), font=f_s)
        y += 28
    for name, c in (('lake', (90, 150, 215)), ('sea, darker with depth', (130, 170, 205))):
        dr.rectangle([x0, y, x0 + 34, y + 20], fill=c, outline=(0, 0, 0))
        dr.text((x0 + 46, y), name, fill=(0, 0, 0), font=f_s)
        y += 28
    dr.line([(x0, y + 10), (x0 + 34, y + 10)], fill=(40, 110, 200), width=3)
    dr.text((x0 + 46, y), 'river', fill=(0, 0, 0), font=f_s)
    y += 44
    dr.text((x0, y), 'Height', fill=(0, 0, 0), font=f_m)
    y += 32
    for line in ('brown lines every 100 m,', 'bold every 500 m', 'triangles: summits, metres above the sea',
                 f'highest point {int(round(float(h[land].max())))} m', 'sea lines at 30, 100 and 200 m depth'):
        dr.text((x0, y), line, fill=(0, 0, 0), font=f_s)
        y += 24
    y += 20
    dr.text((x0, y), 'Grid', fill=(0, 0, 0), font=f_m)
    y += 32
    for line in ('squares of 10 km', 'numbers are km: x to the east,', 'z to the south', f'land {land_n * m * m / 1e6:.0f} km2'):
        dr.text((x0, y), line, fill=(0, 0, 0), font=f_s)
        y += 24
    y += 16
    dr.line([(x0, y), (x0 + px, y)], fill=(0, 0, 0), width=3)
    dr.text((x0, y + 6), '10 km', fill=(0, 0, 0), font=f_s)
    im.save(png)
    print(f'{png}: {im.width} x {im.height} px, {m} m a pixel; ' +
          ', '.join(f'{n} {100 * ((cls == i) & land).sum() / land_n:.0f}%' for i, (n, _, _) in enumerate(KEY)))


if __name__ == '__main__':
    main()
