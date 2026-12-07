"""Quick labs: one process alone on a synthetic setup, with a metric for the
defect itself (ISLAND.md, "Lab test before a diagnostic bake"). Seconds to a
few minutes each, instead of a bake.

  python diag/labs.py lava     [key.path=json ...]   lava flows (construct._flow) building one shield
  python diag/labs.py rain     [key.path=json ...]   orographic rain (erode.rainfall) on a cone
  python diag/labs.py collapse [key.path=json ...]   flank collapse (erode.flank_collapse) on cones

Keys override island.json (as diag/ctest.py). Each writes lab-NAME.png in
the working directory and prints its metrics. The grid checks:
  - rotation residual: the same setup turned 30 degrees, the result turned
    back and diffed (rms over rms; 0 for a process free of the grid);
  - harmonics: a round setup's result around the centre (reach or volume by
    azimuth), its 4- and 8-fold Fourier amplitudes (the grid's square and
    octagon) against the other low orders (what irregularity alone gives).
"""
import json, os, sys, time
import numpy as np
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import construct, erode, timeline  # noqa: E402


def config(args):
    cfg = json.load(open(os.path.join(HERE, '..', 'island.json')))
    for kv in args:
        k, v = kv.split('=', 1)
        d = cfg
        ks = k.split('.')
        for q in ks[:-1]:
            d = d[q]
        d[ks[-1]] = json.loads(v)
    return cfg


def harmonics(f, cy, cx, rmax, cell, thresh=None):
    """f around (cy, cx) by azimuth (720 rays): with thresh, the reach (the
    farthest radius where f > thresh), else the sum along the ray. Returns
    (profile, {k: amplitude over the mean}, noise: the median of orders 2-16
    that are not multiples of 4)."""
    az = np.linspace(0, 2 * np.pi, 720, endpoint=False)
    r = np.arange(0, rmax, cell / 2)
    Y = cy + np.outer(np.sin(az), r) / cell
    X = cx + np.outer(np.cos(az), r) / cell
    v = nd.map_coordinates(f, [Y, X], order=1, mode='constant', cval=0.0)
    if thresh is not None:
        prof = np.array([r[np.nonzero(row > thresh)[0][-1]] if (row > thresh).any() else 0.0 for row in v])
    else:
        prof = (v * r).sum(1)
    F = np.abs(np.fft.rfft(prof)) / len(prof)
    m = max(F[0], 1e-12)
    amp = {k: 2 * F[k] / m for k in range(1, 17)}
    noise = float(np.median([amp[k] for k in range(2, 17) if k % 4]))
    return prof, amp, noise


def rot_residual(a, b, deg, mask):
    """b turned back by deg (either sense: the better) against a, rms over a's rms."""
    best = None
    for sg in (1, -1):
        br = nd.rotate(b, sg * deg, reshape=False, order=1, mode='nearest')
        r = np.sqrt(((a - br)[mask] ** 2).mean()) / max(np.sqrt((a[mask] ** 2).mean()), 1e-12)
        if best is None or r < best[0]:
            best = (r, br)
    return best


def plt_():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    return plt


