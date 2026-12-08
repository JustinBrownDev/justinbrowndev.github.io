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
  python diag/labs.py makatea  [key.path=json ...]   reef grown while the island sinks, then lifted: raised limestone (Mangaia)
  python diag/labs.py ecology  [key.path=json ...]   plant cover on a tall cone: zones, treeline, forest, meadows
  python diag/labs.py rivers   [key.path=json ...]   rivers and creeks on a cone with a coastal plain: density, meanders, oxbows
  python diag/labs.py groundwater [key.path=json ...] the water table under a cone: basal lens, springs, seeps
  python diag/labs.py memory   [key.path=json ...]   each stage's peak memory and time at a few sizes, extrapolated to the full map
  python diag/labs.py [list|built|stubs|new]          every lab the island needs, built or stubbed (diag/catalog.py);
                                                      a stub's name prints its card (what it will ask, set up and measure)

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
import construct, erode, hydro, timeline  # noqa: E402
import ledger  # noqa: E402
M = ledger.metric   # a run's headline numbers, recorded with it (diag/ledger.py)


_sea_level = erode.sea_level


def _lab_sea_level(t, total, sl):
    """The labs' sea: with the real record (seaLevel.record.enabled) a lab's
    run spans its own steps at LAB_KYR_PER_STEP (2.67 kyr, the bake's 900
    steps over 2400 kyr) instead of the record's runKyr (a 150-step lab
    would otherwise skip through 2.4 Myr at 16 kyr a step); and LAB_TREND m
    of sinking over the run (the island's subsidence, which the labs, having
    no construction, otherwise lack): the sea relatively LAB_TREND m lower
    at the start, today's at the end."""
    rec = (sl or {}).get('record') or {}
    if rec.get('enabled'):
        sl = dict(sl, record=dict(rec, runKyr=total * float(os.environ.get('LAB_KYR_PER_STEP', 2.67))))
    tr = float(os.environ.get('LAB_TREND', 0))
    return _sea_level(t, total, sl) - tr * (1 - t / total)


erode.sea_level = _lab_sea_level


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
    M('summit_m', D.max()); M('reach_km', reach / 1e3); M('aspect', ev[1] / ev[0]); M('reach_4fold', amp[4]); M('reach_8fold', amp[8]); M('reach_noise', noise)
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
    M('wind_lee_ratio', ww / lw); M('wet_dry_ratio', a[land].max() / a[land].min()); M('wettest_at_m', h.flat[k]); M('rot_residual', res)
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
    M('top_m', h.max()); M('valley_depth_mean_m', inc[land].mean()); M('valley_depth_p99_m', np.percentile(inc[land], 99)); M('wind_lee_incision', ww / max(lw, 1e-9))
    M('valley_spacing_m', spacing); M('peak_sharpness', sharp); M('inc_4fold', amp[4]); M('inc_8fold', amp[8]); M('inc_noise', noise)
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


# ---------------------------------------------------------------- shared: a ready-made cone, eroded
def _evolve(h, edge, K, rain, cell, cfg):
    """erode.evolve as the labs run it. LAB_EVCACHE=path.npz: the run's arrays
    (and each stack material's thickness, mat_NAME) are kept, and read back
    instead of running when the file exists, so the measures after it
    iterate in seconds (only for measuring: a changed setting needs the run
    again)."""
    cache = os.environ.get('LAB_EVCACHE')
    if cache and os.path.exists(cache):
        z = np.load(cache)
        ev = {k: z[k] for k in z.files if not k.startswith('trace:')}
        ev['trace'] = _untrace(z)
        return ev
    n = h.shape[0]
    # what each stage did to the ground over the run (erode.TRACE: read-only, the run is the same)
    erode.TRACE = {} if os.environ.get('LAB_TRACE', '1') != '0' else None
    ev = erode.evolve(h, edge, edge, K, rain, np.zeros(h.shape), cell, cfg, log=lambda *a: None)
    ev['trace'] = erode.TRACE or {}
    erode.TRACE = None
    if cache:
        keep = {k: v for k, v in ev.items() if isinstance(v, np.ndarray) and v.shape == h.shape}
        for st, d in ev['trace'].items():
            for k, v in d.items():
                keep[f'trace:{st}:{k}'] = np.asarray(v)
        st = ev.get('stack')
        if st is not None and hasattr(st, 'total'):
            for name, mid in timeline.MID.items():
                keep['mat_' + name] = st.total([mid])
        np.savez_compressed(cache, **keep)
    return ev


def _untrace(z):
    tr = {}
    for k in z.files:
        if k.startswith('trace:'):
            _, st, q = k.split(':')
            tr.setdefault(st, {})[q] = z[k] if z[k].ndim else z[k].item()
    return tr


def _traced(ev, stage, land=None, cell=None):
    """A stage's work over the run (erode.TRACE): (lowered, raised, rock taken) fields, m."""
    d = ev.get('trace', {}).get(stage)
    if d is None:
        z = np.zeros_like(ev['height'], dtype=float)
        return z, z, z
    return d['lower'], d['raise'], d['rock']


