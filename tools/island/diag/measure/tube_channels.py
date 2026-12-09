"""Where do lava tubes meet the water? (openings: does a stream reach a tube mouth?)
python diag/measure/tube_channels.py BAKE
For every tube point: the present rock surface (volume-prep E) above its roof;
an entrance where the roof is within ENTRY m of that surface. At entrances:
how many lie on a channel (2D drainage >= --km2 from volume.npz's height and
rain), how deep the loose layer over them is (loose.npy: fill that seals a
mouth), and the angle between the tube and the channel there."""
import os, sys, json, argparse
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import hydro, erode  # noqa

ap = argparse.ArgumentParser()
ap.add_argument('bake'); ap.add_argument('--km2', type=float, default=0.1); ap.add_argument('--entry', type=float, default=5.0)
a = ap.parse_args()
meta = json.load(open(os.path.join(a.bake, 'island.meta.json')))
step = meta['metersPerSample']
prep = os.path.join(a.bake, 'volume-prep')
E = np.load(os.path.join(prep, 'E.npy'), mmap_mode='r')
loose = np.load(os.path.join(prep, 'loose.npy'), mmap_mode='r')
d = np.load(os.path.join(a.bake, 'volume.npz'))
H, rain, sea = d['height'].astype(np.float64), d['rain'].astype(np.float64), d['sea']
f, order = hydro.route(H, sea)
A = hydro.accumulate_spread(f, order, (np.ones_like(H) * step * step).ravel(), 1.1).reshape(H.shape)
ch = (A >= a.km2 * 1e6) & ~sea
tz = np.load(os.path.join(prep, 'tubes.npz'))
tubes = [tz[k] for k in tz.files]
n_pts = n_ent = n_ch = 0
fills, angs, tubes_hit = [], [], 0
gy, gx = np.gradient(H)
for tb in tubes:
    hit = False
    for i in range(len(tb)):
        x, y, z, r = tb[i]
        ix, iz = int(x / step), int(z / step)
        if not (0 <= iz < E.shape[0] and 0 <= ix < E.shape[1]):
            continue
        n_pts += 1
        roof = y + r
        if E[iz, ix] - roof > a.entry:
            continue
        n_ent += 1
        if ch[iz, ix]:
            n_ch += 1; hit = True
            fills.append(float(loose[iz, ix]))
            j = min(i + 1, len(tb) - 1); k = max(i - 1, 0)
            tv = np.array([tb[j, 0] - tb[k, 0], tb[j, 2] - tb[k, 2]])
            cv = -np.array([gx[iz, ix], gy[iz, ix]])
            if np.linalg.norm(tv) > 0 and np.linalg.norm(cv) > 0:
                angs.append(np.degrees(np.arccos(abs(tv @ cv) / np.linalg.norm(tv) / np.linalg.norm(cv))))
    tubes_hit += hit
print(f'{a.bake}: {len(tubes)} tubes, {n_pts} points on the map; entrances (roof within {a.entry} m of the rock surface): {n_ent} ({n_ent / max(n_pts, 1):.1%})')
print(f'  entrances on a channel (>= {a.km2} km2): {n_ch} points in {tubes_hit} tubes')
if fills:
    print(f'  loose fill over them p10/50/90 {np.percentile(fills, [10, 50, 90]).round(1)} m; tube vs channel angle p50 {np.median(angs):.0f} deg '
          f'(< 30 deg along: {np.mean(np.array(angs) < 30):.0%}; > 60 across: {np.mean(np.array(angs) > 60):.0%})')
