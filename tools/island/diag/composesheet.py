"""A compose batch as one picture: each island in plan (shaded, one height scale for all) over its skyline.

  python diag/composesheet.py $ISLAND_WORK/exp/compose/SPEC [OUT.png] [NAME ...]

Plan: north up, the same km per pixel and the same colours for every island (sea dark; land tinted by height,
lit from the north-west). Skyline: the island seen from far off in the east (north to the right), the highest
ground along each line of sight, heights drawn x3 against the lengths (said on the picture); the thin line is
300 m. For reading a composition's general form: what stands over what.
"""
import os, sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, LightSource

TINT = LinearSegmentedColormap.from_list('land', [(0.0, '#5f8f4e'), (0.08, '#86a35c'), (0.25, '#b9b077'), (0.5, '#a58a66'),
                                                  (0.8, '#8d7b72'), (1.0, '#f2f0ee')])
VEX = 3.0


def sheet(root, out, names=None, lab='stage'):
    names = names or sorted(n for n in os.listdir(root) if os.path.exists(os.path.join(root, n, f'lab-{lab}.npz')))
    runs = []
    for n in names:
        d = np.load(os.path.join(root, n, f'lab-{lab}.npz'))
        runs.append((n, d['height'].astype(float), float(d['cell'])))
    top = max(h.max() for _, h, _ in runs)
    hkm = max(h.shape[0] * c for _, h, c in runs) / 1000
    wkm = max(h.shape[1] * c for _, h, c in runs) / 1000
    k = len(runs)
    cols = min(k, 4)
    rows = -(-k // cols)
    sky = top * VEX / 1000 * 1.15                       # the skyline strip's height in the plan's km
    fig = plt.figure(figsize=(cols * 4.0, rows * 4.0 * (hkm + sky) / wkm), facecolor='#0b1b33')
    ls = LightSource(azdeg=315, altdeg=40)
    for i, (n, h, c) in enumerate(runs):
        r, q = divmod(i, cols)
        y0 = 1 - (r + 1) / rows
        fh = 1 / rows
        ax = fig.add_axes([q / cols, y0 + fh * sky / (hkm + sky), 1 / cols, fh * hkm / (hkm + sky)])
        land = h > 0
        rgb = ls.shade(np.where(land, h, 0.0), cmap=TINT, vmin=0, vmax=top, blend_mode='soft', vert_exag=2.0, dx=c, dy=c)[..., :3]
        depth = np.clip(-h / 3000.0, 0, 1)[..., None]
        seac = np.array([0.16, 0.36, 0.52]) * (1 - depth) + np.array([0.04, 0.11, 0.2]) * depth
        rgb = np.where(land[..., None], rgb, seac)
        ax.imshow(rgb, extent=[0, h.shape[1] * c / 1000, h.shape[0] * c / 1000, 0], interpolation='bilinear')
        ax.set_xlim(0, wkm); ax.set_ylim(hkm, 0); ax.axis('off')
        ax.text(0.03, 0.97, f'{n}\n{land.sum() * c * c / 1e6:.0f} km2, top {h.max():.0f} m, {np.mean(h[land] < 300):.0%} under 300 m',
                transform=ax.transAxes, va='top', ha='left', color='white', fontsize=8)
        ax.plot([wkm - 23, wkm - 3], [hkm - 3, hkm - 3], color='white', lw=2)
        ax.text(wkm - 13, hkm - 4.5, '20 km', color='white', ha='center', fontsize=7)
        ax2 = fig.add_axes([q / cols, y0, 1 / cols, fh * sky / (hkm + sky)], facecolor='#0b1b33')
        s = np.maximum(h, 0).max(1)                     # seen from the east: one height per row (north to south)
        z = np.arange(len(s)) * c / 1000
        x = hkm - z                                     # north to the right
        far = np.maximum(h[:, : h.shape[1] // 2], 0).max(1)   # the western half, behind: a paler layer
        ax2.fill_between(x, 0, s * VEX / 1000, color='#93a58a', lw=0)
        ax2.fill_between(x, 0, np.minimum(far, s) * 0 + np.maximum(h[:, h.shape[1] // 2:], 0).max(1) * VEX / 1000, color='#5e7a5a', lw=0)
        ax2.axhline(0.3 * VEX, color='white', lw=0.4, alpha=0.6)
        ax2.axhline(0, color='#2a5c85', lw=2)
        ax2.set_xlim(hkm * (1 - wkm / hkm) / 2, hkm * (1 + wkm / hkm) / 2); ax2.set_ylim(-0.3, sky); ax2.axis('off')
        ax2.set_aspect('equal', adjustable='box', anchor='S')
        ax2.text(0.03, 0.9, f'from the east (S left, N right), heights x{VEX:.0f}', transform=ax2.transAxes, va='top', color='white', fontsize=6)
    fig.savefig(out, dpi=110, facecolor=fig.get_facecolor())
    plt.close(fig)
    return out


if __name__ == '__main__':
    root = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(root, 'sheet.png')
    print(sheet(root, out, sys.argv[3:] or None))
