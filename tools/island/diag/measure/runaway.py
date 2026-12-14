"""Runaway at the island's scale: do a few valleys make the island's shape? (Justin, 2026-12-12: the acceptance criteria.)

  python diag/measure/runaway.py NAME ...     (real: kauai.cop tahiti.cop ...; bakes: q-NAME; labs: PATH.npz with height, cell)

120 m grid, the largest island, land above 30 m. The uncut volcano is read as the ridge tops' envelope at the ISLAND's
scale: the ground closed with a disk of 6 km (valleys and cirques up to 12 km across are bridged; giants.py / macro.py use
3 km, which cannot see Tahiti's or Reunion's largest). A valley = one drainage basin (to one shore cell); its cut = the
volume missing under the envelope over the whole basin (no depth or area floor: small ones count as small).
  gone    share of the envelope's volume above the sea that is missing                       (how much of the island is cut away)
  Neff    1 / sum(share_i^2) over every basin's share of the cut: the number of equal valleys that would hold the cut the
          same way (a comb of 40 gulches: 40; one winner: 1; Kaua'i: a handful)              (how FEW valleys did it)
  top1/3/5  share of the cut in the largest one / three / five basins
  giant   the largest basin: its deep ground (> 100 m under the envelope) in km2 and as a share of the land; its depth p90
  reach   the highest ridge-top envelope the three largest cut into (deep ground), over the summit's height
          (1 = the giants head at the summit; the bakes' valleys die out at 0.4)
  deep    share of the land more than 300 m under the envelope                                (ground that IS valley)
  indent  the 0.2-summit contour's planform: area inside its outline closed at 3 km that is below it, share
          (the island's SHAPE at mid height: a cone 0; a star of ridges between amphitheatres 0.3+)
Over time:  python diag/measure/runaway.py --series A.npz B.npz [C.npz]   (one world at successive times, earliest first)
  each of the 40 largest valleys of the earlier time is followed into the later one (the basin holding most of its ground):
  p       the slope of log(growth) on log(size): dV/dt ~ V^(1+p). p > 0: the bigger grow faster (runaway); p < 0: they converge (a comb)
  stalled valleys whose cut grew less than a quarter as fast as the whole island's (losers: hanging, starved)
  beheaded  valleys whose catchment shrank by more than 15% (their headwaters went to a neighbour: capture)
  runaway = Neff FALLING while gone rises, with p > 0 and losers. See runawaysheet.py.
By volcano:  python diag/measure/runaway.py --by "55,25;69,43;..." A.npz ...   (summits in map km, x,z; labs only)
  the real band is single volcanoes (Kaua'i, Tahiti, West Maui...): a chain of seven with five valleys each reads Neff 35 as a
  whole and is not a comb. Each basin goes to the summit nearest the centre of its own cut; Neff / top1 / top3 per volcano,
  and reach and the mid-height planform on the volcano's own top (the highest ground within 3 km of its summit) and own ground (nearest summit). (tellapart.py --by=... judges neff / top1 / top5 / reach by these.)
"""
import os, sys
import numpy as np
from scipy import ndimage as nd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coastshape, macro