# ---------------------------------------------------------------- lava
def lab_lava(cfg):
    """One volcano on a flat sea floor, built by the construction alone (no
    erosion, no flexure, no vertical motion). Summit vents only by default
    (rifts.summitShare 1): a round shield is the right answer, so its 4- and
    8-fold harmonics are the grid's. Also: the profile's shape (a real
    shield is convex: Mauna Loa's flanks steepen down to the sea, then the
    submarine slope steepens again), the aspect (the long over the short
    axis), the volume kept and the reach."""
    cc = cfg['construction']
    cc['rifts']['summitShare'] = cc['rifts'].get('summitShare', 1.0) if os.environ.get('LAB_RIFTS') else 1.0
    cc['flexure']['share'] = 0.0
    cc['postshield']['enabled'] = False
    cc.setdefault('vertical', {}).update(coreShare=0.0, underplateShare=0.0, swellMeters=0.0, spreadShare=0.0)
    total = int(os.environ.get('LAB_STEPS', 300))
    cc['volcano']['volumeKm3'] = float(os.environ.get('LAB_KM3', 300))
    cc['volcano']['lifeShare'] = 0.6
    cc['hotspot']['startShare'] = cc['hotspot']['endShare'] = 0.0
    C = cc['flows']['gridMeters']
    n = int(os.environ.get('LAB_CELLS', 500))
    c0 = n // 2 * C
    con = construct.Construction(cc, [(c0, c0)], total)
    shape = (n, n)
    b = con.floor(shape, C)
    z = np.zeros(shape)
    s, g, w, a, sa, last, uplift = (z.copy() for _ in range(7))
    stk = timeline.Stack(shape)
    edge = np.zeros(shape, bool)
    edge[:2] = edge[-2:] = True
    edge[:, :2] = edge[:, -2:] = True
    con.grids(shape, C, b, uplift)
    t0 = time.time()
    for t in range(total):
        con.step(t, b, s, g, w, a, sa, stk, last, uplift, 0.0, edge, C)
    h = b + s
    D = h - con.floor(shape, C)
    _, amp, noise = harmonics(D, n // 2, n // 2, c0 - 2 * C, C, thresh=20.0)
    _, ampv, noisev = harmonics(D, n // 2, n // 2, c0 - 2 * C, C)
    # the radial profile (mean by radius) and its shape: the height at each tenth of the
    # reach against the straight line from summit to toe (+: convex)
    Y, X = np.mgrid[0:n, 0:n]
    r = np.hypot(Y - n // 2, X - n // 2) * C
    rb = (r / (2 * C)).astype(int)
    prof = nd.mean(D, rb, np.arange(rb.max() + 1))
    reach = np.nonzero(prof > 20)[0][-1] * 2 * C if (prof > 20).any() else 0
    xs = np.linspace(0, reach, 11)
    ph = np.interp(xs, np.arange(len(prof)) * 2 * C, prof)
    lin = ph[0] + (ph[-1] - ph[0]) * xs / max(reach, 1)
    conv = (ph - lin)[1:-1] / max(ph[0] - ph[-1], 1)
    on = D > 20
    ys, xs_ = np.nonzero(on)
    cov = np.cov(np.vstack([xs_, ys])) if on.sum() > 2 else np.eye(2)
    ev = np.sqrt(np.maximum(np.linalg.eigvalsh(cov), 1e-9))
    print(f'lava: {time.time() - t0:.0f} s, {con.flows} flows, {total} steps; kept {D[D > 0].sum() * C * C / 1e9:.0f} km3 '
          f'of {cc["volcano"]["volumeKm3"]:.0f}; summit {D.max():.0f} m above the floor (top {h.max():.0f} m), reach {reach / 1e3:.1f} km; '
          f'aspect {ev[1] / ev[0]:.2f}')
    print(f'  reach harmonics: 4-fold {amp[4]:.3f}, 8-fold {amp[8]:.3f}, others (median 2-16) {noise:.3f}; '
          f'volume harmonics: 4-fold {ampv[4]:.3f}, 8-fold {ampv[8]:.3f}, others {noisev:.3f}')
    print(f'  profile against the straight line, tenths of the reach (+ convex, share of the relief): {np.round(conv, 2)}')
    plt = plt_()
    from matplotlib.colors import LightSource
    fig, ax = plt.subplots(1, 3, figsize=(16, 5))
    ax[0].imshow(LightSource(315, 35).shade(h, plt.cm.gist_earth, vert_exag=3, dx=C, dy=C, vmin=-4000, vmax=max(h.max(), 0) + 500))
    ax[0].contour(D, [20, 500, 1000, 2000, 3000], colors='k', linewidths=0.4)
    ax[0].set_title('shield (contours above the floor)')
    ax[1].plot(np.arange(len(prof)) * 2 * C / 1e3, prof)
    ax[1].plot(xs / 1e3, lin, 'k:')
    ax[1].set_title('mean profile by radius (dotted: straight)'); ax[1].set_xlabel('km')
    ax[2].bar(range(1, 17), [amp[k] for k in range(1, 17)])
    ax[2].axhline(noise, color='r', lw=0.6)
    ax[2].set_title('reach harmonics (red: median of non-grid orders)')
    fig.tight_layout()
    fig.savefig('lab-lava.png', dpi=60)


# ---------------------------------------------------------------- rain
def lab_rain(cfg):
    """Orographic rain on a cone in the sea (a round island: Mauna Kea's
    or Kauai's shape). Windward over leeward rain (Kauai: ~10-20x from
    Wai'ale'ale to the Mana plain; Hawai'i Island: Hilo ~3.3 m vs Kona ~0.6
    m), the wettest point's height (under the inversion in the trades) and
    the grid: the wind turned 30 degrees, the rain turned back."""
    cell = float(os.environ.get('LAB_CELL', 240))
    n = int(80000 / cell)
    Y, X = np.mgrid[0:n, 0:n] * cell
    r = np.hypot(Y - n // 2 * cell, X - n // 2 * cell)
    top = float(os.environ.get('LAB_TOP', 3000))
    h = np.where(r < 25000, top * (1 - r / 25000) ** 1.3, 0) - np.where(r >= 25000, (r - 25000) * 0.1, 0) + 1.0
    sea = h <= 0
    t0 = time.time()
    a = erode.rainfall(h, sea, cell, cfg)
    w0 = cfg['windFromDegrees']
    cfg['windFromDegrees'] = w0 + 30
    b = erode.rainfall(h, sea, cell, cfg)
    cfg['windFromDegrees'] = w0
    land = ~sea
    res, br = rot_residual(np.where(land, a, 0), np.where(land, b, 0), 30, land)
    vy, vx = erode.wind_vector(cfg)
    up = ((Y - n // 2 * cell) * vy + (X - n // 2 * cell) * vx) < 0     # the windward half (facing the wind)
    ww, lw = a[land & up].mean(), a[land & ~up].mean()
    k = np.argmax(np.where(land, a, -1))
    print(f'rain: {time.time() - t0:.1f} s; windward/leeward mean {ww / lw:.2f} (wettest {a[land].max():.2f}, driest {a[land].min():.2f} of the land mean; '
          f'ratio {a[land].max() / a[land].min():.1f}); wettest at {h.flat[k]:.0f} m; rotation residual {res:.3f}')
    plt = plt_()
    fig, ax = plt.subplots(1, 3, figsize=(15, 5))
    for i, (f, tt) in enumerate(((a, f'rain, wind from {w0}'), (br, 'wind +30, turned back'), (a - br, 'difference'))):
        im = ax[i].imshow(np.where(land, f, np.nan), cmap='viridis' if i < 2 else 'RdBu_r')
        ax[i].contour(h, [0, 1000, 2000], colors='w', linewidths=0.4)
        ax[i].set_title(tt)
        plt.colorbar(im, ax=ax[i], shrink=0.7)
    fig.tight_layout()
    fig.savefig('lab-rain.png', dpi=60)


# ---------------------------------------------------------------- collapse
def lab_collapse(cfg):
    """Flank collapse on bare cones of a range of heights and flank slopes,
    each with an active rift through the summit (the intrusion field: a
    Gaussian riftPoreMeters wide along it), at sea level 0. Which ones fail
    (the real giants fail Hawaiian shields at 2-4 km with ~5-12 degree
    flanks and active rifts), the scar's volume, area and FS, and the grid:
    the rift turned 30 degrees, the scar turned back."""
    fc = dict(cfg['flankCollapse'])
    cell = float(os.environ.get('LAB_CELL', 120))
    n = int(90000 / cell)
    Y, X = np.mgrid[0:n, 0:n] * cell
    cy = cx = n // 2 * cell

    def cone(top, slope):
        r = np.hypot(Y - cy, X - cx)
        return np.maximum(top - r * slope, -4000.0)

    def rift(az):
        along = (Y - cy) * np.sin(az) + (X - cx) * np.cos(az)
        across = -(Y - cy) * np.cos(az) + (X - cx) * np.sin(az)
        m = fc.get('riftPoreMeters', 3000.0)
        return np.maximum(np.exp(-((Y - cy) ** 2 + (X - cx) ** 2) / m ** 2),
                          np.exp(-(across / m) ** 2) * (np.abs(along) < 25000))

    def run(top, slope, az):
        erode._COLLAPSES.clear()
        b = cone(top, slope)
        z = np.zeros_like(b)
        s, g, sa, a, w = z.copy(), z.copy(), z.copy(), z.copy(), z.copy()
        sea = b <= 0
        b0 = b.copy()
        r = erode.flank_collapse(b, s, g, sa, a, w, sea, 0.0, cell, fc, 0, rift(az))
        return r, b0 - b

    t0 = time.time()
    rows = []
    for top in (1000, 2000, 3000, 4000):
        line = []
        for deg in (3, 5, 8, 12):
            r, _ = run(top, np.tan(np.radians(deg)), 0.3)
            line.append('    -    ' if r is None else f'{r[0]:5.0f}/{r[2]:.2f}')
        rows.append(f'  {top:5d} m: ' + '  '.join(line))
    print(f'collapse: which cones fail (km3 / FS min), flank slope 3, 5, 8, 12 deg across; {time.time() - t0:.0f} s')
    print('\n'.join(rows))
    top, deg = float(os.environ.get('LAB_TOP', 3000)), float(os.environ.get('LAB_DEG', 8))
    ra, da = run(top, np.tan(np.radians(deg)), 0.3)
    rb, db = run(top, np.tan(np.radians(deg)), 0.3 + np.radians(30))
    if ra is None or rb is None:
        print(f'  grid check ({top:.0f} m, {deg:.0f} deg): no collapse ({ra}, {rb})')
        return
    m = (da > 0) | (db > 0)
    res, br = rot_residual(da, db, 30, np.ones_like(m))
    sc = da > 1.0
    # the scar's shape: its outline's compactness and its headwall (the steepest
    # ground left at the scar's upslope rim)
    after = cone(top, np.tan(np.radians(deg))) - da
    gy, gx = np.gradient(after, cell)
    sl = np.degrees(np.arctan(np.hypot(gy, gx)))
    rim = sc ^ nd.binary_erosion(sc)
    print(f'  grid check ({top:.0f} m, {deg:.0f} deg): {ra[0]:.0f} vs {rb[0]:.0f} km3, rotation residual {res:.2f}; '
          f'scar {ra[1]:.0f} km2, headwall slope max {sl[rim].max():.0f} deg, p90 {np.percentile(sl[rim], 90):.0f}')
    plt = plt_()
    from matplotlib.colors import LightSource
    fig, ax = plt.subplots(1, 3, figsize=(15, 5))
    ax[0].imshow(LightSource(315, 35).shade(after, plt.cm.gist_earth, vert_exag=3, dx=cell, dy=cell, vmin=-4000, vmax=top + 500))
    ax[0].contour(after, [0], colors='b', linewidths=0.6)
    ax[0].set_title(f'{top:.0f} m cone, {deg:.0f} deg, after')
    for i, (f, tt) in enumerate(((da, 'removed'), (da - br, 'removed minus turned-back'))):
        im = ax[i + 1].imshow(f, cmap='magma' if i == 0 else 'RdBu_r')
        ax[i + 1].set_title(tt)
        plt.colorbar(im, ax=ax[i + 1], shrink=0.7)
    fig.tight_layout()
    fig.savefig('lab-collapse.png', dpi=60)


if __name__ == '__main__':
    which = sys.argv[1]
    cfg = config(sys.argv[2:])
    {'lava': lab_lava, 'rain': lab_rain, 'collapse': lab_collapse}[which](cfg)
