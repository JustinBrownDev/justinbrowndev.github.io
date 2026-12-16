"""Do the valleys prefer the grid's own directions? (Justin 12-15: 'a preference for the 90 and 45 degree angles of the combs'.)

  python diag/measure/combdir.py NPZ|real-name ... [--grid=240] [--smooth=1] [--png=OUT.png]

For each ground: the axis of every valley cell (the direction ALONG the valley: the Hessian's low-curvature direction of the
height smoothed over one cell, where the cross-valley curvature is concave past --curv, default 2e-4 /m), folded to 0-180 deg.
Printed: the share of valley cells whose axis lies within 11.25 deg of a grid axis (0 / 90: isotropic 25%), of a diagonal
(45 / 135: 25%), of either (50%), and the 4-fold and 8-fold harmonics of the axis (0: none; the sign of the 4-fold says axes
(+) or diagonals (-)). The real islands on the same grid are the control: their valleys have no reason to follow a raster.

THE RULER LEANS TO THE DIAGONALS (12-16): on synthetic valleys of every direction equally (straight V-notches 240-600 m wide)
it reads axis 18-21%, diagonal 33%, 4-fold -0.13..-0.16 at --smooth=1 (axis 22-24%, diagonal 26-29%, 4-fold -0.04..-0.07 at 2),
8-fold 0.00-0.08; Kauai reads 19% / 31% / -0.125. So 'isotropic' on this ruler is those numbers, not 25 / 25 / 0: read the
8-fold, and the axis share against ~20% (more = the grid's rows and columns)."""
import os, sys
import numpy as np
from scipy import ndimage as nd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coastshape


def axes(h, c, curv=2e-4, lo=20.0, sm=1.0):
    s = nd.gaussian_filter(np.where(h > 0, h, 0.0), sm)
    gy, gx = np.gradient(s, c)
    hyy, hyx = np.gradient(gy, c)
    hxy, hxx = np.gradient(gx, c)
    hxy = 0.5 * (hxy + hyx)
    tr, det = hxx + hyy, hxx * hyy - hxy * hxy
    d = np.sqrt(np.maximum(tr * tr / 4 - det, 0.0))
    l1 = tr / 2 + d                                    # the larger curvature: across a valley it is concave up (> 0)
    th = 0.5 * np.arctan2(2 * hxy, hxx - hyy)          # direction of the larger curvature (across the valley)
    m = (h > lo) & (l1 > curv) & (l1 > 2 * np.abs(tr / 2 - d))
    m &= nd.binary_erosion(h > 0, iterations=2)
    return np.degrees(th[m] + np.pi / 2) % 180.0, l1[m], m


def measure(h, c, curv=2e-4, sm=1.0):
    a, w, m = axes(h, c, curv / sm ** 2, sm=sm)
    if a.size < 50:
        return None
    r = np.radians(a)
    d = np.abs((a + 22.5) % 45.0 - 22.5)               # distance to the nearest multiple of 45
    near = d < 11.25
    ax = near & (np.abs((a + 45.0) % 90.0 - 45.0) < 11.25)
    return dict(n=int(a.size), axis=float(ax.mean()), diag=float((near & ~ax).mean()), grid=float(near.mean()),
                h4=float(np.cos(4 * r).mean()), h8=float(np.cos(8 * r).mean()), hist=np.histogram(a, bins=36, range=(0, 180))[0] / a.size)


if __name__ == '__main__':
    g = next((float(x.split('=')[1]) for x in sys.argv if x.startswith('--grid=')), 240.0)
    png = next((x.split('=')[1] for x in sys.argv if x.startswith('--png=')), None)
    coastshape.G = g
    sm = next((float(x.split('=')[1]) for x in sys.argv if x.startswith('--smooth=')), 1.0)   # cells: the scale the axis is read at
    rows = []
    print(f'valley axes against the grid, on {g:.0f} m (isotropic: axis 25%, diagonal 25%, either 50%, harmonics 0)')
    for nm in [x for x in sys.argv[1:] if not x.startswith('--')]:
        lbl = nm.split('::')[1] if '::' in nm else os.path.basename(os.path.dirname(nm)) or nm
        h, c = coastshape.load(nm.split('::')[0])
        o = measure(h, c, sm=sm)
        if o is None:
            print(f'  {lbl:28} too few valley cells'); continue
        rows.append((lbl, o))
        print(f"  {lbl:28} {o['n']:6d} cells: axis {o['axis']*100:4.1f}%  diagonal {o['diag']*100:4.1f}%  either {o['grid']*100:4.1f}%   4-fold {o['h4']:+.3f}  8-fold {o['h8']:+.3f}")
    if png and rows:
        import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(9, 4.5))
        x = np.arange(2.5, 180, 5)
        for lbl, o in rows:
            ax.plot(x, o['hist'] * 100, label=lbl, lw=2)
        ax.axhline(100 / 36, color='0.6', lw=1)
        for v in (0, 45, 90, 135, 180):
            ax.axvline(v, color='0.85', lw=1, zorder=0)
        ax.set_xlabel('valley axis, degrees from east (grid axes at 0 and 90, diagonals at 45 and 135)'); ax.set_ylabel('% of valley cells per 5 degrees')
        ax.set_xticks(range(0, 181, 45)); ax.legend(fontsize=8, frameon=False); ax.set_title('Direction of valleys')
        fig.tight_layout(); fig.savefig(png, dpi=110); print(png)