def envelope(h, c, radius=6000.0):
    """Grey closing with a disk of `radius`, done on a 2x coarser grid (block max) for speed."""
    H, W = h.shape[0] // 2 * 2, h.shape[1] // 2 * 2
    g = np.zeros((h.shape[0] + h.shape[0] % 2, h.shape[1] + h.shape[1] % 2))
    g[:h.shape[0], :h.shape[1]] = h
    g = g.reshape(g.shape[0] // 2, 2, g.shape[1] // 2, 2).max((1, 3))
    e = nd.grey_closing(g, footprint=macro.disk(int(round(radius / (2 * c)))))
    e = np.kron(e, np.ones((2, 2)))[:h.shape[0], :h.shape[1]]
    return np.maximum(e, h)


def island(h):
    """The largest island alone (lakes filled), sea at 0."""
    land = h > 0.0
    lab, n = nd.label(land)
    if n > 1:
        land = lab == (np.bincount(lab.ravel())[1:].argmax() + 1)
    land = nd.binary_fill_holes(land)
    return np.where(land, np.maximum(h, 0.0), 0.0), land


def basins(h, land):
    from skimage.segmentation import watershed
    shore = land & nd.binary_dilation(~land, np.ones((3, 3), bool))
    edge = np.zeros_like(land); edge[0] = edge[-1] = True; edge[:, 0] = edge[:, -1] = True
    shore |= land & edge                                    # (a DEM cut through an island: its edge is an outlet too)
    mk = np.zeros(h.shape, np.int32)
    mk[shore] = np.arange(1, shore.sum() + 1)
    return watershed(h, mk, mask=land, connectivity=2)


def measure(h, c, full=False):
    pad = int(round(7000 / c))
    h = np.pad(np.maximum(h, 0.0), pad, constant_values=0.0)
    h, land = island(h)
    env = envelope(h, c)
    ok = land & (h > 30.0)
    d = np.where(ok, env - h, 0.0)
    bas = basins(h, land)
    n = int(bas.max())
    idx = np.arange(1, n + 1)
    vol = nd.sum(d, bas, idx)
    tot = max(vol.sum(), 1e-9)
    s = vol / tot
    order = np.argsort(-vol)
    deep = d > 100.0
    g = bas == idx[order[0]]
    top = h.max()
    t3 = np.isin(bas, idx[order[:3]]) & deep
    # the mid-height contour's planform
    z = 0.2 * top
    up = h > z
    lab, k = nd.label(up)
    if k > 1:
        up = lab == (np.bincount(lab.ravel())[1:].argmax() + 1)
    up = nd.binary_fill_holes(up)
    closed = nd.binary_closing(up, macro.disk(int(round(3000 / c))))
    out = dict(km2=land.sum() * c * c / 1e6, top=top, gone=d.sum() / max(env[ok].sum(), 1e-9), neff=1.0 / (s * s).sum(),
               top1=s[order[0]], top3=s[order[:3]].sum(), top5=s[order[:5]].sum(),
               giant_km2=(g & deep).sum() * c * c / 1e6, giant_share=(g & deep).sum() / land.sum(),
               giant_depth=np.percentile(d[g & deep], 90) if (g & deep).any() else 0.0,
               reach=(env[t3].max() / top) if t3.any() else 0.0, deep=(d[ok] > 300.0).mean(),
               indent=(closed & ~up).sum() / max(closed.sum(), 1), shares=np.sort(s)[::-1])
    if full:
        rank = np.zeros(n + 1, np.int32)
        rank[idx[order]] = np.arange(1, n + 1)
        out.update(h=h, land=land, env=env, d=d, rank=rank[bas] * land, up=up, closed=closed, cell=c, bas=bas, vol=vol * c * c / 1e9)
    return out


def follow(a, b, k=40):
    """Valleys of the earlier measure `a` (full=True) followed into the later `b`: rows of (V1 km3, V2 km3, area1 km2, area2 km2)."""
    order = np.argsort(-a['vol'])[:k]
    rows = []
    for i in order:
        m = a['bas'] == i + 1
        if a['vol'][i] <= 0 or not m.any():
            continue
        w = np.bincount(b['bas'][m], weights=b['d'][m] + 1.0)   # the later basin holding most of this valley's ground (by depth)
        w[0] = 0
        j = int(w.argmax())
        if j == 0:
            continue
        cc = a['cell'] ** 2 / 1e6
        rows.append((a['vol'][i], b['vol'][j - 1], m.sum() * cc, (b['bas'] == j).sum() * cc))
    return np.array(rows)


def growth(a, b):
    r = follow(a, b)
    g = np.log(np.maximum(r[:, 1], 1e-6) / r[:, 0])
    p = np.polyfit(np.log(r[:, 0]), g, 1)[0]
    whole = np.log(b['vol'].sum() / a['vol'].sum())
    return dict(p=p, stalled=int((g < 0.25 * whole).sum()), beheaded=int((r[:, 3] < 0.85 * r[:, 2]).sum()), n=len(r), rows=r, whole=whole)


def by_volcano(o, summits):
    """Rows of (cut km3, share of the island's cut, basins, Neff, top1, top3) per summit (map km x, z) from a full measure."""
    c = o['cell']; pad = int(round(7000 / c))
    bas, d = o['bas'], o['d']
    n = int(bas.max()); idx = np.arange(1, n + 1)
    zz, xx = np.indices(bas.shape)
    w = np.maximum(nd.sum(d, bas, idx), 1e-9)
    cz = nd.sum(d * zz, bas, idx) / w; cx = nd.sum(d * xx, bas, idx) / w
    sx = np.array([s[0] * 1000 / c + pad for s in summits]); sz = np.array([s[1] * 1000 / c + pad for s in summits])
    own = np.argmin((cx[:, None] - sx[None]) ** 2 + (cz[:, None] - sz[None]) ** 2, 1)
    vol = o['vol']; rows = []
    near = np.argmin((xx[None] - sx[:, None, None]) ** 2 + (zz[None] - sz[:, None, None]) ** 2, 0)   # the ground nearest each summit
    for k in range(len(summits)):
        vor = o['land'] & (near == k)
        tk = max(float(o['h'][vor & ((xx - sx[k]) ** 2 + (zz - sz[k]) ** 2 <= (3000 / c) ** 2)].max(initial=0.0)), 1.0)   # its own top: within 3 km of the summit
        mine = np.nonzero(own == k)[0]
        mine = mine[np.argsort(-vol[mine])]
        v = vol[mine]
        t = max(v.sum(), 1e-9); s = v / t
        # the reach on the volcano's own height: the highest envelope its three largest cut into, over its own top
        g = np.isin(bas, mine + 1)
        t3 = np.isin(bas, mine[:3] + 1) & (d > 100.0)
        reach = min(o['env'][t3 & vor].max(initial=0.0) / tk, 1.0)
        # the planform at 0.35 and 0.5 of the volcano's OWN top, on its own ground (tellapart's indent.z for one volcano)
        ind = []
        for z in (0.35, 0.5):
            up = vor & (o['h'] > z * tk)
            lab, nl = nd.label(up)
            if nl > 1:
                up = lab == (np.bincount(lab.ravel())[1:].argmax() + 1)
            up = nd.binary_fill_holes(up)
            cl = nd.binary_closing(up, macro.disk(int(round(3000 / c)))) & vor
            ind.append((cl & ~up).sum() / max(cl.sum(), 1))
        rows.append((t, t / max(vol.sum(), 1e-9), int((v > 0.01 * t).sum()), 1.0 / max((s * s).sum(), 1e-9), s[:1].sum(), s[:3].sum(), s[:5].sum(), reach,
                     ind[0], ind[1], tk))
    return rows


def line(lbl, o):
    return (f"{lbl:22} {o['km2']:6.0f} {o['top']:5.0f} | gone {o['gone']*100:5.1f}% | Neff {o['neff']:5.1f} | top1/3/5 {o['top1']*100:3.0f}/{o['top3']*100:3.0f}/{o['top5']*100:3.0f}% | "
            f"giant {o['giant_km2']:5.0f} km2 = {o['giant_share']*100:4.1f}% of the land, {o['giant_depth']:4.0f} m | reach {o['reach']:.2f} | deep {o['deep']*100:4.1f}% | indent {o['indent']*100:4.1f}%")


if __name__ == '__main__':
    print(f"{'':22}    km2 top m | volume      | valleys    | share of the cut    | the largest valley's deep ground, depth p90 | heads  | > 300 m    | 0.2-summit contour")
    ser = '--series' in sys.argv
    prev = None
    args = [a for a in sys.argv[1:] if a != '--series']
    by = None
    if '--by' in args:
        i = args.index('--by')
        by = [tuple(float(v) for v in p.split(',')) for p in args[i + 1].split(';')]
        del args[i:i + 2]
    for nm in args:
        hh, cc = coastshape.load(nm)
        if by:
            o = measure(hh, cc, full=True)
            print(line(os.path.basename(os.path.dirname(nm)), o), flush=True)
            for sm, r in zip(by, by_volcano(o, by)):
                print(f"    ({sm[0]:.0f},{sm[1]:.0f}): cut {r[0]:6.1f} km3 = {r[1]*100:4.1f}% of the island's | {r[2]:3d} valleys over 1% | Neff {r[3]:5.1f} | top1 / 3 {r[4]*100:3.0f} / {r[5]*100:3.0f}% | reach {r[7]:.2f} | top {r[10]:4.0f} m, indent 0.35 / 0.5 {r[8]*100:4.1f} / {r[9]*100:4.1f}%")
            continue
        if ser:
            o = measure(hh, cc, full=True)
            print(line(os.path.basename(os.path.dirname(nm)), o), flush=True)
            if prev is not None:
                g = growth(prev, o)
                print(f"    since the last: the cut grew x{np.exp(g['whole']):.2f}; p {g['p']:+.2f} (of the {g['n']} largest); stalled {g['stalled']}; beheaded {g['beheaded']}; Neff {prev['neff']:.1f} -> {o['neff']:.1f}")
            prev = o
            continue
        print(line((os.path.basename(os.path.dirname(nm)) if nm.endswith('.npz') else nm), measure(hh, cc)), flush=True)