def _cone(cfg, R, top, cell, steps, apron=0.0, sink=None, sea_cfg=None):
    """A cone of radius R (m), top m high, on a grid of `cell` m, eroded for
    `steps` (rain, rivers, the sea; no construction), with an optional gentle
    apron (a coastal plain `apron` m wide at slope 0.01 outside R) and the
    sea's history (sea_cfg: seaLevel's keys). -> (ev, h0, r, n, c0)."""
    n = int((2 * (R + apron) + 12000) / cell)
    cfg['construction']['enabled'] = False
    if 'volcanism' in cfg:
        cfg['volcanism']['enabled'] = False
    cfg['flankCollapse']['enabled'] = False
    if 'farLoad' in cfg:
        cfg['farLoad']['enabled'] = False
    cfg['upliftStart'] = 1.0
    cfg['evolution'] = [{'meters': cell, 'steps': steps}]
    if sea_cfg:
        cfg['seaLevel'] = dict(cfg['seaLevel'], **sea_cfg)
    if 'frames' in cfg:
        cfg['frames'] = None
    Y, X = np.mgrid[0:n, 0:n] * cell
    c0 = n // 2 * cell
    r = np.hypot(Y - c0, X - c0)
    h = np.where(r < R, apron * 0.01 + top * np.clip(1 - r / R, 0, 1) ** 1.2,
                 np.where(r < R + apron, (R + apron - r) * 0.01, -(r - R - apron) * 0.15))
    h = np.maximum(h, -2000.0)
    h = h + np.where(h > 0, 20.0, 0.0) * erode.noise((n, n), cell, 2000.0, 2 * cell, 0.5)
    e = np.ones((n, n), bool)
    e[1:-1, 1:-1] = False
    edge = nd.distance_transform_edt(~e) * cell < 1000
    K = np.full((n, n), cfg['erosionK'])
    rain = erode.rainfall(h, h <= 0, cell, cfg)
    # LAB_EVCACHE=path.npz: the run's arrays are kept, so the measures after it iterate in seconds
    # (only for measuring: a changed setting needs the run again)
    ev = _evolve(h, edge, K, rain, cell, cfg)
    ev['rain'] = rain
    ev['edge'] = edge
    return ev, h, r, n, c0


# ---------------------------------------------------------------- makatea (raised limestone)
def lab_makatea(cfg):
    """Raised reef limestone as thick as real makatea (Mangaia, Atiu,
    Henderson: tens of metres, standing as a cliffed rim around the old
    volcano). The reef grows while the island sinks (the sea rising
    LAB_SINK m over the first LAB_SINK_SHARE of the run: accommodation),
    then the island is lifted (the sea falling back over the last
    LAB_LIFT_SHARE: the far load's bulge, `farLoad`). Metrics: limestone on
    land (area, thickness p50/p90, height reached), its rim (limestone
    standing higher than the volcanic ground inside it: Mangaia's makatea
    rings a lower interior), and terraces (old crests at distinct heights).
    Real: Mangaia's makatea 20-60 m thick, up to ~70 m above the sea."""
    cell = float(os.environ.get('LAB_CELL', 60))
    steps = int(os.environ.get('LAB_STEPS', 300))
    sink = float(os.environ.get('LAB_SINK', 100))
    s1 = float(os.environ.get('LAB_SINK_SHARE', 0.6))
    l0 = 1 - float(os.environ.get('LAB_LIFT_SHARE', 0.3))
    t0 = time.time()
    # (the sea rises to +sink over [0, s1] and falls back to 0 over [l0, 1]: sinking, then the lift)
    ev, h0, r, n, c0 = _cone(cfg, 8000.0, 1200.0, cell, steps,
                             sea_cfg=dict(lowMeters=sink, fallShare=[0.0, s1], riseShare=[l0, 1.0]))
    H, lime = ev['height'], ev['lime']
    land = H > 0
    L_ = land & (lime > 1.0)
    print(f'makatea: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m; sea up {sink:.0f} m over {s1:.0%} of the run, '
          f'back over the last {1 - l0:.0%}')
    if not L_.any():
        print('  no limestone on land'); return
    print(f'  limestone on land: {L_.sum() * cell * cell / 1e6:.2f} km2, thickness p50/p90 {np.percentile(lime[L_], 50):.1f}/'
          f'{np.percentile(lime[L_], 90):.1f} m, up to {H[L_].max():.0f} m')
    M('lime_land_km2', L_.sum() * cell * cell / 1e6); M('lime_p50_m', np.percentile(lime[L_], 50)); M('lime_p90_m', np.percentile(lime[L_], 90)); M('lime_top_m', H[L_].max())
    # the rim: along rays, the limestone's highest point against the volcanic ground just inside it
    az = np.linspace(0, 2 * np.pi, 180, endpoint=False)
    rs = np.arange(2000, 14000, cell / 2)
    rim = 0
    for a in az:
        py, px = (c0 + rs * np.sin(a)) / cell, (c0 + rs * np.cos(a)) / cell
        hp = nd.map_coordinates(H, [py, px], order=1)
        lp = nd.map_coordinates(lime, [py, px], order=1)
        k = np.nonzero((lp > 1.0) & (hp > 0))[0]
        if len(k) and k[0] > 10:
            inner = hp[max(0, k[0] - int(600 / (cell / 2))):k[0]]
            rim += hp[k].max() > inner.min() + 5
    hist, edges_ = np.histogram(H[L_], bins=np.arange(0, H[L_].max() + 5, 5))
    terr = int(np.sum((hist[1:-1] > hist[:-2]) & (hist[1:-1] > hist[2:]) & (hist[1:-1] > 0.05 * hist.max())))
    print(f'  a rim (limestone above the ground inside it) on {rim / len(az):.0%} of rays; terraces (height peaks) {terr}')
    M('rim_rays', rim / len(az)); M('terraces', terr)
    # the radial section, averaged over azimuth (median): the ground, the limestone's base, its
    # thickness, on land and under the sea, every 250 m out from the summit
    rb = np.arange(4000, 13000, 250)
    print('  radial section (median over azimuth): r km, ground m, limestone m (p90), share with any')
    sec = []
    for a0 in rb:
        z = (r >= a0) & (r < a0 + 250)
        g, l_ = np.median(H[z]), lime[z]
        sec.append((a0, g, np.median(l_), np.percentile(l_, 90)))
        if np.percentile(l_, 90) > 0.5 or abs(g) < 150:
            print(f'    {a0 / 1000:5.2f}: {g:7.1f} m, lime {np.median(l_):5.1f} ({np.percentile(l_, 90):5.1f}) m, any {np.mean(l_ > 0.5):.0%}')
    plt = plt_()
    from matplotlib.colors import LightSource
    fig, ax = plt.subplots(1, 3, figsize=(18, 6))
    sec = np.array(sec)
    ax[2].plot(sec[:, 0] / 1000, sec[:, 1], 'k', label='ground')
    ax[2].plot(sec[:, 0] / 1000, sec[:, 1] - sec[:, 2], 'b', label='limestone base (p50)')
    ax[2].plot(sec[:, 0] / 1000, sec[:, 1] - sec[:, 3], 'c', label='limestone base (p90)')
    ax[2].axhline(0, color='0.5', lw=0.5)
    ax[2].set_ylim(-300, 400)
    ax[2].legend()
    ax[2].set_title('radial section (km from the summit)')
    ax[0].imshow(LightSource(315, 35).shade(H, plt.cm.gist_earth, vert_exag=2, dx=cell, dy=cell, vmin=-300, vmax=1300))
    ax[0].contour(H, [0], colors='b', linewidths=0.5)
    ax[0].set_title('after the run')
    im = ax[1].imshow(np.where(land, lime, np.nan), cmap='viridis', vmax=max(np.percentile(lime[L_], 99), 1))
    plt.colorbar(im, ax=ax[1], shrink=0.7)
    ax[1].set_title('limestone on land (m)')
    fig.tight_layout()
    fig.savefig('lab-makatea.png', dpi=60)


