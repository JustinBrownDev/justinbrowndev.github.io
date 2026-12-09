"""The volume's own process as a film: the weathering front eating into the
rock of a block, from the surface it starts at (S) to the final form.

usage: python diag/volume_film.py BAKEDIR OUT.gif --region x0,z0,x1,z1
           [--frames 12] [--azimuth 225] [--elevation 32] [--width 900]
           [--fps 4] [--hold 2.5]

The volume isn't simulated through the run: bake-volume gives the 2D bake's
final ground its 3D form once, with a front that runs a fixed time
(volume.weatherMeters) through the rock at the rock's own speed (soft beds,
joints, rotted rock and soluble layers faster), then the waves' notches,
the old voids (lava tubes, flank-margin caves) and the collapse rule. This
re-runs exactly that pass on the chunks of `region` (BAKEDIR must hold a
prepared volume: volume-prep/, as bake-volume leaves it) with a share of
the time, 1/frames .. 1, and draws the rock's surface at each share
(marching cubes, the final frame of reference: each column moved by the
rock's offset as the bake does). The loose material (soil, scree, sand) is
not shown: this is the rock. Rock below today's sea level is tinted blue.
Nothing is written into BAKEDIR."""
import argparse
import importlib.util
import json
import math
import os
import sys
import time

import numpy as np
import numba as nb
from PIL import Image, ImageDraw, ImageFont
from skimage.measure import marching_cubes

HERE = os.path.dirname(os.path.abspath(__file__))
ISL = os.path.dirname(HERE)
sys.path.insert(0, ISL)


def load_bake_volume():
    spec = importlib.util.spec_from_file_location('bake_volume', os.path.join(ISL, 'bake-volume.py'))
    bv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bv)
    return bv


