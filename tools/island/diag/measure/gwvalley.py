import os; ISL = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')  # tools/island
import sys, json, os, numpy as np
from types import SimpleNamespace
sys.path.insert(0, ISL)
import erode, groundwater, construct
cfg = json.load(open(os.path.join(ISL, 'island.json')))
z = np.load(sys.argv[1]); ev = {k: z[k] for k in z.files}
H = ev['height'].astype(float).copy(); n = H.shape[0]; cell = 90.0; c0 = n // 2 * cell
Y, X = np.mgrid[0:n, 0:n] * cell
r = np.hypot(Y - c0, X - c0); az = np.arctan2(Y - c0, X - c0)
# a valley down the 150 deg azimuth (across between the rifts at 60/240: it heads into the summit complex)
a0 = np.radians(150); d = np.abs(np.angle(np.exp(1j * (az - a0)))) * r
depth = float(sys.argv[2]) if len(sys.argv) > 2 else 600
cut = depth * np.clip(1 - np.abs(r - 6000) / 5000, 0, 1) * np.exp(-(d / 400) ** 2) * (r > 1500)
H = H - cut
gw = cfg['groundwater']; eco = json.load(open(os.path.join(ISL, 'ecology.json')))
edge = np.zeros_like(H, bool); edge[[0, -1], :] = True; edge[:, [0, -1]] = True
sea = erode.drowned(H, edge, 0.0) | edge
gy, gx = np.gradient(H, cell); slope = np.hypot(gx, gy)
P, pet = groundwater.climate(H, erode.rainfall(H, sea, cell, cfg), eco['climate'])
R, _ = groundwater.recharge(P, pet, ev['soil'], slope, gw); R = np.where(sea, 0, R)
dikes = construct.Construction.core(SimpleNamespace(cc=cfg['construction'], v=[{'x': c0, 'z': c0, 'rifts': [np.radians(60), np.radians(240)]}]), X.astype(float), Y.astype(float))
T = groundwater.transmissivity(ev['soil'], ev['coarse'], ev['saprolite'], ev['hard'], gw, ev['alluvium'], dikes)
Hw, seep = groundwater.solve(H, T, R, sea, np.zeros_like(H), cell, gw['iterations'], log=lambda *a: None)
sp = (seep > 0) & ~sea
v = cut > 50
print(f'valley {depth:.0f} m deep: seeping cells {sp.sum()}, in the valley {np.sum(sp & v)}, at heights {np.percentile(H[sp & v], [10, 50, 90]).round(0) if (sp & v).any() else "-"} m, '
      f'dikes there {np.percentile(dikes[sp & v], [10, 50, 90]).round(2) if (sp & v).any() else "-"}; flow {np.sum(seep[sp & v]) * cell * cell / 1e6:.1f} Mm3/yr; '
      f'table in the complex p50 {np.median(Hw[(dikes > 0.5) & ~sea]):.0f} m')