# ---------------------------------------------------------------- ecology zones
def lab_ecology(cfg):
    """The plant cover on a tall eroded cone (LAB_TOP m: wet windward and dry
    leeward, a cloud belt, a treeline), with the ecology's own fields and
    rules (ecology.simulate). What we want (Hawai'i's zones as the
    reference: Mauna Kea and Haleakala): forest blanketing the wet windward
    slopes to the cloud belt's top (~1800-2500 m), a treeline below the
    trade-wind inversion (~2500-3000 m) above which shrubland and alpine
    grass/barren, dry lee slopes with open woodland and grass (meadows), and
    no forest on bare rock or salt-sprayed shore. Metrics: by 250 m height
    band and by windward/leeward half, the cover of each layer and its
    dominant type; the treeline (highest band with tree cover > 0.3); the
    forest share of the land; meadows (ground layer > 0.5, trees < 0.2,
    shrubs < 0.3)."""
    cell = float(os.environ.get('LAB_CELL', 90))
    steps = int(os.environ.get('LAB_STEPS', 100))
    top = float(os.environ.get('LAB_TOP', 3500))
    import ecology
    t0 = time.time()
    # the eroded cone is cached (LAB_CACHE=path.npz): the ecology's own rules iterate in seconds on it
    cache = os.environ.get('LAB_CACHE')
    if cache and os.path.exists(cache):
        z = np.load(cache)
        ev = {k: z[k] for k in ('height', 'soil', 'coarse', 'saprolite')}
        n = ev['height'].shape[0]
        c0 = n // 2 * cell
    else:
        ev, h0, r, n, c0 = _cone(cfg, 22000.0, top, cell, steps)
        if cache:
            np.savez_compressed(cache, **{k: ev[k] for k in ('height', 'soil', 'coarse', 'saprolite')})
    H = ev['height']
    ecfg = json.load(open(os.path.join(os.path.dirname(HERE), 'ecology.json')))
    for kv in os.environ.get('LAB_ECO', '').split():
        k, v = kv.split('=', 1)
        d = ecfg
        ks = k.split('.')
        for kk in ks[:-1]:
            d = d[int(kk)] if isinstance(d, list) else d[kk]
        d[ks[-1]] = json.loads(v)
    inp = dict(height=H, soil=ev['soil'], coarse=ev['coarse'], saprolite=ev['saprolite'], water=np.full(H.shape, np.nan), sea=H <= 0)
    res = ecology.simulate(inp, ecfg, cfg, cell, log=lambda *a: None)
    land = res['land']
    lay = res['layers']
    tree = lay['tree']['cover'] if 'tree' in lay else np.zeros_like(H)
    names = [p['name'] for p in ecfg['pfts']]
    vy, vx = erode.wind_vector(cfg)
    Y, X = np.mgrid[0:n, 0:n] * cell
    wind = ((Y - c0) * vy + (X - c0) * vx) < 0
    print(f'ecology: {time.time() - t0:.0f} s; cone {top:.0f} m, {steps} erosion steps at {cell:.0f} m; layers {list(lay)}')
    bands = np.arange(0, H.max() + 250, 250)
    # the conditions behind the cover, by band and side: rain (mm), fog, the water index, summer
    # drought, the height above drainage (HAND: p50 and the share under 2 m) and the willow's suitability
    fl = res['fields']
    for side, m in (('windward', wind), ('leeward', ~wind)):
        print(f'  {side} conditions:')
        for b0 in bands[:-1:2]:
            z = land & m & (H >= b0) & (H < b0 + 500)
            if z.sum() < 20:
                continue
            print(f'    {b0:5.0f}-{b0 + 500:5.0f} m: rain {np.median(fl["rain"][z]):5.0f} mm, fog {fl["fog"][z].mean():.2f}, '
                  f'water {np.median(fl["water"][z]):.2f}, drought {np.median(fl["drought"][z]):.2f}, '
                  f'hand p50 {np.median(fl["hand"][z]):5.1f} m (<2 m {np.mean(fl["hand"][z] < 2):.0%}), '
                  f'flood {fl["flood"][z].mean():.2f}, willow {res["cover"]["willow"][z].mean():.2f}')
    tl = {}
    for side, m in (('windward', wind), ('leeward', ~wind)):
        rows = []
        for b0 in bands[:-1]:
            z = land & m & (H >= b0) & (H < b0 + 250)
            if z.sum() < 20:
                continue
            dom = {}
            for L in lay:
                d = lay[L]['dominant'][z]
                d = d[d < 255]
                dom[L] = names[np.bincount(d).argmax()] if len(d) else '-'
            rows.append((b0, {L: float(lay[L]['cover'][z].mean()) for L in lay}, dom))
            if float(tree[z].mean()) > 0.3:
                tl[side] = b0 + 250
        print(f'  {side}:')
        for b0, cv, dom in rows:
            print(f'    {b0:5.0f}-{b0 + 250:5.0f} m: ' + ', '.join(f'{L} {cv[L]:.2f} ({dom[L]})' for L in lay))
    grass = lay['ground']['cover'] if 'ground' in lay else np.zeros_like(H)
    shrub = lay['shrub']['cover'] if 'shrub' in lay else np.zeros_like(H)
    meadow = land & (grass > 0.5) & (tree < 0.2) & (shrub < 0.3)
    print(f'  treeline (tree cover > 0.3): windward {tl.get("windward", 0):.0f} m, leeward {tl.get("leeward", 0):.0f} m; '
          f'forest (tree > 0.5) on {np.mean(tree[land] > 0.5):.0%} of the land; meadows on {meadow.sum() / land.sum():.0%}')
    M('treeline_wind_m', tl.get('windward', 0)); M('treeline_lee_m', tl.get('leeward', 0)); M('forest_share', np.mean(tree[land] > 0.5)); M('meadow_share', meadow.sum() / land.sum())
    plt = plt_()
    fig, ax = plt.subplots(1, 2, figsize=(12, 6))
    ax[0].imshow(np.where(land, tree, np.nan), cmap='Greens', vmin=0, vmax=1)
    ax[0].contour(H, np.arange(500, H.max(), 500), colors='k', linewidths=0.3)
    ax[0].set_title('tree cover (contours every 500 m)')
    ax[1].imshow(np.where(land, grass, np.nan), cmap='YlOrBr', vmin=0, vmax=1)
    ax[1].set_title('ground layer cover (grass, herbs)')
    fig.tight_layout()
    fig.savefig('lab-ecology.png', dpi=60)