@nb.njit(cache=True)
def raster(px, py, pz, tris, col, W, H):
    """Flat-coloured triangles into a z-buffered image (smaller pz is nearer)."""
    img = np.empty((H, W, 3), np.uint8)
    img[:, :, 0] = 232; img[:, :, 1] = 236; img[:, :, 2] = 238
    zb = np.full((H, W), np.inf)
    for t in range(tris.shape[0]):
        a, b, c = tris[t, 0], tris[t, 1], tris[t, 2]
        x0, y0, x1, y1, x2, y2 = px[a], py[a], px[b], py[b], px[c], py[c]
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-12:
            continue
        xa = max(0, int(math.floor(min(x0, x1, x2)))); xb = min(W - 1, int(math.ceil(max(x0, x1, x2))))
        ya = max(0, int(math.floor(min(y0, y1, y2)))); yb = min(H - 1, int(math.ceil(max(y0, y1, y2))))
        for yy in range(ya, yb + 1):
            for xx in range(xa, xb + 1):
                sx, sy = xx + 0.5, yy + 0.5
                w0 = ((y1 - y2) * (sx - x2) + (x2 - x1) * (sy - y2)) / den
                w1 = ((y2 - y0) * (sx - x2) + (x0 - x2) * (sy - y2)) / den
                w2 = 1.0 - w0 - w1
                if w0 < 0 or w1 < 0 or w2 < 0:
                    continue
                z = w0 * pz[a] + w1 * pz[b] + w2 * pz[c]
                if z < zb[yy, xx]:
                    zb[yy, xx] = z
                    img[yy, xx, 0] = col[t, 0]; img[yy, xx, 1] = col[t, 1]; img[yy, xx, 2] = col[t, 2]
    return img


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('bake')
    ap.add_argument('out')
    ap.add_argument('--region', required=True, help='x0,z0,x1,z1 in metres (whole chunks are run)')
    ap.add_argument('--frames', type=int, default=12)
    ap.add_argument('--azimuth', type=float, default=225)
    ap.add_argument('--elevation', type=float, default=32)
    ap.add_argument('--width', type=int, default=900)
    ap.add_argument('--fps', type=float, default=4)
    ap.add_argument('--hold', type=float, default=2.5)
    args = ap.parse_args()

    bv = load_bake_volume()
    cfg = json.load(open(os.path.join(ISL, 'island.json')))
    meta = json.load(open(os.path.join(args.bake, 'island.meta.json')))
    step = meta['metersPerSample']
    prep = os.path.join(args.bake, 'volume-prep')
    shape = np.load(os.path.join(prep, 'E.npy'), mmap_mode='r').shape
    bv._init(args.bake, cfg, step, shape)
    bv.G['film'] = True
    h, C, M = bv.chunk_cells(cfg)
    x0, z0, x1, z1 = (float(v) for v in args.region.split(','))
    cxs = range(int(x0 // (C * h)), int(math.ceil(x1 / (C * h))))
    czs = range(int(z0 // (C * h)), int(math.ceil(z1 / (C * h))))
    nx, nz = len(cxs) * C, len(czs) * C
    X0, Z0 = cxs[0] * C * h, czs[0] * C * h
    bias = np.load(os.path.join(prep, 'bias.npy'), mmap_mode='r')
    E2d = np.load(os.path.join(prep, 'E.npy'), mmap_mode='r')
    print(f'{len(cxs) * len(czs)} chunks ({nx * h / 1000:.2f} x {nz * h / 1000:.2f} km, {h:g} m voxels), {args.frames} frames')

    # the view (as diag/animate.py): x east, n north
    A, Ev = np.radians(args.azimuth), np.radians(args.elevation)
    fe, fn = -np.sin(A), -np.cos(A)
    re_, rn = fn, -fe
    sun = np.array([np.sin(np.radians(315)) * np.cos(np.radians(40)), np.sin(np.radians(40)),
                    np.cos(np.radians(315)) * np.cos(np.radians(40))])   # (east, up, north)
    try:
        font = ImageFont.load_default(size=15)
    except TypeError:
        font = ImageFont.load_default()

    shots, frame_box = [], None
    for fi in range(1, args.frames + 1):
        tau = fi / args.frames
        bv.G['thrScale'] = tau
        t0 = time.time()
        parts, kmin, kmax = [], 10 ** 9, -10 ** 9
        for a, cx in enumerate(cxs):
            for b, cz in enumerate(czs):
                res = bv.rock_chunk((cx, cz, True, False))
                if res is None:
                    continue
                f, fallen, k0, _, _ = res
                core = np.asarray(f[M:M + C, M:M + C, :])
                parts.append((a, b, k0, core))
                kmin, kmax = min(kmin, k0), max(kmax, k0 + core.shape[2])
        lim = 2 * h
        Fv = np.full((nx, nz, kmax - kmin + 2), lim, np.float32)   # air above
        Fv[:, :, 0] = -lim                                       # rock below
        for a, b, k0, core in parts:
            k = k0 - kmin
            Fv[a * C:(a + 1) * C, b * C:(b + 1) * C, k:k + core.shape[2]] = core
            Fv[a * C:(a + 1) * C, b * C:(b + 1) * C, :k] = -lim
        verts, faces, _, _ = marching_cubes(Fv, 0.0, spacing=(h, h, h))
        x = X0 + verts[:, 0]
        z = Z0 + verts[:, 1]
        # into the final frame: each column moves by the rock's offset, as the bake does (Rmin - bias)
        ci, ri = np.clip((x / step).astype(int), 0, shape[1] - 1), np.clip((z / step).astype(int), 0, shape[0] - 1)
        y = kmin * h + verts[:, 2] - np.asarray(bias)[ri, ci]
        # outward normals (toward the air, where the field grows), per face
        p0, p1, p2 = (np.c_[x, y, -z][faces[:, q]] for q in range(3))   # (east, up, north)
        nrm = np.cross(p1 - p0, p2 - p0)
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
        cen = (p0 + p1 + p2) / 3
        # the field's gradient at the centre says which side is air: flip faces that point into the rock
        gi = np.clip(((cen[:, 0] - X0) / h).astype(int), 1, nx - 2)
        gj = np.clip(((-cen[:, 2] - Z0) / h).astype(int), 1, nz - 2)
        gk = np.clip(((cen[:, 1] + np.asarray(bias)[ri[faces[:, 0]], ci[faces[:, 0]]] - kmin * h) / h).astype(int), 1, Fv.shape[2] - 2)
        gx = Fv[gi + 1, gj, gk] - Fv[gi - 1, gj, gk]
        gz = Fv[gi, gj + 1, gk] - Fv[gi, gj - 1, gk]
        gy = Fv[gi, gj, gk + 1] - Fv[gi, gj, gk - 1]
        flip = (nrm[:, 0] * gx + nrm[:, 1] * gy - nrm[:, 2] * gz) < 0
        nrm[flip] *= -1
        light = np.clip(nrm @ sun, 0, 1) * 0.7 + 0.3
        # colour: rock grey, warmer where it is the 2D bedrock's own top (within a few m of E), blue under the sea
        Ey = np.asarray(E2d)[ri, ci]
        yc = y[faces].mean(1)
        base = np.where((np.abs(yc - Ey[faces].mean(1)) < 6)[:, None], [[150, 138, 120]], [[128, 124, 118]]).astype(np.float64)
        under = np.clip(-yc / 30, 0, 1)[:, None]
        base = base * (1 - 0.7 * under) + np.array([[40, 90, 130.0]]) * 0.7 * under
        col = np.clip(base * light[:, None], 0, 255).astype(np.uint8)
        # project
        d = x * fe + (-z) * fn
        u = x * re_ + (-z) * rn
        v = -d * np.sin(Ev) - y * np.cos(Ev)
        depth = d * np.cos(Ev) - y * np.sin(Ev)
        if frame_box is None:   # (fixed for the film from the first frame's extent, with room for the front)
            ss = 2
            pad = 0.08 * (u.max() - u.min())
            frame_box = (u.min() - pad, u.max() + pad, v.min() - 2 * pad, v.max() + pad, ss)
        umin, umax, vmin, vmax, ss = frame_box
        scale = args.width * ss / (umax - umin)
        W, H = int(args.width * ss), int((vmax - vmin) * scale)
        img = raster((u - umin) * scale, (v - vmin) * scale, depth, faces.astype(np.int64), col, W, H)
        im = Image.fromarray(img).resize((args.width, H // ss), Image.LANCZOS)
        dr = ImageDraw.Draw(im)
        dr.text((12, 10), f'weathering front: {tau * 100:.0f}% of its time', fill=(30, 30, 30), font=font)
        dr.text((12, 30), 'rock only (soil, scree and sand not shown); blue: below today\'s sea level', fill=(90, 90, 90), font=font)
        shots.append(im)
        print(f'frame {fi}/{args.frames}: {len(faces)} triangles, {time.time() - t0:.0f} s', flush=True)
    strip = Image.new('RGB', (shots[0].width, shots[0].height * 2))
    strip.paste(shots[0], (0, 0)); strip.paste(shots[-1], (0, shots[0].height))
    pal = strip.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    q = [s.quantize(palette=pal, dither=Image.Dither.FLOYDSTEINBERG) for s in shots]
    dur = int(1000 / args.fps)
    q[0].save(args.out, save_all=True, append_images=q[1:], duration=[dur] * (len(q) - 1) + [int(args.hold * 1000)],
              loop=0, optimize=True, disposal=1)
    shots[-1].save(os.path.splitext(args.out)[0] + '-last.png')
    print(f'{args.out}: {len(q)} frames, {os.path.getsize(args.out) / 1e6:.1f} MB')


if __name__ == '__main__':
    main()
