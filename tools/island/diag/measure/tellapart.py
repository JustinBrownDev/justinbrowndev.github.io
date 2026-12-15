"""Tell ours from the real ones: every easy measure at once, ranked by how far outside the real islands' band ours falls.
(Justin, 2026-12-12: 'a better acceptance is that we can't find easily quantifiable measures to see where the differences are'.)

  python diag/measure/tellapart.py NAME ...          (ours: q-NAME, PATH.npz; real names may be given too, to see one against the rest)
  --by=x,z;x,z;...  a chain of volcanoes (summits, map km): neff / top1 / top5 / reach are each volcano's own, cut-weighted
  --class=round|bayed|all (default auto: by the island's own shore): the band of the real islands of that class only (CLASSES)
  python diag/measure/tellapart.py --band            (recompute the real band from $ISLAND_DEM and write real-band.json beside this file)

120 m grid (240 m for ours on 240 m cells: --grid), the largest island. The band = min..max over the real mature islands (REAL below). For each measure: ours, the
band, and the miss in band widths (0 = inside; 1 = one whole band width outside). Sorted worst first. Machines without the
real DEMs use the committed real-band.json.
Measures (beside runaway.py's, coastshape.py's, macro.py's, giants.py's own):
  coast.*      the SHORE's shape: hull = share of the land's convex hull that is sea (a round island 0.03; bays and capes raise it);
               indent0 = sea inside the shore closed at 3 km, share; mouthIn = how far inside the convex hull the five largest
               valleys reach the sea, over the island's mean radius (0 = they end on the round outline; a ria: 0.2+);
               drowned = share of the five largest valleys' deep ground (> 100 m under the envelope) that is below the sea... as
               sea inside the 3 km closing within 3 km of their mouths, km2 per valley
  indent.Z     the contour at Z of the summit: area inside its 3 km closing that lies below it, share (0.05 ... 0.5)
  relictBig    the largest single patch of uncut ground (within 10 m of the envelope), share of the land (one smooth half-dome: large)
  sectorCV     the cut's volume by 12 compass sectors about the island's centre: sd / mean (all on one side: large)
  headWide     the three largest valleys: width of the deep ground in the upper third of its height range over the lower third
               (> 1: amphitheatre heads; < 1: funnels opening seaward)
  hyps         mean height / summit;  slope50 / slope90: all land, deg
  branch       the five largest valleys: outline length of their deep ground over the circle's of the same area (1 = a blob; a
               dendritic valley with side canyons 3+)
"""
import json, os, sys
import numpy as np
from scipy import ndimage as nd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coastshape, macro, giants, runaway

REAL = ['kauai.cop', 'tahiti.cop', 'reunion.cop', 'molokai_e', 'w_maui.cop', 'pohnpei.cop', 'moorea.cop', 'nuku_hiva.cop', 'tutuila.cop', 'hiva_oa.cop']
CLASSES = {'round': ['kauai.cop', 'tahiti.cop', 'reunion.cop', 'w_maui.cop', 'molokai_e'],           # the shore fills its outline
           'bayed': ['moorea.cop', 'nuku_hiva.cop', 'tutuila.cop', 'hiva_oa.cop', 'pohnpei.cop']}   # drowned valleys: sea inside the shore
BAND = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'real-band.json')


