"""Fill versus drowning: the low flat ground a drowned island has made, and where it lies.

  python diag/measure/floors.py NAME_OR_NPZ ... [--z=10] [--pic=OUT.png] [--water]   (--water: the land draining through each of the three best-fed floors)

A floor is land under Z m (default 10; the real DEMs are good to a few metres, and they are surface models: a mangal's
canopy reads 10-20 m too high, so real swamp is under-counted) and gentler than 3 deg, in patches over 0.3 km2.
A bay is the sea inside the shore closed over 3 km (coastshape's). Each floor is a bay-head floor if it touches bay
water, else an open-coast plain. Printed:
  low      floors' share of the land, and km2
  head     the share of the floors that are at bay heads
  fill     bay-head floors / (bay-head floors + bay water): how far the fill has gone against the drowning (1 = filled)
  largest  the largest floor, km2, and how far inland it reaches from the shore, m
  reach90  floors' reach inland, 90th percentile of their cells, m
  grade    the floors' median slope, m a km
  loose    (labs with soil saved) loose ground under the floors, mean m; and under the bay water"""
import os
import sys

import numpy as np
import scipy.ndimage as nd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coastshape   # noqa: E402


def load(nm):
    """Native cells (coastshape.load averages to its own grid); loose ground too where the lab saved it."""
    if nm.endswith('.npz'):
        d = np.load(nm)
        return d['height'].astype(float), float(d['cell']), (d['soil'].astype(float) if 'soil' in d.files else None)
    h, c = coastshape.load(nm)
    return h, c, None


def measure(h, c, loose=None, z=10.0, full=False):
    lab, n = nd.label(h > 0)
    if n == 0:
        return None
    land = lab == (np.argmax(nd.sum(h > 0, lab, range(1, n + 1))) + 1)
    gy, gx = np.gradient(np.where(land, h, 0.0), c)
    slope = np.degrees(np.arctan(np.hypot(gy, gx)))
    low = land & (h < z) & (slope < 3)
    fl, k = nd.label(low)
    if k:
        a = nd.sum(low, fl, range(1, k + 1)) * c * c / 1e6
        keep = np.zeros(k + 1, bool)
        keep[1:] = a >= 0.3
        low = keep[fl]
    r = max(1, int(round(3000 / c)))
    pad = np.pad(land, r)
    closed = nd.binary_erosion(nd.binary_dilation(pad, coastshape.disk(r)), coastshape.disk(r))[r:-r, r:-r] if hasattr(coastshape, 'disk') else land
    bay = closed & ~land
    # (a bay proper: water more than 400 m inside the closed outline, and all the water joined to it; not the slivers
    # the closing leaves along any crinkled shore)
    core = bay & (nd.distance_transform_edt(closed) * c > 400)
    bl, bn = nd.label(bay)
    if bn:
        ok = np.zeros(bn + 1, bool)
        ok[np.unique(bl[core])] = True
        ok[0] = False
        bay = ok[bl]
    inland = nd.distance_transform_edt(land) * c
    fl, k = nd.label(low)
    near_bay = nd.binary_dilation(bay, iterations=2)
    head = np.zeros_like(low)
    areas, reaches = [], []
    for i in range(1, k + 1):
        m = fl == i
        areas.append(m.sum() * c * c / 1e6)
        reaches.append(float(inland[m].max()))
        if (m & near_bay).any():
            head |= m
    km2 = lambda m: float(m.sum() * c * c / 1e6)
    out = dict(land=km2(land), low=km2(low), lowShare=km2(low) / max(km2(land), 1e-9), n=k,
               headShare=km2(head) / max(km2(low), 1e-9), bay=km2(bay),
               fill=km2(head) / max(km2(head) + km2(bay), 1e-9),
               largest=max(areas) if areas else 0.0, largestReach=reaches[int(np.argmax(areas))] if areas else 0.0,
               reach90=float(np.percentile(inland[low], 90)) if low.any() else 0.0,
               grade=float(np.median(np.tan(np.radians(slope[low]))) * 1000) if low.any() else 0.0)
    if loose is not None:
        out['looseFloor'] = float(loose[low].mean()) if low.any() else 0.0
        out['looseBay'] = float(loose[bay].mean()) if bay.any() else 0.0
    if full:
        out.update(_land=land, _low=low, _head=head, _bay=bay)
    return out