# ---------------------------------------------------------------- rivers and creeks
def lab_rivers(cfg):
    """Rivers and creeks on an eroded cone with a coastal plain (LAB_APRON m
    wide, slope 1%: where real islands' rivers meander, Hanalei, Waimea,
    Wailua), as the bake makes them: erode.rivers on the eroded ground,
    widths from drainage, smoothed courses, then meander.run on the gentle
    reaches. Metrics: drainage density (km of channel per km2 of land),
    channel heads per km2, the stream order of the largest (Strahler-like by
    junction counts), sinuosity of the plain's reaches (real meandering
    rivers 1.5-3), oxbow lakes (one oxbow = a win), junction angles (acute
    on steep ground, wider on the plain)."""
    cell = float(os.environ.get('LAB_CELL', 60))
    steps = int(os.environ.get('LAB_STEPS', 150))
    apron = float(os.environ.get('LAB_APRON', 3000))
    import meander
    t0 = time.time()
    ev, h0, r, n, c0 = _cone(cfg, 8000.0, 1200.0, cell, steps, apron=apron)
    H = ev['height']
    sea = erode.drowned(H, ev['edge'], 0.0) | ev['edge']
    lakes = np.zeros_like(sea)
    net, _ = erode.rivers(H, sea, lakes, ev['rain'], cell, cfg['riverMinDrainageKm2'] * 1e6, cfg['routeRho8'], cfg['riverStubMeters'])
    courses = []
    total = 0.0
    for cells, area in net:
        width = np.maximum.accumulate(np.clip(cfg['riverWidthPerSqrtKm2'] * np.sqrt(area / 1e6), cfg['riverMinWidth'], cfg['riverMaxWidth']))
        res_ = hydro.resample(hydro.chaikin(cells.astype(float), 3), 0.25)
        total += np.hypot(*np.diff(res_, axis=0).T).sum() * cell
        courses.append((res_, np.interp(np.linspace(0, 1, len(res_)), np.linspace(0, 1, len(width)), width), 0))
    courses.sort(key=lambda c: -c[1].max())
    land = ~sea
    akm2 = land.sum() * cell * cell / 1e6
    out, oxbows = meander.run(courses, H, cell, cfg.get('meander'), sea=sea, log=lambda *a: None)
    plain = land & (r > 8000)
    sin_ = []
    for pts, w, src in out:
        P = np.asarray(pts) * cell
        on = plain[np.clip(np.asarray(pts)[:, 0].astype(int), 0, n - 1), np.clip(np.asarray(pts)[:, 1].astype(int), 0, n - 1)]
        if on.sum() > 20:
            Q = P[on]
            L_ = np.hypot(*np.diff(Q, axis=0).T).sum()
            sin_.append(L_ / max(np.hypot(*(Q[-1] - Q[0])), 1e-9))
    print(f'rivers: {time.time() - t0:.0f} s; cone 1200 m with a {apron / 1e3:.0f} km plain, {steps} steps at {cell:.0f} m')
    print(f'  {len(net)} channels, drainage density {total / 1e3 / akm2:.2f} km/km2, heads {len(net) / akm2:.2f} per km2; '
          f'on the plain sinuosity p50/max {np.median(sin_) if sin_ else 0:.2f}/{max(sin_) if sin_ else 0:.2f} ({len(sin_)} reaches); '
          f'oxbow lakes {len(oxbows)}')
    M('channels', len(net)); M('drainage_density', total / 1e3 / akm2); M('sinuosity_p50', np.median(sin_) if sin_ else 0); M('sinuosity_max', max(sin_) if sin_ else 0); M('oxbows', len(oxbows))
    plt = plt_()
    from matplotlib.colors import LightSource
    fig, ax = plt.subplots(1, 1, figsize=(8, 8))
    ax.imshow(LightSource(315, 35).shade(H, plt.cm.gist_earth, vert_exag=2, dx=cell, dy=cell, vmin=-200, vmax=1300))
    for pts, w, src in out:
        p = np.asarray(pts)
        ax.plot(p[:, 1], p[:, 0], 'b', lw=0.3 + 0.03 * float(np.max(w)))
    for pts, w in oxbows:
        p = np.asarray(pts)
        ax.plot(p[:, 1], p[:, 0], 'c', lw=1.5)
    ax.set_title(f'rivers (blue) and oxbow lakes (cyan): {len(oxbows)}')
    fig.tight_layout()
    fig.savefig('lab-rivers.png', dpi=60)


