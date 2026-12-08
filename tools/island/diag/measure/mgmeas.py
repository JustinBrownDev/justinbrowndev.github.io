import os; ISL = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')  # tools/island
import numpy as np, sys
sys.path.insert(0, ISL); import erode
z = np.load(sys.argv[1]); H = z['height']; cell = 60.0
e = np.zeros_like(H, bool); e[[0, -1], :] = True; e[:, [0, -1]] = True
sea = erode.drowned(H, e, 0.0) | e
a = cell * cell / 1e6
peat = z.get('mat_peat') if hasattr(z, 'get') else (z['mat_peat'] if 'mat_peat' in z.files else None)
print('peat > 0.5 m: %.2f km2' % ((peat > 0.5).sum() * a), '; max %.1f m' % peat.max())
soil, coarse, sand = z['soil'], z['coarse'], z['sand']
fines = soil - coarse - sand
for lo, hi in ((-10, -3), (-3, -0.75), (-0.75, 0.75), (0.75, 1.75)):
    m = (H >= lo) & (H < hi) & (np.hypot(*np.mgrid[0:H.shape[0], 0:H.shape[1]] - H.shape[0] // 2) * cell < 11000)
    print(f'{lo}..{hi} m: {m.sum() * a:.2f} km2; fines share p50 {np.median((fines / np.maximum(soil, 1e-3))[m]):.2f}, soil p50 {np.median(soil[m]):.2f} m, sand p50 {np.median(sand[m]):.2f} m, peat>0.5 {np.mean(peat[m] > 0.5):.0%}')
