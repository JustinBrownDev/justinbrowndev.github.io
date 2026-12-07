"""Quick labs: one process alone on a synthetic setup, with a metric for the
defect itself (ISLAND.md, "Lab test before a diagnostic bake"). Seconds to a
few minutes each, instead of a bake.

  python diag/labs.py lava     [key.path=json ...]   lava flows (construct._flow) building one shield
  python diag/labs.py rain     [key.path=json ...]   orographic rain (erode.rainfall) on a cone
  python diag/labs.py collapse [key.path=json ...]   flank collapse (erode.flank_collapse) on cones
  python diag/labs.py erosion  [key.path=json ...]   rain, rivers, hillslopes and the sea on a cone
  python diag/labs.py coast    [key.path=json ...]   cliffs, beaches and mud flats: an open coast and a sheltered bay
  python diag/labs.py tubes    [key.path=json ...]   lava tube caves under a gullied shield
  python diag/labs.py karst    [key.path=json ...]   streams off a volcanic cone across a ring of raised limestone
  python diag/labs.py reef     [key.path=json ...]   a fringing reef on a sinking cone: does it become a barrier with a lagoon?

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


# ---------------------------------------------------------------- erosion
def lab_erosion(cfg):
    """Rain, rivers, hillslopes and the sea on a ready-made cone (no
    construction, no uplift: upliftStart 1), with the lava's roughness (the
    model's own noise) on it, the wind from windFromDegrees. What the valleys
    become: their depth (the ground below its 2 km smoothing), their spacing
    and how regular it is around the cone (a comb is one sharp peak in the
    spectrum of the incision by azimuth; real flanks have a hierarchy: a few
    great valleys among many gulches, Waipio and Waimanu among the Kohala
    gulches), windward over leeward incision (the rain's asymmetry), and the
    grid (the 8- and 4-fold harmonics of the incision by azimuth)."""
    cell = float(os.environ.get('LAB_CELL', 120))
    steps = int(os.environ.get('LAB_STEPS', 150))
    top = float(os.environ.get('LAB_TOP', 2500))
    R = float(os.environ.get('LAB_RADIUS', 20000))
    n = int((2 * R + 16000) / cell)
    cfg['construction']['enabled'] = False
    if 'volcanism' in cfg:
        cfg['volcanism']['enabled'] = False
    cfg['flankCollapse']['enabled'] = False
    cfg['upliftStart'] = 1.0
    cfg['evolution'] = [{'meters': cell, 'steps': steps}]
    if 'frames' in cfg:
        cfg['frames'] = None
    Y, X = np.mgrid[0:n, 0:n] * cell
    c0 = n // 2 * cell
    r = np.hypot(Y - c0, X - c0)
    cone = np.where(r < R, top * (1 - r / R) ** 1.2, -(r - R) * 0.15)
    cone = np.maximum(cone, -2000.0)
    cone = cone + np.where(cone > 0, 30.0, 0.0) * erode.noise((n, n), cell, 2000.0, 2 * cell, 0.5)
    e = np.ones((n, n), bool)
    e[1:-1, 1:-1] = False
    edge = nd.distance_transform_edt(~e) * cell < 1000
    K = np.full((n, n), cfg['erosionK'])
    rain = erode.rainfall(cone, cone <= 0, cell, cfg)
    t0 = time.time()
    ev = erode.evolve(cone, edge, edge, K, rain, np.zeros((n, n)), cell, cfg, log=lambda *a: None)
    h = ev['height']
    land = h > 0
    inc = np.maximum(nd.gaussian_filter(h, 2000 / cell / 2) - h, 0) * land
    rr = 0.55 * R
    prof, amp, noise = harmonics(inc, n // 2, n // 2, R, cell)
    # the incision around the ring at rr: its spectrum by wavenumber (valleys around the ring)
    az = np.linspace(0, 2 * np.pi, 2048, endpoint=False)
    ring = nd.map_coordinates(inc, [n // 2 + rr * np.sin(az) / cell, n // 2 + rr * np.cos(az) / cell], order=1)
    P = np.abs(np.fft.rfft(ring - ring.mean())) ** 2
    k = np.arange(len(P))
    band = (k >= 8) & (k <= 400)
    kp = k[band][np.argmax(P[band])]
    spacing = 2 * np.pi * rr / kp
    # how much of the power is in the peak's neighbourhood (+-15%): a comb is one sharp peak
    near = band & (np.abs(k - kp) <= 0.15 * kp)
    sharp = P[near].sum() / P[band].sum()
    # depth by valley: the deepest incision in each 2-degree sector along the ring band; the
    # largest over the median (a hierarchy has a few far deeper than the rest)
    secs = [inc[(r > 0.35 * R) & (r < 0.75 * R) & (np.abs(((np.arctan2(Y - c0, X - c0) - a0 + np.pi) % (2 * np.pi)) - np.pi) < np.radians(1))].max()
            for a0 in np.radians(np.arange(0, 360, 2))]
    secs = np.array(secs)
    vy, vx = erode.wind_vector(cfg)
    wind = ((Y - c0) * vy + (X - c0) * vx) < 0
    ww = inc[land & wind & (r < 0.9 * R)].mean()
    lw = inc[land & ~wind & (r < 0.9 * R)].mean()
    print(f'erosion: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m; top {h.max():.0f} m (cone {top:.0f}); '
          f'valley depth mean {inc[land].mean():.0f} m, p99 {np.percentile(inc[land], 99):.0f} m; windward/leeward incision {ww / max(lw, 1e-9):.2f}')
    print(f'  around the ring at {rr / 1e3:.0f} km: valley spacing {spacing:.0f} m, peak sharpness {sharp:.2f} (one sharp peak: a comb); '
          f'deepest valley over the median {secs.max() / max(np.median(secs), 1e-9):.1f}')
    print(f'  incision harmonics by azimuth: 4-fold {amp[4]:.3f}, 8-fold {amp[8]:.3f}, others {noise:.3f}')
    plt = plt_()
    from matplotlib.colors import LightSource
    fig, ax = plt.subplots(1, 3, figsize=(16, 5))
    ax[0].imshow(LightSource(315, 35).shade(h, plt.cm.gist_earth, vert_exag=2, dx=cell, dy=cell, vmin=-2000, vmax=top + 300))
    ax[0].contour(h, [0], colors='b', linewidths=0.5)
    ax[0].set_title(f'after {steps} steps (wind from {cfg["windFromDegrees"]})')
    im = ax[1].imshow(inc, cmap='magma', vmax=np.percentile(inc[land], 99.5))
    ax[1].set_title('incision (below the 2 km smoothing)')
    plt.colorbar(im, ax=ax[1], shrink=0.7)
    ax[2].semilogy(k[band], P[band])
    ax[2].axvline(kp, color='r', lw=0.6)
    ax[2].set_title(f'ring spectrum (valleys around the ring), peak {spacing:.0f} m')
    ax[2].set_xlabel('valleys around the ring')
    fig.tight_layout()
    fig.savefig('lab-erosion.png', dpi=60)
    np.savez_compressed('lab-erosion.npz', height=h, cell=cell)


# ---------------------------------------------------------------- reef
def lab_reef(cfg):
    """Darwin's sequence on a cone sinking LAB_SINK m over the run (as a
    steady relative sea-level rise: the same thing to a reef), rain, rivers
    and the sea as in the coast lab. A fringing reef should keep its crest
    at the surface while the island sinks and, the crest outpacing the water
    behind it, become a barrier reef with a lagoon between it and the shore
    (Bora Bora, Moorea; the Truk lagoon further on). Along 360 rays from
    the centre: the crest (the reef's highest point, m from today's sea
    level), the share of rays with a living crest (within LAB_LIVE m of the
    surface), and a lagoon (water at least 5 m deeper than the crest between
    it and the shore): its share, width and depth; on the reef, the loose
    cover and the mud in the water (what smothers and shades coral)."""
    cell = float(os.environ.get('LAB_CELL', 60))
    steps = int(os.environ.get('LAB_STEPS', 300))
    top = float(os.environ.get('LAB_TOP', 1200))
    R = float(os.environ.get('LAB_RADIUS', 8000))
    sink = float(os.environ.get('LAB_SINK', 150))
    live = float(os.environ.get('LAB_LIVE', 5))
    n = int((2 * R + 12000) / cell)
    cfg['construction']['enabled'] = False
    if 'volcanism' in cfg:
        cfg['volcanism']['enabled'] = False
    cfg['flankCollapse']['enabled'] = False
    if 'farLoad' in cfg:
        cfg['farLoad']['enabled'] = False
    cfg['upliftStart'] = 1.0
    cfg['evolution'] = [{'meters': cell, 'steps': steps}]
    cfg['seaLevel'] = dict(cfg['seaLevel'], fallShare=[0, 0.001], riseShare=[0.001, 1], lowMeters=-sink)
    if 'frames' in cfg:
        cfg['frames'] = None
    Y, X = np.mgrid[0:n, 0:n] * cell
    c0 = n // 2 * cell
    r = np.hypot(Y - c0, X - c0)
    # a cone with a shelf: the old shore platform the reef starts on (0 to -20 m over 1.5 km), then the flank
    h = np.where(r < R, top * (1 - r / R) ** 1.2, np.where(r < R + 1500, -(r - R) / 1500 * 20.0, -20.0 - (r - R - 1500) * 0.2))
    h = np.maximum(h, -2000.0)
    h = h + np.where(h > 0, 20.0, 0.0) * erode.noise((n, n), cell, 2000.0, 2 * cell, 0.5)
    e = np.ones((n, n), bool)
    e[1:-1, 1:-1] = False
    edge = nd.distance_transform_edt(~e) * cell < 1000
    K = np.full((n, n), cfg['erosionK'])
    rain = erode.rainfall(h, h <= 0, cell, cfg)
    t0 = time.time()
    # (the sea level is lowMeters at the end of a rise from 0: the sinking island's frame. Heights below are
    # measured from the run's last sea level)
    ev = erode.evolve(h, edge, edge, K, rain, np.zeros((n, n)), cell, cfg, log=lambda *a: None)
    Lend = erode.sea_level(steps, steps, cfg['seaLevel'])
    H = ev['height'] - Lend
    lime = ev['lime']
    az = np.linspace(0, 2 * np.pi, 360, endpoint=False)
    rs = np.arange(0.5 * R, R + 4500, cell / 2)
    crest, lag, lw, ld, livec = [], [], [], [], 0
    for a in az:
        py, px = (c0 + rs * np.sin(a)) / cell, (c0 + rs * np.cos(a)) / cell
        hp = nd.map_coordinates(H, [py, px], order=1)
        lp = nd.map_coordinates(lime, [py, px], order=1)
        rf = (lp > 1.0) & (hp < 0)
        if not rf.any():
            crest.append(np.nan); continue
        k = np.argmax(np.where(rf, hp, -1e9))
        crest.append(hp[k])
        if hp[k] > -live:
            livec += 1
            # the shore: the last land before the crest, going out
            landk = np.nonzero(hp[:k] >= 0)[0]
            if len(landk):
                j0 = landk[-1]
                between = hp[j0 + 1:k]
                if len(between) and between.min() < hp[k] - 5:
                    lag.append(1); lw.append(rs[k] - rs[j0]); ld.append(-between.min())
                    continue
            lag.append(0)
    crest = np.array(crest)
    reef = (lime > 1.0) & (H < 0)
    print(f'reef: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m; cone {top:.0f} m R {R / 1e3:.0f} km, sinking {sink:.0f} m')
    ok = np.isfinite(crest)
    print(f'  reef on {ok.mean():.0%} of rays; crest (m from the sea) p10/50/90 '
          + (' '.join(f'{v:.1f}' for v in np.percentile(crest[ok], [10, 50, 90])) if ok.any() else '-')
          + f'; living crest (within {live:.0f} m) on {livec / 360:.0%} of rays')
    print(f'  lagoon behind a living crest on {np.sum(lag) / 360:.0%} of rays'
          + (f': width p50 {np.median(lw):.0f} m, depth p50 {np.median(ld):.0f} m' if lw else ''))
    print(f'  on the reef: limestone p50/p90 {np.percentile(lime[reef], 50):.1f}/{np.percentile(lime[reef], 90):.1f} m, '
          f'loose cover p50/p90 {np.percentile(ev["soil"][reef], 50):.1f}/{np.percentile(ev["soil"][reef], 90):.1f} m, '
          f'mud in the water p50/p90 {np.percentile(ev["seaFines"][reef], 50):.3f}/{np.percentile(ev["seaFines"][reef], 90):.3f}'
          if reef.any() else '  no reef')
    plt = plt_()
    fig, ax = plt.subplots(1, 2, figsize=(14, 5))
    from matplotlib.colors import LightSource
    ax[0].imshow(LightSource(315, 35).shade(H, plt.cm.gist_earth, vert_exag=2, dx=cell, dy=cell, vmin=-300, vmax=top))
    ax[0].contour(H, [0], colors='b', linewidths=0.5)
    ax[0].contour(np.where(reef, 1.0, 0.0), [0.5], colors='r', linewidths=0.5)
    ax[0].set_title('after the run (red: reef limestone >1 m under the sea)')
    for a in np.radians([0, 90, 180, 270]):
        py, px = (c0 + rs * np.sin(a)) / cell, (c0 + rs * np.cos(a)) / cell
        ax[1].plot(rs / 1e3, nd.map_coordinates(H, [py, px], order=1), lw=0.8, label=f'{np.degrees(a):.0f} deg')
        ax[1].plot(rs / 1e3, nd.map_coordinates(h, [py, px], order=1), 'k:', lw=0.4)
    ax[1].axhline(0, color='b', lw=0.5)
    ax[1].set_ylim(-150, 100)
    ax[1].legend(fontsize=7)
    ax[1].set_title(f'profiles (dotted: the start; the sea rose {sink:.0f} m over the run)')
    fig.tight_layout()
    fig.savefig('lab-reef.png', dpi=60)


# ---------------------------------------------------------------- karst
def lab_karst(cfg):
    """Streams off a volcanic cone across a ring of limestone (LAB_LIME m
    thick from LAB_RING x R out past the shore: raised makatea, as Mangaia's
    or Atiu's), rain, rivers and the sea as in the erosion lab. Does the
    limestone keep its plateau (real makatea has no surface streams: they
    sink at the contact) or do the volcanic streams saw straight across it?
    Metrics: valleys around rings on the basalt (just above the contact) and
    on the limestone (near the coast), counted as incision peaks deeper than
    LAB_VALLEY m; incision on each; limestone left."""
    import timeline
    cell = float(os.environ.get('LAB_CELL', 60))
    steps = int(os.environ.get('LAB_STEPS', 150))
    top = float(os.environ.get('LAB_TOP', 1200))
    R = float(os.environ.get('LAB_RADIUS', 8000))
    ring = float(os.environ.get('LAB_RING', 0.6))
    lime = float(os.environ.get('LAB_LIME', 60))
    vdeep = float(os.environ.get('LAB_VALLEY', 5))
    n = int((2 * R + 12000) / cell)
    cfg['construction']['enabled'] = False
    if 'volcanism' in cfg:
        cfg['volcanism']['enabled'] = False
    cfg['flankCollapse']['enabled'] = False
    if 'farLoad' in cfg:
        cfg['farLoad']['enabled'] = False
    cfg['upliftStart'] = 1.0
    cfg['evolution'] = [{'meters': cell, 'steps': steps}]
    if 'frames' in cfg:
        cfg['frames'] = None
    Y, X = np.mgrid[0:n, 0:n] * cell
    c0 = n // 2 * cell
    r = np.hypot(Y - c0, X - c0)
    cone = np.where(r < R, top * (1 - r / R) ** 1.2, -(r - R) * 0.15)
    cone = np.maximum(cone, -2000.0)
    cone = cone + np.where(cone > 0, 20.0, 0.0) * erode.noise((n, n), cell, 2000.0, 2 * cell, 0.5)
    ring_m = np.where((r > ring * R) & (r < R + 600), lime, 0.0)
    # (every new stack of this grid starts with the ring laid on: the run's own Stack, seeded)
    init0 = timeline.Stack.__init__
    def init(self, shape, K=6):
        init0(self, shape, K)
        if tuple(shape) == (n, n):
            self.deposit(timeline.MID['limestone'], ring_m)
    timeline.Stack.__init__ = init
    e = np.ones((n, n), bool)
    e[1:-1, 1:-1] = False
    edge = nd.distance_transform_edt(~e) * cell < 1000
    K = np.full((n, n), cfg['erosionK'])
    rain = erode.rainfall(cone, cone <= 0, cell, cfg)
    t0 = time.time()
    ev = erode.evolve(cone, edge, edge, K, rain, np.zeros((n, n)), cell, cfg, log=lambda *a: None)
    timeline.Stack.__init__ = init0
    h = ev['height']
    land = h > 0
    inc = np.maximum(nd.gaussian_filter(h, 1000 / cell / 2) - h, 0) * land
    az = np.linspace(0, 2 * np.pi, 4096, endpoint=False)
    def valleys(rr):
        v = nd.map_coordinates(inc, [n // 2 + rr * np.sin(az) / cell, n // 2 + rr * np.cos(az) / cell], order=1)
        pk = (v > vdeep) & (v >= np.roll(v, 1)) & (v > np.roll(v, -1))
        return int(pk.sum()), float(v.mean())
    zb = (r > (ring - 0.15) * R) & (r < ring * R) & land
    zl = (r > ring * R + 300) & (r < 0.95 * R) & land
    nb_, ib = valleys((ring - 0.05) * R)
    nl_, il = valleys(0.9 * R)
    left = (ev['lime'] > 1.0) & zl
    print(f'karst: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m; cone {top:.0f} m, R {R / 1e3:.0f} km, '
          f'limestone {lime:.0f} m from {ring:.2f} R')
    print(f'  valleys deeper than {vdeep:.0f} m: on the basalt above the contact {nb_}, on the limestone near the coast {nl_} '
          f'(crossing share {nl_ / max(nb_, 1):.2f}); incision mean basalt {inc[zb].mean():.1f} m, limestone {inc[zl].mean():.1f} m '
          f'(p90 {np.percentile(inc[zl], 90):.1f}); limestone left on {left.sum() / max(zl.sum(), 1):.0%} of its ring')
    plt = plt_()
    from matplotlib.colors import LightSource
    fig, ax = plt.subplots(1, 2, figsize=(12, 6))
    ax[0].imshow(LightSource(315, 35).shade(h, plt.cm.gist_earth, vert_exag=2, dx=cell, dy=cell, vmin=-1000, vmax=top + 200))
    ax[0].contour(r, [ring * R], colors='w', linewidths=0.5)
    ax[0].contour(h, [0], colors='b', linewidths=0.5)
    ax[0].set_title(f'after {steps} steps: limestone ring outside the white line')
    im = ax[1].imshow(inc, cmap='magma', vmax=max(np.percentile(inc[land], 99.5), 1))
    ax[1].contour(r, [ring * R], colors='c', linewidths=0.5)
    ax[1].set_title('incision (below the 1 km smoothing)')
    plt.colorbar(im, ax=ax[1], shrink=0.7)
    fig.tight_layout()
    fig.savefig('lab-karst.png', dpi=60)


# ---------------------------------------------------------------- coast
def lab_coast(cfg):
    """The sea's work on a cone with a sheltered bay: an open coast facing the
    wind (the waves' fetch) and, in the lee, a shallow bay (a drowned
    amphitheatre, 20 m deep, its mouth half closed by headlands), the setup
    where real islands keep their cliffs (windward Moloka'i, Na Pali), their
    beaches and, in the quiet water behind a headland, the mud flats
    mangroves colonise (tidal flats with fine sediment, little wave energy:
    Kosrae's and Pohnpei's lagoons). Per coast: the share of the shore
    that is cliff (ground over 30 degrees within 90 m of the sea), the
    sand and fines at the shore, and the tidal flat (within the tide
    of the sea, under 1 degree) with fine sediment over 0.5 m."""
    cell = float(os.environ.get('LAB_CELL', 60))
    steps = int(os.environ.get('LAB_STEPS', 150))
    top, R = 1500.0, 12000.0
    n = int((2 * R + 10000) / cell)
    cfg['construction']['enabled'] = False
    if 'volcanism' in cfg:
        cfg['volcanism']['enabled'] = False
    cfg['flankCollapse']['enabled'] = False
    cfg['upliftStart'] = 1.0
    cfg['evolution'] = [{'meters': cell, 'steps': steps}]
    if 'frames' in cfg:
        cfg['frames'] = None
    Y, X = np.mgrid[0:n, 0:n] * cell
    c0 = n // 2 * cell
    r = np.hypot(Y - c0, X - c0)
    vy, vx = erode.wind_vector(cfg)
    # the bay: in the lee, centred on the coast, a bowl 4 km across cut to 20 m below the sea
    by, bx = c0 + vy * R * 0.92, c0 + vx * R * 0.92
    rb = np.hypot(Y - by, X - bx)
    h = np.where(r < R, top * (1 - r / R) ** 1.2, -(r - R) * 0.15)
    bowl = -20.0 + 60.0 * (rb / 4000.0) ** 2
    h = np.where(rb < 4000, np.minimum(h, bowl), h)
    h = np.maximum(h, -1500.0)
    h = h + np.where(h > 0, 20.0, 0.0) * erode.noise((n, n), cell, 2000.0, 2 * cell, 0.5)
    e = np.ones((n, n), bool)
    e[1:-1, 1:-1] = False
    edge = nd.distance_transform_edt(~e) * cell < 1000
    K = np.full((n, n), cfg['erosionK'])
    rain = erode.rainfall(h, h <= 0, cell, cfg)
    t0 = time.time()
    ev = erode.evolve(h, edge, edge, K, rain, np.zeros((n, n)), cell, cfg, log=lambda *a: None)
    H = ev['height']
    sea = erode.drowned(H, edge, 0.0) | edge
    land = ~sea
    shore = land & nd.binary_dilation(sea)
    gy, gx = np.gradient(H, cell)
    sl = np.degrees(np.arctan(np.hypot(gy, gx)))
    near = land & (nd.distance_transform_edt(land) * cell <= 90)
    steep = nd.maximum_filter(np.where(near, sl, 0), size=int(180 / cell) | 1)
    tide = (cfg.get('seaLevel') or {}).get('tideMeters', 1.5)
    fines = ev['soil'] - ev['coarse'] - ev['sand']
    flat = (np.abs(H) <= tide) & (sl < 1.0) & (fines > 0.5)
    # the ground the ecology's mangrove takes (ecology.json): land below ~1.75 m, gentle, with fines
    fsh = fines / np.maximum(ev['soil'], 1e-3)
    mgr = land & (H < 1.75) & (np.radians(sl) < 0.14) & (fsh > 0.15) & (ev['soil'] > 0.2)
    reef = sea & (ev['lime'] > 1.0)
    dland = nd.distance_transform_edt(sea) * cell
    bayz = rb < 6000
    windz = (((Y - c0) * vy + (X - c0) * vx) < -0.5 * R) & ~bayz
    # the cliff's height: the rise from each shore cell to the highest ground within 150 m inland
    relief = nd.maximum_filter(np.where(land, H, -1e9), size=int(300 / cell) | 1) - np.maximum(H, 0)
    def coast(z, nm):
        sh = shore & z
        if not sh.any():
            return f'{nm}: no shore'
        nm = f'{nm}: rise within 150 m of the shore p50/p90 {np.percentile(relief[sh], 50):.0f}/{np.percentile(relief[sh], 90):.0f} m;'
        return (f'{nm}: shore {sh.sum() * cell / 1e3:.1f} km, cliff {(steep[sh] > 30).mean():.0%} (slope p90 {np.percentile(steep[sh], 90):.0f} deg), '
                f'sand {ev["sand"][sh].mean():.2f} m, fines {fines[sh].mean():.2f} m; tidal flat with fines {(flat & z).sum() * cell * cell / 1e6:.2f} km2; '
                f'mangrove ground {(mgr & z).sum() * cell * cell / 1e6:.2f} km2; reef {(reef & z).sum() * cell * cell / 1e6:.2f} km2' + (f' (p50 {np.percentile(dland[reef & z], 50):.0f} m offshore, crest p50 {np.percentile(H[reef & z], 50):.1f} m)' if (reef & z).any() else ''))
    print(f'coast: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m')
    # the windward profile: along the wind's line from the centre, start and end (every cell from
    # 3 km inside the old coast to 2 km out)
    rs = np.arange(R - 3000, R + 2000, cell)
    py_, px_ = (c0 - vy * rs) / cell, (c0 - vx * rs) / cell
    h0 = nd.map_coordinates(h, [py_, px_], order=1)
    h1 = nd.map_coordinates(H, [py_, px_], order=1)
    print('  windward profile, km from the centre: ' + ' '.join(f'{v / 1e3:.2f}' for v in rs[::2]))
    print('    start (m): ' + ' '.join(f'{v:.0f}' for v in h0[::2]))
    print('    end   (m): ' + ' '.join(f'{v:.0f}' for v in h1[::2]))
    import timeline
    eol = ev['stack'].total([timeline.MID['eolianite']])
    lime_l = land & (ev['lime'] > 1.0)
    print(f'  carbonate on land: limestone >1 m on {lime_l.sum() * cell * cell / 1e6:.2f} km2'
          + (f' (up to {H[lime_l].max():.0f} m, thickness p50 {np.percentile(ev["lime"][lime_l], 50):.1f} m)' if lime_l.any() else '')
          + f', eolianite >1 m on {(land & (eol > 1.0)).sum() * cell * cell / 1e6:.2f} km2'
          + (f' (max {eol[land].max():.1f} m)' if land.any() else ''))
    print('  ' + coast(windz, 'windward open coast'))
    print('  ' + coast(bayz, 'lee bay'))
    plt = plt_()
    from matplotlib.colors import LightSource
    fig, ax = plt.subplots(1, 3, figsize=(16, 5))
    ax[0].imshow(LightSource(315, 35).shade(H, plt.cm.gist_earth, vert_exag=2, dx=cell, dy=cell, vmin=-1500, vmax=top + 200))
    ax[0].contour(H, [0], colors='b', linewidths=0.5)
    ax[0].set_title(f'after {steps} steps (wind from {cfg["windFromDegrees"]})')
    im = ax[1].imshow(np.where(land | (H > -30), ev['sand'], np.nan), cmap='YlOrBr', vmax=3)
    ax[1].set_title('sand (m)'); plt.colorbar(im, ax=ax[1], shrink=0.7)
    im = ax[2].imshow(np.where(land | (H > -30), fines, np.nan), cmap='BrBG_r', vmax=3)
    ax[2].contour(flat, [0.5], colors='r', linewidths=0.6)
    ax[2].set_title('fines (m); red: tidal flat with fines'); plt.colorbar(im, ax=ax[2], shrink=0.7)
    fig.tight_layout()
    fig.savefig('lab-coast.png', dpi=60)
    np.savez_compressed('lab-coast.npz', height=H, cell=cell, sand=ev['sand'], soil=ev['soil'])


# ---------------------------------------------------------------- lava tubes
def lab_tubes(cfg):
    """Lava tubes (tubes.tubes) under a shield: the old surface a cone (the
    pile), the present ground the cone with radial valleys cut into it
    (hashed azimuths, V-shaped, deepening downslope: the gulches that open
    the tubes). How many vents make tubes, how many entrances the valleys
    open, the caves carved, the tubes' sinuosity (Kazumura's ~1.1-1.3 over
    km), and the grid: the share of tube segments within 5 degrees of the
    grid's eight directions (isotropic: 22%)."""
    import tubes as tubes_mod
    import geology
    tc = cfg['tubes']
    step = float(os.environ.get('LAB_CELL', 30))
    top, R = float(os.environ.get('LAB_TOP', 2500)), 20000.0
    n = int((2 * R + 8000) / step)
    Y, X = np.mgrid[0:n, 0:n] * step
    c0 = n // 2 * step
    r = np.hypot(Y - c0, X - c0)
    th = np.arctan2(Y - c0, X - c0)
    pile = np.where(r < R, top * (1 - r / R) ** 1.1, -(r - R) * 0.2)
    E = pile.copy()
    nv = int(os.environ.get('LAB_VALLEYS', 40))
    for k in range(nv):
        a0 = 2 * np.pi * (k + 0.5 * geology.hash01(k, 1, 77)) / nv
        depth = float(os.environ.get('LAB_VDEPTH', 150)) * (0.5 + 0.5 * (geology.hash01(k, 2, 77) + 1) / 2)
        dth = np.angle(np.exp(1j * (th - a0)))
        across = np.abs(dth) * r
        d = depth * np.clip(r / R, 0, 1) * np.clip(1 - across / 250.0, 0, 1) * (r < R)
        E = E - d
    roof = np.full((n, n), -1e9)
    up = np.zeros((n, n))
    t0 = time.time()
    lines = []
    out = tubes_mod.tubes(pile, up, E, roof, step, tc, log=lambda m: lines.append(m))
    print(f'tubes: {time.time() - t0:.0f} s; ' + ' '.join(lines))
    if not out:
        return
    ang, sin_ = [], []
    for tb in out:
        dx, dz = np.diff(tb[:, 0]), np.diff(tb[:, 2])
        ang.append(np.degrees(np.arctan2(dz, dx)) % 45)
        L = np.hypot(dx, dz).sum()
        sin_.append(L / max(np.hypot(tb[-1, 0] - tb[0, 0], tb[-1, 2] - tb[0, 2]), 1e-9))
    ang = np.concatenate(ang)
    near8 = np.mean(np.minimum(ang, 45 - ang) < 5)
    depth_ = [np.median(at_ - tb[:, 1]) for tb in out for at_ in [nd.map_coordinates(E, [tb[:, 2] / step, tb[:, 0] / step], order=1)]]
    print(f'  {len(out)} caves; length p50 {np.median([np.hypot(np.diff(tb[:, 0]), np.diff(tb[:, 2])).sum() for tb in out]):.0f} m; '
          f'sinuosity p50 {np.median(sin_):.2f}; roof depth p50 {np.median(depth_):.0f} m; '
          f'segments within 5 deg of the grid directions {near8:.0%} (isotropic 22%)')
    plt = plt_()
    from matplotlib.colors import LightSource
    fig, ax = plt.subplots(1, 1, figsize=(8, 8))
    ax.imshow(LightSource(315, 35).shade(E, plt.cm.gist_earth, vert_exag=2, dx=step, dy=step, vmin=-1000, vmax=top + 300),
              extent=(0, n * step, n * step, 0))
    for tb in out:
        ax.plot(tb[:, 0], tb[:, 2], 'r', lw=1.5)
    ax.set_title(f'{len(out)} lava tube caves (red) under a gullied shield')
    fig.tight_layout()
    fig.savefig('lab-tubes.png', dpi=60)


if __name__ == '__main__':
    which = sys.argv[1]
    cfg = config(sys.argv[2:])
    {'lava': lab_lava, 'rain': lab_rain, 'collapse': lab_collapse, 'erosion': lab_erosion, 'coast': lab_coast, 'tubes': lab_tubes, 'karst': lab_karst, 'reef': lab_reef}[which](cfg)
