"""Pictures to talk over (Comms): each ground on the map's own km grid, north up, so a place can be named by (x, z).

  python diag/measure/gridpic.py OUT.png NPZ[::title[::x,z,label;x,z,label...]] ... [--step=10] [--age]

Each NPZ has height and cell (lab-isle.npz, lab-erosion.npz, a lab-snap); x east, z south, km from the map's north-west
corner (the frame of world.mapKm and world.summitsKm). Labels: points to mark (the summits). --age: a second row, the
surface's age where the file has it. The sea is drawn from the ground's own depth; the shore is the black line."""
import os
import sys

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource

if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    step = next((float(a.split('=')[1]) for a in sys.argv if a.startswith('--step=')), 10.0)
    age = '--age' in sys.argv
    out, items = args[0], [a.split('::') for a in args[1:]]
    n = len(items)
    rows = 2 if age else 1
    fig, ax = plt.subplots(rows, n, figsize=(6.4 * n, 7.6 * rows), squeeze=False)
    for k, it in enumerate(items):
        z = np.load(it[0])
        h, c = z['height'].astype(float), float(z['cell'])
        H, W = h.shape
        ext = (0, W * c / 1e3, H * c / 1e3, 0)
        top = max(h.max(), 500.0)
        rgb = LightSource(315, 35).shade(np.where(h > 0, h, 0.0), plt.cm.gist_earth, vert_exag=2, dx=c, dy=c, vmin=-0.35 * top, vmax=1.05 * top)
        sea = plt.cm.Blues_r(np.clip(1 + h / 3000.0, 0.15, 0.85))
        rgb = np.where((h > 0)[..., None], rgb, sea)
        for r in range(rows):
            a = ax[r, k]
            if r == 0:
                a.imshow(rgb, extent=ext)
            else:
                if 'age' in z.files:
                    im = a.imshow(np.where(h > 0, np.log10(np.maximum(z['age'], 1.0)), np.nan), extent=ext, cmap='inferno_r', vmin=0.5, vmax=3.5)
                    plt.colorbar(im, ax=a, shrink=0.6, label='surface age, log10 kyr')
                else:
                    a.axis('off'); continue
            a.contour(np.linspace(0, ext[1], W), np.linspace(0, ext[2], H), h, [0], colors='k', linewidths=0.6)
            a.set_xticks(np.arange(0, ext[1] + 1, step)); a.set_yticks(np.arange(0, ext[2] + 1, step))
            a.grid(color='w', alpha=0.35, lw=0.5)
            a.set_xlabel('x km (east)'); a.set_ylabel('z km (south)')
            a.annotate('N', xy=(0.95, 0.97), xytext=(0.95, 0.89), xycoords='axes fraction', ha='center', color='w', fontsize=12,
                       arrowprops=dict(arrowstyle='->', color='w'))
            if len(it) > 2:
                for p in it[2].split(';'):
                    x, zz, lb = p.split(',')
                    a.plot(float(x), float(zz), 'r^', ms=6); a.text(float(x) + 1, float(zz) - 1, lb, color='r', fontsize=10, weight='bold')
        # the map's NAME (Comms): batch-run, e.g. tongue7-s1 (a snapshot: tongue7-s1@0900), so Justin can say which one
        run = os.path.dirname(os.path.abspath(it[0])); base = os.path.basename(it[0])
        name = os.path.basename(os.path.dirname(run)) + '-' + os.path.basename(run).split('-')[0] + (('@' + base[9:13]) if base.startswith('lab-snap-') else '')
        desc = it[1] if len(it) > 1 and it[1] else os.path.basename(run)
        ax[0, k].set_title(f'{name}\n{desc}\ntop {h.max():.0f} m, land {(h > 0).sum() * c * c / 1e6:.0f} km2', fontsize=11)
        ax[0, k].text(0.02, 0.98, name, transform=ax[0, k].transAxes, ha='left', va='top', fontsize=15, fontweight='bold', color='white', bbox=dict(facecolor='black', alpha=0.6, pad=3, lw=0))
    fig.suptitle('Figure ' + os.path.splitext(os.path.basename(out))[0], fontsize=14, fontweight='bold', x=0.01, ha='left')
    fig.tight_layout(rect=(0, 0, 1, 0.97)); fig.savefig(out, dpi=75); print(out)
