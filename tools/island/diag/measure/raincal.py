"""The model's rain against the real rain (2026-12-10; LABS 'Rain calibrated').
erode.rainfall on each real DEM (the trades from `--wind` deg, 70: ENE) against the Rainfall Atlas of Hawai'i
(Giambelluca et al. 2013, mean annual 1978-2007, 250 m; $ISLAND_RAIN/rfgrid_mm_state_ann.txt, from
rainfall.geography.hawaii.edu downloads, StateASCIIGrids_mm.zip). Both are relative fields (land mean 1): the
model's rain has no absolute scale. Per island: r of log rain, rms of log ratio, the range (p95/p5), the
windward belt over the windward coast, the dry lee over the land mean, and rain by height for both.
usage: raincal.py [--wind DEG] [--fit] [NAME ...] [key=json ...]   (default the Hawaiian 3DEP DEMs)
       --fit: a coordinate search of the rain settings minimising the mean rms of log ratio over the islands"""
import os, sys, json, itertools, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', '..')); sys.path.insert(0, HERE)
import erode, realvalleys as rv  # noqa: E402

RAIN = os.environ.get('ISLAND_RAIN') or os.path.join(os.path.dirname(rv.D), 'rainfall', 'raw')
ISLANDS = ['kauai', 'w_maui', 'molokai_e', 'kohala', 'haleakala', 'mauna_kea']
CELL = 120.


def atlas():
    cache = os.path.join(RAIN, 'state_ann.npz')
    if os.path.exists(cache):
        z = np.load(cache); return z['rf'], dict(zip(('x0', 'y0', 'd'), z['meta']))
    with open(os.path.join(RAIN, 'rfgrid_mm_state_ann.txt')) as fh:
        hd = {fh.readline().split()[0].lower(): None for _ in range(0)}
        hdr = [fh.readline().split() for _ in range(6)]
        rf = np.loadtxt(fh, dtype=np.float32)
    m = {k.lower(): float(v) for k, v in hdr}
    rf[rf == m['nodata_value']] = np.nan
    meta = np.array([m['xllcorner'], m['yllcorner'] + m['nrows'] * m['cellsize'], m['cellsize']])   # top-left corner
    np.savez_compressed(cache, rf=rf, meta=meta)
    return rf, dict(zip(('x0', 'y0', 'd'), meta))


def island(nm):
    """The DEM at CELL (sea -50) and the atlas on its grid (lon/lat box mapped linearly: the UTM grid's
    turn and stretch across a ~40 km box are under the atlas's 250 m)."""
    meta = json.load(open(f'{rv.D}/{nm}.json'))
    f = int(round(CELL / meta['res']))
    h = rv.coarsen(np.load(f'{rv.D}/{nm}.npy').astype(float), f)
    h = np.where(np.isfinite(h), h, -50.)
    rf, am = atlas()
    lon0, lat0, lon1, lat1 = meta['bbox_lonlat']; H, W = h.shape
    lon = lon0 + (np.arange(W) + 0.5) / W * (lon1 - lon0); lat = lat1 - (np.arange(H) + 0.5) / H * (lat1 - lat0)
    ci = np.clip(((lon - am['x0']) / am['d']).astype(int), 0, rf.shape[1] - 1)
    ri = np.clip(((am['y0'] - lat) / am['d']).astype(int), 0, rf.shape[0] - 1)
    return h, rf[np.ix_(ri, ci)]


_CACHE = {}


def compare(nm, cfg):
    if nm not in _CACHE:
        _CACHE[nm] = island(nm)
    h, real = _CACHE[nm]
    land = (h > 5) & np.isfinite(real)
    if nm == 'kohala':      # Kohala itself (the box's NW), not Mauna Kea's flank
        H, W = h.shape; Y, X = np.mgrid[0:H, 0:W]; land &= (X < 0.75 * W) | (Y < 0.4 * H)
    mod = erode.rainfall(h, h <= 0, CELL, cfg)
    a, b = real[land] / real[land].mean(), mod[land] / mod[land].mean()
    la, lb = np.log(a), np.log(np.maximum(b, 1e-3))
    return dict(r=np.corrcoef(la, lb)[0, 1], rms=np.sqrt(np.mean((la - lb) ** 2)),
                range_real=np.percentile(a, 95) / np.percentile(a, 5), range_mod=np.percentile(b, 95) / np.percentile(b, 5),
                h=h[land], real=a, mod=b, max_real=a.max(), max_mod=b.max())


def report(cfg, names):
    out = []
    for nm in names:
        c = compare(nm, cfg); out.append(c['rms'])
        hb = [(lo, (c['h'] >= lo) & (c['h'] < lo + 300)) for lo in range(0, int(c['h'].max()), 300)]
        prof = ' '.join(f'{lo}:{c["real"][m].mean():.2f}/{c["mod"][m].mean():.2f}' for lo, m in hb if m.sum() > 20)
        print(f'{nm:10s} r {c["r"]:.2f} rms {c["rms"]:.2f} | range p95/p5 real {c["range_real"]:5.1f} model {c["range_mod"]:5.1f} | '
              f'max real {c["max_real"]:.1f} model {c["max_mod"]:.1f} | by height (real/model): {prof}', flush=True)
    print(f'mean rms {np.mean(out):.3f}')
    return np.mean(out)


KNOBS = {'rainLift': [0.03, 0.05, 0.1, 0.15, 0.25, 0.5], 'rainBase': [0.0, 0.0025, 0.005, 0.01, 0.02],
         'rainMaritime': [0.06, 0.12, 0.2, 0.3], 'rainDriftMeters': [1000, 2000, 3000, 5000],
         'inversion.meters': [1800, 2100, 2400], 'inversion.cloudBaseMeters': [0, 150, 300, 600],
         'inversion.cloudBaseSpreadMeters': [200, 400, 800], 'inversion.decayMeters': [400, 800, 1200, 2000]}


def setk(cfg, k, v):
    d = cfg
    for q in k.split('.')[:-1]:
        d = d[q]
    d[k.split('.')[-1]] = v


def getk(cfg, k):
    d = cfg
    for q in k.split('.'):
        d = d[q]
    return d


if __name__ == '__main__':
    args = sys.argv[1:]; wind = 70.; fit = False; names = []; sets = []
    while args:
        a = args.pop(0)
        if a == '--wind': wind = float(args.pop(0))
        elif a == '--fit': fit = True
        elif '=' in a: sets.append(a)
        else: names.append(a)
    names = names or ISLANDS
    cfg = json.load(open(os.path.join(HERE, '..', '..', 'island.json'))); cfg['windFromDegrees'] = wind
    for kv in sets:
        k, v = kv.split('=', 1); setk(cfg, k, json.loads(v))
    print(f'wind from {wind:.0f}; settings: ' + ', '.join(f'{k} {getk(cfg, k)}' for k in KNOBS))
    best = report(cfg, names)
    if fit:
        for rnd in range(3):
            for k, vals in KNOBS.items():
                cur = getk(cfg, k); scores = {}
                for v in vals:
                    setk(cfg, k, v); scores[v] = np.mean([compare(nm, cfg)['rms'] for nm in names])
                v = min(scores, key=scores.get); setk(cfg, k, v if scores[v] < best - 1e-4 else cur)
                best = min(best, scores[v])
                print(f'round {rnd} {k}: ' + ' '.join(f'{vv}:{s:.3f}' for vv, s in scores.items()) + f' -> {getk(cfg, k)} ({best:.3f})', flush=True)
        print('fitted: ' + ' '.join(f'{k}={json.dumps(getk(cfg, k))}' for k in KNOBS))
        report(cfg, names)