def water(h, c, m, top=3):
    """The water that reaches each floor (the measure's own masks, full=True): the land draining through it
    (routed on the ground as it is; km2, and as a share of the island), the streams entering it from above
    with over 1 km2 behind them, and the largest of those. A swamp needs both the flat ground and the water."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
    import hydro
    land, low = m['_land'], m['_low']
    out_ = ~land
    f, order = hydro.route(np.where(land, h, np.minimum(h, 0.0)), out_)
    recv, _ = hydro.receivers(f, out_)
    A = hydro.accumulate(order, recv, (land * c * c / 1e6).ravel().astype(np.float64))
    fl, k = nd.label(low)
    flr = fl.ravel()
    src = np.nonzero(recv >= 0)[0]
    to = recv[src]
    rows = []
    for i in range(1, k + 1):
        leave = src[(flr[src] == i) & (flr[to] != i)]
        enter = src[(flr[src] != i) & (flr[to] == i)]
        big = A[enter][A[enter] >= 1.0]
        rows.append((float((flr == i).sum() * c * c / 1e6), float(A[leave].sum()), int(len(big)), float(big.max()) if len(big) else 0.0))
    rows.sort(key=lambda r: -r[1])
    return [dict(km2=r[0], through=r[1], share=r[1] / max(m['land'], 1e-9), streams=r[2], largest=r[3]) for r in rows[:top]]


def line(nm, m):
    s = (f"{nm[:26]:26} {m['land']:6.0f} km2 | low {m['lowShare']*100:4.1f}% = {m['low']:5.1f} km2 in {m['n']:3d} | at bay heads {m['headShare']*100:3.0f}%"
         f" | bay water {m['bay']:5.1f} km2, fill {m['fill']:.2f} | largest {m['largest']:5.1f} km2, in {m['largestReach']:5.0f} m"
         f" | reach90 {m['reach90']:5.0f} m | grade {m['grade']:4.1f} m/km")
    if 'looseFloor' in m:
        s += f" | loose {m['looseFloor']:4.0f} m under floors, {m['looseBay']:4.0f} m under bays"
    return s


if __name__ == '__main__':
    z = next((float(a.split('=')[1]) for a in sys.argv if a.startswith('--z=')), 10.0)
    pic = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--pic=')), None)
    names = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not names:
        sys.exit(__doc__)
    rows = []
    for nm in names:
        h, c, loose = load(nm)
        m = measure(h, c, loose, z, full=bool(pic))
        lbl = os.path.basename(os.path.dirname(nm)) if nm.endswith('.npz') else nm
        print(line(lbl, m))
        if '--water' in sys.argv:
            for w_ in water(h, c, measure(h, c, loose, z, full=True)):
                print(f"    floor of {w_['km2']:5.1f} km2: {w_['through']:6.1f} km2 of land drains through it ({w_['share']*100:4.1f}% of the island), {w_['streams']} streams over 1 km2 enter, the largest {w_['largest']:.1f} km2")
        rows.append((lbl, h, c, m))
    if pic:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        from matplotlib.colors import LightSource, ListedColormap
        cols = min(len(rows), 4)
        nr = -(-len(rows) // cols)
        fig, ax = plt.subplots(nr, cols, figsize=(5.5 * cols, 5.9 * nr), squeeze=False)
        for a in ax.ravel():
            a.axis('off')
        for a, (lbl, h, c, m) in zip(ax.ravel(), rows):
            ys, xs = np.where(m['_land'])
            p = int(2500 / c)
            sl = (slice(max(ys.min() - p, 0), ys.max() + p), slice(max(xs.min() - p, 0), xs.max() + p))
            hh = h[sl]
            a.axis('on')
            a.set_facecolor('#dbe7f1')
            a.imshow(np.where(m['_land'][sl], LightSource(315, 40).hillshade(hh, dx=c, dy=c, vert_exag=2), np.nan), cmap='gray', vmin=0, vmax=1)
            ov = np.full(hh.shape, np.nan)
            ov[m['_bay'][sl]] = 0
            ov[m['_low'][sl]] = 1
            ov[m['_head'][sl]] = 2
            a.imshow(ov, cmap=ListedColormap(['#2b6cb0', '#d9a514', '#2e9e4f']), vmin=0, vmax=2, alpha=0.8)
            a.set_title(f"{lbl}\nfloors {m['lowShare']*100:.1f}% of the land, {m['headShare']*100:.0f}% at bay heads; fill {m['fill']:.2f}", fontsize=10)
            a.set_xticks([]); a.set_yticks([])
        fig.suptitle(f'Floors: land under {z:.0f} m and gentler than 3 deg. Green: at a bay head. Yellow: open-coast plain. Blue: bay water.', fontsize=12)
        fig.tight_layout()
        fig.savefig(pic, dpi=70)