def battery(h, c, by=None):
    o = runaway.measure(h, c, full=True)
    H, land, env, d, rank = o['h'], o['land'], o['env'], o['d'], o['rank']
    m = {k: float(o[k]) for k in ('gone', 'neff', 'top1', 'top5', 'giant_share', 'giant_depth', 'reach', 'deep')}
    if by:
        # a chain of volcanoes (--by=x,z;x,z summits in map km): the hierarchy is each volcano's own (runaway.by_volcano),
        # the mean over the volcanoes weighted by their cut, those under 3% of the island's cut left out
        rows = [r for r in runaway.by_volcano(o, by) if r[1] >= 0.03]
        w = np.array([r[0] for r in rows]); w = w / w.sum()
        for k, j in (('neff', 3), ('top1', 4), ('top5', 6), ('reach', 7), ('indent.0.35', 8), ('indent.0.5', 9)):
            m[k] = float((w * np.array([r[j] for r in rows])).sum())
    m['top5v'] = m['gone'] * m['top5']
    cs = coastshape.measure(h, c)
    m.update({'coast.bays': cs['bay_share'], 'coast.bayN': cs['bay_n'], 'coast.bayReach90': float(cs['reach'][1]), 'coast.shore': cs['shore'],
              'coast.floors': cs['floor_share'], 'coast.cliff10': float(cs['cliff'][0]), 'coast.cliff50': float(cs['cliff'][1]),
              'coast.mouth': cs['mouth'], 'coast.turn': cs['turn']})
    mc = macro.measure(h, c)
    m.update({'macro.relict': mc['relict'], 'macro.wide': mc['wide'], 'macro.ridge': float(mc['ridge'])})
    g = giants.measure(h, c)
    if g:
        m.update({'giants.width': g['width'], 'giants.depthWidth': g['depth'] / max(g['width'], 1), 'giants.wall50': g['wall'][0], 'giants.wall90': g['wall'][1], 'giants.floor': g['floor']})
    from skimage.morphology import convex_hull_image
    hull = convex_hull_image(land)
    r3 = macro.disk(int(round(3000 / c)))
    closed = nd.binary_closing(land, r3)
    m['coast.hull'] = 1 - land.sum() / hull.sum()
    m['coast.indent0'] = (closed & ~land).sum() / closed.sum()
    R = np.sqrt(land.sum() / np.pi)
    inh = nd.distance_transform_edt(hull)
    shore = land & nd.binary_dilation(~land, np.ones((3, 3), bool))
    near = nd.distance_transform_edt(~shore)                 # cells from the nearest shore cell
    mi, dr = [], []
    bays = closed & ~land
    for k in range(1, 6):
        b = (rank == k)
        s = b & shore
        if s.any():
            mi.append(inh[s].min() / R)
            mouth = nd.binary_dilation(s, r3)
            dr.append((bays & mouth).sum() * c * c / 1e6)
    m['coast.mouthIn'] = float(np.mean(mi)) if mi else 0.0
    m['coast.drowned'] = float(np.mean(dr)) if dr else 0.0
    top = H.max()
    for z in (0.05, 0.1, 0.2, 0.35, 0.5):
        up = H > z * top
        lab, n = nd.label(up)
        if n > 1:
            up = lab == (np.bincount(lab.ravel())[1:].argmax() + 1)
        up = nd.binary_fill_holes(up)
        cl = nd.binary_closing(up, r3)
        if not (by and z in (0.35, 0.5)):
            m[f'indent.{z}'] = (cl & ~up).sum() / max(cl.sum(), 1)
    ok = land & (H > 30)
    lab, n = nd.label(ok & (d < 10))
    m['relictBig'] = (np.bincount(lab.ravel())[1:].max() / land.sum()) if n else 0.0
    ys, xs = np.nonzero(land)
    cy, cx = ys.mean(), xs.mean()
    yy, xx = np.indices(H.shape)
    sec = ((np.arctan2(yy - cy, xx - cx) + np.pi) / (2 * np.pi) * 12).astype(int).clip(0, 11)
    v = nd.sum(d, sec, np.arange(12))
    m['sectorCV'] = float(v.std() / max(v.mean(), 1e-9))
    hw, br = [], []
    for k in range(1, 6):
        p = (rank == k) & (d > 100)
        if p.sum() < 30:
            continue
        per = coastshape.perimeter(np.pad(p, 1)) * 0.948
        br.append(per / (2 * np.sqrt(np.pi * p.sum())))
        if k <= 3:
            e = nd.distance_transform_edt(p)
            lo, hi = np.percentile(H[p], [33, 67])
            a, b = p & (H >= hi), p & (H <= lo)
            if a.any() and b.any():
                hw.append(np.percentile(e[a], 90) / max(np.percentile(e[b], 90), 0.5))
    m['headWide'] = float(np.mean(hw)) if hw else 0.0
    m['branch'] = float(np.mean(br)) if br else 0.0
    gy, gx = np.gradient(H, c)
    sl = np.degrees(np.arctan(np.hypot(gy, gx)))[ok]
    m['hyps'] = float(H[land].mean() / top)
    m['slope50'], m['slope90'] = (float(x) for x in np.percentile(sl, [50, 90]))
    return {k: float(x) for k, x in m.items()}


