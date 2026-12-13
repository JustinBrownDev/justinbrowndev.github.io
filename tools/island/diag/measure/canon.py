"""Canonical measures: the published ones, so our numbers can sit beside papers'. Real DEMs, labs, canvases alike.

  python diag/measure/canon.py [--png=OUT.png] NAME|LABEL=PATH.npz ...     (real names from $ISLAND_DEM; --real = the usual ten)

120 m grid, the largest island, land above the sea. Definitions (sources; [M] = formula recalled, not checked at the source):
  H/WB     height over basal width (the circle of the land's area): Grosse et al. 2012 MORVOLC, Geomorphology 136. Shields < ~0.10.
  slope    mean slope of the land, deg (MORVOLC). Shields < ~12 (Grosse & Kervyn 2018).
  EI       ellipticity of the contours, mean over 10 levels: pi (L/2)^2 / A, L the longest axis (circle 1) [M].
  II       irregularity of the contours, mean over 10 levels: di - (di_ellipse - 1), di = P / (2 sqrt(pi A)), the ellipse the
           one of the same EI (smooth 1; a dissected volcano 1.5-3) [M].
  HI       hypsometric integral, (mean - min) / (max - min): Strahler 1952.
  R1 R2.5 R5   relief in a window, max - min within a circle of that radius (km), median over the land, m.
  Dd       drainage density, km of channel per km2 at a 1 km2 channel head (priority-flood routing; fixed for all).
  theta    channel concavity: S ~ A^-theta, log-binned medians, 1-50 km2 (Flint 1974; Wobus et al. 2006).
  ksn      normalised steepness, median S A^0.45 over the same channels (A in m2; theta_ref 0.45).
  hack     Hack's exponent: channel length ~ A^h over the basins' main stems.
  lambda   valley spacing, km: the wavelength where the land's relief spectrum most exceeds its power-law background
           (Perron, Kirchner & Dietrich 2008, 2009), searched 0.8-12 km.
  SDI      shoreline development, P / (2 sqrt(pi A)) (circle 1), the shore at this grid.
  gone     the denudation ratio's cheap stand-in: volume under a 6 km envelope over the envelope's volume (runaway.py).
           The papers fit the envelope through dated relict slabs (Hildenbrand 2008, Salvany 2012, Menendez 2008: 26% Gran Canaria)."""
import os, sys, json, heapq
import numpy as np
from numba import njit
from scipy import ndimage as nd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
D = os.environ.get('ISLAND_DEM') or os.path.join(os.environ.get('ISLAND_WORK', 'work'), 'dem')
G = 120.0
REAL = ['kauai.cop', 'tahiti.cop', 'reunion.cop', 'molokai_e', 'w_maui.cop', 'pohnpei.cop', 'moorea.cop', 'nuku_hiva.cop', 'tutuila.cop', 'hiva_oa.cop']
YOUNG = ['fernandina.cop', 'karthala.cop', 'fogo.cop', 'pico.cop', 'la_palma.cop', 'el_hierro.cop', 'savaii.cop']
COLS = ['km2', 'top', 'H/WB', 'slope', 'EI', 'II', 'HI', 'R1', 'R2.5', 'R5', 'Dd', 'theta', 'ksn', 'hack', 'lambda', 'SDI', 'gone']
FMT = ['{:.0f}', '{:.0f}', '{:.3f}', '{:.1f}', '{:.2f}', '{:.2f}', '{:.2f}', '{:.0f}', '{:.0f}', '{:.0f}', '{:.2f}', '{:.2f}', '{:.0f}', '{:.2f}', '{:.1f}', '{:.2f}', '{:.0%}']