# ---------------------------------------------------------------- groundwater
def lab_groundwater(cfg):
    """The water table under an eroded cone (groundwater.py's climate,
    recharge, transmissivity and solve, as the bake runs it), with the
    rivers held at their surface. What we want (Hawai'i's groundwater as the
    reference): a basal lens near sea level under most of the island (its
    table a metre or few above the sea a few km in: Ghyben-Herzberg, the
    fresh water 40x as deep below the sea), high-level water where dikes or
    ash beds hold it (the rift zones), springs where valleys cut the table
    (Waipio's and Waimanu's headwalls), seeps at the coast. Metrics: depth
    to the table by height band, the table's height above the sea by
    distance from the coast, the seeping share of the land and where it is
    (valley floors, the coast, the slopes), springs on valley heads."""
    cell = float(os.environ.get('LAB_CELL', 90))
    steps = int(os.environ.get('LAB_STEPS', 100))
    import groundwater
    t0 = time.time()
    ev, h0, r, n, c0 = _cone(cfg, 12000.0, 2000.0, cell, steps)
    H = ev['height']
    sea = erode.drowned(H, ev['edge'], 0.0) | ev['edge']
    gw = cfg['groundwater']
    eco = json.load(open(os.path.join(os.path.dirname(HERE), 'ecology.json')))
    net, _ = erode.rivers(H, sea, np.zeros_like(sea), ev['rain'], cell, cfg['riverMinDrainageKm2'] * 1e6, cfg['routeRho8'], cfg['riverStubMeters'])
    riv = np.zeros_like(sea)
    for cells, area in net:
        riv[cells[:, 0], cells[:, 1]] = True
    held = sea | (riv if gw.get('riversHeld', False) else False)   # (as groundwater.run)
    level = np.where(sea, 0.0, H)
    gy, gx = np.gradient(H, cell)
    slope = np.hypot(gx, gy)
    P, pet = groundwater.climate(H, ev['rain'], eco['climate'])
    R_, _ = groundwater.recharge(P, pet, ev['soil'], slope, gw)
    R_ = np.where(held, 0.0, R_)
    # the dike complex (construct.core, as the bake saves it): a summit and two rift arms
    # (LAB_RIFTS degrees, comma separated; empty: none)
    from types import SimpleNamespace
    az = [np.radians(float(a)) for a in os.environ.get('LAB_RIFTS', '60,240').split(',') if a.strip()]
    Y, X = np.mgrid[0:n, 0:n] * cell
    dikes = construct.Construction.core(SimpleNamespace(cc=cfg['construction'], v=[{'x': c0, 'z': c0, 'rifts': az}]),
                                        X.astype(float), Y.astype(float)) if az else np.zeros_like(H)
    T = groundwater.transmissivity(ev['soil'], ev['coarse'], ev['saprolite'], ev['hard'], gw, ev['alluvium'], dikes)
    Hw, seep = groundwater.solve(H, T, R_, held, level, cell, gw['iterations'], log=lambda *a: None)
    land = ~sea
    depth = np.where(sea, 0.0, np.maximum(H - Hw, 0))
    dc = nd.distance_transform_edt(land) * cell
    print(f'groundwater: {time.time() - t0:.0f} s; cone 2000 m, {steps} steps at {cell:.0f} m; dikes '
          f'{gw["conductivity"].get("dikeShare", 0)} of the rock at {gw["conductivity"].get("dike")} m/yr, rifts {os.environ.get("LAB_RIFTS", "60,240")}')
    dz = land & (dikes > 0.5)
    fz = land & (dikes < 0.05)
    if dz.any():
        sd = dz & (seep > 0)
        print(f'  dike complex ({dz.sum() * cell * cell / 1e6:.0f} km2 of land): table above the sea p50/p90 '
              f'{np.median(Hw[dz]):.0f}/{np.percentile(Hw[dz], 90):.0f} m, depth to it p50 {np.median(depth[dz]):.0f} m; '
              f'seeping {sd.sum() / dz.sum():.1%} of it ({np.sum(seep[sd]) * cell * cell / 1e6:.1f} Mm3 a year)')
        M('dike_table_p50_m', np.median(Hw[dz])); M('dike_table_p90_m', np.percentile(Hw[dz], 90)); M('dike_seep_share', sd.sum() / dz.sum())
        print(f'  outside it (dikes < 0.05): table p50/p90 {np.median(Hw[fz]):.1f}/{np.percentile(Hw[fz], 90):.1f} m; '
              f'land seeping {np.mean(seep[fz] > 0):.1%}')
        # the rift's springs by height: where valleys cut into the high water (Waiahole's tunnels, the windward heads)
        hs = H[sd]
        if hs.size:
            print(f'  springs in the complex at heights p10/50/90 {np.percentile(hs, [10, 50, 90]).round(0)} m')
    for lo, hi in ((0, 1000), (1000, 3000), (3000, 6000), (6000, 12000)):
        z = land & (dc >= lo) & (dc < hi) & ~riv
        if z.any():
            print(f'  {lo / 1e3:.0f}-{hi / 1e3:.0f} km from the coast: table above the sea p50 {np.median(Hw[z]):.1f} m, '
                  f'depth to it p50 {np.median(depth[z]):.0f} m')
    sp = land & (seep > 0)
    print(f'  seeping {sp.mean() / max(land.mean(), 1e-9):.1%} of the land: on river cells {np.mean(riv[sp]) if sp.any() else 0:.0%}, '
          f'within 300 m of the coast {np.mean(dc[sp] < 300) if sp.any() else 0:.0%}')
    M('seep_share', sp.mean() / max(land.mean(), 1e-9))
    plt = plt_()
    fig, ax = plt.subplots(1, 2, figsize=(12, 6))
    im = ax[0].imshow(np.where(land, depth, np.nan), cmap='viridis_r')
    plt.colorbar(im, ax=ax[0], shrink=0.7)
    ax[0].set_title('depth to the water table (m)')
    ax[1].imshow(np.where(land, H, np.nan), cmap='gray')
    yy, xx = np.nonzero(sp)
    ax[1].scatter(xx, yy, s=1, c='c')
    ax[1].set_title('seeps (cyan)')
    fig.tight_layout()
    fig.savefig('lab-groundwater.png', dpi=60)


