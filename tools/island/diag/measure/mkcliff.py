import os; ISL = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')  # tools/island
import sys, numpy as np
from scipy import ndimage as nd
z = np.load(sys.argv[1]); H = z['height']; cell = float(sys.argv[2]) if len(sys.argv) > 2 else 60.0
n = H.shape[0]; e = np.zeros_like(H, bool); e[[0, -1], :] = True; e[:, [0, -1]] = True
sys.path.insert(0, ISL); import erode
sea = erode.drowned(H, e, 0.0) | e; land = ~sea
shore = land & nd.binary_dilation(sea)
k = int(round(150 / cell))
rise = nd.maximum_filter(np.where(land, H, 0), size=2 * k + 1)[shore]
gy, gx = np.gradient(H, cell); sl = np.degrees(np.arctan(np.hypot(gy, gx)))
near = land & (nd.distance_transform_edt(land) * cell <= 90)
st = nd.maximum_filter(np.where(near, sl, 0), size=int(180 / cell) | 1)[shore]
lime = z['lime'][shore] if 'lime' in z.files else None
print(f'shore rise within 150 m p50/p90 {np.percentile(rise, 50):.0f}/{np.percentile(rise, 90):.0f} m, >60 m {np.mean(rise > 60):.0%}; '
      f'cliff (>30 deg within 90 m) {np.mean(st > 30):.0%}; limestone at the shore p50 {np.median(lime):.1f} m' if lime is not None else '')
