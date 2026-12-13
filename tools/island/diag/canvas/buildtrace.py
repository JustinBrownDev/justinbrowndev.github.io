"""Construction alone on the c6 recipe (the stage lab's loop), with the repaving traced.
Per step: land km2, the land repaved this step (km2), lava laid on land (km3).
Per cell: how many steps it was repaved while land, the longest quiet gap between two repavings while land.
Snapshots of height + last-repaved every SNAP steps.   usage: buildtrace.py ISLAND_TOOLS OUTDIR"""
import sys, os, json, time
import numpy as np
sys.path.insert(0, sys.argv[1])
import procutil; procutil.background()
import construct, timeline
out = sys.argv[2]; os.makedirs(out, exist_ok=True)
j = json.load(open(os.path.join(sys.argv[1], 'island.json'), encoding='utf8'))
cc = j['construction']
cc['volcano'].update(shape=4, lifeShare=0.10, volumeKm3=5250)
cc['postshield']['startShare'] = 0.94
cc['hotspot'].update(fluxGrowth=1.0, endShare=0.45)
cc['flows'].update(yieldPa=1200, minMeters=4)
cc['perVolcano'] = [{"eruptionKm3": 0.5, "lifeShare": 0.07}, None, None, {"eruptionKm3": 0.12, "yieldPa": 2500, "lifeShare": 0.2}, None, None, None]
S = [[55, 25, 2.2, 0.0], [69, 43, 0.8, 0.4], [35, 50, 1.1, 0.5], [41, 71, 1.8, 0.45], [19, 67, 1.1, 0.52], [35, 95, 1.1, 0.54], [55, 55, 0.9, 0.43]]
T, RUN, C, SNAP = 1350, 3600.0, 240.0, 75
kyr = RUN / T
shape = (int(120e3 / C), int(100e3 / C))
con = construct.Construction(cc, [(s[0] * 1e3, s[1] * 1e3) for s in S], T, [s[2] for s in S], [s[3] for s in S])
b = con.floor(shape, C)
z = np.zeros(shape)
s, g, w, a, sa, uplift = (z.copy() for _ in range(6))
last = np.full(shape, -1.0)
stk = timeline.Stack(shape)
edge = np.zeros(shape, bool); edge[:2] = edge[-2:] = True; edge[:, :2] = edge[:, -2:] = True
con.grids(shape, C, b, uplift)
count = np.zeros(shape, np.int32); gap = np.zeros(shape, np.float32); lastland = np.full(shape, -1.0)
tr = np.zeros((T, 3))
t0 = time.time()
for t in range(T):
    land0 = (b + s) > 0
    add, sink = con.step(t, b, s, g, w, a, sa, stk, last, uplift, 0.0, edge, C)
    b -= sink
    on = (add > 1e-3) & land0
    tr[t] = land0.sum() * C * C / 1e6, on.sum() * C * C / 1e6, (add * on).sum() * C * C / 1e9
    count += on
    had = on & (lastland >= 0)
    gap = np.where(had, np.maximum(gap, (t - lastland) * kyr), gap).astype(np.float32)
    lastland = np.where(on, t, np.where(land0, lastland, -1.0))
    if (t + 1) % SNAP == 0:
        np.savez_compressed(os.path.join(out, f'snap-{t + 1:04d}.npz'), height=(b + s).astype(np.float32), cell=C,
                            age=np.where(last >= 0, (t + 1 - last) * kyr, 1e9).astype(np.float32))
        print(t + 1, f'{time.time() - t0:.0f} s land {tr[t, 0]:.0f} km2 top {(b + s).max():.0f}', flush=True)
h = b + s
np.savez_compressed(os.path.join(out, 'build.npz'), height=h.astype(np.float32), cell=C, age=np.where(last >= 0, (T - last) * kyr, 1e9).astype(np.float32),
                    count=count, gap=gap, trace=tr, kyr=kyr)
print('done', time.time() - t0)