# ---------------------------------------------------------------- memory and time
def lab_memory(cfg):
    """Each bake stage's peak memory and time at a few sizes, each in its own
    process (its peak working set), fitted to a power of the cell count and
    extrapolated to the full map (LAB_FULL cells: full10 is 2561x3311 at
    30 m). Stages: the evolution (erode.evolve, a few steps), the ecology
    (ecology.simulate), the volume's chunk (bake-volume.rock_chunk on one
    lab block chunk, per worker, times the workers). Prints, per stage: the
    sizes, peak GB, seconds, the fitted exponent and the full-size estimate.
    What runs on the full map at once must fit with room to spare (32 GB
    machine, the volume's measured peak 26 GB in full10)."""
    import subprocess
    full = float(os.environ.get('LAB_FULL', 2561 * 3311))
    sizes = [int(s) for s in os.environ.get('LAB_SIZES', '600,850,1200').split(',')]
    stages = os.environ.get('LAB_STAGES', 'evolve,ecology').split(',')
    me = os.path.abspath(__file__)
    if 'volume' in stages:
        # the volume pass: each worker holds the bake's prepared fields (bv._init) and one chunk at a
        # time; a chunk's size is fixed (chunkCells), its depth follows the ground's relief. Measured on
        # LAB_VBAKE's chunks of each kind (lab3d's sites), each in its own process: the worker's peak
        # after _init and after the chunk. The bake's peak ~ workers x the worst chunk's peak (+ the main
        # process's own, measured as the _init alone).
        bake = os.environ.get('LAB_VBAKE', 'S:/jweb-island/exp/labs/v3d/bake')
        workers = int(os.environ.get('LAB_WORKERS', 8))
        worst = 0.0
        for site in os.environ.get('LAB_VSITES', 'cliff,tubes,wall').split(','):
            out = subprocess.run([sys.executable, me, '_memvol', bake, site], capture_output=True, text=True)
            line = [l for l in out.stdout.splitlines() if l.startswith('MEM ')]
            if not line:
                print(f'  volume {site}: failed: {out.stderr[-400:]}'); continue
            _, base, gb, sec = line[-1].split()
            worst = max(worst, float(gb))
            print(f'volume {site}: a worker after _init {float(base):.2f} GB, after the chunk {float(gb):.2f} GB, {float(sec):.0f} s')
        print(f'volume: {workers} workers x {worst:.2f} GB = ~{workers * worst:.1f} GB at the worst chunk kind '
              f'(the measured full10 peak with 8 workers: 26 GB)')
        stages = [s for s in stages if s != 'volume']
    for st in stages:
        rows = []
        for s in sizes:
            out = subprocess.run([sys.executable, me, '_memstage', st, str(s)], capture_output=True, text=True)
            line = [l for l in out.stdout.splitlines() if l.startswith('MEM ')]
            if not line:
                print(f'  {st} at {s}: failed: {out.stderr[-300:]}'); continue
            _, gb, sec = line[-1].split()
            rows.append((s * s, float(gb), float(sec)))
        if len(rows) < 2:
            continue
        c = np.array([q[0] for q in rows], float); g = np.array([q[1] for q in rows]); t = np.array([q[2] for q in rows])
        eg = np.polyfit(np.log(c), np.log(np.maximum(g, 1e-3)), 1)[0]
        et = np.polyfit(np.log(c), np.log(np.maximum(t, 1e-3)), 1)[0]
        print(f'{st}: ' + ', '.join(f'{int(np.sqrt(a))}^2 {b:.2f} GB {d:.0f} s' for a, b, d in rows)
              + f'; memory ~ cells^{eg:.2f}, time ~ cells^{et:.2f}; full map ({full / 1e6:.1f} M cells): '
              f'~{g[-1] * (full / c[-1]) ** eg:.1f} GB, ~{t[-1] * (full / c[-1]) ** et / 60:.0f} min')


