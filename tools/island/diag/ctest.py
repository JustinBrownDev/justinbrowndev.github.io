# Construction-only component test (diag/ctest.py): the volcanoes built on the 120 m lava grid, no rain,
# no waves, sea level 0, optional flank collapse. Minutes, not the hour of a quick bake; it reproduces a
# full bake's outline (full10: 2131 vs 2151 km2 land, top 4734 vs 4876 m): the outline is the construction's.
#   python diag/ctest.py NAME [key.path=json ...]   (e.g. construction.rifts.summitShare=0.1)
# Needs $CTEST_DIR/drawn.npz: land, target (30 m), from bake-heightmap (seeds() is where both exist).
import sys, os, json, time, numpy as np, scipy.ndimage as nd
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); sys.path.insert(0, '.')
import construct, erode, timeline
from procutil import work as _work
SP = os.environ.get("CTEST_DIR") or _work("exp", "ct")   # drawn.npz (the drawn land, the target, from a probe of bake-heightmap) and the outputs
name = sys.argv[1]
sys.path.insert(0, 'diag'); import ledger; ledger.start('ctest', sys.argv[1:], outdir=SP)
cfg = json.load(open('island.json'))
for kv in sys.argv[2:]:
    k, v = kv.split('=', 1); d = cfg; ks = k.split('.')
    for q in ks[:-1]: d = d[q]
    d[ks[-1]] = json.loads(v)
cc = cfg['construction']
D = np.load(f'{SP}/drawn.npz'); land30 = D['land']; tgt30 = D['target']
C = 120.0; f = 4
Hh, W = land30.shape[0] // f, land30.shape[1] // f
tgt = tgt30[:Hh * f, :W * f].reshape(Hh, f, W, f).mean((1, 3))
drawn = land30[:Hh * f, :W * f].reshape(Hh, f, W, f).mean((1, 3)) > 0.5
total = sum(l['steps'] for l in cfg['evolution'])
summits = construct.seeds(tgt, C, cc)
con = construct.Construction(cc, summits, total)
b = con.floor((Hh, W), C); z = np.zeros((Hh, W))
s, g, w, a, sa = z.copy(), z.copy(), z.copy(), z.copy(), z.copy()
last = z.copy(); uplift = z.copy(); stk = timeline.Stack((Hh, W))
edge = np.zeros((Hh, W), bool); edge[:2] = edge[-2:] = True; edge[:, :2] = edge[:, -2:] = True
con.grids((Hh, W), C, b, uplift)
fcc = cfg.get('flankCollapse'); colls = []
Z, X = np.mgrid[0:Hh, 0:W].astype(np.float64) * C
erode._COLLAPSES.clear()
t0 = time.time()
for t in range(total):
    _, sink = con.step(t, b, s, g, w, a, sa, stk, last, uplift, 0.0, edge, C)
    b -= sink * ~edge
    if fcc and fcc.get('enabled') and (t + 1) % fcc['everySteps'] == 0:
        sea = erode.drowned(b + s, edge, 0.0) | edge
        rift = con.intrusion(X, Z, t, fcc.get('riftPoreMeters', 3000.0))
        r = erode.flank_collapse(b, s, g, sa, a, w, sea, 0.0, C, fcc, t, rift)
        if r is not None: colls.append((t + 1, round(r[0], 1), round(r[1]), round(r[2], 2)))
h = b + s
np.savez_compressed(f"{SP}/{name}.npz", height=h, drawn=drawn, cell=C)
# shape against the drawing
def km2(m): return round(m.sum() * C * C / 1e6)
L_ = h > 0; lab, n = nd.label(L_)
def compact(m, smooth):
    mm = nd.gaussian_filter(m.astype(float), smooth / C) > 0.5 if smooth else m
    p = (mm ^ nd.binary_erosion(mm)).sum() * C
    return round(p / (2 * np.sqrt(np.pi * max(mm.sum(), 1) * C * C)), 2)
iou = (L_ & drawn).sum() / max((L_ | drawn).sum(), 1)
print(f'{name}: {time.time() - t0:.0f} s, {con.flows} flows; land {km2(L_)} km2 ({n} pieces), top {h.max():.0f} m, '
      f'>1/2/3 km {km2(h > 1000)}/{km2(h > 2000)}/{km2(h > 3000)}; IoU {iou:.2f}, outside drawing {km2(L_ & ~drawn)}, drawing missed {km2(drawn & ~L_)}; '
      f'coast/circle @0/500/2000 m {compact(L_, 0)}/{compact(L_, 500)}/{compact(L_, 2000)} (drawing {compact(drawn, 0)}/{compact(drawn, 500)}/{compact(drawn, 2000)})'
      + (f'; collapses {colls}' if colls else ''))
print('  volumes km3', [round(v['erupted'] / 1e9) for v in con.v], 'post', [round(v['post'] / 1e9) for v in con.v])