def real_band(write=False):
    if not write and os.path.exists(BAND):
        return json.load(open(BAND))
    vals = {}
    for nm in REAL:
        h, c = coastshape.load(nm)
        vals[nm] = battery(h, c)
        print('  real', nm, flush=True)
    keys = list(next(iter(vals.values())))
    band = {k: [min(v[k] for v in vals.values() if k in v), max(v[k] for v in vals.values() if k in v)] for k in keys}
    out = dict(band=band, islands=vals)
    json.dump(out, open(BAND, 'w'), indent=1)
    return out


def report(lbl, m, band):
    rows = []
    for k, x in m.items():
        if k not in band:
            continue
        lo, hi = band[k]
        w = max(hi - lo, 1e-9)
        miss = (lo - x) / w if x < lo else ((x - hi) / w if x > hi else 0.0)
        rows.append((miss, k, x, lo, hi))
    rows.sort(key=lambda r: -r[0])
    bad = [r for r in rows if r[0] > 0]
    print(f'== {lbl}: {len(bad)} of {len(rows)} measures outside the real band')
    for miss, k, x, lo, hi in rows:
        print(f"  {k:18} {x:9.3f}   real {lo:9.3f} .. {hi:9.3f}   " + (f"{'LOW ' if x < lo else 'HIGH'} by {miss:5.2f} band widths" if miss > 0 else 'inside'))
    return rows


if __name__ == '__main__':
    # like for like (res2, 2026-12-14): ours on 240 m cells is read against the real islands coarsened to 240 m (real-band-240.json);
    # --grid=120|240 forces it (default: by the first of ours' cell; --band --grid=240 rewrites that band)
    g = next((float(a.split('=')[1]) for a in sys.argv if a.startswith('--grid=')), None)
    if g is None:
        f = next((a for a in sys.argv[1:] if a.endswith('.npz')), None)
        g = 240.0 if f and float(np.load(f)['cell']) >= 180 else 120.0
    coastshape.G = g
    if g != 120.0:
        BAND = BAND.replace('real-band.json', f'real-band-{int(g)}.json')
    print(f'(measured on a {int(g)} m grid, ours and the real islands alike)')
    R = real_band(write='--band' in sys.argv)
    for nm in [a for a in sys.argv[1:] if not a.startswith('--')]:
        if nm in R['islands']:                               # one real island against the others
            rest = [v for k, v in R['islands'].items() if k != nm]
            band = {k: [min(v[k] for v in rest), max(v[k] for v in rest)] for k in R['band']}
            report(nm + ' (against the other real islands)', R['islands'][nm], band)
            continue
        h, c = coastshape.load(nm)
        by = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--by=')), None)
        m = battery(h, c, [tuple(float(v) for v in p.split(',')) for p in by.split(';')] if by else None)
        cls = next((a.split('=')[1] for a in sys.argv if a.startswith('--class=')), 'auto')
        if cls == 'auto':                                    # by the shore itself: sea inside the 3 km-closed shore (round <= 2.5%, bayed >= 4.8%)
            cls = 'bayed' if m['coast.indent0'] >= 0.035 else 'round'
        band = R['band']
        if cls in CLASSES:
            rest = [R['islands'][k] for k in CLASSES[cls] if k in R['islands']]
            band = {k: [min(v[k] for v in rest), max(v[k] for v in rest)] for k in R['band']}
        report((os.path.basename(os.path.dirname(nm)) if nm.endswith('.npz') else nm) + f' [against the {cls} islands]', m, band)
