"""The 2D evolution as an isometric animation (GIF) from a bake's frames.npz
(frames.py: the ground every few steps on one coarse grid).

usage: python diag/animate.py BAKEDIR OUT.gif [--azimuth 225] [--elevation 30]
           [--exaggeration 2.5] [--width 900] [--fps 12] [--stride 1]
           [--mode surface|change] [--window x0,z0,x1,z1] [--hold 2.0]

Each frame is the ground as a hill-shaded surface seen from `azimuth`
(degrees clockwise from north: 225 = from the south-west) and `elevation`
degrees up, heights times `exaggeration`. The sea is a flat water surface at
that step's sea level, tinted by depth. Colours: bare rock grey, the loose
layer olive, sand pale, and the run's layers (reef limestone, lava,
duricrust, beachrock, eolianite) in their island.json colours where they are
bare. --mode change colours the land by what happened since the previous
frame (red: worn down, blue: built up; per step). A gauge at the bottom
shows the sea level through the run."""
import argparse
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import timeline  # noqa: E402


def hexrgb(s):
    return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], np.float64)


ROCK, SOIL, SAND = hexrgb('8b847a'), hexrgb('6f7d47'), hexrgb('d9c897')
SHALLOW, DEEP = hexrgb('3f8f9a'), hexrgb('16405e')


