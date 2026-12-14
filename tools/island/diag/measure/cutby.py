"""Cut by height: WHERE on the mountain is the ground missing under the ridge tops (runaway.py's 6 km envelope)? (2026-12-13, the stock-take.)

  python diag/measure/cutby.py NAME | LABEL=PATH.npz[@SPEC.json[@x_km,z_km,radius_km]] ...     (CUTBY=--rel: ten bands of the summit's height, else 500 m bands)

Per band of the ENVELOPE's height: land, mean cut, the cut as a share of the band's volume, ground > 100 / > 300 m under, slope;
with SPEC (a compose spec: island.json + its base + first run's settings) the model's rain there, trades and storms apart. A region
(a circle on the lab's km grid) reads one volcano. Real mature islands are cut DEEPEST at 0.6-0.9 of the summit (amphitheatre
heads: W Maui 32%, Moloka'i 31%, Tahiti 45%); real tall ones (Mauna Kea, Tenerife, Haleakala) are whole above ~2,000 m.
cutbyfig.py draws the same as small multiples."""
import os, sys, json
import numpy as np
from scipy import ndimage as nd
HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, '..', '..')
sys.path.insert(0, T); sys.path.insert(0, HERE)
import coastshape, runaway

def cfg_for(spec):
    cfg = json.load(open(T + '/island.json'))
    if spec:
        s = json.load(open(spec))
        for kv in s.get('base', []) + s['runs'][0].get('set', []):
            k, v = kv.split('=', 1); v = json.loads(v)
            d = cfg; ks = k.split('.')
            for a in ks[:-1]: d = d.setdefault(a, {})
            d[ks[-1]] = v
    return cfg

def table(lbl, nm, spec=None, rel=False, reg=None):
    h, c = coastshape.load(nm)
    o = runaway.measure(h, c, full=True)
    H, land, env, d = o['h'], o['land'], o['env'], o['d']
    sel = np.ones(H.shape, bool)
    if reg:
        pad = int(round(7000 / c)); yy, xx = np.indices(H.shape)
        sel = np.hypot((xx - pad) * c / 1000 - reg[0], (yy - pad) * c / 1000 - reg[1]) < reg[2]
    top = H[sel].max()
    gy, gx = np.gradient(H, c); sl = np.degrees(np.arctan(np.hypot(gy, gx)))
    rain = None
    if spec is not None:
        import erode
        cfg = cfg_for(spec)
        parts = erode.rainfall_parts(H, ~land, c, cfg)
        rain = [p for p, _ in parts]
    ms = sel & land & (H > 30)
    print(f"== {lbl}: {ms.sum()*c*c/1e6:.0f} km2, top {top:.0f} m, gone {d[ms].sum()/env[ms].sum()*100:.1f}%" + (f" (region {reg})" if reg else ''))
    print("  envelope band m   km2   cut mean m  cut/env  >100m  >300m  slope50" + ("   rain trades  storms  total (land mean 1)" if rain else ""))
    edges = np.arange(0, 5000, 500) if not rel else np.linspace(0, 1, 11) * top
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = sel & land & (H > 30) & (env >= lo) & (env < hi)
        if m.sum() < 20: continue
        s = f"  {lo:5.0f}-{hi:5.0f}  {m.sum()*c*c/1e6:6.0f}  {d[m].mean():8.0f}   {d[m].sum()/env[m].sum()*100:5.1f}%  {(d[m]>100).mean()*100:4.0f}%  {(d[m]>300).mean()*100:4.0f}%  {np.median(sl[m]):5.1f}"
        if rain:
            tr = rain[0][m].mean(); st = sum(r[m].mean() for r in rain[1:]) if len(rain) > 1 else 0
            s += f"      {tr:5.2f}       {st:5.2f}   {tr+st:5.2f}"
        print(s)

if __name__ == '__main__':
    for a in sys.argv[1:]:
        if a.startswith('--'): continue
        p = a.split('@')
        lbl, nm = p[0].split('=') if '=' in p[0] else (p[0], p[0])
        table(lbl, nm, (p[1] or None) if len(p) > 1 else None, rel='--rel' in os.environ.get('CUTBY', ''), reg=[float(x) for x in p[2].split(',')] if len(p) > 2 else None)