def resample(h, c):
    if abs(c - G) < 1:
        return h
    if c < G:
        f = int(round(G / c)); H, W = h.shape[0] // f * f, h.shape[1] // f * f
        return h[:H, :W].reshape(H // f, f, W // f, f).mean((1, 3))
    return nd.zoom(h, c / G, order=1)


def load(arg):
    if '=' in arg:
        lab, p = arg.split('=', 1); d = np.load(p); return lab, resample(d['height'].astype(float), float(d['cell']))
    h = np.nan_to_num(np.load(f'{D}/{arg}.npy').astype(float)); c = float(json.load(open(f'{D}/{arg}.json'))['res'])
    return arg.replace('.cop', ''), resample(h, c)


@njit(cache=True)
def _route(h, land):
    """Priority flood from the shore: receivers with no pits, and the order (downstream first)."""
    Hh, W = h.shape
    recv = np.full(Hh * W, -1, np.int64); order = np.empty(Hh * W, np.int64); n = 0
    seen = np.zeros(Hh * W, np.bool_)
    dy = (-1, -1, -1, 0, 0, 1, 1, 1); dx = (-1, 0, 1, -1, 1, -1, 0, 1)
    heap = [(0.0, 0)]; heap.pop()
    for y in range(Hh):
        for x in range(W):
            if land[y, x]:
                for k in range(8):
                    yy, xx = y + dy[k], x + dx[k]
                    if yy < 0 or yy >= Hh or xx < 0 or xx >= W or not land[yy, xx]:
                        seen[y * W + x] = True; heapq.heappush(heap, (h[y, x], y * W + x)); break
    while len(heap) > 0:
        z, c = heapq.heappop(heap)
        order[n] = c; n += 1
        y, x = c // W, c % W
        # (steepest descent where the ground allows: the lowest already-drained neighbour)
        for k in range(8):
            yy, xx = y + dy[k], x + dx[k]
            if 0 <= yy < Hh and 0 <= xx < W and land[yy, xx]:
                m = yy * W + xx
                if not seen[m]:
                    seen[m] = True; recv[m] = c; heapq.heappush(heap, (max(h[yy, xx], z), m))
    A = np.zeros(Hh * W); Lm = np.zeros(Hh * W)
    for i in range(n):
        A[order[i]] = 1.0
    for i in range(n - 1, -1, -1):
        c = order[i]; r = recv[c]
        if r >= 0:
            A[r] += A[c]
            d = 1.4142135623730951 if (c // W != r // W and c % W != r % W) else 1.0
            if Lm[c] + d > Lm[r]:
                Lm[r] = Lm[c] + d
    return recv, order[:n], A, Lm


def contour_shape(land_at):
    """(EI, II) of one contour's largest patch."""
    lab, k = nd.label(land_at)
    if k == 0:
        return None
    m = lab == (np.bincount(lab.ravel())[1:].argmax() + 1)
    A = m.sum()
    if A < 200:
        return None
    edge = m & ~nd.binary_erosion(m)
    ys, xs = np.nonzero(edge)
    s = np.c_[xs, ys][:: max(1, len(xs) // 600)].astype(float)
    L = np.sqrt(((s[:, None, :] - s[None, :, :]) ** 2).sum(-1)).max()
    # the outline's length: cell edges facing out, x pi/4 (a staircase overstates a smooth line by 4/pi)
    P = sum((m & ~np.roll(m, sh, ax)).sum() for sh, ax in ((1, 0), (-1, 0), (1, 1), (-1, 1))) * np.pi / 4
    EI = np.pi * (L / 2) ** 2 / A
    di = P / (2 * np.sqrt(np.pi * A))
    a = L / 2; b = A / (np.pi * a)                              # the ellipse of the same long axis and area
    Pe = np.pi * (3 * (a + b) - np.sqrt((3 * a + b) * (a + 3 * b)))
    return EI, di - (Pe / (2 * np.sqrt(np.pi * A)) - 1)


def spacing(h, land):
    r = (h - nd.gaussian_filter(h, 6000 / G)) * land
    wy, wx = np.hanning(r.shape[0]), np.hanning(r.shape[1])
    P = np.abs(np.fft.fft2(r * wy[:, None] * wx[None, :])) ** 2
    ky, kx = np.meshgrid(np.fft.fftfreq(r.shape[0], G), np.fft.fftfreq(r.shape[1], G), indexing='ij')
    k = np.hypot(ky, kx)
    lam = np.geomspace(800.0, 12000.0, 22); out = []
    for a, b in zip(lam[:-1], lam[1:]):
        s = (k > 1 / b) & (k <= 1 / a)
        out.append(P[s].mean() if s.any() else np.nan)
    out = np.array(out); mid = np.sqrt(lam[:-1] * lam[1:]); ok = np.isfinite(out) & (out > 0)
    p = np.polyfit(np.log(mid[ok]), np.log(out[ok]), 1)
    ex = np.log(out[ok]) - np.polyval(p, np.log(mid[ok]))
    return mid[ok][ex.argmax()] / 1000.0


def measure(h):
    import runaway
    lab, k = nd.label(h > 0)
    land = lab == (np.bincount(lab.ravel())[1:].argmax() + 1)
    ys, xs = np.nonzero(land)
    sl = np.s_[max(ys.min() - 60, 0):ys.max() + 60, max(xs.min() - 60, 0):xs.max() + 60]
    h, land = np.where(land, h, np.minimum(h, 0.0))[sl], land[sl]
    m = {}
    A = land.sum() * G * G
    m['km2'], m['top'] = A / 1e6, h.max()
    m['H/WB'] = h.max() / (2 * np.sqrt(A / np.pi))
    gy, gx = np.gradient(h, G)
    m['slope'] = np.degrees(np.arctan(np.hypot(gy, gx)))[land].mean()
    cs = [contour_shape(h > z * h.max()) for z in np.linspace(0.02, 0.6, 10)]
    cs = [c for c in cs if c]
    m['EI'], m['II'] = np.mean([c[0] for c in cs]), np.mean([c[1] for c in cs])
    m['HI'] = h[land].mean() / h.max()
    for key, rk in (('R1', 1000), ('R2.5', 2500), ('R5', 5000)):
        r = int(rk / G); yy, xx = np.mgrid[-r:r + 1, -r:r + 1]; fp = yy * yy + xx * xx <= r * r
        st = max(1, r // 4)                                     # (on a thinned grid: the window is large)
        hs = h[::st, ::st]; fs = fp[::st, ::st]
        rel = nd.maximum_filter(hs, footprint=fs) - nd.minimum_filter(np.maximum(hs, 0), footprint=fs)
        m[key] = np.median(rel[land[::st, ::st]])
    recv, order, Ac, Lm = _route(h, land)
    Ac = Ac * G * G; hf = h.ravel()
    ch = np.nonzero((Ac >= 1e6) & (recv >= 0))[0]
    W = h.shape[1]
    d = np.where((ch // W != recv[ch] // W) & (ch % W != recv[ch] % W), G * np.sqrt(2), G)
    m['Dd'] = d.sum() / 1e3 / (A / 1e6)
    # slope over ~600 m of channel (five cells down), so one cell's noise does not set it
    dn = ch.copy(); dist = np.zeros(len(ch))
    for _ in range(5):
        r = recv[dn]; ok = r >= 0
        dist += np.where(ok, np.where((dn // W != r // W) & (dn % W != r % W), G * np.sqrt(2), G), 0.0)
        dn = np.where(ok, r, dn)
    S = (hf[ch] - np.maximum(hf[dn], 0)) / np.maximum(dist, G)
    sel = (Ac[ch] < 5e7) & (S > 1e-4)
    bins = np.geomspace(1e6, 5e7, 9); la, ls_ = [], []
    for a, b in zip(bins[:-1], bins[1:]):
        q = sel & (Ac[ch] >= a) & (Ac[ch] < b)
        if q.sum() >= 8:
            la.append(np.log(np.sqrt(a * b))); ls_.append(np.log(np.median(S[q])))
    m['theta'] = -np.polyfit(la, ls_, 1)[0] if len(la) >= 3 else np.nan
    m['ksn'] = np.median(S[sel] * Ac[ch][sel] ** 0.45) if sel.any() else np.nan
    out = np.nonzero((recv < 0) & (Ac >= 2e6))[0]                 # basins by their mouths
    m['hack'] = np.polyfit(np.log(Ac[out]), np.log(np.maximum(Lm[out], 1) * G), 1)[0] if len(out) >= 6 else np.nan
    m['lambda'] = spacing(h, land)
    P = sum((land & ~np.roll(land, s_, ax)).sum() for s_, ax in ((1, 0), (-1, 0), (1, 1), (-1, 1))) * G * np.pi / 4
    m['SDI'] = P / (2 * np.sqrt(np.pi * A))
    try:
        m['gone'] = float(runaway.measure(h, G, full=True)['gone'])
    except Exception:
        m['gone'] = np.nan
    return m


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if '--real' in sys.argv:
        args = REAL + args
    if '--young' in sys.argv:
        args = YOUNG + args
    rows = []
    print(f"{'':22s}" + ''.join(f'{c:>8s}' for c in COLS))
    for a in args:
        lab, h = load(a)
        m = measure(h)
        rows.append((lab, a, m))
        print(f'{lab[:22]:22s}' + ''.join(f'{f.format(m[c]):>8s}' for c, f in zip(COLS, FMT)), flush=True)
    png = [a[6:] for a in sys.argv[1:] if a.startswith('--png=')]
    if png:
        import matplotlib; matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        mature = [m for lab, a, m in rows if a in REAL]
        fig, ax = plt.subplots(figsize=(17, 0.42 * len(rows) + 1.6)); ax.axis('off')
        cell = [[f.format(m[c]) for c, f in zip(COLS, FMT)] for lab, a, m in rows]
        t = ax.table(cellText=cell, rowLabels=[lab for lab, a, m in rows], colLabels=COLS, loc='center', cellLoc='center')
        t.auto_set_font_size(False); t.set_fontsize(9); t.scale(1, 1.4)
        if mature:
            for i, (lab, a, m) in enumerate(rows):
                for j, c in enumerate(COLS[2:], 2):
                    v = [q[c] for q in mature if np.isfinite(q[c])]
                    if a in REAL or '=' not in a:
                        col = '#eef3f8' if a in REAL else '#f6f6f6'
                    else:
                        col = '#d9f0d3' if min(v) <= m[c] <= max(v) else '#f7c6c0'
                    t[i + 1, j].set_facecolor(col)
        ax.set_title(os.path.basename(png[0])[:-4] + ': canonical measures (blue: the ten mature real islands; grey: erupting ones; ours green inside the mature range, red outside)', fontsize=11)
        fig.tight_layout(); fig.savefig(png[0], dpi=90)
