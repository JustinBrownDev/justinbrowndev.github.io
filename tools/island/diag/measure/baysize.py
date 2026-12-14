"""Bay sizes: the same bay water as floors.py --water (sea inside the outline closed at 3 km, joined to water >400 m in).
Per bay: km2, width (twice the widest inscribed radius, m), reach (the farthest it lies in from the closed outline, m;
not along the bay's axis), centroid (x, z) km. Also bay water within a circle: --at=X,Z,R (km), repeatable.
Written at the office (2026-12-14, bay4). It repeats floors.py's bay mask: if floors' closing or core rule changes,
this follows.
Usage: baysize.py [--at=55,25,20] NAME::path/lab-isle.npz ..."""
import sys, numpy as np, scipy.ndimage as nd
def disk(r):
    y, x = np.ogrid[-r:r + 1, -r:r + 1]; return x * x + y * y <= r * r
def bays(h, c):
    lab, n = nd.label(h > 0)
    land = lab == (np.argmax(nd.sum(h > 0, lab, range(1, n + 1))) + 1)
    r = max(1, int(round(3000 / c)))
    pad = np.pad(land, r)
    closed = nd.binary_erosion(nd.binary_dilation(pad, disk(r)), disk(r))[r:-r, r:-r]
    bay = closed & ~land
    din = nd.distance_transform_edt(closed) * c
    core = bay & (din > 400)
    bl, bn = nd.label(bay)
    ok = np.zeros(bn + 1, bool); ok[np.unique(bl[core])] = True; ok[0] = False
    bay = ok[bl]
    bl, bn = nd.label(bay)
    wid = nd.distance_transform_edt(bay) * c
    out = []
    for i in range(1, bn + 1):
        m = bl == i
        zz, xx = np.nonzero(m)
        out.append(dict(km2=m.sum() * c * c / 1e6, width=2 * wid[m].max(), reach=din[m].max(),
                        x=xx.mean() * c / 1000, z=zz.mean() * c / 1000))
    return bay, sorted(out, key=lambda b: -b['km2'])
if __name__ == '__main__':
    at = [tuple(map(float, a.split('=')[1].split(','))) for a in sys.argv if a.startswith('--at=')]
    for nm in [a for a in sys.argv[1:] if not a.startswith('--')]:
        name, path = nm.split('::') if '::' in nm else (nm, nm)
        d = np.load(path); h = d['height'].astype(float); c = float(d['cell'])
        bay, bs = bays(h, c)
        zz, xx = np.mgrid[0:h.shape[0], 0:h.shape[1]] * c / 1000
        tot = bay.sum() * c * c / 1e6
        s = f"{name:4} bay water {tot:6.1f} km2 in {len(bs):3d}"
        for (X, Z, R) in at:
            s += f" | within {R:.0f} km of ({X:.0f},{Z:.0f}) {(bay & ((xx - X) ** 2 + (zz - Z) ** 2 <= R * R)).sum() * c * c / 1e6:6.1f} km2"
        print(s)
        print("     five largest: " + " | ".join(f"{b['km2']:5.1f} km2 w {b['width']:4.0f} m in {b['reach']:4.0f} m at ({b['x']:.0f},{b['z']:.0f})" for b in bs[:5]))