def colours(F, i, mats, mode, prev):
    h, soil, sand, mat, water = F['height'][i], F['soil'][i].astype(np.float64), F['sand'][i].astype(np.float64), F['mat'][i], F['water'][i]
    L = float(F['seaLevel'][i])
    c = ROCK + (SOIL - ROCK) * np.clip(soil / 1.5, 0, 1)[..., None]
    c = np.where((sand > 0.5)[..., None] & (soil > 0.3)[..., None], SAND, c)
    bare = soil < 0.5
    for m, col in mats.items():
        c = np.where(((mat == m) & bare)[..., None], col, c)
    if mode == 'change' and prev is not None:
        dh = (h - prev[0]) / max(prev[1], 1)   # m a step
        r = np.clip(-dh / 0.5, 0, 1)[..., None]
        b = np.clip(dh / 0.5, 0, 1)[..., None]
        c = c * (1 - r - b) + np.array([200, 40, 30.0]) * r + np.array([40, 90, 210.0]) * b
    depth = np.maximum(L - h, 0)
    a = (1 - np.exp(-depth / 25))[..., None]
    sea_c = SHALLOW + (DEEP - SHALLOW) * np.clip(depth / 400, 0, 1)[..., None]
    c = np.where(water[..., None], c * (1 - a) + sea_c * a, c)
    return c, np.where(water, np.maximum(h, L), h)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('bake')
    ap.add_argument('out')
    ap.add_argument('--azimuth', type=float, default=225)
    ap.add_argument('--elevation', type=float, default=30)
    ap.add_argument('--exaggeration', type=float, default=2.5)
    ap.add_argument('--width', type=int, default=900)
    ap.add_argument('--fps', type=float, default=12)
    ap.add_argument('--stride', type=int, default=1)
    ap.add_argument('--hold', type=float, default=2.0, help='seconds the last frame stays')
    ap.add_argument('--mode', choices=('surface', 'change'), default='surface')
    ap.add_argument('--window', default=None, help='x0,z0,x1,z1 in metres')
    args = ap.parse_args()

    F = dict(np.load(os.path.join(args.bake, 'frames.npz')))
    cell = float(F['cellMeters'])
    n = len(F['step'])
    idx = list(range(0, n, args.stride))
    if idx[-1] != n - 1:
        idx.append(n - 1)
    if args.window:
        x0, z0, x1, z1 = (float(v) for v in args.window.split(','))
        r0, r1, c0, c1 = int(z0 // cell), int(np.ceil(z1 / cell)), int(x0 // cell), int(np.ceil(x1 / cell))
        for k in ('height', 'soil', 'sand', 'mat', 'water'):
            F[k] = F[k][:, r0:r1, c0:c1]
    H, W = F['height'].shape[1:]
    cfg = json.load(open(os.path.join(os.path.dirname(HERE), 'island.json')))
    mats = {timeline.MID[k]: hexrgb(v['color']) for k, v in cfg.get('materials', {}).items()
            if isinstance(v, dict) and k in timeline.MID and 'color' in v}

    # the view: x east, n north; d grows away from the camera
    A, E = np.radians(args.azimuth), np.radians(args.elevation)
    fe, fn = -np.sin(A), -np.cos(A)          # looking from the azimuth toward the centre
    re_, rn = fn, -fe
    zz, xx = np.mgrid[0:H, 0:W]
    X, N = xx * cell, -zz * cell
    d = X * fe + N * fn
    u = X * re_ + N * rn
    ex = args.exaggeration
    ymax = float(np.percentile(F['height'][-1], 99.9))
    vmin = (-d * np.sin(E) - ymax * ex * np.cos(E)).min()
    vmax = (-d * np.sin(E) - (-500) * ex * np.cos(E)).max()
    ss = 2   # supersampling
    scale = args.width * ss / (u.max() - u.min())
    PW, PH = int(args.width * ss), int((vmax - vmin) * scale) + 4 + 60 * ss   # (room for the gauge below)
    # quads (r, c) .. (r + 1, c + 1), far to near
    qd = (d[:-1, :-1] + d[1:, 1:]) / 2
    order = np.argsort(-qd.ravel(), kind='stable')
    qr, qc = np.unravel_index(order, (H - 1, W - 1))
    sun = np.array([np.sin(np.radians(315)) * np.cos(np.radians(40)), np.sin(np.radians(40)),
                    np.cos(np.radians(315)) * np.cos(np.radians(40))])   # (east, up, north)
    try:
        font = ImageFont.load_default(size=15)
    except TypeError:
        font = ImageFont.load_default()
    total = int(F['total'])
    seas = F['seaLevel'].astype(np.float64)

    frames, prev = [], None
    for k, i in enumerate(idx):
        col, y = colours(F, i, mats, args.mode, prev)
        prev = (F['height'][i], (F['step'][i] - F['step'][idx[k - 1]]) if k else 1)
        gz, gx = np.gradient(y * ex, cell)             # rows run south: d/dz
        nrm = np.stack([-gx, np.ones_like(y), gz], -1)  # (east, up, north)
        nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
        shade = np.clip(nrm @ sun, 0, 1) * 0.75 + 0.35
        col = np.clip(col * shade[..., None], 0, 255)
        qcol = (col[:-1, :-1] + col[1:, :-1] + col[:-1, 1:] + col[1:, 1:]) / 4
        px = (u - u.min()) * scale
        py = (-d * np.sin(E) - y * ex * np.cos(E) - vmin) * scale
        img = Image.new('RGB', (PW, PH), (232, 236, 238))
        dr = ImageDraw.Draw(img)
        qcol_i = qcol.astype(np.uint8)
        for r, c in zip(qr, qc):
            dr.polygon([(px[r, c], py[r, c]), (px[r, c + 1], py[r, c + 1]), (px[r + 1, c + 1], py[r + 1, c + 1]),
                        (px[r + 1, c], py[r + 1, c])], fill=tuple(qcol_i[r, c]))
        img = img.resize((args.width, PH // ss), Image.LANCZOS)
        # labels and the sea-level gauge
        dr = ImageDraw.Draw(img)
        L = seas[i]
        dr.text((12, 10), f'step {int(F["step"][i])} / {total}    sea level {L:+.0f} m', fill=(30, 30, 30), font=font)
        gx0, gx1, gy0, gy1 = 12, img.width - 12, img.height - 34, img.height - 10
        dr.rectangle([gx0, gy0, gx1, gy1], outline=(150, 150, 150))
        lo, hi = min(seas.min(), -1), max(seas.max(), 1)
        pts = [(gx0 + (gx1 - gx0) * F['step'][j] / total, gy1 - (gy1 - gy0) * (seas[j] - lo) / (hi - lo)) for j in range(n)]
        dr.line(pts, fill=(40, 90, 160), width=1)
        mx = gx0 + (gx1 - gx0) * F['step'][i] / total
        dr.line([(mx, gy0), (mx, gy1)], fill=(200, 60, 40), width=2)
        frames.append(img)
        print(f'\rframe {k + 1}/{len(idx)}', end='', flush=True)
    print()
    # one palette for the whole film (no flicker)
    strip = Image.new('RGB', (frames[0].width, frames[0].height * 3))
    for j, f in enumerate((frames[0], frames[len(frames) // 2], frames[-1])):
        strip.paste(f, (0, j * frames[0].height))
    pal = strip.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    q = [f.quantize(palette=pal, dither=Image.Dither.FLOYDSTEINBERG) for f in frames]
    dur = int(1000 / args.fps)
    q[0].save(args.out, save_all=True, append_images=q[1:], duration=[dur] * (len(q) - 1) + [int(args.hold * 1000)],
              loop=0, optimize=True, disposal=1)
    print(f'{args.out}: {len(q)} frames, {os.path.getsize(args.out) / 1e6:.1f} MB')


if __name__ == '__main__':
    main()