def _memvol(bake, site):
    """(run in its own process by lab_memory) one volume chunk of the kind `site` from a prepared bake,
    as a bake worker runs it; prints MEM baseGB peakGB seconds."""
    import psutil
    sys.path.insert(0, HERE)
    import lab3d
    bv = lab3d.load_bake_volume()
    cfg = config([])
    step = json.load(open(os.path.join(bake, 'island.meta.json')))['metersPerSample']
    shape = np.load(os.path.join(bake, 'volume-prep', 'E.npy'), mmap_mode='r').shape
    bv._init(bake, cfg, step, shape)
    bv.G['film'] = True   # (as lab3d: the chunk's field returned, nothing cached)
    h, C, M = bv.chunk_cells(cfg)
    pk = lambda: (lambda m: getattr(m, 'peak_wset', m.rss))(psutil.Process().memory_info()) / 2 ** 30
    base = pk()
    (cx, cz), why = lab3d.pick_sites(bake, step, C, h, [site])[site]
    t0 = time.time()
    bv.rock_chunk((cx, cz, True, False))
    print(f'MEM {base:.3f} {pk():.3f} {time.time() - t0:.1f}')


def _memstage(st, s):
    """(run in its own process by lab_memory) one stage at s x s cells; prints MEM peakGB seconds."""
    import psutil
    cell = 30.0

    def run(s_):
        cfg = config([])
        if st == 'evolve':
            # (_cone's grid is (2R + 12000) / cell: R from s, so the grid is s cells across)
            _cone(cfg, (s_ * cell - 12000) / 2, 1500.0, cell, 5)
        elif st == 'ecology':
            import ecology
            Y, X = np.mgrid[0:s_, 0:s_] * cell
            r = np.hypot(Y - s_ * cell / 2, X - s_ * cell / 2)
            H = 1500 * np.clip(1 - r / (s_ * cell * 0.4), -0.2, 1)
            ecfg = json.load(open(os.path.join(os.path.dirname(HERE), 'ecology.json')))
            inp = dict(height=H, soil=np.ones_like(H), coarse=np.zeros_like(H), saprolite=None, water=np.full(H.shape, np.nan), sea=H <= 0)
            ecology.simulate(inp, ecfg, cfg, cell, log=lambda *a: None)
        else:
            raise SystemExit(f'unknown stage {st}')
    # a small warm-up first (numba compiles on the first call: not the stage's own time); its peak is
    # below the timed run's, so the process peak is the timed run's
    run(450)
    t0 = time.time()
    run(s)
    pk = psutil.Process().memory_info()
    peak = getattr(pk, 'peak_wset', pk.rss)
    print(f'MEM {peak / 2 ** 30:.3f} {time.time() - t0:.1f}')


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
    ev = _evolve(h, edge, K, rain, cell, cfg)
    Lend = erode.sea_level(steps, steps, cfg['seaLevel'])
    H = ev['height'] - Lend
    lime = ev['lime']
    az = np.linspace(0, 2 * np.pi, 360, endpoint=False)
    rs = np.arange(0.5 * R, R + 4500, cell / 2)
    crest, lag, lw, ld, livec = [], [], [], [], 0
    kept, opened = 0, 0
    for a in az:
        py, px = (c0 + rs * np.sin(a)) / cell, (c0 + rs * np.cos(a)) / cell
        hp = nd.map_coordinates(H, [py, px], order=1)
        lp = nd.map_coordinates(lime, [py, px], order=1)
        # kept up: the reef's outermost point within LAB_LIVE m of the surface, under water (living coral at
        # the margin) or under land (a reef flat the mangal or sand built up to high water: Pohnpei's,
        # Kosrae's mangroves on their lagoons' reef flats) -- a reef buried by land kept up with the sinking
        sh = np.nonzero((lp > 1.0) & (hp > -live))[0]
        if len(sh):
            kept += 1
            opened += hp[sh[-1]] < 0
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
    M('reef_rays', ok.mean()); M('living_crest_rays', livec / 360); M('crest_p50_m', np.percentile(crest[ok], 50) if ok.any() else None)
    print(f'  kept up (reef within {live:.0f} m of the surface or under land) on {kept / 360:.0%} of rays; its outer edge '
          f'open water (coral at the margin) on {opened / 360:.0%}, land (mangal, sand) on {(kept - opened) / 360:.0%}; '
          f'reef limestone under land {((lime > 1.0) & (H >= 0) & (r > 0.5 * R)).sum() * cell * cell / 1e6:.2f} km2')
    print(f'  lagoon behind a living crest on {np.sum(lag) / 360:.0%} of rays'
          + (f': width p50 {np.median(lw):.0f} m, depth p50 {np.median(ld):.0f} m' if lw else ''))
    M('kept_up_rays', kept / 360); M('lagoon_rays', np.sum(lag) / 360); M('lagoon_width_m', np.median(lw) if lw else None); M('lagoon_depth_m', np.median(ld) if lw else None)
    print(f'  on the reef: limestone p50/p90 {np.percentile(lime[reef], 50):.1f}/{np.percentile(lime[reef], 90):.1f} m, '
          f'loose cover p50/p90 {np.percentile(ev["soil"][reef], 50):.1f}/{np.percentile(ev["soil"][reef], 90):.1f} m, '
          f'mud in the water p50/p90 {np.percentile(ev["seaFines"][reef], 50):.3f}/{np.percentile(ev["seaFines"][reef], 90):.3f}'
          if reef.any() else '  no reef')
    # mangal: where the ecology's mangrove can grow (its whole envelope: tide, warmth, fines, slope, calm
    # water), behind the reef's crest (the lagoon's shores) or not; and the mangal the run built
    import ecology
    ecfg = json.load(open(os.path.join(os.path.dirname(HERE), "ecology.json")))
    inp = dict(height=H, soil=ev['soil'], coarse=ev['coarse'], saprolite=None, water=np.full(H.shape, np.nan), sea=H <= 0)
    flds = ecology.simulate(inp, ecfg, cfg, cell, log=lambda *a: None)['fields']
    mp = [q for q in ecfg['pfts'] if q['name'] == 'mangrove'][0]
    su = np.ones(H.shape)
    for var, rr_ in mp['env'].items():
        su *= ecology.envelope(flds[var], rr_)
    su *= H > 0
    rim = np.nanmedian(np.where(np.isfinite(crest), crest, np.nan))
    behind = r < np.percentile(r[reef & (H > -live)], 10) if (reef & (H > -live)).any() else np.zeros_like(su, bool)
    print(f'  mangrove ground (the ecology envelope): {su.sum() * cell * cell / 1e6:.2f} km2, of it behind the reef crest '
          f'{(su * behind).sum() * cell * cell / 1e6:.2f} km2; calm (wave < 0.12) shore {np.mean(flds["wave"][(H > 0) & nd.binary_dilation(H <= 0)] < 0.12):.0%}')
    M('mangrove_ground_km2', su.sum() * cell * cell / 1e6); M('mangrove_behind_reef_km2', (su * behind).sum() * cell * cell / 1e6)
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
    M('valleys_basalt', nb_); M('valleys_lime', nl_); M('crossing_share', nl_ / max(nb_, 1)); M('lime_left_share', left.sum() / max(zl.sum(), 1))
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
    ev = _evolve(h, edge, K, rain, cell, cfg)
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
        k_ = nm.split()[0]
        M(f'{k_}_rise_p50_m', np.percentile(relief[sh], 50)); M(f'{k_}_rise_p90_m', np.percentile(relief[sh], 90)); M(f'{k_}_cliff_share', (steep[sh] > 30).mean())
        M(f'{k_}_tidal_flat_km2', (flat & z).sum() * cell * cell / 1e6); M(f'{k_}_mangrove_km2', (mgr & z).sum() * cell * cell / 1e6); M(f'{k_}_reef_km2', (reef & z).sum() * cell * cell / 1e6)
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
    M('lime_land_km2', lime_l.sum() * cell * cell / 1e6); M('eolianite_land_km2', (land & (eol > 1.0)).sum() * cell * cell / 1e6)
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
    M('caves', len(out)); M('cave_length_p50_m', np.median([np.hypot(np.diff(tb[:, 0]), np.diff(tb[:, 2])).sum() for tb in out])); M('grid_aligned_share', near8)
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
    import procutil
    procutil.background()   # below-normal priority, line-buffered (labs run a few at a time beside other jobs)
    import catalog   # every lab, built or stubbed (diag/catalog.py)
    which = sys.argv[1] if len(sys.argv) > 1 else 'list'
    if which in ('list', 'stubs', 'new', 'built'):
        catalog.listing(None if which == 'list' else {'stubs': 'stub'}.get(which, which))
        sys.exit(0)
    if which == '_memstage':
        _memstage(sys.argv[2], int(sys.argv[3]))
        sys.exit(0)
    if which == '_memvol':
        _memvol(sys.argv[2], sys.argv[3])
        sys.exit(0)
    labs = {'lava': lab_lava, 'rain': lab_rain, 'collapse': lab_collapse, 'erosion': lab_erosion, 'coast': lab_coast, 'tubes': lab_tubes, 'karst': lab_karst, 'reef': lab_reef,
            'makatea': lab_makatea, 'ecology': lab_ecology, 'rivers': lab_rivers, 'groundwater': lab_groundwater, 'memory': lab_memory}
    built = {e['name'] for e in catalog.CATALOG if e['status'] == 'built' and e['runner'] == 'labs.py'}
    assert built == set(labs), f'catalog and labs.py disagree: {built ^ set(labs)}'
    if which not in labs:
        e = catalog.BY.get(which)
        if e is None:
            sys.exit(f'no lab {which!r} (python diag/labs.py list)')
        print(catalog.card(e))
        print()
        sys.exit(f"{which} runs with {e['runner']}" if e['status'] == 'built' else
                 f"{which} is a {e['status']} lab: not written yet (diag/catalog.py)")
    ledger.start(which)   # every run recorded (diag/ledger.py; LAB_NOTE says why, LAB_LEDGER=0 skips)
    labs[which](config(sys.argv[2:]))
