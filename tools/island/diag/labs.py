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
import construct, erode, hydro, procutil, timeline  # noqa: E402
import geology  # noqa: E402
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
    grid (the 8- and 4-fold harmonics of the incision by azimuth).
    LAB_SINK=m: the cone sinks that far over the run (a volcano's subsidence:
    valley mouths drown, the sea cuts a shore that keeps moving inland)."""
    cell = float(os.environ.get('LAB_CELL', 120))
    steps = int(os.environ.get('LAB_STEPS', 150))
    top = float(os.environ.get('LAB_TOP', 2500))
    R = float(os.environ.get('LAB_RADIUS', 20000))
    # LAB_CONE2='along_km,across_km,top_m,radius_m': a second volcano beside the first, its summit that far downwind
    # (negative: upwind) and across the wind from the first's; the two merge where they overlap (the higher ground),
    # a saddle between them. The grid grows to hold both; each has its own dike core, rifts and weak summit rock (LAB_RIFT,
    # geology.alteration); the slump and the shield-start shapes stay the first's.
    cone2 = [float(x) for x in os.environ['LAB_CONE2'].split(',')] if os.environ.get('LAB_CONE2') else None
    n = int((2 * R + 16000 + (2000 * max(abs(cone2[0]), abs(cone2[1])) + 2 * max(cone2[3] - R, 0) if cone2 else 0)) / cell)
    cfg['construction']['enabled'] = False
    if 'volcanism' in cfg:
        cfg['volcanism']['enabled'] = False
    if os.environ.get('LAB_COLLAPSE') != '1':            # LAB_COLLAPSE=1: flank failures in the run, by their own trigger (the settings' flankCollapse; LAB_RIFT's dike core is the busy rift)
        cfg['flankCollapse']['enabled'] = False
    if 'farLoad' in cfg and os.environ.get('LAB_FARLOAD') != '1':
        # (as _cone: the far load's bulge lifted this lab's cone ~125 m over the run's second half, a base-level
        # fall in every erosion-lab number until 2026-12-10; LAB_FARLOAD=1 keeps it, to reproduce those)
        cfg['farLoad']['enabled'] = False
    cfg['upliftStart'] = 1.0
    cfg['evolution'] = [{'meters': cell, 'steps': steps}]
    # LAB_LEVELS='240:100,120:50': coarse to fine as the bake runs them (the last at LAB_CELL), with the
    # bake's hand-off between levels (levelSmoothCells, cubic resampling)
    if os.environ.get('LAB_LEVELS'):
        cfg['evolution'] = [{'meters': float(m), 'steps': int(k)} for m, k in (x.split(':') for x in os.environ['LAB_LEVELS'].split(','))]
        steps = sum(lv['steps'] for lv in cfg['evolution'])
    if 'frames' in cfg:
        cfg['frames'] = None
    Y, X = np.mgrid[0:n, 0:n] * cell
    c0 = n // 2 * cell
    r = np.hypot(Y - c0, X - c0)
    cone = np.where(r < R, top * (1 - r / R) ** 1.2, -(r - R) * 0.15)
    centres = [(c0, c0, R)]
    if cone2:
        vy2, vx2 = erode.wind_vector(cfg)
        cy2 = c0 + 1000 * (cone2[0] * vy2 + cone2[1] * vx2)
        cx2 = c0 + 1000 * (cone2[0] * vx2 - cone2[1] * vy2)
        r2 = np.hypot(Y - cy2, X - cx2)
        centres.append((cy2, cx2, cone2[3]))
        cone = np.maximum(cone, np.where(r2 < cone2[3], cone2[2] * (1 - r2 / cone2[3]) ** 1.2, -(r2 - cone2[3]) * 0.15))
    cone = np.maximum(cone, -2000.0)
    # LAB_ROUGH / LAB_ROUGH_SCALE: the lava's roughness on the cone (m, and its largest scale, m)
    rough, rscale = float(os.environ.get('LAB_ROUGH', 30)), float(os.environ.get('LAB_ROUGH_SCALE', 2000))
    cone = cone + np.where(cone > 0, rough, 0.0) * erode.noise((n, n), cell, rscale, 2 * cell, 0.5)
    cone = _shield_start(cone, Y, X, c0, R, top, cell, cfg)
    e = np.ones((n, n), bool)
    e[1:-1, 1:-1] = False
    edge = nd.distance_transform_edt(~e) * cell < 1000
    K = np.full((n, n), cfg['erosionK'])
    rain = erode.rainfall(cone, cone <= 0, cell, cfg)
    # LAB_RIFT=metres: a dike core for the water table (construct.core's shape: the summit, 3 km, and two
    # rift zones across the wind, LAB_RIFT wide, 0.9 R long), as a volcano's dikes hold water high (Ko'olau)
    rift_m = float(os.environ.get('LAB_RIFT', 0))
    if rift_m > 0:
        core = 0.0
        vy, vx = erode.wind_vector(cfg)
        for cy_, cx_, R_ in centres:               # each volcano's own core and rifts
            dz, dx = Y - cy_, X - cx_
            core = np.maximum(core, np.exp(-(dz * dz + dx * dx) / 3000.0 ** 2))
            for sg in (1, -1):
                cz, cx = sg * vx, -sg * vy          # across the wind
                along = dz * cz + dx * cx
                across = -dz * cx + dx * cz
                on = np.clip(1 - along / (0.9 * R_), 0, 1) * (along > 0)
                core = np.maximum(core, on * np.exp(-(across / rift_m) ** 2))
        erode.LAB_DIKES = core
    alt = cfg['geology'].get('alteration') or {}
    if alt.get('enabled'):
        # the summit's weak rock (geology.alteration; con.altered's shape): the cone's summit, and riftShare of it
        # along two rifts across the wind (core.riftMeters wide, 0.9 R long)
        af = 0.0
        vy, vx = erode.wind_vector(cfg)
        for cy_, cx_, R_ in centres:
            dz, dx = Y - cy_, X - cx_
            af = np.maximum(af, np.exp(-(dz * dz + dx * dx) / alt['summitMeters'] ** 2))
            if alt.get('riftShare', 0) > 0:
                for sg in (1, -1):
                    cz, cx = sg * vx, -sg * vy
                    along = dz * cz + dx * cx; across = -dz * cx + dx * cz
                    on = np.clip(1 - along / (0.9 * R_), 0, 1) * (along > 0)
                    af = np.maximum(af, alt['riftShare'] * on * np.exp(-(across / cfg['construction']['core']['riftMeters']) ** 2))
        erode.LAB_ALTER = af
    erode.HEADS_LOG = [] if (cfg.get('heads') or {}).get('enabled') else None
    erode.WALLS_LOG = [] if (cfg.get('walls') or {}).get('enabled') else None
    erode.COLLAPSE_LOG = None
    if (cfg.get('flankCollapse') or {}).get('enabled'):
        # LAB_COLLAPSE=1: flank failures inside the run by the model's own test (every flankCollapse.everySteps), under a rift
        # in eruption through the summit, LAB_SLUMP_AZ deg round from the wind's line (default 90), pressurized along its
        # whole length (riftPoreRatio over riftPoreMeters): the same rift LAB_SLUMP fires once at the start. Traced on the
        # even cone (2026-12-12): at the default cohesion 1 MPa the flank holds up to riftPoreRatio 0.95 and slumps at 0.97;
        # at 0.5 MPa it slumps at 0.9; the dike core's tapering rift (LAB_RIFT) pressurizes too small an area to fail at all.
        erode.COLLAPSE_LOG = []
        vy_, vx_ = erode.wind_vector(cfg)
        a0 = np.arctan2(vy_, vx_) + np.radians(float(os.environ.get('LAB_SLUMP_AZ', 90)))
        m_ = cfg['flankCollapse'].get('riftPoreMeters', 3000.0)
        dz_, dx_ = Y - c0, X - c0
        al_, ac_ = dz_ * np.sin(a0) + dx_ * np.cos(a0), -dz_ * np.cos(a0) + dx_ * np.sin(a0)
        erode.LAB_PORE = np.maximum(np.exp(-(np.hypot(dz_, dx_) / m_) ** 2), np.exp(-(ac_ / m_) ** 2) * (np.abs(al_) < 0.9 * R))
    erode.LAB_SINK = float(os.environ.get('LAB_SINK', 0)) / steps
    erode.LAB_SNAP = int(os.environ.get('LAB_SNAP', 0))   # LAB_SNAP=N: lab-snap-STEP.npz every N steps (runaway.py --series reads them)
    t0 = time.time()
    # LAB_TRACE=1: each stage's work per cell saved to lab-erosion-trace.npz (erode.TRACE; the run is the same)
    erode.TRACE = {} if os.environ.get('LAB_TRACE') == '1' else None
    ev = erode.evolve(cone, edge, edge, K, rain, np.zeros((n, n)), cell, cfg, log=lambda *a: None)
    ev['trace'] = erode.TRACE or {}
    erode.TRACE = None
    erode.LAB_DIKES = None
    erode.LAB_ALTER = None
    erode.LAB_SINK = 0.0
    erode.LAB_SNAP = 0
    if erode.COLLAPSE_LOG is not None:
        print('  flank failures in the run: ' + ('none (the flank held)' if not erode.COLLAPSE_LOG else '; '.join(
            (f'step {c[0]}: slump, {c[2]:.0f} km2 down up to {-c[1]:.0f} m (FS {c[3]:.2f})' if c[1] < 0 else f'step {c[0]}: avalanche, {c[1]:.0f} km3 from {c[2]:.0f} km2 (FS {c[3]:.2f})') for c in erode.COLLAPSE_LOG)))
        erode.COLLAPSE_LOG = None
        erode.LAB_PORE = None
    if erode.WALLS_LOG:
        print(f"  walls: {np.mean([x[1] for x in erode.WALLS_LOG]):.0f} cells a step, {sum(x[2] for x in erode.WALLS_LOG) / 1e9:.2f} km3 shed")
    if erode.HEADS_LOG:
        hl = np.array([r[1:] for r in erode.HEADS_LOG], float)
        print(f'  heads: {hl[:, 0].mean():.0f} a step, {hl[:, 1].sum():.0f} cells dropped, {hl[:, 2].sum() / 1e9:.2f} km3 taken')
        M('heads_km3', hl[:, 2].sum() / 1e9)
        erode.HEADS_LOG = None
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
    _real_valleys(h, cell, land & (h > 20))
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
    extra = {}
    if ev.get('stack') is not None:
        # what the ground is made of, m of each laid-down material (timeline's stack): floors.py reads mud, peat, sand, reef
        for mat in ('peat', 'limestone', 'beachrock', 'eolianite'):
            if mat in timeline.MID:
                extra['mat_' + mat] = ev['stack'].total([timeline.MID[mat]]).astype(np.float32)
    for k_ in ('sand', 'lime', 'rain', 'saprolite'):          # (soil = all the loose ground; coarse and sand its parts: the rest is fines, mud)
        if ev.get(k_) is not None:
            extra[k_] = np.asarray(ev[k_]).astype(np.float32)
    np.savez_compressed('lab-erosion.npz', height=h, cell=cell, soil=ev['soil'].astype(np.float32),
                        coarse=ev['coarse'].astype(np.float32), alluvium=ev['alluvium'].astype(np.float32), **extra)
    if ev.get('trace'):
        # each stage's work over the run per cell (erode.TRACE): lower / raise / rock, m (the incision audit)
        np.savez_compressed('lab-erosion-trace.npz', **{f'{st}.{k}': v[k].astype(np.float32) for st, v in ev['trace'].items()
                                                        for k in ('lower', 'raise', 'rock')})


def _shield_start(cone, Y, X, c0, R, top, cell, cfg):
    """A real shield's start instead of an even cone (all off unless set; lab only), the wind's
    sides from windFromDegrees:
    LAB_RIDGE=m (LAB_RIDGE_W=m, 3000): two rift ridges across the wind, LAB_RIDGE high at the
      summit falling to 0 at 0.9 R (Kohala's NW and SE rifts, Ko'olau's long rift);
    LAB_CALDERA=m (LAB_CALDERA_R=m, 2500): a summit caldera that deep, its wall 300 m wide;
    LAB_SCARP=m (LAB_SCARP_AT=share of R, 0.5; LAB_SCARP_DEG=deg, 50): a slump on the windward
      flank: beyond the headwall the flank dropped that far (Pololu, Nu'uanu's pali); LAB_SCARP_AZ=deg
      turns it that far round from upwind (0), for replicates;
    LAB_GRABEN=m (LAB_GRABEN_AT=share of R, 0.45; LAB_GRABEN_LEN=m, 16000; LAB_GRABEN_W=m, 4000; LAB_GRABEN_AZ=deg from
      upwind, 90; LAB_GRABEN_SKEW=deg, 20): a half-graben across the flank, its fault facing the summit (Kaua'i's
      Makaweli graben: Waimea Canyon runs along the fault that gathered the flank's drainage);
    LAB_SLUMP=pore ratio (LAB_SLUMP_AZ=deg, 90; LAB_SLUMP_N, 1): the model's own slump (flankCollapse.slump) beside an
      active rift through the summit, that many times;
    LAB_LOBES=m (LAB_LOBES_ELONG, 6; LAB_LOBES_SCALE=m, 2000): flow lobes and channels, roughness
      stretched LAB_LOBES_ELONG times downslope (radially), as lava fields are."""
    E = lambda k, d: float(os.environ.get(k, d))
    dz, dx = Y - c0, X - c0
    r = np.hypot(dz, dx)
    vy, vx = erode.wind_vector(cfg)                  # the way the wind blows (dy, dx)
    st = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
    land0 = cone > 0
    if E('LAB_RIDGE', 0) > 0:
        w = E('LAB_RIDGE_W', 3000)
        for sg in (1, -1):
            cz, cx = sg * vx, -sg * vy              # across the wind
            along = dz * cz + dx * cx
            across = -dz * cx + dx * cz
            on = np.clip(1 - along / (0.9 * R), 0, 1) * (along > 0)
            cone = cone + E('LAB_RIDGE', 0) * on * np.exp(-(across / w) ** 2)
    if E('LAB_LOBES', 0) > 0:
        el, sc = E('LAB_LOBES_ELONG', 6), E('LAB_LOBES_SCALE', 2000)
        Rm = 0.5 * R
        az = (np.arctan2(dz, dx) - np.arctan2(vy, vx)) % (2 * np.pi)    # seam on the lee (az 0: downwind)
        na, nr = int(2 * np.pi * Rm / cell) + 2, int(1.2 * R / el / cell) + 2
        N = erode.noise((na, nr), cell, sc, 2 * cell, 0.5)
        lob = nd.map_coordinates(N, [az * Rm / cell, np.minimum(r / el / cell, nr - 1)], order=1, mode='nearest')
        cone = cone + np.where(cone > 0, E('LAB_LOBES', 0), 0.0) * lob * st(r / 3000.0)   # (vents spread: no star at the summit)
    if E('LAB_CALDERA', 0) > 0:
        rc = E('LAB_CALDERA_R', 2500)
        cone = cone - E('LAB_CALDERA', 0) * st((rc - r) / 300.0)
    if E('LAB_SCARP', 0) > 0:
        r0, half = E('LAB_SCARP_AT', 0.5) * R, np.radians(E('LAB_SCARP_DEG', 50) / 2)
        az = np.abs((np.arctan2(dz, dx) - np.arctan2(-vy, -vx) - np.radians(E('LAB_SCARP_AZ', 0)) + np.pi) % (2 * np.pi) - np.pi)  # from upwind (+ LAB_SCARP_AZ)
        cone = cone - E('LAB_SCARP', 0) * st((r - r0) / 400.0) * st((half - az) / np.radians(5)) * st((1.15 * R - r) / 1500.0)   # (the slump's toe on the apron)
    if E('LAB_GRABEN', 0) > 0:
        # a half-graben across the flank: a fault facing the summit, the block on its summit side dropped
        # (most at the fault, to nothing LAB_GRABEN_W uphill). Flank drainage meets the scarp's foot and runs along it
        x0, L, w = E('LAB_GRABEN_AT', 0.45) * R, E('LAB_GRABEN_LEN', 16000), E('LAB_GRABEN_W', 4000)
        a0 = np.arctan2(-vy, -vx) + np.radians(E('LAB_GRABEN_AZ', 90))            # the flank it lies on (from upwind)
        uy, ux = np.sin(a0), np.cos(a0)
        k = np.radians(E('LAB_GRABEN_SKEW', 20))                                  # the fault turned from square to the flank: its trough drains to one end
        ny, nx = -(uy * np.cos(k) - ux * np.sin(k)), -(ux * np.cos(k) + uy * np.sin(k))   # across the fault, toward the summit
        ty, tx = -nx, ny                                                           # along the fault
        py, px = dz - uy * x0, dx - ux * x0
        along, up = py * ty + px * tx, py * ny + px * nx
        cone = cone - E('LAB_GRABEN', 0) * st(1 - up / w) * (up >= 0) * st((L / 2 - np.abs(along)) / 1000.0) * land0
    if E('LAB_SLUMP', 0) > 0:
        # the model's own slump (erode.flank_collapse, flankCollapse.slump) on the start: an active rift through the
        # summit, LAB_SLUMP_AZ deg round from the wind's line (default 90: across it), its pore ratio LAB_SLUMP
        fc = dict(cfg['flankCollapse'])
        fc['slump'] = dict(fc['slump'], enabled=True)
        fc['riftPoreRatio'] = E('LAB_SLUMP', 0)
        a0 = np.arctan2(vy, vx) + np.radians(E('LAB_SLUMP_AZ', 90))
        m = fc.get('riftPoreMeters', 3000.0)
        along, across = dz * np.sin(a0) + dx * np.cos(a0), -dz * np.cos(a0) + dx * np.sin(a0)
        rift = np.maximum(np.exp(-(r / m) ** 2), np.exp(-(across / m) ** 2) * (np.abs(along) < 0.9 * R))
        erode._COLLAPSES.clear()
        z = np.zeros_like(cone)
        for k in range(int(E('LAB_SLUMP_N', 1))):
            res = erode.flank_collapse(cone, z.copy(), z.copy(), z.copy(), z.copy(), z.copy(), cone <= 0, 0.0, cell, fc, 10 ** 6 * k, rift)
            print('  slump: none (the flank holds)' if res is None else f'  slump: {res[1]:.0f} km2 dropped up to {-res[0]:.0f} m (FS min {res[2]:.2f})'
                  if res[0] < 0 else f'  collapse, not a slump: {res[0]:.0f} km3 from {res[1]:.0f} km2 (FS min {res[2]:.2f})')
        erode._COLLAPSES.clear()
    if any(E(k, 0) > 0 for k in ('LAB_RIDGE', 'LAB_LOBES', 'LAB_CALDERA', 'LAB_SCARP', 'LAB_GRABEN', 'LAB_SLUMP')):
        print(f'  shield start: top {cone.max():.0f} m, land {np.mean(cone > 0) / max(np.mean(land0), 1e-9):.2f} of the even cone\'s')
    return cone


def _real_valleys(h, cell, mask, tag=''):
    """The real-island valley measure (diag/measure/realvalleys.py) on a lab's ground: valleys per 10 km
    along the 200/400/700 m contours, and along the 400 m one the spacing CV and depth p90/p50.
    Real old islands (GLO-30/3DEP, 8 islands): 1.8-5.2 at 200 m, 700/200 1.4-2.1, CV 0.65-0.95,
    p90/p50 2.4-5.2; the quick bakes 5.8-8.2, 1.0-1.2, 0.43-0.57, 1.5-2.1."""
    sys.path.insert(0, os.path.join(HERE, 'measure'))
    import realvalleys as rv
    r = rv.count(h, cell, mask)
    k = rv.crossings(h, cell, mask, 400)
    ratio = r[2] / r[0] if r[0] else float('nan')
    pp = k[3][1] / k[3][0] if k[3][0] else float('nan')
    print(f'  real-island valley measure{tag}: per 10 km at 200/400/700 m {r[0]:.1f}/{r[1]:.1f}/{r[2]:.1f} (700/200 {ratio:.2f}; real 1.8-5.2, 1.4-2.1); '
          f'at 400 m n={k[0]}, spacing CV {k[1]:.2f} (real 0.65-0.95), depth p50/p90 {k[3][0]:.0f}/{k[3][1]:.0f} m, p90/p50 {pp:.2f} (real 2.4-5.2)')
    M('rv_per10km_200' + tag, r[0]); M('rv_ratio_700_200' + tag, ratio); M('rv_cv400' + tag, k[1]); M('rv_p90p50' + tag, pp)
    # the scatter (valleyarea.py): p90/p10 of depth about its drainage area's trend at the 400 m crossings
    # (real x2.9 Kaua'i .. x6.4 Kohala; quick bakes x2.1-2.6; the 120 m cone x2.9-3.6)
    import valleyarea as va
    a, dp, _ = va.areas(h, cell, mask, 400)
    if len(a) >= 5:
        la, ld = np.log(np.maximum(a, 1e-3)), np.log(dp)
        res = ld - np.polyval(np.polyfit(la, ld, 1), la)
        sc = float(np.exp(np.percentile(res, 90) - np.percentile(res, 10)))
        print(f'  scatter{tag}: x{sc:.2f} (real x2.9-6.4), depth-area r {np.corrcoef(la, ld)[0, 1]:.2f}, n={len(a)}')
        M('scatter' + tag, sc)
    # the fixed measure (valleydepth.py, LABS 'Instruments fixed'): valleys as channels crossing the contour, depth
    # rim to floor (no window), spacing across the regional slope; at 400 m and at a quarter of the summit, with
    # bootstrap 10-90% bands. Real 3DEP islands at 60 m, 400 m: p90/p50 2.9-6.6, tail10 x3.3-6.1, spacing CV
    # 0.58-0.82, depth p50 71-90 m; quick bakes 1.4-1.7, x1.35-2.1, 0.39-0.60, 184-200 m.
    import valleydepth as vd
    net = vd.network(h, cell)
    for zn, z in (('400', 400.), ('q25', 0.25 * vd.summit(h, mask))):
        v = vd.measure(h, cell, mask, z, net=net)
        a, d = v['area'], v['depth']
        if len(a) < 6:
            print(f'  valleydepth{tag} z {z:.0f}: n={len(a)} (too few)'); M(f'vd_n_{zn}' + tag, len(a)); continue
        P, T, C = vd.band(vd.pp, a, d), vd.band(vd.tail, a, d), vd.cvband(v['gaps'])
        print(f'  valleydepth{tag} z {z:.0f} m: n={len(a)} ({v["per10km"]:.1f}/10 km), depth p50 {np.median(d):.0f} m, '
              f'p90/p50 {P[0]:.2f} [{P[1]:.2f}-{P[2]:.2f}] (real 2.9-6.6), tail10 x{T[0]:.2f} [{T[1]:.2f}-{T[2]:.2f}] (real 3.3-6.1), '
              f'spacing CV {C[0]:.2f} [{C[1]:.2f}-{C[2]:.2f}] (real 0.58-0.82)')
        for key, val in (('n', len(a)), ('per10km', v['per10km']), ('p50', float(np.median(d))), ('p90p50', P[0]),
                         ('tail10', T[0]), ('cv', C[0])):
            M(f'vd_{key}_{zn}' + tag, float(val))
    return r, k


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
    # (LAB_LOG=1: the evolution's own log, with the sea's mud budget)
    ev = erode.evolve(h, edge, edge, K, rain, np.zeros(h.shape), cell, cfg, log=(print if os.environ.get('LAB_LOG') == '1' else (lambda *a: None)))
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
    sap = ev['saprolite'] if 'LAB_SAP' not in os.environ else np.where(sea, 0.0, float(os.environ['LAB_SAP']))   # (LAB_SAP: an old pile's weathering, m)
    T = groundwater.transmissivity(ev['soil'], ev['coarse'], sap, ev['hard'], gw, ev['alluvium'], dikes)
    pc = gw.get('perched') if (gw.get('perched') or {}).get('enabled') else None
    if pc is not None:
        # the perched layer first (groundwater.perched): its springs where streams cut it; the table gets what leaks down
        import hydro
        f_, order = hydro.route(H, sea)
        recv, _ = hydro.receivers(f_, sea)
        A = hydro.accumulate(order, recv, np.full(H.size, cell * cell)).reshape(H.shape)
        chan = (A >= cfg["channelMinAreaKm2"] * 1e6) & ~sea
        R_all = R_.copy()
        R_, psp, pco = groundwater.perched(R_, sap, chan, order, recv, cell, pc, H)
        R_ = np.where(held, 0.0, R_)
        tot = R_all[~sea].sum() * cell * cell
        print(f'  perched (Kv weathered {pc["weatheredKv"]} m/yr, saprolite p50 {np.median(sap[~sea]):.1f} m): recharge p50 {np.median(R_all[~sea]) * 1000:.0f} mm/yr; '
              f'{psp.sum() / tot:.0%} of it out as springs in the streams, {pco.sum() / tot:.0%} at the coast, {R_[~sea].sum() * cell * cell / tot:.0%} to the deep table')
        ps = psp > 0
        if ps.any():
            print(f'  perched springs at heights p10/50/90 {np.percentile(H[ps], [10, 50, 90]).round(0)} m, '
                  f'{ps.sum()} stream cells; their baseflow {psp.sum() / 3.156e7:.1f} m3/s')
        M('perched_spring_share', psp.sum() / tot); M('perched_coast_share', pco.sum() / tot)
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
        bake = os.environ.get('LAB_VBAKE') or procutil.work('labs', 'v3d', 'bake')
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
    np.savez_compressed('lab-coast.npz', height=H, cell=cell, sand=ev['sand'], soil=ev['soil'], coarse=ev['coarse'].astype(np.float32),
                        alluvium=ev['alluvium'].astype(np.float32), lime=ev['lime'].astype(np.float32), start=h.astype(np.float32),
                        peat=ev['stack'].total([timeline.MID['peat']]).astype(np.float32))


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


# ================================================================ the stub labs, batch 1 (2026-12-07)
# One process each, on the shared cone (_cone) or a small setup of its own; the trace
# (erode.TRACE via _evolve: what each stage did to the ground) measures a stage's own work.

def _land_sea(ev):
    H = ev['height']
    sea = erode.drowned(H, ev['edge'], 0.0) | ev['edge']
    return H, sea, ~sea


def _slope_deg(H, cell):
    gy, gx = np.gradient(H, cell)
    return np.degrees(np.arctan(np.hypot(gx, gy)))


def _shade(ax, H, cell, lo=-300, hi=None, title=''):
    plt = plt_()
    from matplotlib.colors import LightSource
    ax.imshow(LightSource(315, 35).shade(H, plt.cm.gist_earth, vert_exag=2, dx=cell, dy=cell, vmin=lo, vmax=hi or float(H.max())))
    ax.set_title(title, fontsize=9)
    ax.set_xticks([]); ax.set_yticks([])


def _fig(name, panels, size=6):
    plt = plt_()
    fig, ax = plt.subplots(1, len(panels), figsize=(size * len(panels), size))
    ax = np.atleast_1d(ax)
    for a, (kind, args) in zip(ax, panels):
        if kind == 'shade':
            _shade(a, *args)
        else:
            arr, title, cmap = args
            im = a.imshow(arr, cmap=cmap)
            a.set_title(title, fontsize=9); a.set_xticks([]); a.set_yticks([])
            fig.colorbar(im, ax=a, fraction=0.046)
    fig.tight_layout()
    fig.savefig(f'lab-{name}.png', dpi=60)


def _km2(m, cell):
    return float(m.sum()) * cell * cell / 1e6


def _mm3(a, cell):
    return float(a.sum()) * cell * cell / 1e6


def _bay_cone(cfg, cell, steps, top=1500.0, R=12000.0):
    """The coast lab's setup (a cone with an open windward coast and a lee bay 4 km across, 20 m deep),
    eroded. -> (ev, h0, r, n, c0, bay mask, windward mask)."""
    n = int((2 * R + 10000) / cell)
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
    vy, vx = erode.wind_vector(cfg)
    by, bx = c0 + vy * R * 0.92, c0 + vx * R * 0.92
    rb = np.hypot(Y - by, X - bx)
    h = np.where(r < R, top * (1 - r / R) ** 1.2, -(r - R) * 0.15)
    h = np.where(rb < 4000, np.minimum(h, -20.0 + 60.0 * (rb / 4000.0) ** 2), h)
    h = np.maximum(h, -1500.0)
    h = h + np.where(h > 0, 20.0, 0.0) * erode.noise((n, n), cell, 2000.0, 2 * cell, 0.5)
    e = np.ones((n, n), bool)
    e[1:-1, 1:-1] = False
    edge = nd.distance_transform_edt(~e) * cell < 1000
    K = np.full((n, n), cfg['erosionK'])
    rain = erode.rainfall(h, h <= 0, cell, cfg)
    ev = _evolve(h, edge, K, rain, cell, cfg)
    ev['rain'], ev['edge'] = rain, edge
    windz = (((Y - c0) * vy + (X - c0) * vx) < -0.5 * R) & (rb >= 5000)
    return ev, h, r, n, c0, rb < 5000, windz


# ---------------------------------------------------------------- slides
def lab_slides(cfg):
    """Landslides (erode._slide): loose material deeper than its slope can
    hold (cohesion `slides.cohesionMeters`, plus roots: vegetation
    `rootCohesionMeters` times cover) fails when wet and runs out as a debris
    flow. Real: the Ko'olau's walls are scarred by shallow slides a few m
    deep, densest on the wettest steep slopes (Hawai'i: 1-10 slides per km2
    a decade in storms on 30-45 deg). Setup: a steep cone (LAB_TOP 2500 m on
    LAB_RADIUS 9 km) in the trade wind. Metrics (trace 'slide'): volume
    failed against the rivers' incision, scar area (ground lowered > 1 m by
    slides over the run), scar density by slope band and windward/lee,
    runout deposit."""
    cell = float(os.environ.get('LAB_CELL', 90))
    steps = int(os.environ.get('LAB_STEPS', 150))
    top, R = float(os.environ.get('LAB_TOP', 2500)), float(os.environ.get('LAB_RADIUS', 9000))
    t0 = time.time()
    # bare at the start, as a bake's land is (built from flows on the sea floor): the uplift-era 15 m blanket
    # stayed on the dry lee and failed there, a bias of the setup (2026-12-07). LAB_BLANKET=1: the config's.
    if os.environ.get('LAB_BLANKET') != '1':
        cfg['soilInitialMeters'] = 0
    ev, h0, r, n, c0 = _cone(cfg, R, top, cell, steps)
    H, sea, land = _land_sea(ev)
    lo, ra, rk = _traced(ev, 'slide')
    li = _traced(ev, 'incise')[0]
    sl = _slope_deg(H, cell)
    vy, vx = erode.wind_vector(cfg)
    Y, X = np.mgrid[0:n, 0:n] * cell
    wind = ((Y - c0) * vy + (X - c0) * vx) < 0
    scar = land & (lo > 1.0)
    print(f'slides: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m; cone {top:.0f} m on {R / 1e3:.0f} km; '
          f'cohesion {cfg["slides"]["cohesionMeters"]} m + roots {cfg["vegetation"]["rootCohesionMeters"]} m x cover')
    print(f'  failed {_mm3(lo, cell):.1f} Mm3 (incision {_mm3(li, cell):.1f}: slides {_mm3(lo, cell) / max(_mm3(li, cell), 1e-9):.1%} of it); '
          f'runout deposit {_mm3(ra, cell):.1f} Mm3; rock in it {_mm3(rk, cell):.1f}; acted on {ev.get("trace", {}).get("slide", {}).get("steps", 0)} steps')
    print(f'  scars (lowered > 1 m): {_km2(scar, cell):.2f} km2, {scar.sum() / max(land.sum(), 1):.1%} of the land')
    for a, b in ((0, 10), (10, 20), (20, 30), (30, 90)):
        for side, m in (('windward', wind), ('lee', ~wind)):
            z = land & m & (sl >= a) & (sl < b)
            if z.sum() > 20:
                print(f'    {a:2d}-{b:2d} deg {side:8s}: scar share {np.mean(scar[z]):.1%}, failed p90 {np.percentile(lo[z], 90):.2f} m')
    # why one side fails more: what it holds and gets, on the steep ground (the lee/windward question, 2026-12-07)
    rain_ = erode.rainfall(h0, h0 <= 0, cell, cfg)
    for a, b in ((20, 30), (30, 90)):
        for side, m in (('windward', wind), ('lee', ~wind)):
            z = land & m & (sl >= a) & (sl < b)
            if z.sum() > 20:
                print(f'    {a:2d}-{b:2d} deg {side:8s}: loose p50/p90 {np.median(ev["soil"][z]):.2f}/{np.percentile(ev["soil"][z], 90):.2f} m, '
                      f'coarse share {np.median(np.where(ev["soil"][z] > 0.05, ev["coarse"][z] / np.maximum(ev["soil"][z], 1e-9), 0)):.2f}, '
                      f'saprolite p50 {np.median(ev["saprolite"][z]):.2f} m, rain p50 {np.median(rain_[z]):.2f}')
    M('failed_mm3', _mm3(lo, cell)); M('incision_mm3', _mm3(li, cell)); M('scar_km2', _km2(scar, cell))
    M('scar_share', scar.sum() / max(land.sum(), 1)); M('slide_steps', ev.get('trace', {}).get('slide', {}).get('steps', 0))
    _fig('slides', [('shade', (H, cell, -300, top, 'the cone after the run')), ('img', (np.where(land, lo, np.nan), 'ground lowered by slides (m)', 'magma'))])


# ---------------------------------------------------------------- talus
def lab_talus(cfg):
    """Talus and scree (erode._talus, coarse): loose material slumps to its
    angle of repose (fines `talusSlope`, blocks `coarse.reposeSlope`), bare
    rock stands as steep as its hardness lets it (`rockMaxSlope`), and what
    falls from rock lands as blocks. Real: scree aprons stand at 32-38 deg
    under cliffs (Skye's Cuillin, Svinafell), coarse at their foot. Setup: a
    mesa (LAB_TOP 600 m, radius 5 km) with a near-vertical wall standing on a
    low plain, eroded. Metrics: the talus stage's work (trace), the apron's
    slope (p50 of the ground within 400 m of the wall's foot), coarse share
    at the foot vs the plain, the wall's retreat."""
    cell = float(os.environ.get('LAB_CELL', 40))
    steps = int(os.environ.get('LAB_STEPS', 100))
    top, R = float(os.environ.get('LAB_TOP', 600)), 5000.0
    n = int((2 * R + 8000) / cell)
    cfg['construction']['enabled'] = False
    if 'volcanism' in cfg:
        cfg['volcanism']['enabled'] = False
    cfg['flankCollapse']['enabled'] = False
    cfg['farLoad']['enabled'] = False
    cfg['upliftStart'] = 1.0
    cfg['evolution'] = [{'meters': cell, 'steps': steps}]
    cfg['frames'] = None
    Y, X = np.mgrid[0:n, 0:n] * cell
    c0 = n // 2 * cell
    r = np.hypot(Y - c0, X - c0)
    h = np.where(r < R, top, np.where(r < R + 1500, 20.0 * (1 - (r - R) / 1500), -(r - R - 1500) * 0.1))
    h = np.where((r >= R) & (r < R + 300), np.maximum(top * (1 - (r - R) / 300) ** 1.0, 20.0), h)   # the wall (~63 deg)
    h = np.maximum(h, -800.0) + np.where(h > 0, 10.0, 0.0) * erode.noise((n, n), cell, 1500.0, 2 * cell, 0.5)
    e = np.ones((n, n), bool); e[1:-1, 1:-1] = False
    edge = nd.distance_transform_edt(~e) * cell < 600
    t0 = time.time()
    rain = erode.rainfall(h, h <= 0, cell, cfg)
    ev = _evolve(h, edge, np.full((n, n), cfg['erosionK']), rain, cell, cfg)
    ev['edge'] = edge
    H, sea, land = _land_sea(ev)
    lo, ra, rk = _traced(ev, 'talus')
    sl = _slope_deg(H, cell)
    # the wall's foot now: by azimuth, the outermost radius above half the mesa's height
    half = land & (H > top / 2)
    rwall = np.median([r[half & (np.abs(np.arctan2(Y - c0, X - c0) - a) < 0.05)].max() for a in np.linspace(-3, 3, 60)
                       if (half & (np.abs(np.arctan2(Y - c0, X - c0) - a) < 0.05)).any()])
    foot = land & (r > rwall) & (r < rwall + 400)
    plain = land & (r > rwall + 800) & (H < 40)
    cs = np.where(ev['soil'] > 0.05, ev['coarse'] / np.maximum(ev['soil'], 1e-9), 0)
    # (2026-12-07 late: the foot window above sat on the wall's face. The wall: ground between a quarter and
    # nine tenths of the mesa's height; the apron: loose > 5 m below that, its head (nearest third) and toe)
    wall = land & (H > 0.25 * top) & (H < 0.9 * top) & (r > R - 1500)
    apron = land & (H <= 0.25 * top) & (ev['soil'] > 5) & (r > R - 500) & (r < R + 2500)
    if apron.any():
        ra_ = r[apron]
        q1, q2 = np.percentile(ra_, [33, 67])
        head, toe = apron & (r <= q1), apron & (r >= q2)
        print(f'  wall (H {0.25 * top:.0f}-{0.9 * top:.0f} m): slope p50/p90 {np.percentile(sl[wall], 50):.0f}/{np.percentile(sl[wall], 90):.0f} deg, '
              f'loose p50 {np.median(ev["soil"][wall]):.1f} m, width {np.ptp(r[wall]) if wall.any() else 0:.0f} m; '
              f'apron slope p50 {np.median(sl[apron]):.0f} deg, coarse share head {np.median(cs[head]):.2f} toe {np.median(cs[toe]):.2f}')
        M('wall_slope_p50', np.percentile(sl[wall], 50)); M('wall_slope_p90', np.percentile(sl[wall], 90))
        M('wall_loose_p50', np.median(ev['soil'][wall])); M('apron_head_coarse', np.median(cs[head])); M('apron_toe_coarse', np.median(cs[toe]))
    print(f'talus: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m; mesa {top:.0f} m; '
          f'repose fines {np.degrees(np.arctan(cfg["talusSlope"])):.0f} deg, blocks {np.degrees(np.arctan(cfg["coarse"]["reposeSlope"])):.0f} deg, rock max {np.degrees(np.arctan(cfg["rockMaxSlope"])):.0f} deg')
    print(f'  talus moved {_mm3(lo, cell):.2f} Mm3 (rock {_mm3(rk, cell):.2f}) on {ev.get("trace", {}).get("talus", {}).get("steps", 0)} steps; '
          f'wall retreat {rwall - R:.0f} m')
    print(f'  apron (within 400 m of the foot): slope p50/p90 {np.percentile(sl[foot], 50):.0f}/{np.percentile(sl[foot], 90):.0f} deg, '
          f'loose p50 {np.median(ev["soil"][foot]):.1f} m, coarse share {np.median(cs[foot]):.2f} (plain {np.median(cs[plain]) if plain.any() else 0:.2f})')
    M('talus_mm3', _mm3(lo, cell)); M('wall_retreat_m', rwall - R); M('apron_slope_p50', np.percentile(sl[foot], 50))
    M('apron_coarse', np.median(cs[foot])); M('plain_coarse', np.median(cs[plain]) if plain.any() else None)
    k = n // 2
    plt = plt_()
    fig, ax = plt.subplots(1, 2, figsize=(13, 5))
    _shade(ax[0], H, cell, -100, top + 50, 'the mesa after the run')
    xs = np.arange(n) * cell - c0
    ax[1].plot(xs / 1e3, h[k], 'k:', label='start'); ax[1].plot(xs / 1e3, H[k], 'b', label='end')
    ax[1].plot(xs / 1e3, H[k] - ev['soil'][k], 'r', lw=0.6, label='rock')
    ax[1].set_xlim((R - 1500) / 1e3, (R + 1500) / 1e3); ax[1].legend(); ax[1].set_title('section across the wall (km)')
    fig.tight_layout(); fig.savefig('lab-talus.png', dpi=60)


# ---------------------------------------------------------------- soil
def lab_soil(cfg):
    """Soil, saprolite and the plants' hold on them (soil production,
    `saprolite`, `vegetation`: roots, cover slowing creep and wash, litter).
    Real: soil and the rotted rock under it deepen with rain on stable
    ground (Kaua'i's wet uplands: saprolite tens of m; the dry lee a metre
    or two over fresh rock), thin on steep slopes. The audit found the
    model's wet third held less soil than the dry third (rain-wash). Setup:
    a cone in the trade wind (rain 0.1-4x the mean). Metrics: loose depth and
    saprolite p50 by rain tercile on gentle (< 15 deg) and steep land, wet
    over dry."""
    cell = float(os.environ.get('LAB_CELL', 90))
    steps = int(os.environ.get('LAB_STEPS', 150))
    t0 = time.time()
    ev, h0, r, n, c0 = _cone(cfg, 12000.0, 2000.0, cell, steps)
    H, sea, land = _land_sea(ev)
    sl = _slope_deg(H, cell)
    rain = ev['rain']
    q1, q2 = np.percentile(rain[land], [33, 67])
    print(f'soil: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m; cone 2000 m on 12 km')
    out = {}
    for slope_nm, sm in (('gentle', sl < 15), ('steep', sl >= 15)):
        for nm, m in (('dry', rain < q1), ('mid', (rain >= q1) & (rain < q2)), ('wet', rain >= q2)):
            z = land & sm & m & (H > 50)
            if z.sum() > 20:
                out[(slope_nm, nm)] = (np.median(ev['soil'][z]), np.median(ev['saprolite'][z]))
                print(f'  {slope_nm:6s} {nm:3s} (rain p50 {np.median(rain[z]):.2f}): loose p50 {out[(slope_nm, nm)][0]:.2f} m, '
                      f'saprolite p50 {out[(slope_nm, nm)][1]:.1f} m')
    for k in ('gentle', 'steep'):
        if (k, 'wet') in out and (k, 'dry') in out:
            wl, ws = out[(k, 'wet')][0] / max(out[(k, 'dry')][0], 1e-9), out[(k, 'wet')][1] / max(out[(k, 'dry')][1], 1e-9)
            print(f'  {k}: wet over dry loose {wl:.2f}, saprolite {ws:.2f} (real: wet deeper, > 1)')
            M(f'{k}_wet_dry_loose', wl); M(f'{k}_wet_dry_sap', ws)
    M('loose_p50_m', np.median(ev['soil'][land])); M('sap_p50_m', np.median(ev['saprolite'][land]))
    _fig('soil', [('img', (np.where(land, ev['soil'], np.nan), 'loose (m)', 'YlOrBr')),
                  ('img', (np.where(land, ev['saprolite'], np.nan), 'saprolite (m)', 'YlOrBr')),
                  ('img', (np.where(land, rain, np.nan), 'rain (relative)', 'Blues'))], size=5)


# ---------------------------------------------------------------- wind
def lab_wind(cfg):
    """Wind abrasion and carry (`windAbrasion`, `windRockFactor`,
    `windCarryMeters`): exposed crests are worn (loose first, rock slowly)
    and the load dropped downwind. Real: on high windy crests deflation
    strips fines (Mauna Kea's summit, Haleakala's cinder), loess-like
    drapes in the lee; on a wet forested island its work is small. Metrics
    (trace 'wind'): volume moved against creep, crests' lowering (the top
    tenth of local relief) against the rest, downwind deposit."""
    cell = float(os.environ.get('LAB_CELL', 120))
    steps = int(os.environ.get('LAB_STEPS', 100))
    t0 = time.time()
    ev, h0, r, n, c0 = _cone(cfg, 10000.0, 2500.0, cell, steps)
    H, sea, land = _land_sea(ev)
    lo, ra, rk = _traced(ev, 'wind')
    lc = _traced(ev, 'creep')[0]
    crest = H - erode.lowpass(H, cell, cfg['windExposureMeters'])
    top10 = land & (crest > np.percentile(crest[land], 90))
    print(f'wind: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m; abrasion {cfg["windAbrasion"]}, rock factor {cfg["windRockFactor"]}')
    print(f'  moved {_mm3(lo, cell):.2f} Mm3 (creep {_mm3(lc, cell):.2f}), rock {_mm3(rk, cell):.3f}; '
          f'crests lowered p50 {np.median(lo[top10]):.3f} m vs elsewhere {np.median(lo[land & ~top10]):.3f} m; '
          f'raised (downwind) {_mm3(ra, cell):.2f} Mm3')
    M('wind_mm3', _mm3(lo, cell)); M('creep_mm3', _mm3(lc, cell)); M('crest_lowered_m', np.median(lo[top10]))
    _fig('wind', [('img', (np.where(land, lo, np.nan), 'lowered by wind (m)', 'magma')), ('img', (np.where(land, ra, np.nan), 'raised by wind (m)', 'viridis'))])


# ---------------------------------------------------------------- duricrust
def lab_duricrust(cfg):
    """Duricrust (`duricrust`, timeline.duricrust): the top of deep
    saprolite hardens in place (laterite, ferricrete) on old, stable,
    seasonally wet ground. Real: ferricrete caps on old planation surfaces
    (West Africa, the Deccan; on Kaua'i bauxitic crusts on old flat
    interfluves), metres thick, after ~1 Myr. Setup: a low broad dome
    (400 m on 15 km), a long run. Metrics: crust area and thickness, by rain
    tercile and slope; on stable flats vs slopes."""
    cell = float(os.environ.get('LAB_CELL', 120))
    steps = int(os.environ.get('LAB_STEPS', 300))
    t0 = time.time()
    ev, h0, r, n, c0 = _cone(cfg, 15000.0, 400.0, cell, steps)
    H, sea, land = _land_sea(ev)
    cr = ev.get('mat_duricrust')
    if cr is None:
        st = ev.get('stack')
        cr = st.total([timeline.MID['duricrust']]) if st is not None else np.zeros_like(H)
    sl = _slope_deg(H, cell)
    rain = ev['rain']
    on = land & (cr > 0.1)
    print(f'duricrust: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m; dome 400 m on 15 km; '
          f'rate {cfg["duricrust"]["rateMeters"]} m a step, rain {cfg["duricrust"]["rainMin"]}-{cfg["duricrust"]["rainOpt"]}')
    print(f'  crust > 0.1 m on {_km2(on, cell):.1f} km2 ({on.sum() / max(land.sum(), 1):.0%} of the land), '
          f'thickness p50/p90 {np.percentile(cr[on], 50) if on.any() else 0:.2f}/{np.percentile(cr[on], 90) if on.any() else 0:.2f} m; '
          f'on slopes < 2 deg {np.mean(on[land & (sl < 2)]):.0%}, > 5 deg {np.mean(on[land & (sl > 5)]):.0%}')
    q1, q2 = np.percentile(rain[land], [33, 67])
    for nm, m in (('dry', rain < q1), ('mid', (rain >= q1) & (rain < q2)), ('wet', rain >= q2)):
        z = land & m
        print(f'    {nm}: crust share {np.mean(on[z]):.0%}, saprolite p50 {np.median(ev["saprolite"][z]):.1f} m')
    M('crust_km2', _km2(on, cell)); M('crust_share', on.sum() / max(land.sum(), 1)); M('crust_p90_m', np.percentile(cr[on], 90) if on.any() else 0)
    _fig('duricrust', [('img', (np.where(land, cr, np.nan), 'duricrust (m)', 'Oranges')), ('img', (np.where(land, ev['saprolite'], np.nan), 'saprolite (m)', 'YlOrBr'))])


# ---------------------------------------------------------------- cement
def lab_cement(cfg):
    """Beachrock and eolianite (`cement`, timeline.cement): carbonate sand
    (the reef's) cements between the tides into beachrock, and above the
    sea's reach (dunes, chiefly the low stands') into eolianite. Real:
    Bermuda's eolianite ridges (tens of m), Maha'ulepu (Kaua'i), beachrock
    slabs on tropical beaches in a few centuries. Setup: a low cone with its
    reef, through the old sea cycle (a low stand, then today's). Metrics:
    beachrock and eolianite area and thickness, the carbonate share of the
    shore's sand."""
    cell = float(os.environ.get('LAB_CELL', 60))
    steps = int(os.environ.get('LAB_STEPS', 200))
    t0 = time.time()
    ev, h0, r, n, c0 = _cone(cfg, 7000.0, 600.0, cell, steps)
    H, sea, land = _land_sea(ev)
    br, eo = ev.get('mat_beachrock'), ev.get('mat_eolianite')
    if br is None:
        st = ev['stack']
        br, eo = st.total([timeline.MID['beachrock']]), st.total([timeline.MID['eolianite']])
    shore = land & nd.binary_dilation(sea, iterations=2)
    cs = ev.get('carbonateShare', np.zeros_like(H))
    print(f'cement: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m; cone 600 m on 7 km with its reef; '
          f'beachrock {cfg["cement"]["beachrockRate"]}, eolianite {cfg["cement"]["eolianiteRate"]} a step')
    for nm, a in (('beachrock', br), ('eolianite', eo)):
        m = a > 0.2
        print(f'  {nm} > 0.2 m: {_km2(m, cell):.2f} km2 (on land {_km2(m & land, cell):.2f}), thickness p90 {np.percentile(a[m], 90) if m.any() else 0:.1f} m, max {a.max():.1f} m')
        M(f'{nm}_km2', _km2(m, cell)); M(f'{nm}_max_m', a.max())
    print(f'  shore sand p50 {np.median(ev["sand"][shore]):.2f} m, carbonate share p50/p90 {np.median(cs[shore]):.2f}/{np.percentile(cs[shore], 90):.2f}')
    M('shore_carbonate_p50', np.median(cs[shore]))
    _fig('cement', [('shade', (H, cell, -100, 650, 'after the run')), ('img', (np.where(br + eo > 0.05, br + 2 * eo, np.nan), 'beachrock (1) / eolianite (2) m', 'viridis'))])


# ---------------------------------------------------------------- dunes
def lab_dunes(cfg):
    """Dunes (shore.dunes, `dunes`; after the evolution, as the bake runs
    it): the onshore wind lifts the dry surface of the beach sand where too
    little rain lets plants hold it, and carries it inland until plants,
    ground rising into the wind, or friction drop it. Real: Maspalomas (dry,
    bare), K'gari (wet: vegetated parabolic dunes), and South Manitou's
    perched dunes (sand blown up onto a ~100 m bluff). Setup, seconds: a
    coastal plain facing the wind, beach sand 3 m deep along the shore, rain
    rising from dry (south) to wet (north), and a 100 m bluff a km inland
    on the south half. Metrics: sand moved, dune height and reach by rain,
    the foredune (deposit within 300 m of the beach), sand perched on the
    bluff."""
    import shore
    cell = float(os.environ.get('LAB_CELL', 30))
    n = int(12000 / cell)
    Y, X = np.mgrid[0:n, 0:n] * cell
    wf = cfg['windFromDegrees']
    # the coast runs north-south, the sea on the side the wind comes from (rotate the plain to face it)
    a = np.radians(wf)
    ux, uy = np.sin(a), -np.cos(a)                     # toward where the wind comes from (x east, y south)
    d = (X - X.mean()) * ux + (Y - Y.mean()) * uy       # + toward the sea
    along = -(X - X.mean()) * uy + (Y - Y.mean()) * ux
    coast = 2000.0
    h = np.where(d > coast, -(d - coast) * 0.02, (coast - d) * 0.005 + 0.5)
    bluff = (along < 0) & (d < coast - 1000)
    h = np.where(bluff, h + 100.0 * np.clip((coast - 1000 - d) / 60, 0, 1), h)
    h = h + 0.5 * erode.noise((n, n), cell, 600.0, 2 * cell, 0.6)
    sea = h <= 0
    sand = np.where(~sea & (d > coast - 250), 3.0, 0.0)
    rain = 0.3 + 1.4 * (along - along.min()) / (along.max() - along.min())     # dry to wet along the coast
    t0 = time.time()
    dd = shore.dunes(h, sea, sand, rain, cell, wf, cfg['dunes'], log=lambda *x: None)
    gain = np.maximum(dd, 0)
    inland = coast - d
    print(f'dunes: {time.time() - t0:.1f} s on {n}x{n} at {cell:.0f} m; beach sand 3 m, rain 0.3-1.7 along the coast, a 100 m bluff 1 km in')
    print(f'  moved {_mm3(np.maximum(-dd, 0), cell):.2f} Mm3; dunes > 1 m on {_km2(gain > 1, cell):.2f} km2, max {gain.max():.1f} m')
    for nm, m in (('dry', rain < 0.75), ('mid', (rain >= 0.75) & (rain < 1.25)), ('wet', rain >= 1.25)):
        z = m & (gain > 0.1) & ~sea
        if z.any():
            print(f'    {nm}: dune volume {_mm3(gain * m, cell):.2f} Mm3, reach inland p90 {np.percentile(inland[z], 90):.0f} m, '
                  f'foredune share {(gain * m * (inland < 550)).sum() / max((gain * m).sum(), 1e-9):.0%}')
            M(f'{nm}_dune_mm3', _mm3(gain * m, cell)); M(f'{nm}_reach_p90_m', np.percentile(inland[z], 90))
    top_bluff = bluff & (inland > 1100)
    print(f'  perched on the bluff top: {_mm3(gain * top_bluff, cell):.3f} Mm3, max {gain[top_bluff].max():.2f} m')
    M('dune_max_m', gain.max()); M('perched_mm3', _mm3(gain * top_bluff, cell))
    _fig('dunes', [('shade', (h + dd, cell, -20, 130, 'ground + sand after')), ('img', (np.where(~sea, dd, np.nan), 'sand change (m)', 'RdBu'))])


# ---------------------------------------------------------------- deltas
def lab_deltas(cfg):
    """Deltas (erode._spread_mouth, _plume, subaqueous): river load landing
    at a mouth fills to sea level and builds out (blocks and sand at the
    mouth, mud into the plume), the front slumping at its repose. Real: the
    Rewa delta (Viti Levu) building into a sheltered bay; Waipi'o's small
    bayhead delta. Setup: the coast lab's cone with its lee bay (20 m deep).
    Metrics: new land built in the bay, the mouth stage's deposit (trace),
    the delta front's slope, mud in the bay."""
    cell = float(os.environ.get('LAB_CELL', 60))
    steps = int(os.environ.get('LAB_STEPS', 150))
    t0 = time.time()
    ev, h0, r, n, c0, bay, windz = _bay_cone(cfg, cell, steps)
    H, sea, land = _land_sea(ev)
    built = bay & (h0 <= 0) & land
    mo = _traced(ev, 'mouth')[1]
    front = bay & (H < -2) & (H > -20)
    sl = _slope_deg(H, cell)
    fines = ev['soil'] - ev['coarse'] - ev['sand']
    print(f'deltas: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m; the lee bay 4 km across')
    print(f'  land built in the bay {_km2(built, cell):.2f} km2 (bay water at the start {_km2(bay & (h0 <= 0), cell):.1f} km2); '
          f'mouth deposits {_mm3(mo * bay, cell):.1f} Mm3 in the bay ({_mm3(mo, cell):.1f} everywhere)')
    print(f'  delta front (-2..-20 m) slope p50/p90 {np.percentile(sl[front], 50) if front.any() else 0:.1f}/{np.percentile(sl[front], 90) if front.any() else 0:.1f} deg; '
          f'fines on the bay floor p50 {np.median(fines[bay & sea]) if (bay & sea).any() else 0:.2f} m')
    M('built_km2', _km2(built, cell)); M('mouth_bay_mm3', _mm3(mo * bay, cell)); M('front_slope_p50', np.percentile(sl[front], 50) if front.any() else None)
    _fig('deltas', [('shade', (H, cell, -60, 400, 'after the run (the bay: lee side)')), ('img', (np.where(bay, H, np.nan), 'the bay: height (m)', 'terrain'))])


# ---------------------------------------------------------------- tidal flats
def lab_tidal(cfg):
    """Tidal flats, creeks and rias (seaLevel.tideMeters, the flood tide
    carrying the plume's mud, tidal creeks, `subaqueous`): valleys cut at a
    low sea drown as it rises (rias), then fill toward high water. Real:
    Pearl Harbor (a drowned valley system), the Rewa's flats. Setup: a cone
    with a coastal plain, the sea low (-60 m) most of the run and rising to
    today's over its last third. Metrics: ground drowned (land at the start,
    sea at the end), intertidal ground (within the tide), mud on it, the
    flats' share of the coast."""
    cell = float(os.environ.get('LAB_CELL', 60))
    steps = int(os.environ.get('LAB_STEPS', 200))
    t0 = time.time()
    ev, h0, r, n, c0 = _cone(cfg, 8000.0, 1000.0, cell, steps, apron=2000.0,
                             sea_cfg={'lowMeters': -60, 'fallShare': [0.0, 0.05], 'riseShare': [0.65, 0.9]})
    H, sea, land = _land_sea(ev)
    tide = cfg['seaLevel']['tideMeters']
    inter = (H > -tide / 2) & (H < tide / 2) & ~ev['edge']
    fines = ev['soil'] - ev['coarse'] - ev['sand']
    drowned_ = (h0 > 0) & sea
    print(f'tidal: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m; sea -60 m, rising over 0.65-0.9 of the run; tide {tide} m')
    print(f'  drowned (land at the start, sea now) {_km2(drowned_, cell):.1f} km2; intertidal {_km2(inter, cell):.1f} km2, '
          f'with mud > 0.5 m {_km2(inter & (fines > 0.5), cell):.1f} km2; sand on it p50 {np.median(ev["sand"][inter]) if inter.any() else 0:.2f} m')
    M('drowned_km2', _km2(drowned_, cell)); M('intertidal_km2', _km2(inter, cell)); M('mudflat_km2', _km2(inter & (fines > 0.5), cell))
    _fig('tidal', [('shade', (H, cell, -60, 300, 'after the rise')), ('img', (np.where(inter, fines, np.nan), 'mud on the intertidal (m)', 'copper'))])


# ---------------------------------------------------------------- mangal
def lab_mangal(cfg):
    """Mangal (`mangal`: mangroves build their ground, peat and the mud their
    roots hold, toward high water in calm warm water). Real: Pohnpei's and
    Kosrae's mangal on back-reef flats, Belize's peat keeping up with the
    Holocene rise (to ~5 mm/yr) and drowned by faster rises. Setup: the coast
    lab's cone with its lee bay; LAB_SINK m of relative rise over the run
    (default 0: the old cycle). Metrics: peat (> 0.5 m) area, and the ground
    by height band around the tides: how much is at mangal height now."""
    cell = float(os.environ.get('LAB_CELL', 60))
    steps = int(os.environ.get('LAB_STEPS', 150))
    sink = float(os.environ.get('LAB_SINK', 0))
    if sink:
        cfg['seaLevel'] = dict(cfg['seaLevel'], fallShare=[0, 0.001], riseShare=[0.001, 1], lowMeters=-sink)
    t0 = time.time()
    ev, h0, r, n, c0, bay, windz = _bay_cone(cfg, cell, steps)
    H, sea, land = _land_sea(ev)
    peat = ev.get('mat_peat')
    if peat is None:
        peat = ev['stack'].total([timeline.MID['peat']])
    print(f'mangal: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m; rise {sink:.0f} m over the run; '
          f'{cfg["mangal"]["metersPerStep"]} m a step, calm {cfg["mangal"]["calmEnergy"]}')
    print(f'  peat > 0.5 m {_km2(peat > 0.5, cell):.2f} km2 (in the bay {_km2((peat > 0.5) & bay, cell):.2f}), max {peat.max():.1f} m')
    for lo_, hi_ in ((-10, -3), (-3, -0.75), (-0.75, 0.75), (0.75, 1.75)):
        m = (H >= lo_) & (H < hi_) & (r < 14000)
        print(f'    {lo_:6.2f}..{hi_:5.2f} m: {_km2(m, cell):6.2f} km2, peat > 0.5 m on {np.mean(peat[m] > 0.5) if m.any() else 0:.0%}')
    M('peat_km2', _km2(peat > 0.5, cell)); M('peat_bay_km2', _km2((peat > 0.5) & bay, cell)); M('peat_max_m', peat.max())
    M('intertidal_km2', _km2((H >= -0.75) & (H < 0.75) & (r < 14000), cell))
    _fig('mangal', [('shade', (H, cell, -60, 400, 'after the run')), ('img', (np.where(peat > 0.05, peat, np.nan), 'peat (m)', 'Greens'))])


# ---------------------------------------------------------------- beaches
def lab_beaches(cfg):
    """Beaches by exposure and source (erode._sea_bed: wave sorting, onshore
    swash, longshore drift; timeline.provenance: the reef's carbonate sand
    against the rivers' basalt sand). Real: sand in bays, gravel and boulders
    on exposed coasts and under cliffs, none on headlands; black sand where
    basalt breaks down (Punalu'u), white where the reef makes it, green
    where olivine weathers out (Papakolea). Setup: a cone with an irregular
    coast (headlands and bays from a broad hash noise) with its reef. Metrics:
    per exposure tercile, the shore's sand, gravel and mud; the carbonate
    share of the shore's sand by side; sandy shore share."""
    cell = float(os.environ.get('LAB_CELL', 60))
    steps = int(os.environ.get('LAB_STEPS', 150))
    R, top = 9000.0, 1200.0
    n = int((2 * R + 10000) / cell)
    cfg['construction']['enabled'] = False
    if 'volcanism' in cfg:
        cfg['volcanism']['enabled'] = False
    cfg['flankCollapse']['enabled'] = False
    cfg['farLoad']['enabled'] = False
    cfg['upliftStart'] = 1.0
    cfg['evolution'] = [{'meters': cell, 'steps': steps}]
    cfg['frames'] = None
    Y, X = np.mgrid[0:n, 0:n] * cell
    c0 = n // 2 * cell
    r = np.hypot(Y - c0, X - c0)
    lobes = 1500.0 * erode.noise((n, n), cell, 6000.0, 1500.0, 0.6)         # headlands and bays
    rr = r + lobes
    h = np.where(rr < R, top * np.clip(1 - rr / R, 0, 1) ** 1.2 + 5, -(rr - R) * 0.12)
    h = np.maximum(h, -1200.0) + np.where(h > 0, 15.0, 0.0) * erode.noise((n, n), cell, 2000.0, 2 * cell, 0.5)
    e = np.ones((n, n), bool); e[1:-1, 1:-1] = False
    edge = nd.distance_transform_edt(~e) * cell < 1000
    t0 = time.time()
    rain = erode.rainfall(h, h <= 0, cell, cfg)
    ev = _evolve(h, edge, np.full((n, n), cfg['erosionK']), rain, cell, cfg)
    ev['edge'] = edge
    H, sea, land = _land_sea(ev)
    shore = land & nd.binary_dilation(sea)
    ex = erode._exposure(sea, cell, cfg, cfg['seafloor'])[0]
    exs = nd.maximum_filter(np.where(sea, ex, 0), size=5)
    fines = ev['soil'] - ev['coarse'] - ev['sand']
    cs = ev.get('carbonateShare', np.zeros_like(H))
    q1, q2 = np.percentile(exs[shore], [33, 67])
    print(f'beaches: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m; a lobed cone {top:.0f} m with its reef')
    print(f'  sandy shore (sand > 0.5 m) {np.mean(ev["sand"][shore] > 0.5):.0%}; shore {shore.sum() * cell / 1e3:.0f} km')
    for nm, m in (('sheltered', exs < q1), ('moderate', (exs >= q1) & (exs < q2)), ('exposed', exs >= q2)):
        z = shore & m
        print(f'    {nm:9s} (exposure p50 {np.median(exs[z]):.2f}): sand p50 {np.median(ev["sand"][z]):.2f} m, '
              f'gravel/blocks p50 {np.median(ev["coarse"][z]):.2f} m, mud p50 {np.median(fines[z]):.2f} m, sandy {np.mean(ev["sand"][z] > 0.5):.0%}, '
              f'carbonate {np.median(cs[z]):.2f}')
        M(f'{nm}_sand_m', np.median(ev['sand'][z])); M(f'{nm}_coarse_m', np.median(ev['coarse'][z])); M(f'{nm}_mud_m', np.median(fines[z]))
    M('sandy_share', np.mean(ev['sand'][shore] > 0.5)); M('carbonate_p50', np.median(cs[shore]))
    _fig('beaches', [('shade', (H, cell, -60, top, 'after the run')), ('img', (np.where(shore, ev['sand'], np.nan), 'shore sand (m)', 'YlOrBr')),
                     ('img', (np.where(shore, cs, np.nan), 'carbonate share of shore sand', 'Greys'))], size=5)


# ---------------------------------------------------------------- lateral erosion
def lab_lateral(cfg):
    """Lateral erosion (`lateral`, erode._lateral; Langston & Tucker 2018):
    the bank on the outside of a channel's turn is worn back, so valleys
    widen into floors. Real: floors widen downstream with discharge (Waimea,
    Hanalei: a few hundred m near the mouth, a gorge upstream). Setup: the
    rivers lab's cone with a plain, run with lateral erosion and without
    (LAB_COMPARE=0 skips the second run). Metric: valley floor width (ground
    within 3 m of the channel's height across it) by drainage area, with
    and without."""
    cell = float(os.environ.get('LAB_CELL', 60))
    steps = int(os.environ.get('LAB_STEPS', 120))
    import copy
    runs = [('with', True)] + ([('without', False)] if os.environ.get('LAB_COMPARE', '1') != '0' else [])
    t0 = time.time()
    res = {}
    for nm, on in runs:
        c = copy.deepcopy(cfg)
        c['lateral']['enabled'] = on
        if nm == 'without':
            os.environ.pop('LAB_EVCACHE', None)   # the cache holds the first run
        ev, h0, r, n, c0 = _cone(c, 8000.0, 1200.0, cell, steps, apron=2000.0)
        H, sea, land = _land_sea(ev)
        net, _ = erode.rivers(H, sea, np.zeros_like(sea), ev['rain'], cell, 1e6, cfg['routeRho8'], cfg['riverStubMeters'])
        widths = {k: [] for k in ('1-5', '5-20', '20+')}
        for cells, area in net:
            for (y, x), a in list(zip(cells, area))[::5]:
                y0, y1, x0, x1 = max(y - 8, 0), min(y + 9, n), max(x - 8, 0), min(x + 9, n)
                win = H[y0:y1, x0:x1]
                floor = (win < H[y, x] + 3) & (win > H[y, x] - 3)
                lab_, _ = nd.label(floor)
                w = (lab_ == lab_[y - y0, x - x0]).sum() * cell / (y1 - y0)   # floor area over the window's length
                k = '1-5' if a < 5e6 else '5-20' if a < 20e6 else '20+'
                widths[k].append(w)
        res[nm] = {k: float(np.median(v)) if v else 0.0 for k, v in widths.items()}
        print(f'  {nm} lateral erosion: floor width p50 by drainage (km2) ' + ', '.join(f'{k}: {v:.0f} m' for k, v in res[nm].items()))
    print(f'lateral: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m; rate {cfg["lateral"]["rate"]}')
    for k, v in res['with'].items():
        M(f'floor_{k}_m', v)
        if 'without' in res:
            M(f'floor_{k}_without_m', res['without'][k])


# ================================================================ the stub labs, batch 2 (2026-12-07)
# construction, geology, climate and water: the construction labs build on the lava grid
# alone (no erosion), as the lava lab does.

def _build(cfg, summits, total, n, flexure=False, post=False, sea=0.0, lava_km3=None):
    """Volcanoes built by construction alone on an n x n lava grid. summits: [(x, z) m]. Returns
    (h, floor, con, sink_total, C)."""
    cc = cfg['construction']
    if not flexure:
        cc['flexure']['share'] = 0.0
    cc['postshield']['enabled'] = bool(post)
    cc.setdefault('vertical', {}).update(coreShare=0.0, underplateShare=0.0, swellMeters=0.0, spreadShare=0.0)
    if lava_km3:
        cc['volcano']['volumeKm3'] = lava_km3
    cc['volcano']['lifeShare'] = 0.6
    C = cc['flows']['gridMeters']
    con = construct.Construction(cc, summits, total)
    shape = (n, n)
    b = con.floor(shape, C)
    fl = b.copy()
    z = np.zeros(shape)
    s, g, w, a, sa, last, uplift = (z.copy() for _ in range(7))
    stk = timeline.Stack(shape)
    edge = np.zeros(shape, bool)
    edge[:2] = edge[-2:] = True
    edge[:, :2] = edge[:, -2:] = True
    con.grids(shape, C, b, uplift)
    sunk = np.zeros(shape)
    for t in range(total):
        add, sink = con.step(t, b, s, g, w, a, sa, stk, last, uplift, sea, edge, C)
        b -= sink
        sunk += sink
    return b + s, fl, con, sunk, C


# ---------------------------------------------------------------- rifts
def lab_rifts(cfg):
    """Rift zones by stress (construct._rifts): a volcano born on an older
    one's flank opens its rifts across the least compressive stress: along
    the neighbour's contours (it is buttressed there), its free flank
    spreading to the sea. Real: Kilauea's two rifts run along Mauna Loa's
    flank, ~perpendicular to the line between the summits. Setup: an old
    volcano born first, a young one 25 km away born later. Metrics: the
    young volcano's rift axis against the contour direction (0 deg =
    along the neighbour's flank), whether it read as buttressed, the old
    one's against the track."""
    total = int(os.environ.get('LAB_STEPS', 300))
    n = int(os.environ.get('LAB_CELLS', 700))
    C = cfg['construction']['flows']['gridMeters']
    c0 = n // 2 * C
    cfg['construction']['hotspot'].update(startShare=0.0, endShare=0.35, fluxGrowth=1.0)
    old, young = (c0, c0 - 12500.0), (c0, c0 + 12500.0)
    t0 = time.time()
    h, fl, con, sunk, C = _build(cfg, [old, young], total, n, lava_km3=float(os.environ.get('LAB_KM3', cfg['construction']['volcano']['volumeKm3'])))
    out = []
    for i, nm in ((0, 'old'), (1, 'young')):
        v = con.v[i]
        if v['rifts'] is None:
            print(f'  {nm}: never born'); continue
        line = np.arctan2(young[1] - old[1], young[0] - old[0])      # (dz, dx) angle between the summits
        along_contour = line + np.pi / 2
        d = np.degrees(np.abs(np.angle(np.exp(2j * (v['rifts'][0] - along_contour))))) / 2   # axis difference, 0..90
        out.append(d)
        print(f'  {nm}: rift azimuth {np.degrees(v["rifts"][0]) % 180:.0f} deg (an axis), buttressed {v.get("buttressed", 0):.0f}; '
              f'off the contour direction (along the neighbour) {d:.0f} deg; erupted {v["erupted"] / 1e9:.0f} km3')
        M(f'{nm}_off_contour_deg', d); M(f'{nm}_buttressed', v.get('buttressed', 0))
    print(f'rifts: {time.time() - t0:.0f} s, {con.flows} flows, {total} steps; summits {h.max():.0f} m top (floor {fl.max():.0f})')
    _fig('rifts', [('shade', (h, C, fl.max(), h.max(), 'two volcanoes: the old north, the young south'))])


# ---------------------------------------------------------------- flexure
def lab_flexure(cfg):
    """Flexure (construction.flexure): the load bends the plate, so the
    ground sinks under the growing volcano (lighter under water), spread
    over the plate's flexural length, with a lag (relaxSteps). Real: the
    Hawaiian moat (~1-2 km deep around the Big Island), Hawai'i sinking
    ~2.6 mm/yr today, Kohala's drowned reefs; real flexure also lifts a
    bulge ~200-300 km out (tens of m; here only the off-map load's, see
    farload). Setup: one volcano built alone with flexure on. Metrics:
    subsidence under the summit and at 2x the reach, the moat, the rate at
    the end (mm/yr at LAB_KYR_PER_STEP), how long the sinking lags the
    load."""
    total = int(os.environ.get('LAB_STEPS', 300))
    n = int(os.environ.get('LAB_CELLS', 700))
    C = cfg['construction']['flows']['gridMeters']
    c0 = n // 2 * C
    cfg['construction']['hotspot'].update(startShare=0.0, endShare=0.0)
    t0 = time.time()
    cc = cfg['construction']
    # record the sinking through time at the summit
    h, fl, con, sunk, C = _build(cfg, [(c0, c0)], total, n, flexure=True, lava_km3=float(os.environ.get('LAB_KM3', cfg['construction']['volcano']['volumeKm3'])))
    Y, X = np.mgrid[0:n, 0:n] * C
    r = np.hypot(Y - c0, X - c0)
    D = h + sunk - fl
    reach = r[D > 20].max() if (D > 20).any() else 0
    kyr = float(os.environ.get('LAB_KYR_PER_STEP', 2.67))
    rate = con.pending[n // 2, n // 2] / max(cc['flexure']['relaxSteps'], 1) / (kyr * 1000) * 1000   # mm/yr: next step's sink
    print(f'flexure: {time.time() - t0:.0f} s, {total} steps; share {cc["flexure"]["share"]}, flexMeters {cc["flexure"]["flexMeters"]}, relax {cc["flexure"]["relaxSteps"]} steps')
    print(f'  subsidence: summit {sunk[n // 2, n // 2]:.0f} m, at the reach ({reach / 1e3:.0f} km) {np.median(sunk[np.abs(r - reach) < C]):.0f} m, '
          f'at 2x {np.median(sunk[np.abs(r - 2 * reach) < C]) if 2 * reach < c0 else float("nan"):.0f} m; uplift anywhere {max(-sunk.min(), 0):.1f} m (no bulge in this model)')
    print(f'  still pending at the end {con.pending.max():.0f} m: rate now {rate:.2f} mm/yr (Hawaii ~2.6); edifice {D.max():.0f} m, top {h.max():.0f} m')
    M('summit_sunk_m', sunk[n // 2, n // 2]); M('reach_sunk_m', np.median(sunk[np.abs(r - reach) < C])); M('rate_mm_yr', rate)
    M('pending_m', con.pending.max()); M('bulge_m', max(-sunk.min(), 0))
    plt = plt_()
    fig, ax = plt.subplots(1, 2, figsize=(13, 5))
    _shade(ax[0], h, C, fl.max() - sunk.max(), h.max(), 'the shield after sinking')
    k = n // 2; xs = (np.arange(n) * C - c0) / 1e3
    ax[1].plot(xs, h[k], 'b', label='ground'); ax[1].plot(xs, fl[k] - sunk[k], 'r', label='old floor, sunk'); ax[1].plot(xs, fl[k], 'k:')
    ax[1].legend(); ax[1].set_title('section (km)')
    fig.tight_layout(); fig.savefig('lab-flexure.png', dpi=60)


# ---------------------------------------------------------------- farload
def lab_farload(cfg):
    """The off-map island's bulge (`farLoad`, erode.far_load_field: an
    elastic plate's kei profile under a point load distanceMeters away,
    scaled so the crest lifts bulgeMeters): the old north rises late in the
    run. Real: arches lift tens of m (the Hawaiian arch lifted O'ahu's reefs
    ~30 m; Mangaia ~ tens of m by Rarotonga); 150 m is a declared fudge.
    Seconds: the field on the real map. Metrics: the lift at the north,
    centre and south of the map, the tilt across it, and when it grows
    (growthShare against the run)."""
    fl = cfg['farLoad']
    # the bake's map (full10: 2561 x 3311 cells at 30 m); LAB_MAP=W,H km for another
    W, Hm = (float(v) * 1000 for v in os.environ.get('LAB_MAP', '76.8,99.3').split(','))
    cell = 500.0
    Z, X = np.mgrid[0:int(Hm / cell), 0:int(W / cell)] * cell
    t0 = time.time()
    f = erode.far_load_field(Z, X, fl)
    n = Z.shape[0]
    rows = {'north': f[:n // 6].mean(), 'centre': f[n // 2 - n // 12:n // 2 + n // 12].mean(), 'south': f[-n // 6:].mean()}
    print(f'farload: {time.time() - t0:.1f} s; load {fl["distanceMeters"] / 1e3:.0f} km toward {fl["azimuthDegrees"]} deg, alpha {fl["alphaMeters"] / 1e3:.0f} km, '
          f'crest {fl["bulgeMeters"]} m, growing over {fl["growthShare"]} of the run')
    print('  lift once complete: ' + ', '.join(f'{k} {v:.0f} m' for k, v in rows.items())
          + f'; range on the map {f.min():.0f}..{f.max():.0f} m; tilt {(rows["north"] - rows["south"]) / (Hm / 1e3):.1f} m/km')
    for k, v in rows.items():
        M(f'{k}_lift_m', v)
    M('tilt_m_per_km', (rows['north'] - rows['south']) / (Hm / 1e3))
    _fig('farload', [('img', (f, 'lift once the far load is complete (m), north up', 'RdBu_r'))])


# ---------------------------------------------------------------- cones
def lab_cones(cfg):
    """Cinder cones (construction postshield: stiff lava from vents scattered
    about the summit, ventMeters; tuff and littoral cones are not modelled).
    Real: Mauna Kea's summit carries ~300 cinder cones, each ~100-300 m
    high, slopes ~30 deg (H/W ~0.18). Setup: one volcano through its life,
    postshield on. Metrics: cones (peaks standing > 30 m above their
    surroundings within 1 km), their height and steepest side; the cap's
    thickness."""
    total = int(os.environ.get('LAB_STEPS', 300))
    n = int(os.environ.get('LAB_CELLS', 700))
    C = cfg['construction']['flows']['gridMeters']
    c0 = n // 2 * C
    cfg['construction']['hotspot'].update(startShare=0.0, endShare=0.0)
    t0 = time.time()
    h, fl, con, sunk, C = _build(cfg, [(c0, c0)], total, n, post=True, lava_km3=float(os.environ.get('LAB_KM3', cfg['construction']['volcano']['volumeKm3'])))
    base = nd.grey_opening(h, size=int(1000 / C) | 1)
    prom = h - base
    allpk = (h == nd.maximum_filter(h, size=int(600 / C) | 1)) & (prom > 30)
    pk = allpk & (h > 0)   # on land: under the sea a flow front's lobe stands up the same way
    sl = _slope_deg(h, C)
    lab_, k = nd.label(prom > 10)
    sizes = [prom[lab_ == i].max() for i in range(1, k + 1)] if k else []
    print(f'cones: {time.time() - t0:.0f} s, {con.flows} flows, {total} steps; postshield from {cfg["construction"]["postshield"]["startShare"]} of the supply, '
          f'{cfg["construction"]["postshield"]["eruptionKm3"]} km3 eruptions')
    print(f'  postshield erupted {sum(v["post"] for v in con.v) / 1e9:.0f} km3 of {sum(v["erupted"] for v in con.v) / 1e9:.0f}; '
          f'cones on land (peaks > 30 m above 1 km around): {int(pk.sum())} (with the sea floor {int(allpk.sum())}), height p50/max {np.median(prom[pk]) if pk.any() else 0:.0f}/{prom[pk].max() if pk.any() else 0:.0f} m; '
          f'steepest sides p90 {np.percentile(sl[prom > 10], 90) if (prom > 10).any() else 0:.0f} deg (real ~30)')
    M('cones', int(pk.sum())); M('cone_height_p50', np.median(prom[pk]) if pk.any() else 0); M('post_km3', sum(v['post'] for v in con.v) / 1e9)
    _fig('cones', [('shade', (h, C, fl.max(), h.max(), 'the shield and its cap')), ('img', (prom, 'standing above 1 km around (m)', 'magma'))])


# ---------------------------------------------------------------- the island's stage
def lab_stage(cfg):
    """Which stage of its life is each volcano in when the run ends? (Justin,
    2026-12-10: the south should be young as Mauna Kea and Haleakala are:
    tall, its building over, textured; not young as Mauna Loa, repaved
    every few thousand years.) Real: Mauna Loa ~90% of its surface under
    4 kyr; Mauna Kea (shield over ~250 kyr ago, last eruption 4.5 ka) mostly
    10-300 kyr; the postshield cap ~1% of a volcano's volume. Setup: the
    island's summits (world.summitsKm, on world.mapKm) built by construction alone on the lava grid, with flexure, the
    island's schedule (hotspot, volcano, postshield). Metrics: land, top,
    the share of the land by the age of its surface, per volcano its stage
    and what it erupted in the last 100 kyr."""
    total = int(os.environ.get('LAB_STEPS', 900))
    kyr = float(os.environ.get('LAB_RUN_KYR', 2400.0)) / total
    S = os.environ.get('LAB_SUMMITS')   # (or world.summitsKm=[[x,z],...] on the command line)
    summits = ([tuple(float(v) * 1000.0 for v in p.split(',')) for p in S.split(';')] if S
               else [(s_[0] * 1000.0, s_[1] * 1000.0) for s_ in cfg['world']['summitsKm']])
    shares = None if S else [s_[2] if len(s_) > 2 else 1.0 for s_ in cfg['world']['summitsKm']]
    cc = cfg['construction']
    C = float(os.environ.get('LAB_CELL', cc['flows']['gridMeters']))   # (LAB_CELL: a level coarser or finer than the lava's own grid, as a coarse lab or a fine bake level runs it)
    shape = (int(cfg['world']['mapKm'][1] * 1000 / C), int(cfg['world']['mapKm'][0] * 1000 / C))
    t0 = time.time()
    con = construct.Construction(cc, summits, total, shares, None if S else [s_[3] if len(s_) > 3 else None for s_ in cfg['world']['summitsKm']])
    b = con.floor(shape, C)
    z = np.zeros(shape)
    s, g, w, a, sa, uplift = (z.copy() for _ in range(6))
    last = np.full(shape, -1.0)
    stk = timeline.Stack(shape)
    edge = np.zeros(shape, bool)
    edge[:2] = edge[-2:] = True
    edge[:, :2] = edge[:, -2:] = True
    con.grids(shape, C, b, uplift)
    n100 = max(1, int(round(100.0 / kyr)))
    late = [0.0] * len(summits)
    for t in range(total):
        if t == total - n100:
            late = [v['erupted'] for v in con.v]
        add, sink = con.step(t, b, s, g, w, a, sa, stk, last, uplift, 0.0, edge, C)
        b -= sink
    h = b + s
    land = h > 0
    age = np.where(last >= 0, (total - last) * kyr, total * kyr)
    sh = [float((age[land] < v).mean()) for v in (4, 10, 30, 100, 300)]
    print(f'stage: {time.time() - t0:.0f} s, {total} steps of {kyr:.2f} kyr, {con.flows} flows; hotspot ends at {cc["hotspot"]["endShare"]}, '
          f'life {cc["volcano"]["lifeShare"]}, peak {cc["volcano"]["peakShare"]}, shape {cc["volcano"]["shape"]}, postshield from {cc["postshield"]["startShare"]}')
    print(f'  land {_km2(land, C):.0f} km2, top {h.max():.0f} m; surface age on land p25/50/75 {np.percentile(age[land], [25, 50, 75]).round(0)} kyr; '
          f'share under 4/10/30/100/300 kyr: ' + '/'.join(f'{v:.0%}' for v in sh))
    for i, v in enumerate(con.v):
        ag = total - v['birth']
        cum = np.asarray(con._cum)
        ps = int(np.searchsorted(cum, cc['postshield']['startShare'])) if cc['postshield'].get('enabled', True) else 10 ** 9
        since = (ag - ps) * kyr
        r = np.hypot(*np.meshgrid((np.arange(shape[1]) + 0.5) * C - v['x'], (np.arange(shape[0]) + 0.5) * C - v['z']))
        near = land & (r < 12000)
        print(f'  volcano {i}: born {v["birth"] * kyr:.0f} kyr into the run ({ag * kyr:.0f} kyr old), {v["erupted"] / 1e9:.0f} km3 ({v["post"] / 1e9:.0f} postshield); '
              + (f'postshield for {since:.0f} kyr' if since > 0 else f'shield ({-since:.0f} kyr to go)')
              + f'; last 100 kyr {(v["erupted"] - late[i]) / 1e9:.0f} km3; within 12 km: top {h[r < 12000].max():.0f} m, age p50 {np.median(age[near]) if near.any() else 0:.0f} kyr, under 10 kyr {float((age[near] < 10).mean()) if near.any() else 0:.0%}')
    M('land_km2', _km2(land, C)); M('top', h.max()); M('age_p50', np.median(age[land])); M('under10', sh[1]); M('under100', sh[3])
    np.savez_compressed('lab-stage.npz', height=h.astype(np.float32), age=age.astype(np.float32), cell=C)
    _fig('stage', [('shade', (h, C, -300, h.max(), 'built by construction alone')), ('img', (np.where(land, np.log10(np.maximum(age, 1.0)), np.nan), 'age of the surface (log10 kyr)', 'inferno_r'))], size=8)


# ---------------------------------------------------------------- the composed island, whole
def lab_isle(cfg):
    """A small composed island with every process on (2026-12-12; the multi-structure lab). The erosion
    lab's cones are all the same age and ready-made; here the volcanoes are BUILT in their order
    (`world.summitsKm` on `world.mapKm`, construction's schedule: hotspot.startShare / endShare, the
    volcano's pulse, postshield), while rain, rivers, the sea and the plate's flexure work on them,
    on one coarse level (LAB_CELL, 240 m; LAB_STEPS, 900 = the bake's 2.4 Myr). So: an old volcano
    cut and sinking under a young one's load, lava from the young one reaching the old one's valleys
    and bays, a saddle that is fed from both, a collapse followed by lava (flankCollapse with the
    volcanoes' own dikes). It is bake-heightmap's evolution alone (no drawing, no levels, no
    full-resolution steps after it): a lab, not a bake; the erosion recipe is given as settings.
    LAB_SNAP=N: snapshots. Metrics: land, top, each volcano's age and lava, the surface's age;
    writes lab-isle.npz (height, cell, age kyr, the ground's materials) for runaway.py, floors.py,
    tellapart.py, coastshape.py."""
    # (LAB_CELL: a whole multiple of construction.flows.gridMeters (120): 240, 480, or 120 itself. The lava runs on its own
    # 120 m grid under a coarser level (construct: u, detail); at 160 m it would run on 160 m cells, its flows too wide, the
    # island too tall: isle1 and neck1 did)
    cell = float(os.environ.get('LAB_CELL', 240))
    steps = int(os.environ.get('LAB_STEPS', 900))
    cfg['drawing'] = None
    cfg['evolution'] = [{'meters': cell, 'steps': steps}]
    # LAB_LEVELS='240:1050,120:300': coarse to fine as the bake does it (the state carried to the finer grid, the volcanoes'
    # clocks running through); the last level's cell is the lab's, the steps their sum. For 'does a pick made at 240 m
    # keep its character when the long bake refines it?' (Justin 12-16)
    if os.environ.get('LAB_LEVELS'):
        cfg['evolution'] = [{'meters': float(a_.split(':')[0]), 'steps': int(a_.split(':')[1])} for a_ in os.environ['LAB_LEVELS'].split(',')]
        cell, steps = cfg['evolution'][-1]['meters'], sum(l_['steps'] for l_ in cfg['evolution'])
    if 'frames' in cfg:
        cfg['frames'] = None
    if 'farLoad' in cfg and os.environ.get('LAB_FARLOAD') != '1':
        cfg['farLoad']['enabled'] = False
    cfg['construction']['enabled'] = True
    w = cfg['world']
    shape = (int(w['mapKm'][1] * 1000 / cell), int(w['mapKm'][0] * 1000 / cell))
    sfc = cfg['seafloor']
    target = np.full(shape, -float(sfc['maxDepthMeters']))
    e = np.ones(shape, bool)
    e[1:-1, 1:-1] = False
    edge = nd.distance_transform_edt(~e) * cell < sfc['edgeMeters']
    K = np.full(shape, cfg['erosionK'])
    rain = erode.rainfall(target, np.ones(shape, bool), cell, cfg)
    erode.HEADS_LOG = [] if (cfg.get('heads') or {}).get('enabled') else None
    erode.WALLS_LOG = [] if (cfg.get('walls') or {}).get('enabled') else None
    erode.COLLAPSE_LOG = [] if (cfg.get('flankCollapse') or {}).get('enabled') else None
    erode.FS_LOG = [] if erode.COLLAPSE_LOG is not None else None
    walls_new = bool((cfg.get('walls') or {}).get('enabled'))   # (`walls`' own log; else the older `heads.wallMetersPerKyr`'s: one list, two shapes)
    if not walls_new:
        erode.WALLS_LOG = [] if (cfg.get('heads') or {}).get('wallMetersPerKyr') else None
    erode.SLIDE_LOG = []
    erode.LAB_SNAP = int(os.environ.get('LAB_SNAP', 0))
    t0 = time.time()
    ev = erode.evolve(target, edge, edge, K, rain, np.zeros(shape), cell, cfg, log=(print if os.environ.get('LAB_LOG') == '1' else (lambda *a: None)))
    erode.LAB_SNAP = 0
    if erode.SLIDE_LOG:
        sl_ = np.array(erode.SLIDE_LOG, float)
        q_ = max(1, len(sl_) // 4)
        print(f'  slides: {sl_[:, 1].sum() / 1e9:.2f} km3 of loose ground off the slopes to the rivers and sea in the run; by quarter ' + ' / '.join(f'{sl_[i * q_:(i + 1) * q_ if i < 3 else None, 1].sum() / 1e9:.2f}' for i in range(4)) + f' km3; largest step {sl_[:, 1].max() / 1e6:.1f} million m3 (step {int(sl_[int(np.argmax(sl_[:, 1])), 0])})')
    if erode.SLIDE_LOG and len(erode.SLIDE_LOG[0]) > 2:
        print('  slides, the trace (step: soil-covered cells steeper than 0.4, their mean wetness m, cells past friction, cells deeper than they hold, cohesion m, soil m):')
        for c_ in erode.SLIDE_LOG[::max(1, len(erode.SLIDE_LOG) // 12)]:
            print(f'    {c_[0]:5d}: {c_[2]:6d} cells, m {c_[3]:.3f}, {c_[4]:6d} past friction, {c_[5]:6d} too deep, cohesion {c_[6]:.2f} m, soil {c_[7]:.2f} m')
    erode.SLIDE_LOG = None
    if erode.WALLS_LOG and walls_new:
        print(f"  walls: {np.mean([x[1] for x in erode.WALLS_LOG]):.0f} cells a step, {sum(x[2] for x in erode.WALLS_LOG) / 1e9:.2f} km3 shed")
    elif erode.WALLS_LOG:
        wl = np.array(erode.WALLS_LOG, float)
        print(f'  walls: {wl[:, 0].mean():.0f} seeping channel cells a step (max {wl[:, 0].max():.0f}), {wl[:, 1].mean():.0f} floor cells, {wl[:, 2].sum() * cell * cell / 1e9:.2f} km3 taken')
    erode.WALLS_LOG = None
    if erode.FS_LOG:
        fl = erode.FS_LOG
        print('  flank stability by check (step: FS min at (x, z) km, slope to the sea deg, rift there / rift max, km2 under 1):')
        for c in fl[::max(1, len(fl) // 27)]:
            print(f'    {c[0]:5d}: FS {c[1]:.2f} at ({c[2]:.0f}, {c[3]:.0f}), {c[5]:.0f} deg, rift {c[4]:.2f} / {c[7]:.2f}, {c[6]:.0f} km2')
        erode.FS_LOG = None
    if erode.COLLAPSE_LOG is not None:
        print('  flank failures in the run: ' + ('none (the flanks held)' if not erode.COLLAPSE_LOG else '; '.join(
            (f'step {c[0]}: slump, {c[2]:.0f} km2 down up to {-c[1]:.0f} m (FS {c[3]:.2f})' if c[1] < 0 else f'step {c[0]}: avalanche, {c[1]:.0f} km3 from {c[2]:.0f} km2 (FS {c[3]:.2f})') + (f' at ({c[4]:.0f}, {c[5]:.0f}) km' if len(c) > 5 else '') for c in erode.COLLAPSE_LOG)))
        erode.COLLAPSE_LOG = None
    if erode.HEADS_LOG:
        hl = np.array([r[1:] for r in erode.HEADS_LOG], float)
        print(f'  heads: {hl[:, 0].mean():.0f} a step, {hl[:, 1].sum():.0f} cells dropped, {hl[:, 2].sum() / 1e9:.2f} km3 taken')
    erode.HEADS_LOG = None
    h = ev['height']
    land = (h > 0) & ~edge
    kyr = float((cfg.get('infiltration') or {}).get('kyrPerStep', 2.67))
    age = np.asarray(ev['surfaceAge'], float) * kyr
    cc = cfg['construction']
    print(f'isle: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m ({steps * kyr:.0f} kyr), {ev.get("flows", 0)} flows; map {w["mapKm"][0]:.0f} x {w["mapKm"][1]:.0f} km, '
          f'hotspot {cc["hotspot"]["startShare"]}-{cc["hotspot"]["endShare"]}, life {cc["volcano"]["lifeShare"]}, {cc["volcano"]["volumeKm3"]} km3 a volcano, yield {cc["flows"]["yieldPa"]} Pa')
    if not land.any():
        print('  no land'); np.savez_compressed('lab-isle.npz', height=h.astype(np.float32), cell=cell); return
    sh = [float((age[land] < v).mean()) for v in (10, 100, 300, 1000)]
    print(f'  land {_km2(land, cell):.0f} km2, top {h.max():.0f} m; under 100 / 300 m {(h[land] < 100).mean():.0%} / {(h[land] < 300).mean():.0%}; '
          f'surface under 10 / 100 / 300 / 1000 kyr old: ' + ' / '.join(f'{v:.0%}' for v in sh))
    Zc, Xc = (np.mgrid[0:shape[0], 0:shape[1]] + 0.5) * cell
    inc = np.maximum(nd.gaussian_filter(h, 2000 / cell / 2) - h, 0) * land
    for i, v in enumerate(ev.get('volcanoes') or []):
        r = np.hypot(Xc - v['x'], Zc - v['z'])
        near = land & (r < 10000)
        print(f'  volcano {i} at ({v["x"] / 1e3:.0f}, {v["z"] / 1e3:.0f}) km: born at {v["birth"] * kyr:.0f} kyr ({(steps - v["birth"]) * kyr:.0f} kyr old), {v["erupted"] / 1e9:.0f} km3 ({v["post"] / 1e9:.0f} postshield); '
              + f'sunk {-float(np.asarray(ev["uplift"])[r < 10000].mean()):.0f} m; '
              + (f'within 10 km: top {h[r < 10000].max():.0f} m, surface age p50 {np.median(age[near]):.0f} kyr, valley depth mean {inc[near].mean():.0f} m, p99 {np.percentile(inc[near], 99):.0f} m' if near.any() else 'within 10 km: no land'))
    M('land_km2', _km2(land, cell)); M('top', h.max()); M('under300', float((h[land] < 300).mean())); M('age_p50', float(np.median(age[land])))
    extra = {}
    if ev.get('stack') is not None:
        for mat in ('peat', 'limestone', 'beachrock', 'eolianite'):
            if mat in timeline.MID:
                extra['mat_' + mat] = ev['stack'].total([timeline.MID[mat]]).astype(np.float32)
    for k_ in ('sand', 'lime', 'saprolite'):
        if ev.get(k_) is not None:
            extra[k_] = np.asarray(ev[k_]).astype(np.float32)
    np.savez_compressed('lab-isle.npz', height=h.astype(np.float32), cell=cell, age=age.astype(np.float32), soil=ev['soil'].astype(np.float32),
                        coarse=ev['coarse'].astype(np.float32), alluvium=ev['alluvium'].astype(np.float32), **extra)
    _fig('isle', [('shade', (h, cell, -300, h.max(), f'the composed island after {steps * kyr:.0f} kyr')),
                  ('img', (np.where(land, np.log10(np.maximum(age, 1.0)), np.nan), 'age of the surface (log10 kyr)', 'inferno_r'))], size=8)


# ---------------------------------------------------------------- the canvas, handed to the long model
def lab_canvas(cfg):
    """The long model on a ready-made island: the instant canvas (diag/canvas/canvas.py: pile, fabric, cones,
    calderas, collapse, the great valleys primed on the domes) is the starting ground, and rain, rivers, hillslopes
    and the sea work on it with no construction (as the erosion lab does on its cone; upliftStart 1). LAB_CANVAS: a
    canvas .npz (its `ground`: the canvas before its sinking; `core`: the weak summit rock and dike cores; `sink` m).
    The ground sinks the canvas's `sink` over the run (LAB_SINK overrides), so the coast the canvas left whole is the
    long model's to make. LAB_CELL (240), LAB_STEPS (300), LAB_SNAP. Writes lab-isle.npz (height, cell, the ground's
    materials: read by runaway.py, tellapart.py, floors.py, coastshape.py as the isle lab's) and lab-canvas-start.npz."""
    cell = float(os.environ.get('LAB_CELL', 240))
    steps = int(os.environ.get('LAB_STEPS', 300))
    z = np.load(os.environ['LAB_CANVAS'])
    g0, c0 = z['ground'].astype(float), float(z['cell'])
    core0 = z['core'].astype(float)
    f = cell / c0
    if abs(f - round(f)) < 1e-9 and f >= 1:
        k = int(round(f)); sh = (g0.shape[0] // k, g0.shape[1] // k)
        blk = lambda a: a[:sh[0] * k, :sh[1] * k].reshape(sh[0], k, sh[1], k).mean((1, 3))
        ground, core = blk(g0), blk(core0)
    else:
        ground, core = nd.zoom(g0, 1 / f, order=1), nd.zoom(core0, 1 / f, order=1)
    shape = ground.shape
    cfg['drawing'] = None
    cfg['construction']['enabled'] = False
    if 'volcanism' in cfg:
        cfg['volcanism']['enabled'] = False
    if os.environ.get('LAB_COLLAPSE') != '1':
        cfg['flankCollapse']['enabled'] = False            # (the canvas carries its own scar)
    if 'farLoad' in cfg and os.environ.get('LAB_FARLOAD') != '1':
        cfg['farLoad']['enabled'] = False
    cfg['upliftStart'] = 1.0
    cfg['evolution'] = [{'meters': cell, 'steps': steps}]
    if 'frames' in cfg:
        cfg['frames'] = None
    e = np.ones(shape, bool)
    e[1:-1, 1:-1] = False
    edge = nd.distance_transform_edt(~e) * cell < 1000
    K = np.full(shape, cfg['erosionK'])
    rain = erode.rainfall(ground, ground <= 0, cell, cfg)
    erode.LAB_DIKES = np.clip(core, 0, 1)
    if (cfg['geology'].get('alteration') or {}).get('enabled'):
        erode.LAB_ALTER = np.clip(core, 0, 1)
    erode.HEADS_LOG = [] if (cfg.get('heads') or {}).get('enabled') else None
    erode.WALLS_LOG = [] if (cfg.get('walls') or {}).get('enabled') else None
    erode.COLLAPSE_LOG = None
    sink = float(os.environ.get('LAB_SINK', float(z['sink']) if 'sink' in z else 0.0))
    erode.LAB_SINK = sink / steps
    erode.LAB_SNAP = int(os.environ.get('LAB_SNAP', 0))
    np.savez_compressed('lab-canvas-start.npz', height=(ground - sink).astype(np.float32), cell=cell)
    t0 = time.time()
    ev = erode.evolve(ground, edge, edge, K, rain, np.zeros(shape), cell, cfg, log=(print if os.environ.get('LAB_LOG') == '1' else (lambda *a: None)))
    erode.LAB_DIKES = None; erode.LAB_ALTER = None; erode.LAB_SINK = 0.0; erode.LAB_SNAP = 0
    if erode.HEADS_LOG:
        hl = np.array([r[1:] for r in erode.HEADS_LOG], float)
        print(f'  heads: {hl[:, 0].mean():.0f} a step, {hl[:, 1].sum():.0f} cells dropped, {hl[:, 2].sum() / 1e9:.2f} km3 taken')
    erode.HEADS_LOG = None
    h = ev['height']
    land = (h > 0) & ~edge
    kyr = float((cfg.get('infiltration') or {}).get('kyrPerStep', 2.67))
    start = ground - sink
    l0 = (start > 0) & ~edge
    took = np.maximum(start - h, 0) * l0
    inc = np.maximum(nd.gaussian_filter(h, 2000 / cell / 2) - h, 0) * land
    inc0 = np.maximum(nd.gaussian_filter(start, 2000 / cell / 2) - start, 0) * l0
    print(f'canvas: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m ({steps * kyr:.0f} kyr) on {os.path.basename(os.environ["LAB_CANVAS"])}, sunk {sink:.0f} m')
    print(f'  land {_km2(l0, cell):.0f} -> {_km2(land, cell):.0f} km2, top {start.max():.0f} -> {h.max():.0f} m; the long model took {took.sum() * cell * cell / 1e9:.0f} km3 '
          f'({took.sum() / max((start * l0).sum(), 1):.1%} of the canvas above the sea)')
    print(f'  valley depth (below the 2 km smoothing) mean {inc0[l0].mean():.0f} -> {inc[land].mean():.0f} m, p99 {np.percentile(inc0[l0], 99):.0f} -> {np.percentile(inc[land], 99):.0f} m')
    M('land_km2', _km2(land, cell)); M('top', h.max()); M('took_km3', took.sum() * cell * cell / 1e9); M('valley_depth_p99_m', np.percentile(inc[land], 99))
    extra = {}
    for k_ in ('sand', 'lime', 'saprolite'):
        if ev.get(k_) is not None:
            extra[k_] = np.asarray(ev[k_]).astype(np.float32)
    np.savez_compressed('lab-isle.npz', height=h.astype(np.float32), cell=cell, soil=ev['soil'].astype(np.float32),
                        coarse=ev['coarse'].astype(np.float32), alluvium=ev['alluvium'].astype(np.float32), **extra)
    import shutil; shutil.copyfile('lab-isle.npz', 'lab-canvas.npz')      # (compose.py reads lab-LAB.npz)
    _fig('canvas', [('shade', (start, cell, -300, start.max(), 'the canvas (sunk)')),
                    ('shade', (h, cell, -300, start.max(), f'after {steps * kyr:.0f} kyr of the long model'))], size=8)


# ---------------------------------------------------------------- lava deltas
def lab_lavadelta(cfg):
    """The slope break at the shoreline and lava deltas (construct._flow's
    seaFactor: under water lava quenches to pillows and hyaloclastite and
    piles steeper). Real: Hawaiian shields stand 3-6 deg above the sea and
    10-20 deg below it (the break at the old shorelines: Moore & Clague);
    Kilauea's deltas build benches of steep breccia. Setup: one volcano
    rising from a 2000 m floor through the sea. Metrics: slope above
    (0-500 m) and below (-500-0 m) the sea, the break's ratio."""
    total = int(os.environ.get('LAB_STEPS', 300))
    n = int(os.environ.get('LAB_CELLS', 700))
    cfg['construction']['baseDepthMeters'] = float(os.environ.get('LAB_FLOOR', 2000))
    C = cfg['construction']['flows']['gridMeters']
    c0 = n // 2 * C
    cfg['construction']['hotspot'].update(startShare=0.0, endShare=0.0)
    t0 = time.time()
    h, fl, con, sunk, C = _build(cfg, [(c0, c0)], total, n, lava_km3=float(os.environ.get('LAB_KM3', cfg['construction']['volcano']['volumeKm3'] / 2)))
    sl = _slope_deg(h, C)
    above = (h > 0) & (h < 500)
    below = (h > -500) & (h < 0)
    a, b_ = (np.median(sl[above]) if above.any() else 0), (np.median(sl[below]) if below.any() else 0)
    print(f'lavadelta: {time.time() - t0:.0f} s, {con.flows} flows; floor -{cfg["construction"]["baseDepthMeters"]:.0f} m, seaFactor {cfg["construction"]["flows"]["seaFactor"]}; top {h.max():.0f} m')
    print(f'  slope p50 above the sea (0-500 m) {a:.1f} deg, below (-500-0 m) {b_:.1f} deg: break ratio {b_ / max(a, 1e-9):.1f} (real ~3)')
    M('slope_above_deg', a); M('slope_below_deg', b_); M('break_ratio', b_ / max(a, 1e-9)); M('top_m', h.max())
    plt = plt_()
    fig, ax = plt.subplots(1, 2, figsize=(13, 5))
    _shade(ax[0], h, C, fl.max(), h.max(), 'the shield through the sea')
    xs = (np.arange(n) * C - c0) / 1e3
    ax[1].plot(xs, h[n // 2], 'k'); ax[1].axhline(0, color='b'); ax[1].set_title('section (km)')
    fig.tight_layout(); fig.savefig('lab-lavadelta.png', dpi=60)


# ---------------------------------------------------------------- plateau
def lab_plateau(cfg):
    """Highlands: where flat high ground comes from on a built volcano
    (broad shield summits, ponded flows, the postshield cap, old caldera
    floors; then erosion). Real: the Alaka'i plateau on Kaua'i (~1200 m,
    flat, boggy), Waimea's plateau, the Kohala summit. Setup: one volcano
    through its life with postshield on, construction alone. Metrics: area
    above 1000 m with slope < 5 deg, its share of the ground above 1000 m,
    the cap's edge (steep rim: the full10 'mesa' defect)."""
    total = int(os.environ.get('LAB_STEPS', 300))
    n = int(os.environ.get('LAB_CELLS', 700))
    C = cfg['construction']['flows']['gridMeters']
    c0 = n // 2 * C
    cfg['construction']['hotspot'].update(startShare=0.0, endShare=0.0)
    t0 = time.time()
    h, fl, con, sunk, C = _build(cfg, [(c0, c0)], total, n, post=True, lava_km3=float(os.environ.get('LAB_KM3', cfg['construction']['volcano']['volumeKm3'])))
    h = h - fl.max() + 0.0 if os.environ.get('LAB_RELATIVE') else h
    sl = _slope_deg(h, C)
    hi = h > 1000
    flat = hi & (sl < 5)
    rim = hi & (sl > 25)
    print(f'plateau: {time.time() - t0:.0f} s, {con.flows} flows; top {h.max():.0f} m')
    print(f'  above 1000 m {_km2(hi, C):.0f} km2, of it flat (< 5 deg) {_km2(flat, C):.0f} km2 ({flat.sum() / max(hi.sum(), 1):.0%}); '
          f'rim steeper than 25 deg {_km2(rim, C):.1f} km2')
    M('high_km2', _km2(hi, C)); M('flat_high_km2', _km2(flat, C)); M('flat_share', flat.sum() / max(hi.sum(), 1)); M('steep_rim_km2', _km2(rim, C))
    _fig('plateau', [('shade', (h, C, 0, h.max(), 'the built shield')), ('img', (np.where(hi, sl, np.nan), 'slope above 1000 m (deg)', 'viridis'))])


# ---------------------------------------------------------------- geology
def lab_geology(cfg):
    """The rock's structure (geology.py: beds and flows with clinker, dikes,
    joints): the hardness contrasts the landforms work on, and whether they
    are irregular, not periodic (principle 1). Real: a lava pile is flows
    2-10 m thick, a hard core between rubbly clinker; the Ko'olau dike
    complex has hundreds of dikes per km. Seconds: a vertical section and a
    plan of the joints and dikes. Metrics: hardness p10/p50/p90 in the
    section, flow thickness, clinker share, joint spacing and the strongest
    repeat in it (autocorrelation away from 0: 0 is irregular), dike share."""
    geo = cfg['geology']
    t0 = time.time()
    # section: x along 2 km, b from -300 to 700 m, at 1 m
    xs = np.arange(0, 2000.0, 2.0)
    bs = np.arange(-300.0, 700.0, 1.0)
    B, Xs = np.meshgrid(bs, xs, indexing='ij')
    hard = geology.strata(B, Xs, np.zeros_like(B), geo)
    col = hard[:, 500]
    # flow and clinker: runs of the column's hardness above / below its median
    soft = col < np.percentile(col, 30)
    runs = np.diff(np.nonzero(np.diff(soft.astype(int)))[0])
    # plan: joints and dikes on 4 km at 2 m
    p = np.arange(0, 4000.0, 2.0)
    PZ, PX = np.meshgrid(p, p, indexing='ij')
    jw, blk = geology.joints(PX, PZ, geo)
    dk = geology.dikes(PX, PZ, geo)
    row = jw[1000] > 0.5
    edges = np.nonzero(np.diff(row.astype(int)) == 1)[0]
    sp = np.diff(edges) * 2.0
    ac = np.correlate(jw[1000] - jw[1000].mean(), jw[1000] - jw[1000].mean(), 'full')[len(p) - 1:]
    ac = ac / max(ac[0], 1e-12)
    rep = float(ac[int(len(ac) * 0.02):int(len(ac) * 0.5)].max())
    print(f'geology: {time.time() - t0:.1f} s; bedMeters {geo["bedMeters"]}, flowMeters {geo["flowMeters"]}, clinker {geo["clinkerMeters"]} m, '
          f'joints {geo["jointSpacing"]}, dikes {geo["dikeSpacing"]}')
    print(f'  section hardness p10/p50/p90 {np.percentile(hard, 10):.2f}/{np.percentile(hard, 50):.2f}/{np.percentile(hard, 90):.2f}; '
          f'hard/soft runs in a column p50 {np.median(runs) if len(runs) else 0:.1f} m (flows: 2-10 m)')
    print(f'  joints: open on {np.mean(jw > 0.5):.1%} of the plan, spacing along a line p50/p90 {np.median(sp) if len(sp) else 0:.0f}/{np.percentile(sp, 90) if len(sp) else 0:.0f} m; '
          f'strongest repeat {rep:.2f} (0 irregular, 1 periodic); dikes on {np.mean(dk > 0.5):.1%} of the plan')
    M('hard_p10', np.percentile(hard, 10)); M('hard_p90', np.percentile(hard, 90)); M('run_p50_m', np.median(runs) if len(runs) else 0)
    M('joint_spacing_p50_m', np.median(sp) if len(sp) else 0); M('joint_repeat', rep); M('dike_share', np.mean(dk > 0.5))
    _fig('geology', [('img', (hard[::-1], 'section: hardness (2 km x 1 km)', 'gray')), ('img', (np.maximum(jw, np.where(dk > 0.5, 2.0, 0)), 'plan: joints (1) and dikes (2), 4 km', 'magma'))])


# ---------------------------------------------------------------- fog
def lab_fog(cfg):
    """The cloud belt (ecology.fog: the trade-wind deck between base and top
    intercepted by the ground, depositPerKm, the lee clearing) and the drip
    it gives (dripMm). Real: Anaga and Garajonay comb 300-900 mm a year out
    of a cloud sea at 600-1500 m; Hawai'i's belt 600-2500 m on windward
    slopes. Fog drip feeds the plants in the ecology; it doesn't yet reach
    the groundwater or the weathering (BROWSER-HANDOFF open item). Setup: a
    tall cone. Metrics: the belt's heights by side, interception, the drip
    against the rain in the belt."""
    import ecology
    eco = json.load(open(os.path.join(os.path.dirname(HERE), 'ecology.json')))
    cell = 90.0
    R, top = 14000.0, 3000.0
    n = int((2 * R + 8000) / cell)
    Y, X = np.mgrid[0:n, 0:n] * cell
    c0 = n // 2 * cell
    r = np.hypot(Y - c0, X - c0)
    h = np.where(r < R, top * (1 - r / R) ** 1.2, -(r - R) * 0.15)
    sea = h <= 0
    t0 = time.time()
    wind = erode.wind_vector(cfg)
    fg = ecology.fog(h, sea, cell, wind, eco['climate']['fog'])
    import groundwater
    rain = groundwater.climate(h, erode.rainfall(h, sea, cell, cfg), eco['climate'])[0]   # mm a year
    vy, vx = wind
    up = ((Y - c0) * vy + (X - c0) * vx) < 0
    print(f'fog: {time.time() - t0:.1f} s; deck {eco["climate"]["fog"]["base"]}-{eco["climate"]["fog"]["top"]} m, drip {eco["climate"]["fog"]["dripMm"]} mm at full')
    for side, m in (('windward', up), ('lee', ~up)):
        z = ~sea & m & (fg > 0.3)
        if z.any():
            print(f'  {side}: belt (fog > 0.3) {np.percentile(h[z], 10):.0f}-{np.percentile(h[z], 90):.0f} m, fog p50 {np.median(fg[z]):.2f}; '
                  f'rain in it p50 {np.median(rain[z]):.0f} mm, drip {np.median(fg[z]) * eco["climate"]["fog"]["dripMm"]:.0f} mm ({np.median(fg[z]) * eco["climate"]["fog"]["dripMm"] / max(np.median(rain[z]), 1e-9):.0%} of it)')
            M(f'{side}_belt_lo_m', np.percentile(h[z], 10)); M(f'{side}_belt_hi_m', np.percentile(h[z], 90)); M(f'{side}_fog_p50', np.median(fg[z]))
            M(f'{side}_drip_share', np.median(fg[z]) * eco['climate']['fog']['dripMm'] / max(np.median(rain[z]), 1e-9))
        else:
            print(f'  {side}: no belt')
            M(f'{side}_belt_lo_m', None)
    _fig('fog', [('img', (np.where(sea, np.nan, fg), 'fog interception 0..1', 'Blues'))])


# ---------------------------------------------------------------- lakes
def lab_lakes(cfg):
    """Lakes by water balance (bake-heightmap settle_lakes with
    `lakeBalance`: a hollow fills only as far as its catchment's surplus
    against the lake's evaporation; too shallow: marsh). Real: in a wet
    climate closed hollows fill to spill (Lake Waiau holds water above
    3900 m on frozen ground; Sete Cidades fills its caldera), in a dry one
    they hold playas or nothing. Seconds: a slope with hollows of several
    sizes (0.2-2 km across, 5-60 m deep), under the default rain and a dry
    one (LAB_RAIN scales the base rain). Metrics: lakes and marshes found,
    their area and depth against the hollows', water above the rim (must be
    none)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location('bakehm', os.path.join(os.path.dirname(HERE), 'bake-heightmap.py'))
    bh = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bh)
    cell = 30.0
    n = int(12000 / cell)
    Y, X = np.mgrid[0:n, 0:n] * cell
    h = 50.0 + 0.04 * X + 5.0 * erode.noise((n, n), cell, 3000.0, 2 * cell, 0.6)   # a slope rising inland (west to east)
    hollows = [(3000, 3000, 200, 8), (3000, 7000, 500, 20), (8000, 3000, 900, 40), (8000, 8000, 1200, 60), (5500, 10000, 350, 5)]
    for cy, cx, rad, dep in hollows:
        rr = np.hypot(Y - cy, X - cx)
        h = np.where(rr < rad, np.minimum(h, h[int(cy / cell), int(cx / cell)] - dep * (1 - (rr / rad) ** 2)), h)
    sea = np.zeros_like(h, bool)
    sea[:, :2] = True
    h[:, :2] = -5.0
    t0 = time.time()
    import io, contextlib
    buf = io.StringIO()
    res = {}
    import groundwater
    clim = groundwater.climate
    for nm, scale in (('default', 1.0), ('dry', float(os.environ.get('LAB_DRY', 0.2)))):
        # the lake balance's rain comes from the ecology's climate (mm a year): scaled there
        groundwater.climate = lambda *a, _s=scale, **k: (lambda P, pet: (P * _s, pet))(*clim(*a, **k))
        with contextlib.redirect_stdout(buf):
            labs_, lv = bh.settle_lakes(h, sea, cell, cfg)
        groundwater.climate = clim
        k = labs_.max()
        areas = [_km2(labs_ == i, cell) for i in range(1, k + 1)]
        depths = [float((lv[i] - h)[labs_ == i].max()) for i in range(1, k + 1)]
        res[nm] = (k, areas, depths, buf.getvalue().count('marsh'))
        print(f'  {nm} rain (x{scale}): {k} lakes of {len(hollows)} hollows, area {sum(areas):.2f} km2, depths {np.round(depths, 0).tolist()} m; '
              f'marsh {res[nm][3]}')
        buf.truncate(0); buf.seek(0)
        M(f'{nm}_lakes', k); M(f'{nm}_lake_km2', sum(areas)); M(f'{nm}_marsh', res[nm][3])
    print(f'lakes: {time.time() - t0:.1f} s; {len(hollows)} hollows 0.2-1.2 km in radius, 5-60 m deep, on a slope')


# ---------------------------------------------------------------- channels
def lab_channels(cfg):
    """Channel heads by slope and area (`channelMinAreaKm2`, or area x
    slope^`channelSlopeExponent` past it at `channelHeadSlope`) and the
    rivers in their valleys. Real: channel heads need less area on steeper
    ground (Montgomery & Dietrich 1988: A ~ S^-2); every major valley
    carries a stream. Setup: the erosion cone. Metrics: head drainage area by
    slope band (should fall as slope rises), the share of valleys (ground
    over 30 m below its 1 km surroundings) with a river within 120 m."""
    cell = float(os.environ.get('LAB_CELL', 90))
    steps = int(os.environ.get('LAB_STEPS', 150))
    t0 = time.time()
    ev, h0, r, n, c0 = _cone(cfg, 10000.0, 2000.0, cell, steps)
    H, sea, land = _land_sea(ev)
    net, _ = erode.rivers(H, sea, np.zeros_like(sea), ev['rain'], cell, cfg['riverMinDrainageKm2'] * 1e6 / 10, cfg['routeRho8'], cfg['riverStubMeters'])
    sl = np.tan(np.radians(_slope_deg(H, cell)))
    heads = [(sl[c[0][0], c[0][1]], a[0]) for c, a in net if len(c)]
    print(f'channels: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m; {len(net)} channels (threshold {cfg["riverMinDrainageKm2"] / 10} km2)')
    for lo_, hi_ in ((0, 0.1), (0.1, 0.25), (0.25, 0.5), (0.5, 9)):
        a_ = [a for s_, a in heads if lo_ <= s_ < hi_]
        if a_:
            print(f'    head slope {lo_:.2f}-{hi_:.2f}: {len(a_)} heads, area p50 {np.median(a_) / 1e6:.2f} km2')
            M(f'head_area_s{lo_:.2f}_km2', np.median(a_) / 1e6)
    riv = np.zeros_like(sea)
    for c, a in net:
        riv[c[:, 0], c[:, 1]] = True
    valley = land & (H < erode.lowpass(H, cell, 1000.0) - 30)
    near = nd.binary_dilation(riv, iterations=max(1, int(120 / cell)))
    vl, k = nd.label(valley)
    big = [i for i in range(1, k + 1) if (vl == i).sum() * cell * cell > 0.2e6]
    carried = [i for i in big if (near & (vl == i)).any()]
    print(f'  valleys (> 30 m deep, > 0.2 km2): {len(big)}, with a river: {len(carried)} ({len(carried) / max(len(big), 1):.0%})')
    M('valleys', len(big)); M('valleys_with_river', len(carried) / max(len(big), 1))


# ---------------------------------------------------------------- budget
def lab_budget(cfg):
    """The mass budget per stage (erode.TRACE): what each process takes
    off the ground and puts back over the run. Movers (creep, talus,
    wind, slides) should give back what they take (net 0 but for what
    leaves to the sea); sources and sinks should be the ones that are
    (uplift, weathering in place, the sea's losses). A leak is a mover with
    a net. Setup: the erosion cone. Metrics: per stage lowered, raised and
    net (Mm3); the whole domain's change."""
    cell = float(os.environ.get('LAB_CELL', 120))
    steps = int(os.environ.get('LAB_STEPS', 100))
    t0 = time.time()
    ev, h0, r, n, c0 = _cone(cfg, 10000.0, 2000.0, cell, steps)
    print(f'budget: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m (Mm3 over the run; net = raised - lowered)')
    tot = 0.0
    for st, d in ev.get('trace', {}).items():
        lo, ra = _mm3(d['lower'], cell), _mm3(d['raise'], cell)
        if lo or ra:
            print(f'    {st:24s} lowered {lo:9.2f}  raised {ra:9.2f}  net {ra - lo:+9.2f}')
            M(f'net_{st.replace(" ", "_")}', ra - lo)
            tot += ra - lo
    dom = _mm3(ev['height'] - h0, cell)
    print(f'  sum of stage nets {tot:+.2f}; the domain changed {dom:+.2f} (the difference: between the trace\'s first stage and the start)')
    M('domain_mm3', dom)


# ---------------------------------------------------------------- sweeps
def lab_sweeps(cfg):
    """Directional bias per stage (HANDOFF tech debt 7: raster-order sweeps
    in the spread under water, the bed's diffusion and the cliff's retreat):
    on a round cone, each stage's work by azimuth and its 4- and 8-fold
    harmonics against the other orders (what irregularity gives). The wind
    and rain make orders 1-2; the grid shows at 4 and 8. Setup: the erosion
    cone. Metrics: per stage, 4-fold and 8-fold over noise."""
    cell = float(os.environ.get('LAB_CELL', 90))
    steps = int(os.environ.get('LAB_STEPS', 120))
    t0 = time.time()
    ev, h0, r, n, c0 = _cone(cfg, 9000.0, 1500.0, cell, steps)
    print(f'sweeps: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m; per stage work by azimuth: 4-fold, 8-fold / noise (>> 1: the grid)')
    worst = 0.0
    for st, d in ev.get('trace', {}).items():
        f = d['lower'] + d['raise']
        if f.sum() <= 0:
            continue
        _, amp, noise = harmonics(f, n // 2, n // 2, c0 - 2 * cell, cell)
        q4, q8 = amp[4] / max(noise, 1e-9), amp[8] / max(noise, 1e-9)
        worst = max(worst, q4, q8)
        print(f'    {st:24s} 4-fold {amp[4]:.3f} ({q4:4.1f}x), 8-fold {amp[8]:.3f} ({q8:4.1f}x), noise {noise:.3f}')
        M(f'q4_{st.replace(" ", "_")}', q4); M(f'q8_{st.replace(" ", "_")}', q8)
    M('worst_grid_ratio', worst)


# ================================================================ the stub labs, batch 3 (2026-12-07)

# ---------------------------------------------------------------- riparian
def lab_riparian(cfg):
    """Riverside wetness: the ecology's groundwater term (water within the
    roots' reach: `water.groundwaterMeters`) from the height above the
    nearest drainage (HAND, a stand-in: ISLAND step 5's rule to retire) or
    from the water table (groundwater.py) when the bake has one. Real: the
    wet band along a stream is wide on a floodplain over a shallow table and
    narrow in a gorge; on high permeable basalt the table is hundreds of m
    down and only the streambed is wet (Hawai'i's losing streams). Setup:
    the groundwater lab's cone, its rivers and table. Metrics: the wet land
    (groundwater term > 0.5) by each, its width beside the streams, and how
    much they agree."""
    import groundwater, ecology
    cell = float(os.environ.get('LAB_CELL', 90))
    steps = int(os.environ.get('LAB_STEPS', 100))
    t0 = time.time()
    ev, h0, r, n, c0 = _cone(cfg, 12000.0, 2000.0, cell, steps)
    H, sea, land = _land_sea(ev)
    gw = cfg['groundwater']
    eco = json.load(open(os.path.join(os.path.dirname(HERE), 'ecology.json')))
    net, _ = erode.rivers(H, sea, np.zeros_like(sea), ev['rain'], cell, cfg['riverMinDrainageKm2'] * 1e6, cfg['routeRho8'], cfg['riverStubMeters'])
    riv = np.zeros_like(sea)
    for cells, area in net:
        riv[cells[:, 0], cells[:, 1]] = True
    held = sea | (riv if gw.get('riversHeld', False) else False)
    gy, gx = np.gradient(H, cell)
    P, pet = groundwater.climate(H, ev['rain'], eco['climate'])
    R_, _ = groundwater.recharge(P, pet, ev['soil'], np.hypot(gx, gy), gw)
    R_ = np.where(held, 0.0, R_)
    T = groundwater.transmissivity(ev['soil'], ev['coarse'], ev['saprolite'], ev['hard'], gw, ev['alluvium'], np.zeros_like(H))
    Hw, seep = groundwater.solve(H, T, R_, held, np.where(sea, 0.0, H), cell, gw['iterations'], log=lambda *a: None)
    table = np.where(sea, 0.0, np.maximum(H - Hw, 0))
    area, twi, hand = ecology.drainage(H, sea, np.zeros_like(sea), cell, eco['water'])
    g0, g1 = eco['water']['groundwaterMeters']
    wet_hand = land & (1 - ecology.smoothstep(g0, g1, hand) > 0.5)
    wet_tab = land & (1 - ecology.smoothstep(g0, g1, table) > 0.5)
    dr = nd.distance_transform_edt(~riv) * cell
    print(f'riparian: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m; groundwaterMeters {g0}-{g1}')
    for nm, w in (('HAND', wet_hand), ('table', wet_tab)):
        near = w & (dr < 1000)
        print(f'  by {nm:5s}: wet {w.sum() / land.sum():.1%} of the land; beside streams (within 1 km) width p50/p90 '
              f'{np.percentile(dr[near], 50) if near.any() else 0:.0f}/{np.percentile(dr[near], 90) if near.any() else 0:.0f} m from the channel; '
              f'away from streams (> 1 km) {np.mean(w[land & (dr >= 1000)]):.1%}')
        M(f'{nm}_wet_share', w.sum() / land.sum()); M(f'{nm}_width_p90_m', np.percentile(dr[near], 90) if near.any() else 0)
    agree = (wet_hand == wet_tab)[land].mean()
    print(f'  agree on {agree:.0%} of the land; HAND wet but table dry {np.mean((wet_hand & ~wet_tab)[land]):.1%}, the reverse {np.mean((wet_tab & ~wet_hand)[land]):.1%}')
    M('agree', agree)
    _fig('riparian', [('img', (np.where(land, wet_hand + 2 * wet_tab, np.nan), 'wet by HAND (1), table (2), both (3)', 'viridis'))])


# ---------------------------------------------------------------- shoaling
def lab_shoaling(cfg):
    """Wave breaking (erode.broken_exposure, `seafloor.breakDepthMeters`): the
    waves break on water shallower than breakDepthMeters (a reef crest, a
    shallow platform), so the coast behind is calm. The open problem: on
    the old sea curve, breaking at 2 m took the windward cliffs from 65 to
    0% (the surf-zone fade and the bed's foot-depth rule spend the waves on
    the platform twice); with the ice-age record they keep 58%. One
    shoaling model should give both. Setup: the coast lab's cone and bay,
    with breaking at LAB_BREAK m (default 2) and without. Metrics: the
    windward cliff share and shore rise, the bay's calm shore, both ways."""
    import copy
    cell = float(os.environ.get('LAB_CELL', 60))
    steps = int(os.environ.get('LAB_STEPS', 150))
    brk = float(os.environ.get('LAB_BREAK', 2))
    t0 = time.time()
    for nm, bd in (('off', 0.0), (f'at {brk:g} m', brk)):
        c = copy.deepcopy(cfg)
        c['seafloor']['breakDepthMeters'] = bd
        if bd:
            os.environ.pop('LAB_EVCACHE', None)
        ev, h0, r, n, c0, bay, windz = _bay_cone(c, cell, steps)
        H, sea, land = _land_sea(ev)
        shore = land & nd.binary_dilation(sea)
        sl = _slope_deg(H, cell)
        relief = nd.maximum_filter(np.where(land, H, -1e9), size=int(300 / cell) | 1) - np.maximum(H, 0)
        ws = shore & windz
        raw = erode.broken_exposure(sea, -H, cell, c, c['seafloor'], raw_only=True)
        bs = shore & bay
        calm = np.mean(nd.maximum_filter(np.where(sea, raw, 0), 5)[bs] < 0.12) if bs.any() else 0
        k = 'off' if not bd else 'on'
        print(f'  breaking {nm}: windward cliff {(sl[ws] > 30).mean():.0%}, rise p50/p90 {np.percentile(relief[ws], 50):.0f}/{np.percentile(relief[ws], 90):.0f} m; '
              f'bay shore calm {calm:.0%}')
        M(f'{k}_cliff_share', (sl[ws] > 30).mean()); M(f'{k}_rise_p50_m', np.percentile(relief[ws], 50)); M(f'{k}_bay_calm', calm)
    print(f'shoaling: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m (both runs)')


# ---------------------------------------------------------------- provenance
def lab_provenance(cfg):
    """Loose material by kind (ISLAND step 0's remainder): what the model
    tells apart today is loose (fines), coarse (blocks and gravel), sand,
    alluvium (deposited fines), saprolite, the carbonate share of the sand
    (timeline.provenance) and the stack's laid layers; colluvium, slide
    debris, lake fill and fan gravel are not their own (boulder beaches,
    storm ridges and fans need them). Setup: the coast lab's cone and bay.
    Metrics: how much of the loose cover each kind holds, by setting
    (slopes, valley floors, the coast)."""
    cell = float(os.environ.get('LAB_CELL', 60))
    steps = int(os.environ.get('LAB_STEPS', 150))
    t0 = time.time()
    ev, h0, r, n, c0, bay, windz = _bay_cone(cfg, cell, steps)
    H, sea, land = _land_sea(ev)
    sl = _slope_deg(H, cell)
    shore = land & (nd.distance_transform_edt(~sea) * cell < 300)
    floor = land & ~shore & (sl < 3)
    slope = land & ~shore & (sl >= 10)
    soil = ev['soil']
    kinds = {'coarse': ev['coarse'], 'sand': ev['sand'], 'alluvium': ev.get('alluvium', np.zeros_like(H)),
             'other fines': np.maximum(soil - ev['coarse'] - ev['sand'] - ev.get('alluvium', 0), 0)}
    print(f'provenance: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m; loose kinds the model keeps: {", ".join(kinds)} '
          f'(+ saprolite, carbonate share, stack layers); missing: colluvium, slide debris, lake fill, fan gravel')
    for nm, m in (('slopes > 10 deg', slope), ('valley floors < 3 deg', floor), ('the coast (300 m)', shore)):
        tot = max(soil[m].sum(), 1e-9)
        print(f'  {nm:22s} loose p50 {np.median(soil[m]):.2f} m: ' + ', '.join(f'{k} {v[m].sum() / tot:.0%}' for k, v in kinds.items()))
        for k, v in kinds.items():
            M(f'{nm.split()[0]}_{k.replace(" ", "_")}_share', v[m].sum() / tot)


# ---------------------------------------------------------------- conduits
def lab_conduits(cfg):
    """Stream caves (conduits.py): where a stream runs off ground that
    does not dissolve onto limestone, it sinks (a ponor) and runs on
    underground toward the sea, a conduit along the water table's gradient.
    Real: Harrison's Cave (Barbados), Mangaia's stream caves at the contact,
    the Yucatan's conduits. Seconds, 2D: a cone with a ring of limestone
    (LAB_LIME m thick from 0.6 of the radius), its drainage, conduits.conduits.
    Metrics: conduits found, length, depth below the ground, sinuosity, and
    the share of segments along the grid's 8 directions (isotropic 22%)."""
    import conduits as cmod
    cell = 30.0
    R, top = 6000.0, 400.0
    n = int((2 * R + 3000) / cell)
    Y, X = np.mgrid[0:n, 0:n] * cell
    c0 = n // 2 * cell
    r = np.hypot(Y - c0, X - c0)
    E = np.where(r < R, top * (1 - r / R) ** 1.1, -(r - R) * 0.1) + 8.0 * erode.noise((n, n), cell, 1500.0, 2 * cell, 0.6)
    sea = E <= 0
    sol = np.where((r > 0.6 * R) & ~sea, float(os.environ.get('LAB_LIME', 40)), 0.0)
    fill, order = hydro.route(E, sea)
    r8, _ = hydro.receivers_rho8(fill, sea, erode.rho8_field(E.shape, cell))
    a8 = hydro.accumulate(order, r8, np.full(E.size, cell * cell / 1e6))
    t0 = time.time()
    lines = []
    out = cmod.conduits(E, sea, sol, r8, a8, cell, cfg['conduits'], log=lambda m: lines.append(m))
    print(f'conduits: {time.time() - t0:.1f} s; cone {top:.0f} m, limestone {os.environ.get("LAB_LIME", 40)} m from 0.6 R; ' + ' '.join(lines))
    if not out:
        print('  no conduits'); M('conduits', 0); return
    L_, sin_, ang, dep = [], [], [], []
    for tb in out:
        tb = np.asarray(tb)
        dx, dz = np.diff(tb[:, 0]), np.diff(tb[:, 2])
        seg = np.hypot(dx, dz)
        L_.append(seg.sum())
        sin_.append(seg.sum() / max(np.hypot(tb[-1, 0] - tb[0, 0], tb[-1, 2] - tb[0, 2]), 1e-9))
        ang.append(np.degrees(np.arctan2(dz, dx)) % 45)
        g = nd.map_coordinates(E, [tb[:, 2] / cell, tb[:, 0] / cell], order=1)
        dep.append(np.median(g - tb[:, 1]))
    ang = np.concatenate(ang)
    near8 = np.mean(np.minimum(ang, 45 - ang) < 5)
    print(f'  {len(out)} conduits, length p50 {np.median(L_):.0f} m, sinuosity p50 {np.median(sin_):.2f}, depth p50 {np.median(dep):.0f} m; '
          f'segments within 5 deg of the grid directions {near8:.0%} (isotropic 22%)')
    M('conduits', len(out)); M('length_p50_m', np.median(L_)); M('sinuosity_p50', np.median(sin_)); M('grid_aligned_share', near8)
    plt = plt_()
    fig, ax = plt.subplots(1, 1, figsize=(7, 7))
    _shade(ax, E, cell, -100, top, 'conduits (red) under the limestone ring')
    for tb in out:
        tb = np.asarray(tb)
        ax.plot(tb[:, 0] / cell, tb[:, 2] / cell, 'r', lw=1)
    fig.tight_layout(); fig.savefig('lab-conduits.png', dpi=60)


# ---------------------------------------------------------------- checks (on a bake)
def lab_checks(cfg):
    """The audit's measures for check.py (ISLAND.md 'Measures to add'), run on a
    bake's outputs (LAB_BAKE, default tools/island/out) at 60 m, so they can be
    tried and tuned here before they go into check.py as gates. Measures:
    every major valley carries a river (rivers.json); valleys crossed per
    contour band; coarse share on the shore by side (windward/lee, north/
    middle/south thirds); lakes' depth and the slope of the ground around them;
    near-planar 1 km windows on steep ground (a sign of smoothed or uplifted
    planes, not carved ground). Not yet: the 3D measures (bare share by slope
    band 3D vs 2D, mesh minus 2D height by soil depth) need the mesh."""
    bake = os.environ.get('LAB_BAKE', os.path.join(os.path.dirname(HERE), 'out'))
    meta = json.load(open(os.path.join(bake, 'island.meta.json')))
    step = meta['metersPerSample']
    t0 = time.time()
    z = np.load(os.path.join(bake, 'volume.npz'))
    f = max(1, int(round(60 / step)))
    cell = step * f
    sub = lambda a: a[::f, ::f].astype(np.float64)
    H, soil, coarse, water = sub(z['height']), sub(z['soil']), sub(z['coarse']), sub(z['water'])
    sea = z['sea'][::f, ::f].astype(bool)
    land = ~sea
    n0, n1 = H.shape
    sl = _slope_deg(H, cell)
    print(f'checks: bake {bake} ({meta["samples"]} at {step} m, read at {cell:.0f} m), {time.time() - t0:.0f} s to load')
    # 1. every major valley carries a river
    riv = np.zeros_like(sea)
    for course in json.load(open(os.path.join(bake, 'rivers.json'))):
        p = np.asarray(course)
        riv[np.clip((p[:, 1] / cell).astype(int), 0, n0 - 1), np.clip((p[:, 0] / cell).astype(int), 0, n1 - 1)] = True
    valley = land & (H < erode.lowpass(H, cell, 1000.0) - 30)
    vl, k = nd.label(valley)
    sizes = nd.sum(valley, vl, range(1, k + 1)) * cell * cell / 1e6
    big = np.nonzero(sizes > 0.5)[0] + 1
    near = nd.binary_dilation(riv, iterations=max(1, int(150 / cell)))
    hit = nd.maximum(near, vl, big) if len(big) else []
    share = float(np.mean(hit)) if len(big) else 0.0
    print(f'  major valleys (> 30 m deep against 1 km, > 0.5 km2): {len(big)}, with a river within 150 m: {share:.0%}')
    M('valleys', len(big)); M('valleys_with_river', share)
    # 2. valleys crossed per contour band
    out = []
    for L_ in (100, 300, 600, 1000, 1500, 2000, 3000):
        band = land & (np.abs(H - L_) < 20)
        if band.sum() < 50:
            continue
        _, nv = nd.label(valley & band)
        km = band.sum() * cell / 40 / 1e3 * cell        # the contour's length: band area over its width (40 m)
        out.append(f'{L_} m: {nv} ({nv / max(km, 1e-9):.2f}/km)')
        M(f'valleys_at_{L_}', nv)
    print('  valleys crossed per contour: ' + ', '.join(out))
    # 3. coarse on the shore by side
    shore = land & nd.binary_dilation(sea, iterations=2)
    vy, vx = erode.wind_vector(cfg)
    Y, X = np.mgrid[0:n0, 0:n1]
    cy, cx = np.mean(Y[land]), np.mean(X[land])
    wind = ((Y - cy) * vy + (X - cx) * vx) < 0
    cs = np.where(soil > 0.05, coarse / np.maximum(soil, 1e-9), 0)
    rows = []
    for nm, m in (('windward', wind), ('lee', ~wind), ('north', Y < n0 / 3), ('middle', (Y >= n0 / 3) & (Y < 2 * n0 / 3)), ('south', Y >= 2 * n0 / 3)):
        zz = shore & m
        if zz.any():
            rows.append(f'{nm} {np.mean(cs[zz]):.3f}')
            M(f'shore_coarse_{nm}', np.mean(cs[zz]))
    print('  coarse share of the shore\'s loose cover (mean): ' + ', '.join(rows))
    # 4. lakes: depth and the ground around them (the bake's own lakes, meta['lakes']: the water
    # surface also covers the rivers' channels)
    wet = land & (water > H + 0.3)
    ll, _ = nd.label(wet)
    ids = sorted({int(ll[min(int(q['lookAt'][1] / cell), n0 - 1), min(int(q['lookAt'][0] / cell), n1 - 1)])
                  for q in meta.get('lakes', [])} - {0})
    nl = len(ids)
    lake = np.isin(ll, ids)
    if nl:
        dep = np.asarray(nd.maximum(water - H, ll, ids))
        rim = nd.binary_dilation(lake, iterations=max(1, int(200 / cell))) & ~lake & land
        print(f'  lakes: {len(meta.get("lakes", []))} in the bake ({nl} found at {cell:.0f} m), depth p50/max {np.median(dep):.1f}/{np.max(dep):.1f} m, ground within 200 m slope p50 {np.median(sl[rim]):.1f} deg')
        M('lakes', nl); M('lake_depth_p50', np.median(dep)); M('lake_rim_slope_p50', np.median(sl[rim]))
    else:
        print('  lakes: none'); M('lakes', 0)
    # 5. near-planar 1 km windows on steep ground
    w = max(3, int(1000 / cell))
    plan, steep = 0, 0
    for i in range(0, n0 - w, w):
        for j in range(0, n1 - w, w):
            hw = H[i:i + w, j:j + w]
            if not land[i:i + w, j:j + w].all() or sl[i:i + w, j:j + w].mean() < 20:
                continue
            steep += 1
            yy, xx = np.mgrid[0:w, 0:w]
            A = np.c_[yy.ravel(), xx.ravel(), np.ones(w * w)]
            res = hw.ravel() - A @ np.linalg.lstsq(A, hw.ravel(), rcond=None)[0]
            plan += np.sqrt(np.mean(res ** 2)) < 5
    print(f'  steep 1 km windows (mean slope > 20 deg): {steep}, near-planar (rms off a plane < 5 m): {plan} ({plan / max(steep, 1):.0%})')
    M('steep_windows', steep); M('planar_share', plan / max(steep, 1))
    print('  not yet: 3D bare share by slope band vs 2D; mesh minus 2D height by soil depth (need the mesh)')


# ---------------------------------------------------------------- ground (the mesh as the browser lights it)
def lab_ground(cfg):
    """The ground's normal seams and palette, read from a bake's ground.bin
    (LAB_BAKE, default tools/island/out) as terrain.js draws it: each of the
    file's ground pieces gets three.js computeVertexNormals on its own, so a
    vertex on the edge between two pieces is lit with a normal from one side
    only, and the same point on the neighbour piece with another. Measures, at
    every point shared by more than one piece: the angle between the pieces'
    normals there, and the step in Lambert light under a 45 deg sun (what the
    eye sees as a line), weighted off where the rock facet replaces the vertex
    normal with the face's own. Points repeated inside one piece (creases)
    the same way. Palette: the vertex colours' sRGB lightness and saturation,
    bare rock against soil; whether it reads well is Justin's call."""
    import surface   # tools/island/surface.py: load_ground, vertex_normals
    bake = os.environ.get('LAB_BAKE', os.path.join(os.path.dirname(HERE), 'out'))
    path = os.path.join(bake, 'ground.bin')
    t0 = time.time()
    pieces, _ = surface.load_ground(path)
    buf = open(path, 'rb').read()
    pos, nrm, pid, facet, col = [], [], [], [], []
    import struct
    for k, p in enumerate(pieces):
        n = surface.vertex_normals(p['pos'], p['tri'])
        pos.append(p['pos']); nrm.append(n); pid.append(np.full(len(n), k, np.int32)); facet.append(p['facet'])
    # the colours: re-read after the positions (load_ground skips them)
    o, pad = 8, (lambda n: (n + 3) & ~3)
    for m in range(struct.unpack_from('<I', buf, 4)[0]):
        kind, nv, nt, ib = struct.unpack_from('<4I', buf, o)
        o += 40 + pad(nv * 6)
        if kind == 0:
            col.append(np.frombuffer(buf, np.uint8, nv * 3, o).reshape(nv, 3)); o += pad(nv * 3) + pad(nv)
        o += pad(nt * 3 * ib)
    pos, nrm, pid, facet, col = (np.concatenate(a) for a in (pos, nrm, pid, facet, col))
    print(f'ground: {path}, {len(pieces)} pieces, {len(pos):,} vertices, {time.time() - t0:.0f} s to load')
    # weld: one key per point (1 cm)
    q = np.round(pos.astype(np.float64) * 100).astype(np.int64)
    q -= q.min(0)
    key = (q[:, 0] * (q[:, 1].max() + 1) + q[:, 1]) * (q[:, 2].max() + 1) + q[:, 2]
    order = np.argsort(key, kind='stable')
    ks = key[order]
    first = np.r_[True, ks[1:] != ks[:-1]]
    grp = np.cumsum(first) - 1
    gsize = np.bincount(grp)
    shared = gsize[grp] > 1
    o_sh = order[shared]
    g_sh = grp[shared]
    # each repeated vertex against the first of its point
    head = np.zeros(grp.max() + 1, np.int64); head[grp[first]] = order[first]
    a, b = head[g_sh], o_sh
    keep = a != b
    a, b = a[keep], b[keep]
    cross = pid[a] != pid[b]
    ang = np.degrees(np.arccos(np.clip(np.sum(nrm[a] * nrm[b], 1), -1, 1)))
    sun = np.array([np.cos(np.radians(45)) * 0.6, np.sin(np.radians(45)), np.cos(np.radians(45)) * 0.8])
    sun /= np.linalg.norm(sun)
    dl = np.abs((nrm[a] - nrm[b]) @ sun)
    soft = 1 - np.maximum(facet[a], facet[b])   # the rock facet draws the face normal instead
    for name, m in (('between pieces', cross), ('inside a piece (creases)', ~cross)):
        if not m.any():
            print(f'  {name}: none'); continue
        w = soft[m]
        print(f'  {name}: {m.sum():,} repeated vertices; normal angle p50/p90/max {np.percentile(ang[m], 50):.1f}/'
              f'{np.percentile(ang[m], 90):.1f}/{ang[m].max():.1f} deg; light step p50/p90 {np.percentile(dl[m], 50):.3f}/'
              f'{np.percentile(dl[m], 90):.3f} (soft-shaded share {np.mean(w > 0.5):.0%}); seen steps (>0.05 light, soft) '
              f'{np.mean((dl[m] > 0.05) & (w > 0.5)):.0%}')
    M('seam_vertices', int(cross.sum())); M('seam_angle_p90', float(np.percentile(ang[cross], 90)) if cross.any() else 0.0)
    M('seam_seen_share', float(np.mean((dl[cross] > 0.05) & (soft[cross] > 0.5))) if cross.any() else 0.0)
    # the palette: sRGB as stored; lightness and saturation, rock against soil
    c = col.astype(np.float64) / 255
    mx, mn = c.max(1), c.min(1)
    light = 0.2126 * c[:, 0] + 0.7152 * c[:, 1] + 0.0722 * c[:, 2]
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-9), 0)
    for name, m in (('bare rock (facet > 0.5)', facet > 0.5), ('soil', facet <= 0.5)):
        if not m.any():
            continue
        print(f'  palette, {name}: {m.mean():.0%} of vertices; sRGB lightness p10/p50/p90 {np.percentile(light[m], 10):.2f}/'
              f'{np.percentile(light[m], 50):.2f}/{np.percentile(light[m], 90):.2f}; saturation p50 {np.percentile(sat[m], 50):.2f}; '
              f'mean colour #{"".join(f"{int(v * 255):02x}" for v in c[m].mean(0))}')
    M('rock_light_p50', float(np.percentile(light[facet > 0.5], 50)) if (facet > 0.5).any() else 0.0)
    M('soil_light_p50', float(np.percentile(light[facet <= 0.5], 50)))


# ---------------------------------------------------------------- ice ages (climate through time)
def lab_iceage(cfg):
    """The climate through the ice ages (timeline.cooling: coolingAtLowStand
    degrees at the glacial sea, glacialMeters down, in proportion between;
    ecology.json climate: sea-level temperature and lapse rate), on the real
    sea record (Bintanja & van de Wal 2008) over its last LAB_KYR (default
    800) kyr, read against the bake's own hypsometry (LAB_BAKE volume.npz,
    default tools/island/out). Lines through time: the snowline (the
    glacier equilibrium line, taken at the LAB_ELA_T (default -2 C) mean
    annual isotherm: Mauna Kea's LGM ELA ~3780 m at ~7 C colder, Porter
    1979, Blard et al. 2007; no ice there today at 4205 m) and the treeline
    (LAB_TREE_T, default 6.5 C: Korner's growing-season isotherm; Mauna
    Kea's ~2800-3000 m). Metrics: today's and the glacial maximum's lines,
    the land above each (ice cap area; Mauna Kea's LGM cap ~70 km2), the
    share of the time the summit carried ice, and how often the treeline
    sat below today's by > 500 m. Builds nothing yet: what the glacial and
    periglacial labs will take as their clock."""
    import copy
    bake = os.environ.get('LAB_BAKE', os.path.join(os.path.dirname(HERE), 'out'))
    z = np.load(os.path.join(bake, 'volume.npz'))
    meta = json.load(open(os.path.join(bake, 'island.meta.json')))
    f = max(1, int(round(60 / meta['metersPerSample'])))
    H = z['height'][::f, ::f].astype(np.float64)
    a_cell = (meta['metersPerSample'] * f) ** 2 / 1e6
    hs = np.sort(H[H > 0])[::-1]
    above = lambda alt: np.searchsorted(-hs, -alt) * a_cell   # km2 of land above alt
    eco = json.load(open(os.path.join(os.path.dirname(HERE), 'ecology.json')))['climate']
    T0 = float(os.environ.get('LAB_T0', eco['seaLevelTemp']))
    lapse = float(os.environ.get('LAB_LAPSE', eco['lapseRate'])) / 1000
    ela_t, tree_t = float(os.environ.get('LAB_ELA_T', -2)), float(os.environ.get('LAB_TREE_T', 6.5))
    kyr = int(os.environ.get('LAB_KYR', 800))
    c = copy.deepcopy(cfg)
    c['seaLevel'].setdefault('record', {})['enabled'] = True
    ky, m = erode.sea_record(c['seaLevel']['record'])
    ages = np.arange(kyr, -1, -1)
    sea = np.interp(ages, ky, m)
    cool = np.array([timeline.cooling(L, c) for L in sea])
    ela = (T0 - cool - ela_t) / lapse
    tree = (T0 - cool - tree_t) / lapse
    top = hs[0]
    ice = np.array([above(e) for e in ela])
    print(f'iceage: bake {bake}, summit {top:.0f} m, land {hs.size * a_cell:.0f} km2; sea-level {T0} C, lapse {lapse * 1000} C/km, '
          f'cooling {c["timeline"]["coolingAtLowStand"]} C at {c["seaLevel"]["record"].get("glacialMeters", 120)} m down; last {kyr} kyr')
    g = int(np.argmin(sea))
    print(f'  today: snowline ({ela_t:g} C) {ela[-1]:.0f} m, ice cap {ice[-1]:.0f} km2; treeline ({tree_t:g} C) {tree[-1]:.0f} m '
          f'(Mauna Kea: no ice at 4205 m, treeline ~2800-3000 m)')
    print(f'  glacial maximum ({ages[g]} kyr, sea {sea[g]:.0f} m, {cool[g]:.1f} C colder): snowline {ela[g]:.0f} m, ice cap {ice[g]:.0f} km2; '
          f'treeline {tree[g]:.0f} m (Mauna Kea LGM: ELA ~3780 m, cap ~70 km2)')
    print(f'  the summit above the snowline {np.mean(ela < top):.0%} of the time; ice cap > 10 km2 {np.mean(ice > 10):.0%}; '
          f'treeline > 500 m below today {np.mean(tree < tree[-1] - 500):.0%}')
    for a0 in (800, 400, 130, 20):
        if a0 <= kyr:
            k = kyr - a0
            print(f'    {a0:4d} kyr: sea {sea[k]:5.0f} m, colder {cool[k]:.1f} C, snowline {ela[k]:5.0f} m, ice {ice[k]:6.0f} km2, treeline {tree[k]:5.0f} m')
    M('ela_today', ela[-1]); M('ela_lgm', ela[g]); M('ice_today_km2', ice[-1]); M('ice_lgm_km2', ice[g])
    M('treeline_today', tree[-1]); M('ice_time_share', float(np.mean(ice > 10)))
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    ax[0].plot(-ages, sea, 'b'); ax[0].set_ylabel('sea (m)')
    ax[1].plot(-ages, ela, 'c', label=f'snowline ({ela_t:g} C)'); ax[1].plot(-ages, tree, 'g', label=f'treeline ({tree_t:g} C)')
    ax[1].axhline(top, color='k', ls=':', label='summit'); ax[1].set_ylabel('m'); ax[1].set_xlabel('kyr'); ax[1].legend()
    fig.savefig('lab-iceage.png', dpi=90); plt.close(fig)


# ---------------------------------------------------------------- glaciers (a prototype: the process is missing)
def _sia_kernel():
    from numba import njit

    @njit(cache=True)
    def run(b, H, ela, dt_out, cell, Aglen, slide, Kero, beta, bmax, bmin, cfl, dtmin):
        """Shallow ice on bed b over the snowline series ela (one value per
        dt_out years): mass balance beta (z - ela) clipped to [bmin, bmax]
        m/yr; ice flux by Glen's law (n = 3) on a staggered grid; sliding
        `slide` times the deformation speed; the bed lowered Kero x sliding
        speed; what it took dropped where the ice ends (a ring of cells with
        ice under 10 m in the ablation zone). Returns eroded, deposited,
        max ice thickness, ice area per output step (cells), H at the end."""
        ny, nx = b.shape
        rg = 917.0 * 9.81
        Dc = 2.0 * Aglen / 5.0 * rg ** 3
        ero = np.zeros((ny, nx)); dep = np.zeros((ny, nx)); hmax = np.zeros((ny, nx))
        area = np.zeros(ela.size)
        taken = 0.0   # debris carried in the ice until it reaches a melting margin
        qx = np.zeros((ny, nx + 1)); qy = np.zeros((ny + 1, nx))
        ub = np.zeros((ny, nx))
        Dcap = cfl * cell * cell / (4.0 * dtmin)   # the diffusivity cap: a step never shorter than dtmin
        capped = 0.0
        for k in range(ela.size):
            t = 0.0
            while t < dt_out:
                s = b + H
                dmax = 1e-9
                for i in range(ny):
                    for j in range(1, nx):
                        hh = 0.5 * (H[i, j] + H[i, j - 1])
                        if hh <= 0:
                            qx[i, j] = 0.0; continue
                        sx = (s[i, j] - s[i, j - 1]) / cell
                        sy = 0.0
                        if 0 < i < ny - 1:
                            sy = 0.25 * (s[i + 1, j] - s[i - 1, j] + s[i + 1, j - 1] - s[i - 1, j - 1]) / cell
                        g2 = sx * sx + sy * sy
                        D = Dc * hh ** 5 * g2 * (1.0 + slide)
                        if D > Dcap:
                            D = Dcap; capped += 1.0
                        if D > dmax: dmax = D
                        qx[i, j] = -D * sx
                for i in range(1, ny):
                    for j in range(nx):
                        hh = 0.5 * (H[i, j] + H[i - 1, j])
                        if hh <= 0:
                            qy[i, j] = 0.0; continue
                        sy = (s[i, j] - s[i - 1, j]) / cell
                        sx = 0.0
                        if 0 < j < nx - 1:
                            sx = 0.25 * (s[i, j + 1] - s[i, j - 1] + s[i - 1, j + 1] - s[i - 1, j - 1]) / cell
                        g2 = sx * sx + sy * sy
                        D = Dc * hh ** 5 * g2 * (1.0 + slide)
                        if D > Dcap:
                            D = Dcap; capped += 1.0
                        if D > dmax: dmax = D
                        qy[i, j] = -D * sy
                dt = min(cfl * cell * cell / (4.0 * dmax), dt_out - t, 10.0)
                for i in range(ny):
                    for j in range(nx):
                        z = b[i, j] + H[i, j]
                        m = beta * (z - ela[k])
                        if m > bmax: m = bmax
                        if m < bmin: m = bmin
                        div = (qx[i, j + 1] - qx[i, j] + qy[i + 1, j] - qy[i, j]) / cell
                        hn = H[i, j] + dt * (m - div)
                        if hn < 0: hn = 0.0
                        if i == 0 or j == 0 or i == ny - 1 or j == nx - 1: hn = 0.0
                        # sliding speed ~ slide x mean deformation speed (flux / thickness)
                        if H[i, j] > 1.0:
                            u = 0.5 * np.sqrt((qx[i, j] + qx[i, j + 1]) ** 2 + (qy[i, j] + qy[i + 1, j]) ** 2) / H[i, j]
                            u = u * slide / (1.0 + slide)
                            e = Kero * u * dt
                            ero[i, j] += e; b[i, j] -= e; taken += e
                        H[i, j] = hn
                        if hn > hmax[i, j]: hmax[i, j] = hn
                # what the ice took, at its margin: thin ice where it melts
                nm = 0
                for i in range(ny):
                    for j in range(nx):
                        if 0 < H[i, j] < 10.0 and beta * (b[i, j] + H[i, j] - ela[k]) < 0: nm += 1
                if nm > 0 and taken > 0:
                    d = taken / nm
                    for i in range(ny):
                        for j in range(nx):
                            if 0 < H[i, j] < 10.0 and beta * (b[i, j] + H[i, j] - ela[k]) < 0:
                                dep[i, j] += d; b[i, j] += d
                    taken = 0.0
                t += dt
            c = 0
            for i in range(ny):
                for j in range(nx):
                    if H[i, j] > 1.0: c += 1
            area[k] = c
        return ero, dep, hmax, area, H, taken, capped
    return run


def lab_glacial(cfg):
    """Glaciers on the summit (a prototype; the model has no ice). The bake's
    summit (LAB_BAKE volume.npz at 120 m) under the ice-age clock of the
    iceage lab (the real sea record, timeline.cooling, the climate
    LAB_T0/LAB_LAPSE, default Hawaii's 24.5 C and 6 C/km, the snowline at
    the LAB_ELA_T isotherm, default -2 C), 1 kyr at a time over the last
    LAB_KYR (default 800) kyr. Ice by the quick glaciology (an explicit
    shallow-ice model needed sub-day steps on the volcano's steep thick
    ice): the ice covers the land above the snowline and reaches down until
    the accumulation area is LAB_AAR (default 0.6) of it (steady glaciers'
    accumulation-area ratio); perfectly plastic ice, thickness tau / (rho g
    sin slope), tau LAB_TAU (default 100 kPa: Nye), at most 400 m. Erosion
    LAB_ERO (default 0.3 mm/yr: thin tropical caps, partly frozen to their
    bed; temperate valley glaciers ~1) under ice; what it took dropped on
    the terminus band (the lowest LAB_BAND m of the ice, default 150) as
    moraine, LAB_MOR (default 0.3) of it: the rest leaves in the meltwater. Real: Mauna
    Kea's LGM cap ~70 km2, ice ~70-100 m, end moraines to ~3500 m
    (Makanaka), little erosion; Lake Waiau. Metrics: ice area, its lowest
    reach and thickness at the glacial maximum and today; the share of
    the time each place was under ice; erosion and moraine."""
    bake = os.environ.get('LAB_BAKE', os.path.join(os.path.dirname(HERE), 'out'))
    meta = json.load(open(os.path.join(bake, 'island.meta.json')))
    f = max(1, int(round(120 / meta['metersPerSample'])))
    cell = meta['metersPerSample'] * f
    Hb = np.load(os.path.join(bake, 'volume.npz'))['height'][::f, ::f].astype(np.float64)
    T0 = float(os.environ.get('LAB_T0', 24.5)); lapse = float(os.environ.get('LAB_LAPSE', 6.0)) / 1000
    ela_t = float(os.environ.get('LAB_ELA_T', -2)); kyr = int(os.environ.get('LAB_KYR', 800))
    aar, tau, ero = float(os.environ.get('LAB_AAR', 0.6)), float(os.environ.get('LAB_TAU', 100e3)), float(os.environ.get('LAB_ERO', 0.3)) / 1000
    import copy
    c = copy.deepcopy(cfg)
    c['seaLevel'].setdefault('record', {})['enabled'] = True
    ky, m = erode.sea_record(c['seaLevel']['record'])
    ages = np.arange(kyr, -1, -1)
    ela = np.array([(T0 - timeline.cooling(L, c) - ela_t) / lapse for L in np.interp(ages, ky, m)])
    land = Hb > 0
    hs = np.sort(Hb[land])[::-1]
    a = cell * cell / 1e6
    sl = np.radians(np.maximum(_slope_deg(Hb, cell), 1.0))
    thick = np.minimum(tau / (917 * 9.81 * np.sin(sl)), 400.0)
    under = np.zeros(Hb.shape); eroded = np.zeros(Hb.shape); moraine = np.zeros(Hb.shape)
    hist = []
    for k, e in enumerate(ela):
        n_acc = np.searchsorted(-hs, -e)   # cells above the snowline
        if n_acc == 0:
            hist.append((0.0, np.nan, 0.0)); continue
        n_ice = min(int(n_acc / aar), hs.size - 1)
        z_end = hs[n_ice]
        ice = land & (Hb >= z_end)
        under += ice
        dz = ero * 1000 * ice   # 1 kyr
        eroded += dz
        band = ice & (Hb < z_end + float(os.environ.get('LAB_BAND', 150)))
        if band.any():
            moraine[band] += float(os.environ.get('LAB_MOR', 0.3)) * dz.sum() / band.sum()   # the rest leaves in the meltwater
        hist.append((ice.sum() * a, z_end, np.percentile(thick[ice], 90)))
    hist = np.array(hist)
    g = int(np.argmin(ela))
    print(f'glacial: bake {bake} at {cell:.0f} m, summit {hs[0]:.0f} m; {T0} C, {lapse * 1000} C/km, snowline at {ela_t:g} C; AAR {aar}, tau {tau / 1e3:.0f} kPa, '
          f'erosion {ero * 1000} mm/yr; last {kyr} kyr')
    print(f'  today: snowline {ela[-1]:.0f} m, ice {hist[-1, 0]:.0f} km2 down to {hist[-1, 1]:.0f} m, thickness p90 {hist[-1, 2]:.0f} m '
          f'(Puncak Jaya ~20 km2 in the 1930s, 4884 m)')
    print(f'  glacial maximum ({ages[g]} kyr): snowline {ela[g]:.0f} m, ice {hist[g, 0]:.0f} km2 down to {hist[g, 1]:.0f} m, thickness p90 {hist[g, 2]:.0f} m '
          f'(Mauna Kea LGM ~70 km2, moraines to ~3500 m, ~70-100 m thick)')
    sh = under / len(ela)
    print(f'  under ice > 50% of the time {np.sum(sh > 0.5) * a:.0f} km2, ever {np.sum(sh > 0) * a:.0f} km2; eroded {eroded.sum() * a:.0f} Mm3 (deepest {eroded.max():.0f} m); '
          f'moraine {moraine.sum() * a:.0f} Mm3 (thickest {moraine.max():.0f} m, > 2 m on {np.sum(moraine > 2) * a:.1f} km2)')
    M('ice_today_km2', float(hist[-1, 0])); M('ice_lgm_km2', float(hist[g, 0])); M('ice_lgm_end_m', float(hist[g, 1]))
    M('eroded_mm3', float(eroded.sum() * a)); M('moraine_max_m', float(moraine.max()))
    _fig('glacial', [('img', (np.where(land, sh, np.nan), 'share of the time under ice', 'Blues')), ('img', (np.where(land, moraine, np.nan), 'moraine (m)', 'YlOrBr'))])


def lab_periglacial(cfg):
    """Frost on the summit (a prototype; the model has no frost process). On
    the iceage lab's clock (the real sea record, timeline.cooling, the
    climate LAB_T0/LAB_LAPSE, default Hawaii's 24.5 C and 6 C/km), each
    altitude's temperature through a day and a year (LAB_DAY_C, default 10
    C diurnal range: tropical high mountains have a big day and a small
    year, LAB_YEAR_C default 4 C). Frost cracking: the time in the
    -8..-3 C window (Anderson 1998, Hales and Roering 2007) makes coarse
    loose at LAB_FROST_MM (default 0.5 mm/yr of rock, full-time in the
    window; frost weathering 0.1-1 mm/yr) on bare rock, slowing under its own
    scree (e-fold LAB_FROST_D0, default 0.5 m), over the last LAB_KYR (default
    800) kyr. Sorted ground: freeze-thaw days (the day's minimum below 0 C,
    its maximum above) over LAB_FT_DAYS (default 100) a year (Mauna Kea's
    summit: sorted stripes and circles, Woodcock 1974; permafrost under
    Pu'u Wekiu). On the bake's hypsometry (LAB_BAKE). Metrics: the frost
    window's altitude today and at the glacial maximum, scree made by
    altitude band, land with sorted ground today and at the maximum."""
    bake = os.environ.get('LAB_BAKE', os.path.join(os.path.dirname(HERE), 'out'))
    z = np.load(os.path.join(bake, 'volume.npz'))
    meta = json.load(open(os.path.join(bake, 'island.meta.json')))
    f = max(1, int(round(60 / meta['metersPerSample'])))
    H = z['height'][::f, ::f].astype(np.float64)
    a_cell = (meta['metersPerSample'] * f) ** 2 / 1e6
    T0 = float(os.environ.get('LAB_T0', 24.5)); lapse = float(os.environ.get('LAB_LAPSE', 6.0)) / 1000
    dayc, yearc = float(os.environ.get('LAB_DAY_C', 10)), float(os.environ.get('LAB_YEAR_C', 4))
    rate = float(os.environ.get('LAB_FROST_MM', 0.5)) / 1000
    ftd = float(os.environ.get('LAB_FT_DAYS', 100)); kyr = int(os.environ.get('LAB_KYR', 800))
    import copy
    c = copy.deepcopy(cfg)
    c['seaLevel'].setdefault('record', {})['enabled'] = True
    ky, m = erode.sea_record(c['seaLevel']['record'])
    ages = np.arange(kyr, -1, -1)
    cool = np.array([timeline.cooling(L, c) for L in np.interp(ages, ky, m)])
    top = H.max()
    alts = np.arange(0, top + 100, 100.0)
    area = np.array([np.sum((H >= a) & (H < a + 100)) * a_cell for a in alts])
    # a day (96 samples) in each of 24 parts of the year: offsets from the mean annual temperature
    dph = np.linspace(0, 2 * np.pi, 96, endpoint=False)
    yph = np.linspace(0, 2 * np.pi, 24, endpoint=False)
    off = (dayc / 2 * np.sin(dph)[None, :] + yearc / 2 * np.sin(yph)[:, None])   # (24, 96)
    dmin = -dayc / 2 + yearc / 2 * np.sin(yph)   # each part of the year's day minimum offset
    dmax = dayc / 2 + yearc / 2 * np.sin(yph)
    def frost(mat):   # mat: any shape -> (window share, freeze-thaw days a year)
        t = mat[..., None, None] + off
        win = np.mean((t >= -8) & (t <= -3), axis=(-2, -1))
        ft = 365 * np.mean((mat[..., None] + dmin < 0) & (mat[..., None] + dmax > 0), axis=-1)
        return win, ft
    mat = T0 - lapse * alts[None, :] - cool[:, None]   # (time, band)
    win, ft = frost(mat)
    # the scree buries the rock: cracking decays under it, e-fold LAB_FROST_D0 m (default 0.5:
    # the frost window reaches the rock only through a thin cover), 1 kyr a row
    d0 = float(os.environ.get('LAB_FROST_D0', 0.5))
    scree = np.zeros(alts.size)
    for k in range(win.shape[0]):
        for _ in range(10):   # 100-yr substeps
            scree += rate * 100 * win[k] * np.exp(-scree / d0)
    g = int(np.argmax(cool))
    band = lambda w: (alts[w > 0.05].min() if (w > 0.05).any() else np.nan)
    print(f'periglacial: bake {bake}, summit {top:.0f} m; {T0} C, {lapse * 1000} C/km; day {dayc} C, year {yearc} C; '
          f'frost {rate * 1000} mm/yr in the window; last {kyr} kyr (cooling {cool.max():.1f} C at most)')
    print(f'  frost window (> 5% of the time) from {band(win[-1]):.0f} m today, {band(win[g]):.0f} m at the maximum ({ages[g]} kyr)')
    sg_now, sg_max = area[ft[-1] > ftd].sum(), area[ft[g] > ftd].sum()
    print(f'  sorted ground (> {ftd:g} freeze-thaw days): today {sg_now:.0f} km2 (from {alts[ft[-1] > ftd].min() if (ft[-1] > ftd).any() else np.nan:.0f} m), '
          f'at the maximum {sg_max:.0f} km2 (from {alts[ft[g] > ftd].min() if (ft[g] > ftd).any() else np.nan:.0f} m)')
    for a in range(int(alts[0]), int(top) + 1, 500):
        k = int(a / 100)
        print(f'    {a:5d} m: {area[k:k + 5].sum():6.0f} km2; today window {win[-1, k]:.0%}, freeze-thaw {ft[-1, k]:3.0f} days; scree made {scree[k]:6.1f} m')
    vol = np.sum(scree * area)   # km2 x m = Mm3
    print(f'  scree made over the run {vol:.0f} Mm3; where the frost reached: {area[scree > 1].sum():.0f} km2 with > 1 m')
    M('frost_from_today', band(win[-1])); M('frost_from_lgm', band(win[g])); M('sorted_km2_today', sg_now); M('sorted_km2_lgm', sg_max)
    M('scree_mm3', vol)


# ---------------------------------------------------------------- sapping (a prototype: the process is missing)
def lab_sapping(cfg):
    """Valley heads eaten back by seepage (a prototype; the model has no
    sapping). A plateau (LAB_CELLS default 120 cells of LAB_CELL 100 m,
    sloping 2 deg to a sea at row 0, recharge uniform) with one notch cut
    at the coast. Each step the water table is solved (Dupuit, steady:
    transmissivity uniform, the valley and the sea fixed at 0, no flow at
    the other edges), and the wall cells beside the valley are eaten back
    in proportion to what they pass: sapping, the groundwater seeping out
    across each face; or runoff, the surface catchment draining over it
    (D8 on the plateau). Both grow the same total area (LAB_AREA, default
    6 km2). Real: Kohala's and Waipi'o's amphitheatre heads (as wide at
    the head as down-valley, walls 300-900 m; Kochel and Piper 1986; Lamb
    et al. 2006 argue plunge pools), against runoff's V-heads that branch.
    Metrics per mode: valley length, width at the head (its top fifth)
    over width at mid-length (amphitheatre ~1, V-head << 1), tributaries."""
    import scipy.sparse as sp, scipy.sparse.linalg as spl
    n = int(os.environ.get('LAB_CELLS', 120)); cell = float(os.environ.get('LAB_CELL', 100))
    target = float(os.environ.get('LAB_AREA', 6)) * 1e6 / cell ** 2
    Y, X = np.mgrid[0:n, 0:n]
    Z = 50 + Y * cell * np.tan(np.radians(2)) + 3 * erode.noise((n, n), cell, 1500.0, 2 * cell, 0.5)
    def table(valley):
        fixed = valley | (Y == 0)
        idx = -np.ones((n, n), int); free = ~fixed
        idx[free] = np.arange(free.sum())
        rows, cols, vals = [], [], []
        rhs = np.ones(free.sum())   # recharge (scaled)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            yy, xx = Y + dy, X + dx
            ok = free & (yy >= 0) & (yy < n) & (xx >= 0) & (xx < n)
            i = idx[ok]
            ny_, nx_ = yy[ok], xx[ok]
            nb_free = free[ny_, nx_]
            rows += [i]; cols += [i]; vals += [np.ones(i.size)]
            rows += [i[nb_free]]; cols += [idx[ny_[nb_free], nx_[nb_free]]]; vals += [-np.ones(nb_free.sum())]
        A = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(free.sum(),) * 2)
        h = np.zeros((n, n)); h[free] = spl.spsolve(A, rhs)
        return h
    def catchment(valley):
        a = np.ones((n, n))
        order = np.argsort(-Z, axis=None)
        for k in order:
            y, x = divmod(k, n)
            if valley[y, x] or y == 0:
                continue
            best, by, bx = 0.0, -1, -1
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    yy, xx = y + dy, x + dx
                    if (dy or dx) and 0 <= yy < n and 0 <= xx < n:
                        d = (Z[y, x] - (0 if valley[yy, xx] else Z[yy, xx])) / np.hypot(dy, dx)
                        if d > best:
                            best, by, bx = d, yy, xx
            if by >= 0 and not valley[by, bx]:
                a[by, bx] += a[y, x]
        return a
    out = {}
    for mode in ('sapping', 'runoff'):
        valley = np.zeros((n, n), bool)
        valley[0:4, n // 2 - 1:n // 2 + 2] = True
        eaten = np.zeros((n, n))
        t0, steps = time.time(), 0
        while valley.sum() < target and steps < 2000:
            steps += 1
            wall = nd.binary_dilation(valley, np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])) & ~valley & (Y > 0)
            if mode == 'sapping':
                h = table(valley)
                drive = np.where(wall, h, 0.0)   # the head behind each face: what seeps out across it
            else:
                a = catchment(valley)
                drive = np.where(wall, a, 0.0)
            drive = drive / max(drive.max(), 1e-12)
            eaten += drive * 0.25
            new = eaten >= 1.0
            if not new.any():
                k = np.unravel_index(np.argmax(np.where(wall, eaten, -1)), eaten.shape)
                new = np.zeros_like(valley); new[k] = True
            valley |= new
            eaten[new] = 0
        rows = np.nonzero(valley.any(1))[0]
        L = rows.max() + 1
        width = valley.sum(1)[:L]
        head = width[int(0.8 * L):L].mean(); mid = width[int(0.4 * L):int(0.6 * L)].mean()
        skel = valley & ~nd.binary_erosion(valley)
        tips = 0
        lab_, k = nd.label(valley)
        # tributaries: valley rows with more than one separate run of valley cells
        tribs = max(int(max((np.diff(np.r_[0, valley[r].astype(int), 0]) == 1).sum() for r in range(L))) - 1, 0)
        print(f'  {mode:8s}: {steps} steps ({time.time() - t0:.0f} s); length {L * cell / 1e3:.1f} km, width at the head {head * cell:.0f} m, '
              f'mid {mid * cell:.0f} m, head/mid {head / max(mid, 1e-9):.2f}; most parallel arms {tribs + 1}')
        M(f'{mode}_head_mid', head / max(mid, 1e-9)); M(f'{mode}_length_km', L * cell / 1e3); M(f'{mode}_arms', tribs + 1)
        out[mode] = valley
    print(f'sapping: plateau {n * cell / 1e3:.0f} km at {cell:.0f} m, {target * cell ** 2 / 1e6:.0f} km2 of valley each way')
    _fig('sapping', [('img', (out['sapping'].astype(float), 'by seepage', 'Greys')), ('img', (out['runoff'].astype(float), 'by runoff', 'Greys'))])


# ---------------------------------------------------------------- wetlands (a prototype: the process is missing)
def lab_wetlands(cfg):
    """Bog and freshwater marsh (a prototype; the model has no wetland). On a
    bake's own fields (LAB_BAKE: groundwater.npz, the ecology's climate and
    slope), at the groundwater's cell: marsh (fen) where the water table
    stands within LAB_MARSH_M (default 0.5) m of flat ground (slope below
    LAB_FLAT, default 0.04), whatever the climate; bog where the rain
    and fog beat the evaporation LAB_BOG_PPET (default 2) times over on flat
    ground, cool enough (below LAB_BOG_T, default 17 C) that litter outlasts
    its rot, the water held up by the rain alone. Peat over the Holocene
    (LAB_PEAT_KYR, default 10 kyr) at LAB_PEAT_MM (default 0.5 mm/yr: bogs
    0.2-1). Real: the Alaka'i Swamp (Kaua'i, 1200-1600 m, ~20 km2 of
    montane bog on a flat old summit under ~8-11 m of rain), Mauna Kahalawai's
    Pu'u Kukui bog; lowland marsh behind beach ridges and in valley floors
    (Kawainui Marsh, ~3 km2). Metrics: bog and marsh area, by altitude; peat."""
    bake = os.environ.get('LAB_BAKE', os.path.join(os.path.dirname(HERE), 'out'))
    gw = np.load(os.path.join(bake, 'groundwater.npz'))
    eco = np.load(os.path.join(bake, 'ecology.npz'))
    # every array is stored on the bake's grid (the groundwater upsampled from its solve cell): read all at the solve cell
    gc = float(gw['cellMeters'])
    vol = np.load(os.path.join(bake, 'volume.npz'))
    meta = json.load(open(os.path.join(bake, 'island.meta.json')))
    fv = max(1, int(round(gc / meta['metersPerSample'])))
    H = vol['height'][::fv, ::fv].astype(np.float64)
    land = H > 1.0
    depth = gw['depth'][::fv, ::fv].astype(np.float64)
    e = lambda k: eco[k][::fv, ::fv].astype(np.float64)
    T, P, fog, pet, slope, tidal = e('field_temp'), e('field_rain'), e('field_fog'), e('field_pet'), e('field_slope'), e('field_tidal')
    flat = slope < float(os.environ.get('LAB_FLAT', 0.04))
    marsh = land & flat & (depth < float(os.environ.get('LAB_MARSH_M', 0.5))) & (tidal < 0.5)
    ppet = (P + fog) / np.maximum(pet, 1)
    bog = land & flat & (ppet > float(os.environ.get('LAB_BOG_PPET', 2))) & (T < float(os.environ.get('LAB_BOG_T', 17)))
    marsh &= ~bog
    a = gc * gc / 1e6
    peat = float(os.environ.get('LAB_PEAT_MM', 0.5)) * float(os.environ.get('LAB_PEAT_KYR', 10))   # m
    print(f'wetlands: bake {bake} at {gc:.0f} m; land {land.sum() * a:.0f} km2, flat {np.sum(land & flat) * a:.0f} km2')
    print(f'  bog {bog.sum() * a:.1f} km2 (patches > 0.5 km2: {sum(1 for r in nd.find_objects(nd.label(bog)[0]) if r is not None and False) or int(np.sum(np.bincount(nd.label(bog)[0].ravel())[1:] * a > 0.5))}), '
          f'marsh {marsh.sum() * a:.1f} km2 (patches > 0.5 km2: {int(np.sum(np.bincount(nd.label(marsh)[0].ravel())[1:] * a > 0.5))}); peat ~{peat:.0f} m where it held through the Holocene')
    for lo, hi in ((0, 50), (50, 300), (300, 1000), (1000, 2000), (2000, 3000), (3000, 6000)):
        b = land & (H >= lo) & (H < hi)
        if b.any():
            print(f'    {lo:4d}-{hi:4d} m: land {b.sum() * a:6.0f} km2, flat {np.sum(b & flat) * a:5.0f}; bog {np.sum(b & bog) * a:5.1f} km2, marsh {np.sum(b & marsh) * a:5.1f} km2; '
                  f'rain p50 {np.median(P[b]):.0f} mm, P/PET p50 {np.median(ppet[b]):.1f}, table depth p50 {np.median(depth[b]):.1f} m')
    M('bog_km2', bog.sum() * a); M('marsh_km2', marsh.sum() * a)
    _fig('wetlands', [('img', (np.where(land, bog * 2.0 + marsh, np.nan), 'marsh (1), bog (2)', 'viridis'))])


# ---------------------------------------------------------------- reef sand (a prototype: the process is missing)
def lab_parrotfish(cfg):
    """Reef sand by bioerosion (a prototype; the reef's sand is a share of
    its growth, reef.sandShare, so a reef grown up to low water, its flat,
    stops making sand). Real: a living reef flat and fore-reef keep making
    sand by grazing and boring, growing or not; parrotfish make most of it
    on Indo-Pacific reefs (Perry et al. 2015, Maldives) and most beach and
    reef-island sand is theirs. Setup: the beaches lab's lobed cone with
    its reef (LAB_EVCACHE reads a kept run). Measures: reef (limestone >
    0.5 m) under the sea, its flat (top within 1 m of low water: at its
    ceiling) and what still grows; the carbonate sand the run made and
    where it lies (reef flat, deeper sea, shore within 120 m, inland);
    what grazing at LAB_PF_MM (default 0.5 mm/yr of sand over the living
    reef to 20 m deep) would add in a kyr, against the run's whole stock."""
    cell = float(os.environ.get('LAB_CELL', 60))
    steps = int(os.environ.get('LAB_STEPS', 150))
    R, top = 9000.0, 1200.0
    n = int((2 * R + 10000) / cell)
    cfg['construction']['enabled'] = False
    if 'volcanism' in cfg:
        cfg['volcanism']['enabled'] = False
    cfg['flankCollapse']['enabled'] = False
    cfg['farLoad']['enabled'] = False
    cfg['upliftStart'] = 1.0
    cfg['evolution'] = [{'meters': cell, 'steps': steps}]
    cfg['frames'] = None
    Y, X = np.mgrid[0:n, 0:n] * cell
    c0 = n // 2 * cell
    r = np.hypot(Y - c0, X - c0)
    rr = r + 1500.0 * erode.noise((n, n), cell, 6000.0, 1500.0, 0.6)
    h = np.where(rr < R, top * np.clip(1 - rr / R, 0, 1) ** 1.2 + 5, -(rr - R) * 0.12)
    h = np.maximum(h, -1200.0) + np.where(h > 0, 15.0, 0.0) * erode.noise((n, n), cell, 2000.0, 2 * cell, 0.5)
    e = np.ones((n, n), bool); e[1:-1, 1:-1] = False
    edge = nd.distance_transform_edt(~e) * cell < 1000
    rain = erode.rainfall(h, h <= 0, cell, cfg)
    ev = _evolve(h, edge, np.full((n, n), cfg['erosionK']), rain, cell, cfg)
    ev['edge'] = edge
    H, sea, land = _land_sea(ev)
    tide = float(cfg['seaLevel'].get('tideMeters', 1.5))
    low = -tide / 2
    lime = ev.get('mat_limestone', np.zeros_like(H))
    reef = sea & (lime > 0.5)
    flat = reef & (H > low - 1)
    living = sea & (H > -20) & (lime > 0.5)
    a = cell * cell / 1e6
    carb = ev['sand'] * ev.get('carbonateShare', np.zeros_like(H))
    shore = land & (nd.distance_transform_edt(~sea) * cell <= 120)
    where = {'reef flat': flat, 'deeper sea': sea & ~flat, 'shore (120 m)': shore, 'inland': land & ~shore}
    tot = carb.sum() * a
    pf = float(os.environ.get('LAB_PF_MM', 0.5)) / 1000 * 1000 * living.sum() * a   # Mm3 a kyr
    print(f'parrotfish: lobed cone, {steps} steps at {cell:.0f} m; tide {tide} m; sandShare {cfg["reef"]["sandShare"]}')
    print(f'  reef under the sea {reef.sum() * a:.1f} km2: at its ceiling (flat) {flat.sum() * a:.1f} km2 ({flat.sum() / max(reef.sum(), 1):.0%}, making no sand in the model), '
          f'still growing {(reef & ~flat).sum() * a:.1f} km2; living reef to 20 m {living.sum() * a:.1f} km2')
    print(f'  carbonate sand the run left {tot:.1f} Mm3: ' + ', '.join(f'{k} {(carb[m].sum() * a) / max(tot, 1e-9):.0%}' for k, m in where.items()))
    print(f'  grazing at {os.environ.get("LAB_PF_MM", 0.5)} mm/yr over the living reef: {pf:.1f} Mm3 a kyr ({pf / max(tot, 1e-9):.1%} of the run whole stock a kyr)')
    M('reef_km2', reef.sum() * a); M('flat_share', flat.sum() / max(reef.sum(), 1)); M('carb_sand_mm3', tot)
    M('carb_shore_share', carb[shore].sum() * a / max(tot, 1e-9)); M('graze_mm3_kyr', pf)


# ---------------------------------------------------------------- the flow field (a prototype: the process is missing)
def lab_flowfield(cfg):
    """The lava flow field's mosaic (a prototype; construct records no kind
    per flow). One shield built by construction alone (LAB_KM3, default
    the config's volume, LAB_CELLS 700, LAB_STEPS 300); every flow recorded as it is
    laid (construct._flow wrapped: the cells it covered, its volume and
    vent). Pahoehoe or 'a'a by a strain-rate proxy: 'a'a where (slope /
    LAB_AA_DEG, default 4 deg) x (volume / the mean eruption)^0.5 x (1 +
    distance from the vent / LAB_AA_KM, default 10 km: cooling stiffens it)
    > 1; real 'a'a takes the steep flanks, the big fast eruptions and the
    far reaches, pahoehoe the gentle ground near the vents (Peterson and
    Tilling 1980). Kipuka: older ground a flow surrounds and leaves
    (Mauna Loa: 0.01-10 km2). Metrics: the 'a'a share of the surface by
    slope and distance, kipuka count and size, the surface's age mosaic."""
    import construct as C_
    total = int(os.environ.get('LAB_STEPS', 300)); n = int(os.environ.get('LAB_CELLS', 700))
    lc = cfg['construction']['flows']['gridMeters']
    c0 = n // 2 * lc
    aa_deg, aa_km = float(os.environ.get('LAB_AA_DEG', 4)), float(os.environ.get('LAB_AA_KM', 10))
    V0 = cfg['construction']['flows']['eruptionKm3'] * 1e9
    kind = np.zeros(n * n, np.int8)   # the surface's kind: 0 none, 1 pahoehoe, 2 'a'a
    stats = {'flows': 0, 'kipuka': []}
    orig = C_._flow
    def flow(H, vent, V, area, cell, *a):
        L = a[0]
        out = a[8]
        before = out.copy()
        kept = orig(H, vent, V, area, cell, *a)
        cov = (out - before) > 0.05
        if cov.any():
            W = H.shape[1]
            vy, vx = divmod(vent, W)
            yy, xx = np.nonzero(cov)
            sy, sx = np.gradient(H, cell)
            sl = np.degrees(np.arctan(np.hypot(sy[yy, xx], sx[yy, xx])))
            d = np.hypot(yy - vy, xx - vx) * cell / 1e3
            aa = (sl / aa_deg) * np.sqrt(max(V, 1.0) / V0) * (1 + d / aa_km) > 1
            kind[yy * W + xx] = np.where(aa, 2, 1)
            y0, y1, x0, x1 = yy.min(), yy.max() + 1, xx.min(), xx.max() + 1
            box = cov[y0:y1, x0:x1]
            holes = nd.binary_fill_holes(box) & ~box
            if holes.any():
                lab_, k = nd.label(holes)
                cnt = np.bincount(lab_.ravel())[1:]
                above = nd.maximum(H[y0:y1, x0:x1], lab_, np.arange(1, k + 1)) > L   # on land
                # at least 4 cells: a flow's patchy edge leaves single-cell gaps
                stats['kipuka'] += list(cnt[(cnt >= 4) & above] * cell * cell / 1e6)
            stats['flows'] += 1
        return kept
    C_._flow = flow
    try:
        t0 = time.time()
        h, fl, con, sunk, Cc = _build(cfg, [(c0, c0)], total, n, lava_km3=float(os.environ.get('LAB_KM3', cfg['construction']['volcano']['volumeKm3'])))
    finally:
        C_._flow = orig
    k2 = kind.reshape(n, n)
    land = h > 0
    sl = _slope_deg(h, Cc)
    r = np.hypot(*(np.mgrid[0:n, 0:n] * Cc - c0)) / 1e3
    kp = np.array(stats['kipuka'])
    print(f'flowfield: {time.time() - t0:.0f} s, {stats["flows"]} flows recorded, {total} steps; top {h.max():.0f} m; aa at {aa_deg} deg, {aa_km} km')
    on = land & (k2 > 0)
    print(f'  land surface: aa {np.mean(k2[on] == 2):.0%}, pahoehoe {np.mean(k2[on] == 1):.0%}')
    for lo, hi in ((0, 2), (2, 5), (5, 10), (10, 90)):
        m = on & (sl >= lo) & (sl < hi)
        if m.any():
            print(f'    slope {lo:2d}-{hi:2d} deg: aa {np.mean(k2[m] == 2):.0%} of {m.sum() * Cc * Cc / 1e6:.0f} km2')
    for lo, hi in ((0, 5), (5, 15), (15, 30), (30, 99)):
        m = on & (r >= lo) & (r < hi)
        if m.any():
            print(f'    {lo:2d}-{hi:2d} km from the summit: aa {np.mean(k2[m] == 2):.0%}')
    if kp.size:
        print(f'  kipuka made: {kp.size}, size p50/p90/max {np.median(kp):.2f}/{np.percentile(kp, 90):.2f}/{kp.max():.1f} km2 '
              f'(4 cells and more, on land)')
    M('aa_share', float(np.mean(k2[on] == 2)) if on.any() else 0.0); M('kipuka', int(kp.size)); M('kipuka_p50_km2', float(np.median(kp)) if kp.size else 0.0)
    _fig('flowfield', [('img', (np.where(land, k2.astype(float), np.nan), "pahoehoe (1), 'a'a (2)", 'coolwarm'))])


# ---------------------------------------------------------------- storms (a prototype: the process is missing)
def lab_storms(cfg):
    """Rare storms (a prototype; the model's coast works on averaged rates,
    no events). On a coast lab's result (LAB_NPZ, default the record +
    sinking + retreat 100 run: height and cell), along 360 rays from the
    cone's centre: each year's largest waves (LAB_YEARS, default 10000: the
    Holocene) from a Gumbel law (mode LAB_HS 6 m, scale LAB_HSCALE 1.5 m:
    Hawai'i's winter swell), drawn by a fixed hash (one world, no
    randomness); each runs up LAB_RUNUP (default 1.0) x its height and
    throws blocks (LAB_BLOCK_M3, default 0.01 m3 a metre of shore per metre
    of wave above LAB_HMOVE, default 8 m: what moves metre-sized blocks off
    a platform; Nott 2003) to the farthest ground it reaches. Real:
    boulder ridges +3-6 m on Pacific atoll and basalt coasts; cliff-top
    storm deposits to tens of metres on the exposed Atlantic (Aran
    Islands: Cox et al. 2012). Metrics: rays with a ridge, ridge crest
    height and distance from the shore, rays whose cliff stands above the
    largest run-up (blocks only at its foot)."""
    p = os.environ.get('LAB_NPZ') or procutil.work('labs', 'sea-sub-cr100', 'lab-coast.npz')
    z = np.load(p)
    H, cell = z['height'].astype(np.float64), float(z['cell'])
    n = H.shape[0]
    c0 = (n // 2) * cell
    years = int(os.environ.get('LAB_YEARS', 10000))
    mode, scale = float(os.environ.get('LAB_HS', 6)), float(os.environ.get('LAB_HSCALE', 1.5))
    runup, hmove, blk = float(os.environ.get('LAB_RUNUP', 1.0)), float(os.environ.get('LAB_HMOVE', 8)), float(os.environ.get('LAB_BLOCK_M3', 0.01))
    # one fixed hash per year: the Gumbel quantile of a golden-ratio sequence (no random draws)
    u = (np.arange(1, years + 1) * 0.6180339887498949) % 1.0
    u = np.clip(u, 1e-9, 1 - 1e-9)
    hs = mode - scale * np.log(-np.log(u))
    hs_top = np.sort(hs)[-1]
    step = cell / 2
    ridges, tall, crest_h, crest_d, feet = 0, 0, [], [], []
    for k in range(360):
        a = np.radians(k)
        rr = np.arange(0, c0 - 2 * cell, step)
        ys = np.clip(((c0 + rr * np.cos(a)) / cell).astype(int), 0, n - 1)
        xs = np.clip(((c0 + rr * np.sin(a)) / cell).astype(int), 0, n - 1)
        prof = H[ys, xs][::-1]   # from the sea inland
        land = np.nonzero(prof > 0)[0]
        if land.size == 0:
            continue
        i0 = land[0]
        dep = np.zeros(prof.size)
        foot_ = 0.0
        cliff = prof[i0:i0 + int(300 / step)].max() if i0 < prof.size else 0
        for h in hs[hs > hmove]:
            R = runup * h
            above = np.nonzero(prof[i0:] > R)[0]
            if above.size and above[0] == 0:
                foot_ += blk * (h - hmove)   # the shore itself stands above the run-up: blocks stay at its foot
                continue
            j = i0 + (above[0] - 1 if above.size else prof.size - 1 - i0)
            dep[j] += blk * (h - hmove)   # m3 per metre of shore, at the run-up limit
        if cliff > runup * hs_top:
            tall += 1
        feet.append(foot_)
        if dep.sum() > 0:
            j = int(np.argmax(dep))
            th = dep[j] / step
            if th > 0.5:
                ridges += 1
                crest_h.append(prof[j] + th); crest_d.append((j - i0) * step)
    print(f'storms: {p}, {years} years; largest wave {hs_top:.1f} m (run-up {runup * hs_top:.1f} m), {np.sum(hs > hmove)} years above {hmove} m')
    print(f'  rays with a boulder ridge (> 0.5 m of blocks): {ridges} of 360; crest height p50/p90 {np.median(crest_h) if crest_h else 0:.1f}/'
          f'{np.percentile(crest_h, 90) if crest_h else 0:.1f} m, distance from the shore p50 {np.median(crest_d) if crest_d else 0:.0f} m')
    print(f'  rays whose cliff (within 300 m) stands above the largest run-up: {tall} of 360; blocks left at a plunging shore p50 {np.median(feet):.1f} m3 a metre')
    M('ridge_rays', ridges); M('crest_h_p50', float(np.median(crest_h)) if crest_h else 0.0); M('tall_cliff_rays', tall); M('largest_wave_m', float(hs_top))


# ---------------------------------------------------------------- perched water (a prototype: the process is missing)
def lab_perched(cfg):
    """Water perched on a tight bed (a prototype; groundwater is one aquifer).
    The groundwater lab's cone (LAB_CELL 90, LAB_STEPS 100; LAB_EVCACHE
    reads a kept run) with one buried ash bed (an aquitard): LAB_BED_DEPTH
    (default 30) m under the ground, between LAB_BED_LO and LAB_BED_HI m
    (default 600-1800: the band of the old ash), passing LAB_LEAK (default
    0.2) of the recharge down; the rest runs along it in the rock above
    (transmissivity LAB_PERCH_T, default 1e5 m2/yr: ~10 m/day through
    30 m) to where a valley cuts through it: a spring line on the valley
    walls at the bed's height. Real: perched water on Pahala ash and soil
    horizons; the windward valleys' perennial streams fed high up (Kohala,
    East Maui; Mink and Lau); Waipi'o's springs. Metrics: springs (cells
    where the perched water comes out), their heights and output, against
    the basal water's springs on the same cone (which come out only near
    the coast or where valleys reach the dike-held water)."""
    import groundwater
    cell = float(os.environ.get('LAB_CELL', 90))
    steps = int(os.environ.get('LAB_STEPS', 100))
    t0 = time.time()
    ev, h0, r, n, c0 = _cone(cfg, 12000.0, 2000.0, cell, steps)
    H = ev['height']
    sea = erode.drowned(H, ev['edge'], 0.0) | ev['edge']
    land = ~sea
    gw = cfg['groundwater']
    eco = json.load(open(os.path.join(os.path.dirname(HERE), 'ecology.json')))
    gy, gx = np.gradient(H, cell)
    slope = np.hypot(gx, gy)
    P, pet = groundwater.climate(H, ev['rain'], eco['climate'])
    R_, _ = groundwater.recharge(P, pet, ev['soil'], slope, gw)
    R_ = np.where(sea, 0.0, R_)
    T = groundwater.transmissivity(ev['soil'], ev['coarse'], ev['saprolite'], ev['hard'], gw, ev['alluvium'], None)
    # the basal water, for comparison
    Hb, seep_b = groundwater.solve(H, T, R_, sea, np.where(sea, 0.0, H), cell, gw['iterations'], log=lambda *a: None)
    # the bed: the old surface, buried; a smoothed copy of today's ground, LAB_BED_DEPTH under it, in its band
    d = float(os.environ.get('LAB_BED_DEPTH', 30)); lo, hi = float(os.environ.get('LAB_BED_LO', 600)), float(os.environ.get('LAB_BED_HI', 1800))
    smooth = erode.lowpass(H, cell, 1500.0)
    bed = smooth - d
    inband = land & (bed > lo) & (bed < hi)
    cut = inband & (H <= bed + 1.0)   # where a valley has cut down through it
    under = inband & ~cut
    leak = float(os.environ.get('LAB_LEAK', 0.2))
    # the rock above the bed: LAB_PERCH_T m2/yr (default 1e5: ~10 m/day through 30 m), uniform (held cells are identity rows)
    Tp_ = np.full(H.shape, float(os.environ.get('LAB_PERCH_T', 1e5)))
    held = ~under   # off the bed (beyond its band, or where it is cut) the perched water drains: held at the bed
    Hp, seep_p = groundwater.solve(np.where(under, H, bed), Tp_, np.where(under, (1 - leak) * R_, 0.0), held, bed, cell,
                                    gw['iterations'], log=lambda *a: None)
    # what leaves the bed at its cut edges: the perched water's springs (the inflow to held cells beside the bed)
    q = (groundwater._system(Tp_, np.zeros_like(held), cell) @ Hp.ravel()).reshape(H.shape)
    edge_cells = cut & nd.binary_dilation(under)
    spring = edge_cells & (q > 0)
    out = np.where(spring, q, 0.0) * cell * cell / 1e6   # Mm3 a year
    a = cell * cell / 1e6
    bs = land & (seep_b > 0)
    print(f'perched: {time.time() - t0:.0f} s; cone 2000 m, {steps} steps at {cell:.0f} m; a bed {d:.0f} m down, {lo:.0f}-{hi:.0f} m, leaking {leak:.0%}')
    print(f'  the bed under {under.sum() * a:.0f} km2, cut through by valleys on {cut.sum() * a:.1f} km2')
    print(f'  perched springs: {int(spring.sum())} cells at heights p10/50/90 '
          f'{np.percentile(H[spring], [10, 50, 90]).round(0) if spring.any() else "-"} m, {out.sum():.2f} Mm3 a year')
    print(f'  basal springs (one aquifer): {int(bs.sum())} cells at heights p10/50/90 {np.percentile(H[bs], [10, 50, 90]).round(0) if bs.any() else "-"} m, '
          f'{(seep_b[bs] * cell * cell / 1e6).sum():.2f} Mm3 a year')
    print(f'  (recharge on the bed p50 {np.median(R_[under]):.3g} m/yr; perched transmissivity p50 {np.median(Tp_[under]):.3g} m2/yr; '
          f'basal p50 {np.median(T[land]):.3g}; perched head over the bed max {np.max((Hp - bed)[under]) if under.any() else 0:.2f} m)')
    pw = under & (Hp - bed > 1)
    print(f'  perched water > 1 m deep over {pw.sum() * a:.0f} km2 ({pw.sum() / max(under.sum(), 1):.0%} of the bed), p50 {np.median((Hp - bed)[pw]) if pw.any() else 0:.1f} m')
    M('perched_springs', int(spring.sum())); M('perched_spring_h_p50', float(np.median(H[spring])) if spring.any() else 0.0)
    M('perched_mm3_yr', float(out.sum())); M('basal_spring_h_p50', float(np.median(H[bs])) if bs.any() else 0.0)


# ---------------------------------------------------------------- seagrass (a prototype: the process is missing)
def lab_seagrass(cfg):
    """Seagrass meadows (a prototype; nothing grows on the sea floor but the
    reef). On a kept reef lab run (LAB_NPZ, default the record + sinking
    reef run's arrays at 60 m): seagrass where the bed is soft (sand or mud
    over LAB_SOFT_M, default 0.2 m, not reef rock), sheltered (wave
    exposure under LAB_EXPO, default 0.5), and the light at the bottom is
    over LAB_LIGHT (default 0.11 of the surface's: Duarte 1991's depth
    limit) under attenuation LAB_KD /m (default 0.12: clear tropical
    lagoon; the rivers' mud in the water, seaFines, darkens it by
    LAB_KMUD per m of mud, default 0.05). Real: Thalassia and Halodule
    meadows in Pacific lagoons to ~10-20 m; Halophila deeper in clear
    water; none on exposed surf or reef rock. Metrics: meadow area by
    depth band, the lagoon's share, the deepest meadow."""
    p = os.environ.get('LAB_NPZ') or procutil.work('labs', 'reef-mg05c', 'ev.npz')
    z = np.load(p)
    cell = float(os.environ.get('LAB_CELL', 60))
    H = z['height'].astype(np.float64)
    n = H.shape[0]
    e = np.ones(H.shape, bool); e[1:-1, 1:-1] = False
    edge = nd.distance_transform_edt(~e) * cell < 1000
    sea = erode.drowned(H, edge, 0.0) | edge
    depth = np.where(sea, -H, 0.0)
    loose = z['soil'] - z['coarse']
    soft = sea & (loose > float(os.environ.get('LAB_SOFT_M', 0.2)))
    ex = erode._exposure(sea, cell, cfg, cfg['seafloor'])[0]
    calm = ex < float(os.environ.get('LAB_EXPO', 0.5))
    kd = float(os.environ.get('LAB_KD', 0.12)) + float(os.environ.get('LAB_KMUD', 0.05)) * z['seaFines']
    light = np.exp(-kd * depth)
    lit = light > float(os.environ.get('LAB_LIGHT', 0.11))
    grass = sea & ~edge & soft & calm & lit & (depth > 0.5)
    a = cell * cell / 1e6
    print(f'seagrass: {p}, {H.shape} at {cell:.0f} m; Kd {os.environ.get("LAB_KD", 0.12)} /m: light limit at {np.log(1 / float(os.environ.get("LAB_LIGHT", 0.11))) / float(os.environ.get("LAB_KD", 0.12)):.0f} m in clear water')
    print(f'  meadows {grass.sum() * a:.1f} km2; deepest {depth[grass].max() if grass.any() else 0:.1f} m; '
          f'the sea 0-20 m: {np.sum(sea & ~edge & (depth > 0.5) & (depth < 20)) * a:.1f} km2, of it soft {np.sum(soft & (depth > 0.5) & (depth < 20)) * a:.1f}, calm {np.sum(sea & calm & (depth > 0.5) & (depth < 20)) * a:.1f}')
    for lo, hi in ((0.5, 3), (3, 8), (8, 15), (15, 30)):
        m = sea & ~edge & (depth >= lo) & (depth < hi)
        print(f'    {lo:4.1f}-{hi:2d} m: sea {m.sum() * a:6.1f} km2, meadow {np.sum(grass & m) * a:5.1f} km2 ({np.sum(grass & m) / max(m.sum(), 1):.0%}); '
              f'soft {np.sum(soft & m) / max(m.sum(), 1):.0%}, calm {np.sum(calm & m) / max(m.sum(), 1):.0%}')
    M('seagrass_km2', grass.sum() * a); M('seagrass_deepest_m', float(depth[grass].max()) if grass.any() else 0.0)
    _fig('seagrass', [('img', (np.where(sea, grass * 1.0 + 0.2 * soft, np.nan), 'meadow (1), soft bed (0.2)', 'Greens'))])


# ---------------------------------------------------------------- surface age: succession and soils (prototypes)
def _ages(bake):
    """A bake's land at 60 m: (height, years since the ground was last made, rain mm, tree cover 0..1, cell).
    surfaceAge counts steps since the last lava (or sea): within a step a cell's
    age is spread by a fixed hash (one world, no random draws), over LAB_KYR_PER_STEP
    (default 2.67: the record's 2400 kyr over 900 steps)."""
    meta = json.load(open(os.path.join(bake, 'island.meta.json')))
    f = max(1, int(round(60 / meta['metersPerSample'])))
    v = np.load(os.path.join(bake, 'volume.npz'))
    e = np.load(os.path.join(bake, 'ecology.npz'))
    H = v['height'][::f, ::f].astype(np.float64)
    A = v['surfaceAge'][::f, ::f].astype(np.float64)
    yy, xx = np.mgrid[0:H.shape[0], 0:H.shape[1]]
    hsh = ((yy * 73856093) ^ (xx * 19349663)) % 1000003 / 1000003.0
    kyr = float(os.environ.get('LAB_KYR_PER_STEP', 2.67))
    years = (np.maximum(A - 1, 0) + hsh) * kyr * 1000
    rain = e['field_rain'][::f, ::f].astype(np.float64)
    tc = e['tree_cover'][::f, ::f].astype(np.float64) / 255
    return H, years, rain, tc, meta['metersPerSample'] * f


def lab_succession(cfg):
    """Primary succession on dated ground (a prototype; the ecology reads no
    surface age). On a bake (LAB_BAKE) with each cell's years since its
    last lava (_ages): bare lava until pioneers take it, in LAB_WET_YR
    (default 150) years at 2500 mm of rain and slower as it dries (x
    (2500 / rain)^LAB_DRY_EXP, default 1.5: on dry Kona flows lichen and
    a few shrubs after centuries); a closed forest at LAB_CLOSE (default
    4) x that. Real: 'ohi'a and ferns on Kilauea's wet flows within
    decades, forest by ~300-400 years (Thurston); dry flows stay open for
    millennia (flora/succession.json, pathways wet_primary, dry_primary).
    Metrics: the land that should be bare lava and still pioneer, by rain;
    the model's tree cover there now."""
    bake = os.environ.get('LAB_BAKE', os.path.join(os.path.dirname(HERE), 'out'))
    H, years, rain, tc, cell = _ages(bake)
    land = H > 1
    t_p = float(os.environ.get('LAB_WET_YR', 150)) * (2500 / np.maximum(rain, 100)) ** float(os.environ.get('LAB_DRY_EXP', 1.5))
    close = float(os.environ.get('LAB_CLOSE', 4))
    bare = land & (years < t_p)
    pioneer = land & ~bare & (years < close * t_p)
    a = cell * cell / 1e6
    print(f'succession: bake {bake} at {cell:.0f} m; {os.environ.get("LAB_KYR_PER_STEP", 2.67)} kyr a step; land {land.sum() * a:.0f} km2')
    print(f'  surface younger than 1 kyr {np.mean(years[land] < 1000):.0%}, 10 kyr {np.mean(years[land] < 1e4):.0%}, 100 kyr {np.mean(years[land] < 1e5):.0%}')
    print(f'  should be bare lava {bare.sum() * a:.0f} km2 ({bare.sum() / land.sum():.0%}), pioneer {pioneer.sum() * a:.0f} km2; '
          f'the model tree cover on them p50 {np.median(tc[bare]) if bare.any() else 0:.0%} / {np.median(tc[pioneer]) if pioneer.any() else 0:.0%} '
          f'(elsewhere {np.median(tc[land & ~bare & ~pioneer]):.0%})')
    for lo, hi in ((0, 500), (500, 1500), (1500, 3000), (3000, 20000)):
        m = land & (rain >= lo) & (rain < hi)
        if m.any():
            print(f'    rain {lo:5d}-{hi:5d} mm: land {m.sum() * a:5.0f} km2, bare {np.sum(bare & m) / m.sum():.0%}, pioneer {np.sum(pioneer & m) / m.sum():.0%}; '
                  f'pioneering takes p50 {np.median(t_p[m]):.0f} yr')
    M('bare_lava_share', bare.sum() / land.sum()); M('pioneer_share', pioneer.sum() / land.sum()); M('tree_on_bare', float(np.median(tc[bare])) if bare.any() else 0.0)


def lab_substrate(cfg):
    """Soils by age and rain (a prototype; the model's soil is a depth, not a
    kind). On a bake's dated ground (_ages) and its rain: the Hawaiian
    chronosequence (Vitousek's Long Substrate Age Sequence, Chadwick et
    al. 1999): fresh lava (< LAB_FRESH yr, default 300); andisols (young
    volcanic soils, allophane, nitrogen-limited) to LAB_ANDI (default
    150 kyr); then in the wet (> LAB_WET_MM, default 2500) leached to
    ultisols and to oxisols past LAB_OXI (default 1.5 Myr: Kaua'i's
    Koke'e, phosphorus-limited), in the dry mollisols and aridisols
    (rain under LAB_DRY_MM, default 750). Metrics: the land by soil
    order, against the island's age mosaic."""
    bake = os.environ.get('LAB_BAKE', os.path.join(os.path.dirname(HERE), 'out'))
    H, years, rain, tc, cell = _ages(bake)
    land = H > 1
    fresh, andi, oxi = float(os.environ.get('LAB_FRESH', 300)), float(os.environ.get('LAB_ANDI', 150e3)), float(os.environ.get('LAB_OXI', 1.5e6))
    wet, dry = float(os.environ.get('LAB_WET_MM', 2500)), float(os.environ.get('LAB_DRY_MM', 750))
    order = np.full(H.shape, '', dtype=object)
    order[land & (years < fresh)] = 'fresh lava'
    mid = land & (years >= fresh)
    order[mid & (years < andi)] = 'andisol'
    old = mid & (years >= andi)
    order[old & (rain >= wet) & (years >= oxi)] = 'oxisol'
    order[old & (rain >= wet) & (years < oxi)] = 'ultisol'
    order[old & (rain < wet) & (rain >= dry)] = 'mollisol'
    order[old & (rain < dry)] = 'aridisol'
    a = cell * cell / 1e6
    print(f'substrate: bake {bake} at {cell:.0f} m; land {land.sum() * a:.0f} km2; oldest ground {years[land].max() / 1e3:.0f} kyr')
    for k in ('fresh lava', 'andisol', 'ultisol', 'oxisol', 'mollisol', 'aridisol'):
        m = order == k
        print(f'    {k:10s}: {m.sum() * a:6.0f} km2 ({m.sum() / land.sum():.0%}); rain p50 {np.median(rain[m]) if m.any() else 0:.0f} mm')
        M(f'soil_{k.replace(" ", "_")}', m.sum() / land.sum())
    print('  (Hawai\'i island: mostly andisols and histosols on young flows; oxisols only on Kaua\'i and old O\'ahu)')


# ---------------------------------------------------------------- caldera (a prototype: the process is missing)
def lab_caldera(cfg):
    """A summit caldera (a prototype; construct has no reservoir). One shield
    built by construction alone (the config's volume, 700 cells, 300
    steps); every LAB_CYCLE (default 10) steps the summit reservoir (at
    LAB_RES_DEPTH, default 2.5 km: Kilauea's ~1-3 km) drains LAB_DRAIN
    (default 0.05) of the lava the volcano erupted in those steps sideways
    (a rift intrusion, a flank eruption far down), and its roof drops: a
    piston over a ring fault of radius LAB_RING_SHARE (default 0.8) x the
    reservoir's depth, its floor down by the drained volume over its area.
    The summit vents (construct's summitShare) refill it. Real: Kilauea's
    caldera 3 x 5 km, ~100-500 m deep across its cycles (2018: ~0.8 km3,
    the floor down ~500 m in 3 months); Mokuaweoweo 3 x 5 km, 180 m.
    Metrics: the caldera's depth (its rim over its floor) and width at
    the end, and through the run (filled or open); the drop per cycle."""
    total = int(os.environ.get('LAB_STEPS', 300)); n = int(os.environ.get('LAB_CELLS', 700))
    cyc = int(os.environ.get('LAB_CYCLE', 10)); drain = float(os.environ.get('LAB_DRAIN', 0.05))
    dres = float(os.environ.get('LAB_RES_DEPTH', 2500)); ring = float(os.environ.get('LAB_RING_SHARE', 0.8)) * dres
    cc = cfg['construction']
    cc['flexure']['share'] = 0.0
    cc['postshield']['enabled'] = False
    cc.setdefault('vertical', {}).update(coreShare=0.0, underplateShare=0.0, swellMeters=0.0, spreadShare=0.0)
    cc['volcano']['lifeShare'] = 0.6
    C = cc['flows']['gridMeters']
    c0 = n // 2 * C
    con = construct.Construction(cc, [(c0, c0)], total)
    shape = (n, n)
    b = con.floor(shape, C)
    z = np.zeros(shape)
    s, g, w, a, sa, last, uplift = (z.copy() for _ in range(7))
    stk = timeline.Stack(shape)
    edge = np.zeros(shape, bool); edge[:2] = edge[-2:] = True; edge[:, :2] = edge[:, -2:] = True
    con.grids(shape, C, b, uplift)
    Y, X = np.mgrid[0:n, 0:n] * C
    t0 = time.time()
    erupted0, hist, drops = 0.0, [], []
    for t in range(total):
        con.step(t, b, s, g, w, a, sa, stk, last, uplift, 0.0, edge, C)
        if (t + 1) % cyc == 0:
            er = sum(v['erupted'] for v in con.v)
            V = drain * (er - erupted0); erupted0 = er
            v0 = con.v[0]
            # the summit: the highest ground near the vent centre
            r = np.hypot(Y - v0['z'], X - v0['x'])
            inside = r < ring
            if V > 0 and inside.any():
                dz = V / (inside.sum() * C * C)
                b[inside] -= dz
                drops.append(dz)
        if (t + 1) % 10 == 0:
            v0 = con.v[0]
            r = np.hypot(Y - v0['z'], X - v0['x'])
            h = b + s
            rim = np.percentile(h[(r > ring) & (r < ring + 1500)], 90)
            floor = np.median(h[r < ring * 0.5])
            hist.append((t + 1, h.max(), rim - floor))
    h = b + s
    v0 = con.v[0]
    r = np.hypot(Y - v0['z'], X - v0['x'])
    rim = np.percentile(h[(r > ring) & (r < ring + 1500)], 90)
    pit = (r < ring + 1500) & (h < rim - 50)
    lab_, k = nd.label(pit)
    width = 0.0
    if k:
        big = lab_ == (np.argmax(np.bincount(lab_.ravel())[1:]) + 1)
        ys, xs = np.nonzero(big)
        width = max(ys.ptp(), xs.ptp()) * C
    print(f'caldera: {time.time() - t0:.0f} s, {total} steps; drain {drain:.1%} of each {cyc} steps of lava; ring {ring / 1e3:.1f} km; top {h.max():.0f} m')
    print(f'  drop per cycle p50/max {np.median(drops) if drops else 0:.0f}/{max(drops) if drops else 0:.0f} m; at the end: depth (rim over floor) {rim - np.median(h[r < ring * 0.5]):.0f} m, '
          f'width {width / 1e3:.1f} km (Kilauea 3 x 5 km, 100-500 m; Mokuaweoweo 180 m)')
    open_ = [d for (_, _, d) in hist]
    print('  depth through the run (every 10 steps): ' + ' '.join(f'{d:.0f}' for d in open_[::3]))
    M('caldera_depth_m', float(rim - np.median(h[r < ring * 0.5]))); M('caldera_width_km', width / 1e3); M('drop_p50_m', float(np.median(drops)) if drops else 0.0)
    _fig('caldera', [('shade', (h, C, h.min(), h.max(), 'the shield and its caldera'))])


# ---------------------------------------------------------------- waterfalls (a prototype: the process is missing)
def _lips_run(z0, x, A, rock, soft_strip, cell, K, kyr, base_n, kp, hmin, rain, kblock, log_every=2000):
    """A stream profile whose falls are objects (the waterfalls lab's lips):
    a fall is a lip cell i with its plunge pool at i-1; its height h the
    drop from the lip to the pool's bed. Each year the jet's work on the
    pool, W = q h (q the discharge per metre of channel width: rain x area
    / width, width 3 m x (area km2)^0.5), first wears the blocks lying in
    the pool (the hard rock's rate, kp x hard x W, over the pool's length),
    then, with the pool clear, scours its bed at kp x k(rock) x W (Lamb et
    al. 2007: falls retreat by plunge-pool erosion and the face's collapse,
    and the collapsed blocks must be removed first). When the pool is a
    block (one cell) deeper than the bed below it, the face is undermined
    and falls: the lip moves one cell upstream, the face's cell drops to
    the bed below, the old pool fills with the rubble and the rest lies in
    the new pool as blocks. A
    lip in soft rock can't stand: it strips back to the hard core under it.
    Everywhere else stream power (E = K k A^0.5 S). A new fall is born
    where a step steeper than hmin m between cells appears; a fall lower
    than hmin / 2 is no longer one. -> (z, falls, history)."""
    z = z0.copy()
    nx = z.size
    width = 3.0 * np.sqrt(A / 1e6)
    q = rain * A / width
    falls = []   # dicts: i (lip), B (blocks, m2 a metre of width), born (yr), x0 (m), hist [(yr, x, h)]
    dt = 10.0
    hist = []
    for it in range(int(kyr * 1000 / dt)):
        yr = it * dt
        # new falls: steps over hmin not already a fall's lip or pool
        busy = set()
        for f in falls:
            busy.update((f['i'] - 1, f['i'], f['i'] + 1))
        step = np.nonzero(z[1:] - z[:-1] > hmin)[0] + 1
        for i in step:
            if i not in busy and i >= base_n:
                falls.append({'i': int(i), 'B': 0.0, 'born': yr, 'x0': x[i], 'hist': []})
                busy.update((i - 1, i, i + 1))
        # stream power off the falls
        S = np.maximum((z[1:] - z[:-1]) / cell, 0)
        k_ = rock(z[1:], x[1:])
        E = K * k_ * np.sqrt(A[1:]) * S
        fix = np.zeros(nx, bool)
        for f in falls:
            fix[f['i']] = fix[f['i'] - 1] = True
        E[fix[1:]] = 0
        z[1:] -= np.minimum(E * dt, np.maximum(z[1:] - z[:-1], 0) * 0.5)
        z[:base_n] = np.minimum(z[:base_n], z0[:base_n])
        z[0] = z0[0]
        keep = []
        for f in falls:
            i, j = f['i'], f['i'] - 1
            # a soft lip strips to the hard core beneath it
            u = soft_strip(z[i], x[i])
            if u is not None:
                z[i] -= u
            h = z[i] - z[j]
            if h < hmin / 2 or j < 1:
                continue
            W = q[j] * h
            wear = kp * kblock * W * dt * cell
            if f['B'] > 0:
                f['B'] = max(f['B'] - wear, 0.0)
            else:
                z[j] -= kp * float(rock(np.array([z[j]]), np.array([x[j]]))[0]) * W * dt
            zd = z[j - 1]
            if zd - z[j] >= cell and i + 1 < nx:
                # the face falls: the lip moves a cell upstream
                # the face falls to the bed below; the old pool fills with its rubble; the rest lies
                # in the new pool as blocks (the new pool starts at the bed's level: it must be cut again)
                vol = (z[i] - zd) * cell
                fill = (zd - z[j]) * cell
                z[i] = zd
                z[j] = zd
                f['B'] += max(vol - fill, 0.0)
                f['i'] = i + 1
                f['hist'].append((yr, x[i + 1], z[i + 1] - z[i]))
            keep.append(f)
        # a fall that has climbed into the pool of the one above merges with it
        keep.sort(key=lambda f: -f['i'])
        falls = []
        for f in keep:
            if not falls or f['i'] < falls[-1]['i'] - 1:
                falls.append(f)
        if it % log_every == 0:
            hist.append((yr, [(x[f['i']], z[f['i']] - z[f['i'] - 1]) for f in falls]))
    return z, falls, hist


def lab_waterfalls(cfg):
    """Knickpoints at a hard cap over soft rock (a prototype; the model has
    no undercutting, so a hard layer makes a steep reach, never a fall).
    A stream's long profile (LAB_LEN km, default 12, cells of LAB_CELL m,
    default 30; drainage growing downstream as Hack's law, A = 0.3 L^1.7
    km2) cut into a pile of flows LAB_FLOW m thick (default 8): each a hard
    core (erodibility x LAB_HARD, default 0.1) over a soft base of clinker
    or ash LAB_SOFT m thick (default 2), the pile dipping seaward LAB_DIP
    deg (default 3); the base level drops LAB_DROP m (default 200) at the
    mouth at the start (a sea cliff cut back, or a sea-level fall), then
    the stream cuts back: stream power E = K k(rock) A^0.5 S each year
    (K LAB_K, default 2e-5), run LAB_KYR (default 200) kyr. With
    undercutting on (LAB_UNDERCUT, default 1): where the bed below a hard
    lip has been cut into the soft base, the lip falls at the soft rock's
    rate (a fall's face retreats as its plunge pool eats the base). Real:
    Hawai'i's stepped stream profiles, falls at every few flows' hard
    cores (Akaka, 135 m; Hi'ilawe, 440 m at Waipi'o's head). Metrics: falls
    (drops > 20 m steeper than 35 deg over the profile), their heights,
    the knickpoint's retreat; off and on."""
    Lk = float(os.environ.get('LAB_LEN', 12)); cell = float(os.environ.get('LAB_CELL', 30))
    flow, soft, dip = float(os.environ.get('LAB_FLOW', 8)), float(os.environ.get('LAB_SOFT', 2)), float(os.environ.get('LAB_DIP', 3))
    hard_k, K, drop = float(os.environ.get('LAB_HARD', 0.1)), float(os.environ.get('LAB_K', 2e-5)), float(os.environ.get('LAB_DROP', 200))
    kyr = int(os.environ.get('LAB_KYR', 200))
    x = np.arange(0, Lk * 1000, cell)        # from the mouth upstream
    nx = x.size
    A = 0.3 * ((Lk * 1000 - x) / 1000) ** 1.7 * 1e6 + cell * cell   # m2: the most at the mouth
    z0 = 50 + x * np.tan(np.radians(4))
    def rock(zz, xx=None):   # erodibility at height zz in the dipping pile (cells 1..): soft in the bottom LAB_SOFT m of each flow
        u = (zz + (x[1:] if xx is None else xx) * np.tan(np.radians(dip))) % flow
        return np.where(u < soft, 1.0, hard_k)
    res = {}
    for under in ((False, True) if os.environ.get('LAB_UNDERCUT', '1') != '0' else (False,)):
        z = z0.copy()
        z[0] = z0[0] - drop
        dt = 10.0
        kp = []
        for it in range(int(kyr * 1000 / dt)):
            S = np.maximum((z[1:] - z[:-1]) / cell, 0)   # slope to the next cell downstream
            k_ = rock(z[1:])
            E = K * k_ * np.sqrt(A[1:]) * S
            if under:
                # a hard lip over soft rock already cut: the bed one cell down is below the lip's soft base
                base = z[1:] - ((z[1:] + x[1:] * np.tan(np.radians(dip))) % flow)   # the bottom of the flow the lip is in
                lip = (k_ < 1) & (z[:-1] < base - 1.0)
                E = np.where(lip, np.maximum(E, K * np.sqrt(A[1:]) * S), E)
            z[1:] -= np.minimum(E * dt, np.maximum(z[1:] - z[:-1], 0) * 0.5)
            z[0] = z0[0] - drop
            if it % 2000 == 0:
                st = (z[1:] - z[:-1]) / cell
                steep = np.nonzero(st > 0.7)[0]
                kp.append(x[steep.max()] if steep.size else 0.0)
        st = np.degrees(np.arctan((z[1:] - z[:-1]) / cell))
        # falls: runs of cells steeper than 35 deg dropping > 20 m together
        f = st > 35
        falls = []
        i = 0
        while i < f.size:
            if f[i]:
                j = i
                while j + 1 < f.size and f[j + 1]:
                    j += 1
                d = z[j + 1] - z[i]
                if d > 20:
                    falls.append(d)
                i = j + 1
            else:
                i += 1
        steep_reach = np.sum(st > 15) * cell
        name = 'undercut' if under else 'stream power only'
        print(f'  {name:17s}: falls {len(falls)} (heights {", ".join(f"{d:.0f}" for d in sorted(falls)[::-1][:6])} m); '
              f'reach steeper than 15 deg {steep_reach:.0f} m; knickpoint {kp[-1] / 1e3 if kp else 0:.1f} km up after {kyr} kyr '
              f'({(kp[-1] if kp else 0) / (kyr * 1000) * 1000:.0f} mm/yr)')
        res[name] = (len(falls), max(falls) if falls else 0.0)
        M(f'falls_{"under" if under else "plain"}', len(falls)); M(f'fall_max_{"under" if under else "plain"}', max(falls) if falls else 0.0)
    print(f'waterfalls: profile {Lk} km at {cell} m; flows {flow} m (soft {soft} m, hard x{hard_k}); dip {dip} deg; base dropped {drop} m; {kyr} kyr')
    if os.environ.get('LAB_LIPS', '1') != '0':
        # the falls as objects (_lips_run) on a finer profile (LAB_LIPCELL m, default 5: a block)
        lc = float(os.environ.get('LAB_LIPCELL', 5))
        kp, kb = float(os.environ.get('LAB_KP', 1e-9)), float(os.environ.get('LAB_KBLOCK', 1.0))
        runoff, hmin = float(os.environ.get('LAB_RUNOFF', 2.5)), float(os.environ.get('LAB_HMIN', 10))
        xl = np.arange(0, Lk * 1000, lc)
        Al = 0.3 * ((Lk * 1000 - xl) / 1000) ** 1.7 * 1e6 + lc * lc
        zl0 = 50 + xl * np.tan(np.radians(4))
        bn = int(round(50 / lc))   # 50 m of lowered floor at the mouth
        zl0[:bn] -= drop
        t1 = time.time()
        def strip(zz, xx):
            u = (zz + xx * np.tan(np.radians(dip))) % flow
            return u + 0.01 if u < soft else None
        zl, falls, hist = _lips_run(zl0, xl, Al, rock, strip, lc, K, kyr, bn, kp, hmin, runoff, kb)
        T = kyr * 1000
        for yr, fs in hist[::max(len(hist) // 5, 1)] + hist[-1:]:
            print(f'    {yr / 1000:5.0f} kyr: ' + (', '.join(f'{xx / 1000:.2f} km {hh:.0f} m' for xx, hh in sorted(fs)) or 'no falls'))
        rates = []
        for f in sorted(falls, key=lambda f: f['x0']):
            age = T - f['born']
            h = zl[f['i']] - zl[f['i'] - 1]
            r = (xl[f['i']] - f['x0']) / max(age, 1) * 1000
            rates.append(r)
            print(f'    fall born {f["born"] / 1000:.0f} kyr at {f["x0"] / 1000:.2f} km: now {xl[f["i"]] / 1000:.2f} km, {h:.0f} m high, '
                  f'drains {Al[f["i"]] / 1e6:.1f} km2, {len(f["hist"])} collapses, retreat {r:.2f} mm/yr; blocks in the pool {f["B"]:.0f} m2')
        hs = [zl[f['i']] - zl[f['i'] - 1] for f in falls]
        print(f'  lips (objects)     : falls {len(falls)} (heights {", ".join(f"{d:.0f}" for d in sorted(hs)[::-1][:6])} m), '
              f'retreat p50 {np.median(rates) if rates else 0:.2f} mm/yr; kp {kp:g}, blocks x{kb}, runoff {runoff} m; {time.time() - t1:.0f} s')
        M('falls_lips', len(falls)); M('fall_max_lips', max(hs) if hs else 0.0); M('retreat_lips_mm', float(np.median(rates)) if rates else 0.0)


def _grid_falls(H, Q, recv, dist, qmin, hmin, slope_deg):
    """Falls read off a grid: channel links dropping >= hmin, steeper than slope_deg."""
    z = H.ravel()
    ok = recv != np.arange(z.size)
    d = np.where(ok, z - z[recv], 0.0)
    m = ok & (Q >= qmin) & (d >= hmin) & (d >= np.tan(np.radians(slope_deg)) * np.maximum(dist, 1e-9)) & (z[recv] > 0)
    return np.nonzero(m)[0], d


def lab_gorge(cfg):
    """A slot gorge clearing its walls (the falls lab's open defect: every
    head sat on 40-250 m of its own walls' rubble, ponded behind rockfall
    dams). A plateau LAB_TOP m high (default 300) tilted LAB_TILT deg (2)
    toward a low coastal plain; a slot LAB_SLOTW cells wide (1) and down to
    a floor at 1% cut LAB_SLOTL km (4) back into it from the plain, the
    plateau's water led into its head. LAB_W x LAB_L km (3 x 8) at LAB_CELL
    m (30), LAB_STEPS (60), uniform rain (LAB_RAIN x the cone's windward
    p75, or LAB_RAINM). No falls (lips off): the question is the floor.
    Real: Waipi'o's and Waimanu's upper valleys are boulder-bed streams at a
    few per cent between walls that go back by slides and rockfall; floods
    carry the blocks; a rockfall dam breaches within years to decades
    (Costa & Schuster 1988), far under a 2.7 kyr step: no ponded fill.
    Metrics along the gorge's thalweg (its lowest cell across, between 0.5
    and 0.9 of its length): the loose fill p50/max, pits (thalweg cells
    lower than the next one down) and their depth, the floor's slope, the
    width at half the plateau's height; each stage's raise and cut on the
    thalweg (erode.TRACE), every LAB_EVERY steps (20)."""
    import copy
    cell = float(os.environ.get('LAB_CELL', 30))
    steps = int(os.environ.get('LAB_STEPS', 60))
    every = int(os.environ.get('LAB_EVERY', 20))
    Wk, Lk = float(os.environ.get('LAB_W', 3)), float(os.environ.get('LAB_L', 8))
    top, tilt = float(os.environ.get('LAB_TOP', 300)), float(os.environ.get('LAB_TILT', 2))
    sw, sl = int(os.environ.get('LAB_SLOTW', 1)), float(os.environ.get('LAB_SLOTL', 4)) * 1000
    ny, nx = int(round(Wk * 1000 / cell)), int(round(Lk * 1000 / cell))
    Y, X = np.mgrid[0:ny, 0:nx] * cell
    shore, cliff = 500.0, 1500.0
    plat = top + (X - cliff) * np.tan(np.radians(tilt))
    h = np.where(X < shore, -(shore - X) * 0.1, np.where(X < cliff, 2 + (X - shore) * 0.02, plat))
    # the plateau falls gently to its middle line too, so its streams gather into the slot's head
    yc = (ny // 2) * cell
    h = np.where(X >= cliff, h + np.abs(Y - yc) * 0.01, h)
    slot = (np.abs(Y - yc) < sw * cell / 2 + 1e-6) & (X >= cliff - cell) & (X < cliff + sl)
    floor = 2 + (cliff - shore) * 0.02 + (X - cliff) * 0.01
    h = np.where(slot, np.minimum(h, floor), h)
    h = h + np.where(h > 0, 2.0, 0.0) * erode.noise((ny, nx), cell, 1000.0, 2 * cell, 0.5)
    edge = X < 2 * cell
    K = np.full((ny, nx), cfg['erosionK'])
    rr = erode.rainfall(h, h <= 0, cell, cfg)
    r0 = float(os.environ['LAB_RAINM']) if os.environ.get('LAB_RAINM') else float(np.percentile(rr[h > 0], 75))
    rain = np.full((ny, nx), r0 * float(os.environ.get('LAB_RAIN', 1.0)))
    c = copy.deepcopy(cfg)
    c['construction']['enabled'] = False
    for k in ('volcanism', 'farLoad', 'lips'):
        if k in c:
            c[k]['enabled'] = False
    c['flankCollapse']['enabled'] = False
    c['upliftStart'] = 1.0
    if 'frames' in c:
        c['frames'] = None
    t0 = time.time()
    H = h
    ev = None
    j0, j1 = int((cliff + 0.5 * sl) / cell), int((cliff + 0.9 * sl) / cell)
    band = slice(max(ny // 2 - 6, 0), ny // 2 + 7)
    print(f'gorge: {ny} x {nx} at {cell:.0f} m, plateau {top:.0f} m, slot {sw} cell(s) x {sl / 1e3:.1f} km, rain {rain.flat[0]:.3g}')
    # (each checkpoint its own run from the cut slot: a run can't be resumed with its loose ground)
    for done in sorted(set(list(range(every, steps, every)) + [steps])):
        c['evolution'] = [{'meters': cell, 'steps': done}]
        erode.BREACH_LOG = []
        ev = _evolve(h, edge, K, rain, cell, c)
        bl = erode.BREACH_LOG
        erode.BREACH_LOG = None
        if bl:
            print(f'           breaches: {sum(x[1] for x in bl)} dams over {len(bl)} steps, {sum(x[2] for x in bl) / 1e6:.2f} Mm3 cut')
        H = ev['height']
        S = ev['soil']
        # the thalweg: the lowest cell across the gorge's band, between 0.5 and 0.9 of its length
        th = np.argmin(H[band, j0:j1], axis=0) + band.start
        xs = np.arange(j0, j1)
        zt = H[th, xs]
        st = S[th, xs]
        dn = zt[1:] - zt[:-1]                          # rise up the gorge per cell
        pits = int((dn < -0.5).sum())
        slope = np.median(dn) / cell
        half = 0.5 * (top + (X[0, xs] - cliff) * np.tan(np.radians(tilt)))
        width = np.median([(H[band, x] < half[k]).sum() * cell for k, x in enumerate(xs)])
        tr = ev.get('trace') or {}
        msg = []
        for nm_, d in tr.items():
            if 'raise' in d and np.ndim(d['raise']) == 2:
                ra = float(np.asarray(d['raise'])[th, xs].mean())
                lo = float(np.asarray(d['lower'])[th, xs].mean())
                if ra > 0.5 or lo > 0.5:
                    msg.append(f'{nm_} +{ra:.0f}/-{lo:.0f}')
        print(f'  step {done:4d}: thalweg fill p50/max {np.median(st):.0f}/{st.max():.0f} m, pits {pits} of {xs.size - 1} '
              f'(deepest {-(dn.min()) if dn.size else 0:.0f} m), floor slope p50 {slope * 100:.1f}%, width at half height p50 {width:.0f} m; '
              f'on the thalweg (m, raised/lowered): ' + ', '.join(msg))
        M(f'gorge_fill_{done}', float(np.median(st))); M(f'gorge_pits_{done}', pits); M(f'gorge_width_{done}', float(width))
    _fig('gorge', [('shade', (H, cell, H.min(), H.max(), 'gorge'))])
    print(f'gorge: {time.time() - t0:.0f} s')


def lab_lips(cfg):
    """Falls as objects on the 2D grid (`lips`, erode.lips_find/lips_step):
    a plateau sloping LAB_TILT deg (default 4) to the sea, broken LAB_SCARPX
    km (default 3) inland by a scarp LAB_SCARP m high (default 200: a fault
    or an old sea cliff left by uplift), a lower plain at 2% below it; LAB_W
    x LAB_L km (default 6 x 12) at LAB_CELL m (default 30), LAB_STEPS
    (default 120) steps, uniform rain (LAB_RAIN x the cone's windward p75).
    Streams off the plateau meet the scarp: with lips, falls hold their
    drop and retreat by their pools; off, stream power wears each lip into
    a steep reach. Real: Kohala's windward valleys, Waipi'o's and Waimanu's
    heads cut ~8 km back behind falls (Hi'ilawe 440 m), and Moloka'i's north
    shore. Metrics: falls at the end (count, heights), how far the heads
    retreated from the scarp, the pools (depth, blocks); with and without."""
    import copy
    cell = float(os.environ.get('LAB_CELL', 30))
    steps = int(os.environ.get('LAB_STEPS', 120))
    Wk, Lk = float(os.environ.get('LAB_W', 6)), float(os.environ.get('LAB_L', 12))
    tilt, sx, sh = float(os.environ.get('LAB_TILT', 4)), float(os.environ.get('LAB_SCARPX', 3)) * 1000, float(os.environ.get('LAB_SCARP', 200))
    # LAB_ROT deg: the whole setting turned on the grid (the grid-bias check: the lip climbs the main donor
    # in 8 directions); the grid is the turned rectangle's bounding box, the plateau carried out to its corners
    rot = np.radians(float(os.environ.get('LAB_ROT', 0)))
    cr, sr = np.cos(rot), np.sin(rot)
    ny = int(round((Wk * abs(cr) + Lk * abs(sr)) * 1000 / cell))
    nx = int(round((Lk * abs(cr) + Wk * abs(sr)) * 1000 / cell))
    Yg, Xg = np.mgrid[0:ny, 0:nx] * cell
    cx0, cy0 = (nx - 1) * cell / 2, (ny - 1) * cell / 2
    X = (Xg - cx0) * cr + (Yg - cy0) * sr + Lk * 500.0          # down the plateau's slope (m from the sea's side)
    Yv = -(Xg - cx0) * sr + (Yg - cy0) * cr + Wk * 500.0        # along the scarp
    if rot == 0:
        X = Xg.astype(float)
        Yv = Yg.astype(float)
    shore = 1000.0
    h = np.where(X < shore, -(shore - X) * 0.1,
                 np.where(X < sx, 2 + (X - shore) * 0.02, 2 + (sx - shore) * 0.02 + sh + (X - sx) * np.tan(np.radians(tilt))))
    h = h + np.where(h > 0, 20.0, 0.0) * erode.noise((ny, nx), cell, 2000.0, 2 * cell, 0.5)
    if os.environ.get('LAB_TRANSPOSE') == '1':
        # (the same setting, noise and all, with the grid's axes swapped: any difference is the code's)
        h, X, Yv = h.T.copy(), X.T.copy(), Yv.T.copy()
        ny, nx = nx, ny
    edge = X < 2 * cell
    if rot != 0:
        bd = np.zeros_like(edge)
        bd[0, :] = bd[-1, :] = bd[:, 0] = bd[:, -1] = True
        edge = edge | (bd & (h <= 0))
    K = np.full((ny, nx), cfg['erosionK'])
    rr = erode.rainfall(h, h <= 0, cell, cfg)
    # (LAB_RAINM m/yr: the rain given outright; else the cone's p75 over this setting, which the climate's
    # wind makes depend on the setting's turn: LAB_ROT changes it)
    r0 = float(os.environ['LAB_RAINM']) if os.environ.get('LAB_RAINM') else float(np.percentile(rr[h > 0], 75))
    rain = np.full((ny, nx), r0 * float(os.environ.get('LAB_RAIN', 1.0)))
    print(f'lips: rain {rain.flat[0]:.3g} (units of erode.rainfall)')
    runs = [('lips', True)] + ([('no lips', False)] if os.environ.get('LAB_COMPARE', '1') != '0' else [])
    lc = cfg['lips']
    qmin = lc['minAreaKm2'] * 1e6
    t0 = time.time()
    for nm, on in runs:
        c = copy.deepcopy(cfg)
        c['construction']['enabled'] = False
        for k in ('volcanism', 'farLoad'):
            if k in c:
                c[k]['enabled'] = False
        c['flankCollapse']['enabled'] = False
        c['upliftStart'] = 1.0
        c['evolution'] = [{'meters': cell, 'steps': steps}]
        if 'frames' in c:
            c['frames'] = None
        c['lips']['enabled'] = on
        if nm == 'no lips':
            os.environ.pop('LAB_EVCACHE', None)
        erode.LIPS_LOG = [] if on else None
        erode.LIPS_BIRTHS = [] if on else None
        erode.LIPS_DEATHS = {} if on else None
        erode.LIPS_OUT = None
        t1 = time.time()
        ev = _evolve(h, edge, K, rain, cell, c)
        H = ev['height']
        f, order = hydro.route(H, edge)
        recv, dist = hydro.receivers(f, edge)
        Q = hydro.accumulate_spread(f, order, (rain * cell * cell).ravel() / rain.mean(), c['flowSpreadExponent'])
        fi, d = _grid_falls(H, Q, recv, dist * cell, qmin, lc['hminMeters'], lc['minSlopeDeg'])
        Xf = X.ravel()
        Yf = Yv.ravel()
        inr = ((Yf >= cell) & (Yf < Wk * 1000 - cell) & (Xf >= 0) & (Xf < Lk * 1000))
        fi = fi[inr[fi]]
        ret = Xf[fi] - sx
        # each head's valley: down its stream to the old scarp's line; the course's bearing off the plateau's
        # fall line (a grid bias shows as valleys that lean to the grid's axes or diagonals)
        dev = []
        for i in fi:
            k = int(i)
            for _ in range(5000):
                if Xf[k] <= sx or recv[k] == k:
                    break
                k = int(recv[k])
            du, dv = Xf[i] - Xf[k], Yf[i] - Yf[k]
            if du > 2 * cell:
                dev.append(np.degrees(np.arctan2(abs(dv), du)))
        if dev:
            print(f'           the heads\' valleys off the fall line p50/p90 {np.median(dev):.0f}/{np.percentile(dev, 90):.0f} deg ({len(dev)} valleys)')
            M(f'valley_dev_{nm.replace(" ", "_")}', float(np.median(dev)))
        print(f'  {nm:8s} ({time.time() - t1:.0f} s): falls on the grid {fi.size} (heights p50/max {np.median(d[fi]) if fi.size else 0:.0f}/'
              f'{d[fi].max() if fi.size else 0:.0f} m; drains p50 {np.median(Q[fi]) / 1e6 if fi.size else 0:.2f} km2); '
              f'heads back from the scarp p50/max {np.median(ret) / 1e3 if fi.size else 0:.2f}/{ret.max() / 1e3 if fi.size else 0:.2f} km')
        # the scarp's line: the steepest drop per row, how far it stands back
        top = 2 + (sx - shore) * 0.02 + sh * 0.5
        # (per strip of the scarp, cell wide, inside the setting's own rectangle)
        vb = np.floor(Yv / cell).astype(int)
        inside = (Yv >= cell) & (Yv < Wk * 1000 - cell) & (X >= 0) & (X < Lk * 1000)
        back = []
        for v in np.unique(vb[inside]):
            m = inside & (vb == v) & (H > top)
            back.append(X[m].min() - sx if m.any() else np.nan)
        print(f'           the scarp (half height) back p10/50/90 {np.nanpercentile(back, 10):.0f}/{np.nanpercentile(back, 50):.0f}/{np.nanpercentile(back, 90):.0f} m')
        if on:
            lo = erode.LIPS_LOG
            bi = erode.LIPS_BIRTHS or []
            if bi:
                cl = [b_[0] for b_ in bi]
                ab = [b_ for b_ in bi if b_[0] == 'above']
                print(f'           births {len(bi)}: ' + ', '.join(f'{k} {cl.count(k)}' for k in ('above', 'far', 'free'))
                      + (f'; above a fall: cells to it p50 {np.median([b_[1] for b_ in ab]):.0f}, drop p50 {np.median([b_[2] for b_ in ab]):.0f} m, '
                         f'drains p50 {np.median([b_[3] for b_ in ab]) / 1e6:.2f} km2' if ab else ''))
                for k in ('above', 'far', 'free'):
                    M(f'lips_births_{k}', cl.count(k))
            if erode.LIPS_DEATHS:
                print('           deaths: ' + ', '.join(f'{k} {v}' for k, v in sorted(((k_, v_) for k_, v_ in erode.LIPS_DEATHS.items() if not k_.startswith('_')), key=lambda kv: -kv[1])))
                for k_, (lo_, ra_, n_) in sorted(erode.LIPS_DEATHS.get('_stage', {}).items(), key=lambda kv: kv[1][0]):
                    if lo_ < -1 or ra_ > 1:
                        print(f'             stage {k_}: lips lowered {-lo_:.0f} m in all, feet raised {ra_:.0f} m ({n_} lip-steps)')
                rows = erode.LIPS_DEATHS.get('_rows', [])
                for c_ in ('find:Q', 'find:reversed', 'find:low'):
                    r_ = [r for r in rows if r[0] == c_]
                    if r_:
                        a_ = np.array([r[1:6] for r in r_], float)
                        print(f'             {c_}: Q now/before p50 {np.median(a_[:, 0]) / 1e6:.3f}/{np.median(a_[:, 1]) / 1e6:.3f} km2, '
                              f'drop now/before p50 {np.median(a_[:, 2]):.0f}/{np.median(a_[:, 3]):.0f} m, collapses p50 {np.median(a_[:, 4]):.0f}, '
                              f'same receiver {np.mean([r[6] for r in r_]):.2f}, never fell {np.mean(a_[:, 4] == 0):.2f}')
                        for r in r_[:8]:
                            print(f'               z now {r[7]:.0f} at last find {r[8]:.0f} (same cell {r[10]}), receiver z {r[9]:.0f}, born {r[11]}, collapses {r[5]}; since the step: lip {r[12]:+.1f} m (same cell {r[15]}), old foot {r[13]:+.1f} m, same foot {r[14]}')
            print('           falls through the run (every 20 steps): ' + ', '.join(f'{t}: {n} ({nc} collapses, {nmv} cells)' for t, n, nc, nmv, _ in lo[::20]))
            out = [o for o in (erode.LIPS_OUT or []) if inr[o['lip']]]
            # the farthest head's stem, down to the sea: its falls (link drops > hmin) and their heights
            if out:
                o0 = max(out, key=lambda o: Xf[o['lip']])
                k = int(o0['lip'])
                st = []
                while recv[k] != k and recv[k] >= 0 and len(st) < 2000:
                    j = int(recv[k])
                    dz = float(H.ravel()[k] - H.ravel()[j])
                    if dz > lc['hminMeters']:
                        st.append((Xf[k] - sx, dz, '*' if any(o['lip'] == k for o in out) else ''))
                    k = j
                print('           the farthest head\'s stem: links over hmin (km behind the scarp: m): '
                      + ', '.join(f'{x / 1e3:.2f}: {d:.0f}{m_}' for x, d, m_ in st[:20]))
            if out:
                hs_ = np.array([o['h'] for o in out]); P = np.array([o['P'] for o in out]); B = np.array([o['B'] for o in out])
                rt = np.array([(Xf[o['lip']] - sx) for o in out])
                rate = rt.max() / (steps * lc['kyrPerStep'] * 1000) * 1000   # the farthest head over the run (falls die and are born again)
                print(f'           standing {len(out)}: heights p50/max {np.median(hs_):.0f}/{hs_.max():.0f} m, pools p50/max {np.median(P):.1f}/{P.max():.1f} m, '
                      f'blocks p50 {np.median(B):.0f} m2/m, collapses p50 {np.median([o["col"] for o in out]):.0f}; '
                      f'back from the scarp p50/max {np.median(rt) / 1e3:.2f}/{rt.max() / 1e3:.2f} km, the farthest at {rate:.1f} mm/yr')
                M('lips_standing', len(out)); M('lips_h_max', float(hs_.max())); M('lips_retreat_km', float(rt.max() / 1e3))
            if os.environ.get('LAB_SAVE'):   # (the ground and its falls, for diag/block3d.py --heights: the volume behind the falls)
                np.savez(os.environ['LAB_SAVE'], H=np.asarray(H, np.float32), cell=cell, soil=np.asarray(ev['soil'], np.float32), coarse=np.asarray(ev.get('coarse', np.zeros_like(H)), np.float32), X=np.asarray(X, np.float32), sx=sx, falls=erode.falls_records(erode.LIPS_OUT or []))
        M(f'falls_{nm.replace(" ", "_")}', int(fi.size))
        _fig(f'lips-{nm.replace(" ", "")}', [('shade', (H, cell, H.min(), H.max(), f'{nm}'))])
    print(f'lips: {time.time() - t0:.0f} s, {steps} steps at {cell:.0f} m; scarp {sh:.0f} m at {sx / 1e3:.1f} km; tilt {tilt} deg; '
          f'turned {np.degrees(rot):.0f} deg; poolScour {lc["poolScour"]:g}')


# ---------------------------------------------------------------- stands (the flora corpus's communities)
def _stand_fields(bake):
    """A bake's land at 60 m with the site variables the corpus's communities
    read (flora/communities.json environmentWindows): elevation, rain, substrate
    age (_ages), soil depth, cloud (the fog field, normalised), slope, distance
    to the coast and to a stream, waterlogging (the water table within 0.5 m),
    wind exposure, snow (above the iceage lab's snowline today)."""
    H, years, rain, tc, cell = _ages(bake)
    meta = json.load(open(os.path.join(bake, 'island.meta.json')))
    f = max(1, int(round(60 / meta['metersPerSample'])))
    v = np.load(os.path.join(bake, 'volume.npz'))
    e = np.load(os.path.join(bake, 'ecology.npz'))
    gw = np.load(os.path.join(bake, 'groundwater.npz'))
    land = H > 1
    sea = ~land
    fog = e['field_fog'][::f, ::f].astype(np.float64)
    area = e['field_area'][::f, ::f].astype(np.float64)
    wind = e['field_wind'][::f, ::f].astype(np.float64)
    sl = _slope_deg(H, cell)
    stream = land & (area > 1.0)   # km2 of drainage
    T0, lapse = float(os.environ.get('LAB_T0', 24.5)), float(os.environ.get('LAB_LAPSE', 6.0)) / 1000
    ela = (T0 + 2) / lapse
    F = {'elevationM': H, 'rainMmYr': rain, 'substrateAgeYr': years,
         'soilDepthM': v['soil'][::f, ::f].astype(np.float64),
         'cloudFrequency01': np.clip(fog / max(np.percentile(fog[land], 99), 1e-9), 0, 1),
         'slopeDeg': sl, 'distanceCoastM': nd.distance_transform_edt(land) * cell,
         'distanceStreamM': nd.distance_transform_edt(~stream) * cell,
         'waterlogging01': np.clip(1 - gw['depth'][::f, ::f].astype(np.float64) / 0.5, 0, 1),
         'windExposure01': np.clip(wind, 0, 1), 'snowCover01': (H > ela).astype(float)}
    return F, land, cell, tc


def _stand_scores(F, land, comms, feather=0.2):
    """Each terrestrial community's fit per cell: 1 inside every window it has,
    falling off linearly over `feather` of the window's width outside it."""
    out = []
    for c in comms:
        sc = np.ones(land.shape)
        wins = dict(c.get('environmentWindows') or {})
        wins['elevationM'] = c['elevationM']; wins['rainMmYr'] = c['rainMmYr']
        for k, (lo, hi) in wins.items():
            if k not in F:
                continue
            x = F[k]
            w = max((hi - lo) * feather, 1e-6)
            sc *= np.clip(1 - np.maximum(lo - x, 0) / w, 0, 1) * np.clip(1 - np.maximum(x - hi, 0) / w, 0, 1)
            # inside: the window's middle fits best (so overlapping communities part by their centres,
            # not by their order in the file)
            mid, half = (lo + hi) / 2, max((hi - lo) / 2, 1e-6)
            sc *= 1 - 0.3 * np.clip(np.abs(x - mid) / half, 0, 1) ** 2
        out.append(sc * land)
    return np.array(out)


def lab_stands(cfg):
    """The flora corpus's stands on a bake (flora/communities.json: 34
    terrestrial communities, each with elevation and rain windows and its
    own site windows: substrate age, soil depth, cloud, slope, coast,
    stream, waterlogging, wind, snow). Each cell takes the best-fitting
    community (windows feathered over LAB_FEATHER, default 0.2, of their
    width), a border where the second is within LAB_MIX (default 0.1); the
    corpus's elevations are for a ~4000 m island at Hawai'i's lapse (6
    C/km, 24.5 C), so they read as temperatures. Real: Mauna Kea's and
    Haleakala's belts (wet lowland, montane 'ohi'a-koa, cloud forest,
    mamane-naio above the inversion, alpine cinder). Metrics: each
    community's share of the land, the unfitted share (no community above
    0.05), patch size, border share, and Hawaiian vs Mascarene stands."""
    bake = os.environ.get('LAB_BAKE', os.path.join(os.path.dirname(HERE), 'out'))
    comms = [c for c in json.load(open(os.path.join(os.path.dirname(HERE), 'flora', 'communities.json'))) if c.get('domain') == 'terrestrial']
    F, land, cell, tc = _stand_fields(bake)
    S = _stand_scores(F, land, comms, float(os.environ.get('LAB_FEATHER', 0.2)))
    best = np.argmax(S, 0)
    top = np.take_along_axis(S, best[None], 0)[0]
    S2 = np.sort(S, 0)
    second = S2[-2]
    none = land & (top < 0.05)
    border = land & ~none & (second > top - float(os.environ.get('LAB_MIX', 0.1)))
    a = cell * cell / 1e6
    print(f'stands: bake {bake} at {cell:.0f} m; {len(comms)} terrestrial communities; land {land.sum() * a:.0f} km2')
    print(f'  unfitted {none.sum() / land.sum():.0%}; border (two within 0.1) {border.sum() / land.sum():.0%}')
    rows = []
    for i, c in enumerate(comms):
        m = land & ~none & (best == i)
        if m.any():
            lab_, k = nd.label(m)
            sizes = np.bincount(lab_.ravel())[1:] * a
            aw = np.sum(sizes ** 2) / max(sizes.sum(), 1e-9)   # the patch the average cell sits in
            rows.append((m.sum() / land.sum(), c['id'], c.get('analogPreference'), k, aw, np.median(F['elevationM'][m])))
    for sh, cid, an, k, ps, el in sorted(rows, reverse=True):
        print(f'    {cid:24s} {sh:5.1%}  ({an}; {k} patches, the average cell in one of {ps:.2f} km2; at p50 {el:.0f} m)')
    hw = sum(r[0] for r in rows if r[2] == 'hawaiian'); ms = sum(r[0] for r in rows if r[2] == 'mascarene')
    print(f'  hawaiian {hw:.0%}, mascarene {ms:.0%} of the land')
    M('unfitted_share', none.sum() / land.sum()); M('border_share', border.sum() / land.sum()); M('communities_used', len(rows))
    M('hawaiian_share', hw); M('mascarene_share', ms)


# ---------------------------------------------------------------- roots (the corpus's root priors against rootCohesionMeters)
def lab_roots(cfg):
    """Root cohesion by stand (the flora corpus's root priors, flora/flora.json
    root: tensile strength, root area ratio, depth, profile; mixed as
    flora/ecology.mjs mixedRootCohesionKPa: Wu's c = T x RAR, decaying with
    depth, occupancies normalised when they overlap) against the model's one
    vegetation.rootCohesionMeters (x cover; in metres of soil: c / (rho g)).
    Per terrestrial community: each layer's members, occupancy = the
    layer's cover (landscapeLOD approxCoverRange01 mid, or the fractional
    budget's mid) x member weight; cohesion at LAB_DEPTH (default 0.5 m) in
    soil LAB_SOIL m deep (default 1); the critical slope of a saturated
    LAB_SOIL m soil on an infinite slope (friction LAB_PHI, default 35 deg):
    tan(t) = tan(phi)(1 - m rho_w / rho) + c / (rho g z cos^2 t), iterated.
    Real: forest root cohesion ~2-20 kPa (Schmidt et al. 2001; Sidle and
    Ochiai 2006), grass ~1-5, bare 0. Metrics: per community the cohesion
    and critical slope, the model's at full cover."""
    fl = {x['id']: x for x in json.load(open(os.path.join(os.path.dirname(HERE), 'flora', 'flora.json')))}
    comms = [c for c in json.load(open(os.path.join(os.path.dirname(HERE), 'flora', 'communities.json'))) if c.get('domain') == 'terrestrial']
    dz, Z = float(os.environ.get('LAB_DEPTH', 0.5)), float(os.environ.get('LAB_SOIL', 1.0))
    phi = np.radians(float(os.environ.get('LAB_PHI', 35)))
    rho, g = 1800.0, 9.81
    def root_kpa(p, occ):
        r = p.get('root') or {}
        D = min(r.get('depthM', 0), Z)
        if D <= 0 or dz >= D:
            return 0.0
        k = 2 if r.get('profile') == 'deep_exponential' else 4
        return 1000 * r.get('tensileMPa', 0) * r.get('surfaceRAR', 0) * np.exp(-k * dz / D) * occ * 0.3   # orientation 0.3 (the helper's default)
    def crit(c_kpa):
        t = phi
        for _ in range(50):
            t = np.arctan(np.tan(phi) * (1 - 1000 / rho) + c_kpa * 1000 / (rho * g * Z * np.cos(t) ** 2))
        return np.degrees(t)
    vg = cfg.get('vegetation') or {}
    model_m = float(vg.get('rootCohesionMeters', 1.5))
    model_kpa = model_m * rho * g / 1000
    print(f'roots: cohesion at {dz} m in {Z} m of soil; friction {np.degrees(phi):.0f} deg, saturated; '
          f'the model: rootCohesionMeters {model_m} x cover = {model_kpa:.1f} kPa at full cover (critical slope {crit(model_kpa):.0f} deg; bare {crit(0):.0f} deg)')
    rows = []
    lod = {}
    for c in comms:
        covers = {s['layer']: np.mean(s['approxCoverRange01']) for s in (c.get('landscapeLOD') or {}).get('strata', []) if s.get('approxCoverRange01')}
        contrib = []
        for L in c['layers']:
            cov = covers.get(L['layer'])
            if cov is None and L['budgetUnit'] == 'fractional_cover':
                cov = np.mean(L['budgetRange'])
            if cov is None or L['budgetUnit'] == 'fraction_of_eligible_hosts':
                continue
            for mbr in L['members']:
                p = fl.get(mbr['speciesId'])
                if p:
                    contrib.append((p, cov * mbr['relativeWeight']))
        tot = sum(o for _, o in contrib)
        den = max(1.0, tot)
        ck = sum(root_kpa(p, o / den) for p, o in contrib)
        rows.append((ck, c['id']))
    ks = np.array([r[0] for r in rows])
    for ck, cid in sorted(rows, reverse=True):
        print(f'    {cid:24s} {ck:6.1f} kPa  critical slope {crit(ck):4.0f} deg')
    print(f'  the corpus: p10/p50/p90 {np.percentile(ks, 10):.1f}/{np.percentile(ks, 50):.1f}/{np.percentile(ks, 90):.1f} kPa against the model one {model_kpa:.1f} x cover')
    M('root_kpa_p50', float(np.median(ks))); M('root_kpa_p90', float(np.percentile(ks, 90))); M('model_kpa', model_kpa)


# ---------------------------------------------------------------- flora: plant types from the corpus
_PFT_LAYER = {'tree': 'tree', 'drytree': 'tree', 'koa': 'tree', 'ohia': 'tree', 'palm': 'tree', 'fanpalm': 'tree',
              'pandanus': 'tree', 'mangrove': 'tree', 'bamboo': 'tree', 'shrub': 'shrub', 'succulent': 'shrub',
              'grass': 'ground', 'sedge': 'ground', 'fern': 'ground', 'fernmat': 'ground', 'herb': 'ground',
              'rosette': 'ground', 'mat': 'ground', 'creeper': 'ground', 'reed': 'ground'}
_PFT_ZONES = ((700, 'lowland'), (1900, 'montane'), (3000, 'subalpine'), (1e9, 'alpine'))
# Mauna Kea's belts (windward: Hilo side; leeward: the saddle and Waimea side), by band: the zone of the
# dominant tree (or, above the treeline, shrub/ground) and the moisture class expected there
_MK_WIND = ((0, 700, 'lowland', 'wet'), (700, 1900, 'montane', 'wet'), (1900, 2900, 'subalpine', 'mesic'),
            (2900, 3500, 'alpine', 'dry'), (3500, 9000, 'alpine', 'dry'))
_MK_LEE = ((0, 700, 'lowland', 'dry'), (700, 1900, 'montane', 'mesic'), (1900, 2900, 'subalpine', 'dry'),
           (2900, 9000, 'alpine', 'dry'))


def _pft_group(s):
    """A corpus species' plant type: its layer, then a special niche
    (mangal, salt coast, wetland) or its zone (by the middle of its
    elevation range) and its moisture (dry < 1200 mm < mesic < 2500 mm < wet,
    by the geometric middle of its rain range)."""
    L = _PFT_LAYER.get(s['form'])
    if L is None:
        return None
    lo, hi = s['elevationM']
    if s['form'] == 'mangrove':
        return (L, 'mangal', '')
    if (s.get('saltTolerance') or 0) >= 0.8 and hi <= 300:
        return (L, 'coast', '')
    if (s.get('waterloggingTolerance') or 0) >= 0.8:
        return (L, 'wetland', '')
    mid = (lo + hi) / 2
    zone = next(z for top, z in _PFT_ZONES if mid < top)
    r = (max(s['rainMmYr'][0], 50) * s['rainMmYr'][1]) ** 0.5
    return (L, zone, 'dry' if r < 1200 else 'mesic' if r < 2500 else 'wet')


def _pft_build(flora, water_of, T0, lapse, old):
    """The corpus's species grouped (_pft_group) into plant types, each
    type's niche the median of its members' (elevation read as temperature
    at the lab's climate; rain read as the ecology's water index through
    water_of, the run's own rain-to-water relation), its height, colour and
    light need from its members. -> (pfts, members {name: [ids]})."""
    groups = {}
    for s in flora:
        g = _pft_group(s)
        if g:
            groups.setdefault(g, []).append(s)
    oldp = {p['name']: p for p in old}
    pfts, members = [], {}
    cover = {'tree': 0.9, 'shrub': 0.7, 'ground': 0.9}
    shade = {'tree': 0.8, 'shrub': 0.35, 'ground': 0.0}
    for (L, zone, wet), ss in sorted(groups.items()):
        name = f'{L}-{zone}' + (f'-{wet}' if wet else '')
        elo = float(np.median([s['elevationM'][0] for s in ss]))
        ehi = float(np.median([s['elevationM'][1] for s in ss]))
        rlo = float(np.median([s['rainMmYr'][0] for s in ss]))
        rhi = float(np.median([s['rainMmYr'][1] for s in ss]))
        tw, tc = T0 - lapse * max(ehi, 0), T0 - lapse * max(elo, 0)
        env = {'temp': [tw - 1.5, tw, None if elo <= 50 else tc, None if elo <= 50 else tc + 1.5]}
        wlo, whi = water_of(rlo), water_of(rhi)
        env['water'] = [wlo * 0.7, wlo, None if rhi >= 5000 else whi, None if rhi >= 5000 else whi * 1.4]
        if wet == 'wet':
            env['drought'] = [None, None, 0.3, 0.6]
        elif wet == 'mesic':
            env['drought'] = [None, None, 0.6, 0.85]
        st = float(np.median([s.get('saltTolerance') or 0 for s in ss]))
        if st < 0.8:
            env['salt'] = [None, None, 0.1 + 0.5 * st, 0.35 + 0.5 * st]
        fl = float(np.median([s.get('waterloggingTolerance') or 0 for s in ss]))
        if fl < 0.8:
            env['flood'] = [None, None, 0.2 + 0.5 * fl, 0.5 + 0.5 * fl]
        env['slope'] = [None, None, 1.0, 1.5] if L == 'tree' else [None, None, 1.4, 2.0]
        if zone == 'mangal':   # the tide, calm water and mud: the model's own mangrove niche
            env = dict(oldp['mangrove']['env']); env['temp'] = [tw - 1.5, tw, None, None]
        if zone == 'coast':
            env.pop('water'); env['salt'] = [0.15, 0.4, None, None]
        if zone == 'wetland':
            env = {'temp': env['temp'], 'hand': [None, None, 0.5, 1.5], 'slope': [None, None, 0.1, 0.25]}
        lt = [s.get('light') for s in ss]
        ml = 0.0 if L == 'tree' else float(np.median([{'shade': 0.0, 'partial': 0.2}.get(x, 0.45) for x in lt]))
        col = np.median([[int(s['visual']['foliageColor'][i:i + 2], 16) for i in (1, 3, 5)] for s in ss], 0)
        pfts.append({'name': name, 'layer': L, 'about': f'{len(ss)} corpus species',
                     'height': float(np.median([s['heightM'] for s in ss])), 'maxCover': cover[L], 'vigor': 1.0,
                     'shadeCast': shade[L], 'minLight': ml, 'color': ''.join(f'{int(c):02x}' for c in col), 'env': env})
        members[name] = [s['id'] for s in ss]
    return pfts, members


def lab_pfts(cfg):
    """Plant types from the flora corpus (flora/flora.json: 170 species)
    instead of the Canary 16, zoned by the ecology's own rules on a tall
    eroded cone (LAB_TOP, default 4200 m: Mauna Kea) in Hawai'i's climate
    (24.5 C at sea level, 6 C/km, latitude 19.7, rain LAB_RAIN mm 'base
    orographic', default 250 2000; the summer share of rain 0.3: a weak dry
    season). The species group into types by layer, zone and moisture
    (_pft_group); each type's niche is its members' median, elevation read
    as temperature, rain read as the run's own water index. Real: Mauna
    Kea's belts (windward wet lowland forest, montane 'ohi'a-koa with the
    cloud belt, mamane-naio subalpine woodland, the treeline ~2900 m,
    alpine shrub and grass, alpine desert above ~3500 m; leeward dry
    lowland, mesic koa, mamane-naio). Metrics: the number of types and
    their members; by 250 m band and side the dominant type per layer;
    the zone match (the share of land whose dominant type's zone and
    moisture are Mauna Kea's for that band and side), against the Canary
    16 in the same climate; the treeline; forest share."""
    cell = float(os.environ.get('LAB_CELL', 90))
    steps = int(os.environ.get('LAB_STEPS', 100))
    top = float(os.environ.get('LAB_TOP', 4200))
    import ecology
    t0 = time.time()
    cache = os.environ.get('LAB_CACHE') or procutil.work('labs', f'pfts-cone{top:.0f}.npz')
    if os.path.exists(cache):
        z = np.load(cache)
        ev = {k: z[k] for k in ('height', 'soil', 'coarse', 'saprolite')}
        n = ev['height'].shape[0]
        c0 = n // 2 * cell
    else:
        ev, h0, r, n, c0 = _cone(cfg, 22000.0, top, cell, steps)
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        np.savez_compressed(cache, **{k: ev[k] for k in ('height', 'soil', 'coarse', 'saprolite')})
    H = ev['height']
    here = os.path.dirname(HERE)
    ecfg = json.load(open(os.path.join(here, 'ecology.json')))
    T0, lapse = 24.5, 6.0
    rb, ro = (float(x) for x in os.environ.get('LAB_RAIN', '250 2000').split())
    ecfg['latitude'] = 19.7
    ecfg['climate'].update(seaLevelTemp=T0, lapseRate=lapse, rainBaseMm=rb, rainOrographicMm=ro)
    ecfg['climate']['summer']['rainShare'] = float(os.environ.get('LAB_SUMMER', 0.3))
    flora = json.load(open(os.path.join(here, 'flora', 'flora.json')))
    inp = dict(height=H, soil=ev['soil'], coarse=ev['coarse'], saprolite=ev['saprolite'], water=np.full(H.shape, np.nan), sea=H <= 0)
    vy, vx = erode.wind_vector(cfg)
    Y, X = np.mgrid[0:n, 0:n] * cell
    wind = ((Y - c0) * vy + (X - c0) * vx) < 0
    print(f'pfts: cone {top:.0f} m at {cell:.0f} m; Hawaii climate {T0} C, {lapse} C/km, rain {rb:.0f} + {ro:.0f} x orographic')

    def run(pfts):
        e = dict(ecfg); e['pfts'] = pfts
        return ecology.simulate(inp, e, cfg, cell, log=lambda *a: None)

    old = ecfg['pfts']
    r0 = run(old)
    land = r0['land']
    fl = r0['fields']
    # the run's own rain -> water index (fog drip and run-on included): the median per rain bin
    P, W = fl['rain'][land].astype(float), fl['water'][land].astype(float)
    qs = np.percentile(P, np.linspace(1, 99, 25))
    wm = np.array([np.median(W[(P >= a) & (P < b)]) if ((P >= a) & (P < b)).sum() > 10 else np.nan for a, b in zip(qs[:-1], qs[1:])])
    pm = (qs[:-1] + qs[1:]) / 2
    ok = np.isfinite(wm)
    pm, wm = pm[ok], wm[ok]
    lo_r, hi_r = wm[0] / pm[0], wm[-1] / pm[-1]
    water_of = lambda r: float(np.interp(r, pm, wm)) if pm[0] <= r <= pm[-1] else r * (lo_r if r < pm[0] else hi_r)
    for side, m in (('windward', wind), ('leeward', ~wind)):
        print(f'  {side} climate: ' + '; '.join(
            f'{b:.0f} m rain {np.median(fl["rain"][land & m & (H >= b) & (H < b + 500)]):.0f} water {np.median(fl["water"][land & m & (H >= b) & (H < b + 500)]):.2f} drought {np.median(fl["drought"][land & m & (H >= b) & (H < b + 500)]):.2f}'
            for b in range(0, int(H.max()), 1000) if (land & m & (H >= b) & (H < b + 500)).sum() > 20))
    new, mem = _pft_build(flora, water_of, T0, lapse / 1000, old)   # C per m
    print(f'  {len(new)} types from {sum(len(v) for v in mem.values())} of {len(flora)} species '
          f'(skipped: seagrass, epiphytes, climbers, orchids): ' + ', '.join(f'{k} {len(v)}' for k, v in mem.items()))
    r1 = run(new)

    def zone_of(name):
        for z in ('lowland', 'montane', 'subalpine', 'alpine'):
            if z in name:
                return z, ('dry' if 'dry' in name else 'mesic' if 'mesic' in name else 'wet' if 'wet' in name else '')
        return None, None

    def old_zone(name):   # the Canary 16 read as Hawaiian belts, for the same score
        return {'laurel': ('montane', 'wet'), 'heath': ('montane', 'mesic'), 'pine': ('subalpine', 'dry'),
                'thermophile': ('lowland', 'dry'), 'palm': ('lowland', 'dry'), 'willow': ('lowland', 'wet'),
                'spurge': ('lowland', 'dry'), 'cistus': ('lowland', 'dry'), 'broom': ('alpine', 'dry'),
                'saltscrub': (None, None), 'mangrove': (None, None), 'grass': ('lowland', 'dry'),
                'herb': ('montane', 'mesic'), 'fern': ('montane', 'wet'), 'reed': (None, None),
                'moss': ('montane', 'wet'), 'lichen': ('alpine', 'dry')}.get(name, (None, None))

    def report(res, pfts, zf, label):
        lay = res['layers']
        names = [p['name'] for p in pfts]
        tree = lay['tree']['cover']
        tot = hit = hitz = 0
        tl = {}
        print(f'  {label}:')
        for side, m, ref in (('windward', wind, _MK_WIND), ('leeward', ~wind, _MK_LEE)):
            print(f'    {side}:')
            for b0 in range(0, int(H.max()), 250):
                z = land & m & (H >= b0) & (H < b0 + 250)
                if z.sum() < 20:
                    continue
                want = next(r for r in ref if r[0] <= b0 < r[1])
                # the visible type: the tree layer's where trees cover > 0.3, else the shrub's > 0.2, else the ground's
                tc, sc = lay['tree']['cover'], lay['shrub']['cover']
                vis = np.where(tc > 0.3, lay['tree']['dominant'], np.where(sc > 0.2, lay['shrub']['dominant'], lay['ground']['dominant']))
                d = vis[z]
                d = d[d < 255]
                zz = [zf(names[i]) for i in d]
                hz = sum(1 for a, w in zz if a == want[2])
                hm = sum(1 for a, w in zz if a == want[2] and (w == want[3] or not w))
                tot += z.sum(); hit += hm; hitz += hz
                dom = {L: (names[np.bincount(lay[L]['dominant'][z][lay[L]['dominant'][z] < 255]).argmax()]
                           if (lay[L]['dominant'][z] < 255).any() else '-') for L in lay}
                if float(tree[z].mean()) > 0.3:
                    tl[side] = b0 + 250
                print(f'      {b0:5.0f}: ' + ', '.join(f'{L} {lay[L]["cover"][z].mean():.2f} ({dom[L]})' for L in lay)
                      + f'; want {want[2]} {want[3]}: zone {hz / max(z.sum(), 1):.0%}, +moisture {hm / max(z.sum(), 1):.0%}')
        print(f'    zone match {hitz / tot:.0%}, zone and moisture {hit / tot:.0%}; treeline windward {tl.get("windward", 0)} m, '
              f'leeward {tl.get("leeward", 0)} m; forest (tree > 0.5) {np.mean(tree[land] > 0.5):.0%}')
        return hitz / tot, hit / tot, tl

    z0, m0, tl0 = report(r0, old, old_zone, 'the Canary 16 in the Hawaii climate')
    z1, m1, tl1 = report(r1, new, zone_of, f'the corpus {len(new)}')
    M('types', len(new)); M('zone_old', z0); M('zone_new', z1); M('zonemoist_old', m0); M('zonemoist_new', m1)
    M('treeline_wind_new', tl1.get('windward', 0)); M('treeline_lee_new', tl1.get('leeward', 0))
    json.dump({'pfts': new, 'members': mem}, open('lab-pfts.json', 'w'), indent=1)
    print(f'pfts: {time.time() - t0:.0f} s; types in lab-pfts.json')


# ---------------------------------------------------------------- canopy (browser)
def lab_canopy(cfg):
    """The forest impression from afar (memory 'forest impression': the
    island blanketed in trees from a distance, with few polygons;
    home/forest.js crowns over the ground's colour). Real: windward Hawai'i
    and Reunion read as unbroken dark green from offshore and from the air
    up to the treeline. Shoots far views of the current browser island
    (server on ISLAND_PORT, default 8123, serving the master worktree's assets; diag/shoot.mjs,
    headless Chrome) from LAB_ALT m (default 3000) at 8 azimuths around the
    island, LAB_DIST (default 5 km) past the map's edge, looking at its centre, and classes each pixel
    (sky, sea, dark canopy, light vegetation, bare). Metrics: canopy share of
    the land in view, by view; the island's mean."""
    import subprocess
    from PIL import Image
    meta_p = os.environ.get('LAB_META', os.path.join(os.path.dirname(HERE), 'out', 'island.meta.json'))
    W_, H_ = json.load(open(meta_p))['sizeMeters']
    cx, cz = W_ / 2, H_ / 2
    # from offshore: LAB_DIST (default 5 km) past the map's edge on each azimuth
    alt, off = float(os.environ.get('LAB_ALT', 3000)), float(os.environ.get('LAB_DIST', 5000))
    views = []
    for k in range(8):
        a = np.radians(45 * k)
        dist = min(W_ / 2 / max(abs(np.sin(a)), 1e-9), H_ / 2 / max(abs(np.cos(a)), 1e-9)) + off
        views.append({'name': f'az{45 * k:03d}', 'x': cx + dist * np.sin(a), 'z': cz - dist * np.cos(a), 'y': alt,
                      'lx': cx, 'lz': cz, 'ly': 0, 'fov': 50})
    out = os.path.abspath('canopy-shots')
    vf = os.path.join(out, 'views.json')
    os.makedirs(out, exist_ok=True)
    json.dump(views, open(vf, 'w'))
    t0 = time.time()
    r = subprocess.run(['node', os.path.join(HERE, 'shoot.mjs'), vf, out], capture_output=True, text=True, timeout=1800)
    if r.returncode:
        print('canopy: shoot.mjs failed (is the server up on ISLAND_PORT? node tools/island/serve.mjs --port PORT (8123 may be reserved by Windows: try 8510))\n' + r.stderr[-800:])
        sys.exit(1)
    shares = []
    for v in views:
        p = os.path.join(out, v['name'] + '.jpg')   # shoot.mjs writes jpeg
        if not os.path.exists(p):
            continue
        im = np.asarray(Image.open(p).convert('RGB')).astype(float) / 255
        R, G, B = im[..., 0], im[..., 1], im[..., 2]
        mx, mn = im.max(2), im.min(2)
        sat = (mx - mn) / np.maximum(mx, 1e-6)
        hue = np.degrees(np.arctan2(np.sqrt(3) * (G - B), 2 * R - G - B)) % 360
        sky_sea = (hue > 170) & (hue < 260) & (sat > 0.12)
        veg = (hue > 60) & (hue < 170) & (sat > 0.15)
        canopy = veg & (mx < 0.45)
        land = ~sky_sea & (mx > 0.03)
        sh = canopy.sum() / max(land.sum(), 1)
        shares.append(sh)
        print(f'  {v["name"]}: land {land.mean():.0%} of the frame, canopy {sh:.0%} of it, light vegetation {(veg & ~canopy).sum() / max(land.sum(), 1):.0%}, '
              f'bare/other {(land & ~veg).sum() / max(land.sum(), 1):.0%}')
        M(f'canopy_{v["name"]}', sh)
    print(f'canopy: {time.time() - t0:.0f} s; 8 views from {alt:.0f} m, {off / 1e3:.0f} km past the map edge; canopy share of the land in view mean {np.mean(shares) if shares else 0:.0%}')
    M('canopy_mean', np.mean(shares) if shares else None)


# ---------------------------------------------------------------- infiltration (storms into young lava)
def lab_infiltration(cfg):
    """Does young lava drink its storms, and do channels come only as
    weathering clogs it? (erode.overland_share; `infiltration` in
    island.json, on here unless LAB_OFF=1.) A cone (LAB_R m, default 10 km,
    LAB_TOP m high, default 2500: through the inversion) under the bake's
    orographic rain, eroded LAB_STEPS steps at LAB_CELL m from bare fresh
    rock (the cone is all one age: lava last covered it at the start, plus
    infiltration.startAgeKyr). Real: Mauna Loa and Kona (surfaces < ~10
    kyr) carry almost no streams, Hilo's young flows only a few (the most
    rain); Kohala (~250-450 kyr) is cut by deep windward valleys and few lee
    gulches; Kaua'i (~4-5 Myr) densely everywhere (Lohse & Dietrich 2005;
    the Oregon Cascades, Jefferson et al.). Metrics: valleys crossing rings at
    0.3/0.55/0.8 R (runs cut at least 10 m below the starting cone and 5 m
    below the ring's own smoothed profile), windward (wetter half) vs lee; volume eroded; the runoff share
    on land over the run (p50 windward and lee, at a few steps)."""
    cell = float(os.environ.get('LAB_CELL', 60))
    steps = int(os.environ.get('LAB_STEPS', 150))
    R, top = float(os.environ.get('LAB_R', 10000)), float(os.environ.get('LAB_TOP', 2500))
    cfg['infiltration']['enabled'] = os.environ.get('LAB_OFF', '0') != '1'
    cfg['soilInitialMeters'] = 0.0   # fresh lava: no starting blanket
    class _Thin(list):   # every 10th step's runoff share (the whole run's would fill the memory)
        def append(self, it):
            if it[0] % 10 == 0:
                super().append((it[0], it[1].astype(np.float32)))
    erode.INFIL_LOG = _Thin() if cfg['infiltration']['enabled'] else None
    t0 = time.time()
    ev, h0, r, n, c0 = _cone(cfg, R, top, cell, steps)
    log_ = erode.INFIL_LOG or []
    erode.INFIL_LOG = None
    H, rain = ev['height'], ev['rain']
    land = H > 0
    wet = rain > np.median(rain[land])
    Y, X = np.mgrid[0:n, 0:n] * cell
    az = np.arctan2(Y - c0, X - c0)
    kyr = steps * cfg['infiltration']['kyrPerStep']
    print(f'infiltration ({"on" if cfg["infiltration"]["enabled"] else "OFF"}): {time.time() - t0:.0f} s; cone {top:.0f} m, R {R / 1e3:.0f} km, '
          f'{steps} steps at {cell:.0f} m (~{kyr:.0f} kyr); eroded {np.maximum(h0 - H, 0)[land].sum() * cell * cell / 1e9:.2f} km3')
    for fr in (0.3, 0.55, 0.8):
        # sample the ring at ~cell spacing; a valley is a run >= 10 m under the ring's smoothed profile
        m_ = max(64, int(2 * np.pi * fr * R / cell))
        th = np.linspace(-np.pi, np.pi, m_, endpoint=False)
        yy, xx = c0 + fr * R * np.sin(th), c0 + fr * R * np.cos(th)
        z = nd.map_coordinates(H, [yy / cell, xx / cell], order=1)
        wr = nd.map_coordinates(wet.astype(float), [yy / cell, xx / cell], order=0) > 0.5
        base = nd.uniform_filter1d(nd.maximum_filter1d(z, max(3, int(1500 / cell)), mode='wrap'), max(3, int(1500 / cell)), mode='wrap')
        cut = nd.map_coordinates(h0, [yy / cell, xx / cell], order=1) - z   # what erosion took (the start's roughness is not a valley)
        dep = (cut > 10) & (base - z > 5)
        starts = dep & ~np.roll(dep, 1)
        nw, nl = int((starts & wr).sum()), int((starts & ~wr).sum())
        ring_h = float(np.median(nd.map_coordinates(h0, [yy / cell, xx / cell], order=1)))
        print(f'  ring {fr:.2f} R (~{ring_h:.0f} m): valleys windward {nw}, lee {nl}; cut p90 {np.percentile(cut, 90):.0f} m')
        M(f'valleys_{int(fr * 100)}_wind', nw); M(f'valleys_{int(fr * 100)}_lee', nl)
    if log_:
        for t, phi in log_[::max(1, len(log_) // 5)] + [log_[-1]]:
            l_ = land
            print(f'  step {t} (~{t * cfg["infiltration"]["kyrPerStep"]:.0f} kyr): runoff share p50 windward {np.median(phi[l_ & wet]):.3f}, lee {np.median(phi[l_ & ~wet]):.3f}; '
                  f'of all the rain {(phi * rain)[l_].sum() / rain[l_].sum():.3f}')
        phi = log_[-1][1]
        M('runoff_wind', float(np.median(phi[land & wet]))); M('runoff_lee', float(np.median(phi[land & ~wet])))
    M('eroded_km3', float(np.maximum(h0 - H, 0)[land].sum() * cell * cell / 1e9))
    plt = plt_()
    from matplotlib.colors import LightSource
    fig, axs = plt.subplots(1, 2 if log_ else 1, figsize=(14 if log_ else 7, 7))
    axs = np.atleast_1d(axs)
    axs[0].imshow(LightSource(315, 35).shade(H, plt.cm.gist_earth, vert_exag=2, dx=cell, dy=cell, vmin=-200, vmax=top + 200))
    axs[0].set_title(f'~{kyr:.0f} kyr, infiltration {"on" if log_ else "off"}')
    if log_:
        im = axs[1].imshow(np.where(land, log_[-1][1], np.nan), cmap='viridis', vmin=0, vmax=1)
        axs[1].set_title('runoff share at the end')
        fig.colorbar(im, ax=axs[1], shrink=0.7)
    fig.tight_layout()
    fig.savefig('lab-infiltration.png', dpi=60)



def _ring_valleys(H, h0, wet, R, c0, cell, tag=''):
    """Valleys crossing rings at 0.3/0.55/0.8 R: runs cut >= 10 m below the
    starting cone and 5 m below the ring's smoothed profile, windward (wet)
    vs lee; recorded as metrics."""
    for fr in (0.3, 0.55, 0.8):
        m_ = max(64, int(2 * np.pi * fr * R / cell))
        th = np.linspace(-np.pi, np.pi, m_, endpoint=False)
        yy, xx = c0 + fr * R * np.sin(th), c0 + fr * R * np.cos(th)
        z = nd.map_coordinates(H, [yy / cell, xx / cell], order=1)
        wr = nd.map_coordinates(wet.astype(float), [yy / cell, xx / cell], order=0) > 0.5
        base = nd.uniform_filter1d(nd.maximum_filter1d(z, max(3, int(1500 / cell)), mode='wrap'), max(3, int(1500 / cell)), mode='wrap')
        z0 = nd.map_coordinates(h0, [yy / cell, xx / cell], order=1)
        cut = z0 - z
        dep = (cut > 10) & (base - z > 5)
        starts = dep & ~np.roll(dep, 1)
        nw, nl = int((starts & wr).sum()), int((starts & ~wr).sum())
        print(f'  ring {fr:.2f} R (~{np.median(z0):.0f} m): valleys windward {nw}, lee {nl}; cut p90 {np.percentile(cut, 90):.0f} m, max {cut.max():.0f} m')
        M(f'valleys_{int(fr * 100)}_wind', nw); M(f'valleys_{int(fr * 100)}_lee', nl); M(f'cut_{int(fr * 100)}_p90', float(np.percentile(cut, 90)))


# ---------------------------------------------------------------- floods and springs
def lab_floods(cfg):
    """Floods do the cutting, and the water table gives back what soaks in
    (erode.flood_factor, water_table_springs; `floods`, `baseflow`, with
    `infiltration`). The infiltration lab's cone (LAB_R, LAB_TOP, LAB_STEPS,
    LAB_CELL), its ground LAB_AGE kyr old at the start (default 1000: clogged,
    old-island ground; 0: fresh lava). LAB_FLOODS=0 / LAB_SPRINGS=0 /
    LAB_INFIL=0 switch each off. Real: old windward valleys run all year on
    springs (Kaua'i, the Ko'olau: dike-held and perched water), young flows'
    water comes out at the shore (Kona's coastal springs); the work is done
    by floods over a threshold, baseflow does almost none (Lague et al.
    2005). Metrics: the rings' valleys and cut depth; eroded volume; springs:
    water out by height band and the share in channels vs at the coast; the
    baseflow's share of the rivers' mean flow at the shore; the flood factor
    on channels (rock: < 1 where the threshold stops the mean flow's work,
    > 1 where floods do more)."""
    cell = float(os.environ.get('LAB_CELL', 60))
    steps = int(os.environ.get('LAB_STEPS', 150))
    R, top = float(os.environ.get('LAB_R', 10000)), float(os.environ.get('LAB_TOP', 2500))
    on = lambda k: os.environ.get(k, '1') != '0'
    cfg['infiltration']['enabled'] = on('LAB_INFIL')
    cfg['infiltration']['startAgeKyr'] = float(os.environ.get('LAB_AGE', 1000))
    cfg['floods']['enabled'] = on('LAB_FLOODS')
    cfg['baseflow']['enabled'] = on('LAB_SPRINGS')
    cfg['soilInitialMeters'] = 0.0

    class _Log(list):
        def append(self, it):
            if it[0] % 10 == 0:
                super().append((it[0], it[1].astype(np.float32)))
    lg = _Log()
    lg.springs, lg.floods = [], []
    erode.INFIL_LOG = lg
    t0 = time.time()
    ev, h0, r, n, c0 = _cone(cfg, R, top, cell, steps)
    erode.INFIL_LOG = None
    H, rain = ev['height'], ev['rain']
    land = H > 0
    wet = rain > np.median(rain[land])
    flags = ', '.join(f'{k} {"on" if cfg[k]["enabled"] else "off"}' for k in ('infiltration', 'floods', 'baseflow'))
    print(f'floods: {time.time() - t0:.0f} s; cone {top:.0f} m, {steps} steps at {cell:.0f} m (~{steps * cfg["infiltration"]["kyrPerStep"]:.0f} kyr), '
          f'ground {cfg["infiltration"]["startAgeKyr"]:.0f} kyr old at the start; {flags}; eroded {np.maximum(h0 - H, 0)[land].sum() * cell * cell / 1e9:.2f} km3')
    M('eroded_km3', float(np.maximum(h0 - H, 0)[land].sum() * cell * cell / 1e9))
    _ring_valleys(H, h0, wet, R, c0, cell)
    if lg:
        phi = lg[-1][1]
        P = cfg['infiltration'].get('rainBaseMm', 200) + np.maximum(rain, 0) * 1400
        print(f'  runoff share p50 windward {np.median(phi[land & wet]):.3f}, lee {np.median(phi[land & ~wet]):.3f}')
    if lg.springs:
        t_, sv = lg.springs[-1]
        tot = sv[land].sum()
        hb = H
        bands = [(-1e9, 20), (20, 300), (300, 1000), (1000, 1e9)]
        sh = [sv[land & (hb >= a) & (hb < b_)].sum() / max(tot, 1e-9) for a, b_ in bands]
        coast = nd.binary_dilation(~land, iterations=2) & land
        print(f'  springs (step {t_}): {tot / 1e6:.1f} Mm3/yr; by height <20 m {sh[0]:.0%}, 20-300 {sh[1]:.0%}, 300-1000 {sh[2]:.0%}, >1000 {sh[3]:.0%}; '
              f'at the coast {sv[coast].sum() / max(tot, 1e-9):.0%}; windward {sv[land & wet].sum() / max(tot, 1e-9):.0%}')
        M('springs_mm3', tot / 1e6); M('springs_coast', float(sv[coast].sum() / max(tot, 1e-9))); M('springs_above300', sh[2] + sh[3])
    if lg.floods:
        t_, fr = lg.floods[-1]
        # channels: the end's mean flow over the channel threshold
        f_, order = hydro.route(H, ~land)
        A = hydro.accumulate_spread(f_, order, (rain * cell * cell).ravel(), cfg['flowSpreadExponent']).reshape(H.shape)
        ch = land & (A >= cfg['channelMinAreaKm2'] * 1e6)
        q = np.percentile(fr[ch], [10, 50, 90])
        print(f'  flood factor on channels (rock; step {t_}): p10/50/90 {q.round(2)}')
        M('flood_rock_p50', float(q[1]))
    plt = plt_()
    from matplotlib.colors import LightSource
    fig, axs = plt.subplots(1, 2, figsize=(14, 7))
    axs[0].imshow(LightSource(315, 35).shade(H, plt.cm.gist_earth, vert_exag=2, dx=cell, dy=cell, vmin=-200, vmax=top + 200))
    axs[0].set_title(flags)
    if lg.springs:
        sv = lg.springs[-1][1]
        axs[1].imshow(LightSource(315, 35).hillshade(H, vert_exag=2, dx=cell, dy=cell), cmap='gray')
        yy, xx = np.nonzero(sv > 0)
        axs[1].scatter(xx, yy, s=2 + 30 * sv[yy, xx] / sv.max(), c='c')
        axs[1].set_title('springs')
    fig.tight_layout()
    fig.savefig('lab-floods.png', dpi=60)


# ---------------------------------------------------------------- swarms (dated storms trigger slides)
def lab_swarms(cfg):
    """Does each step's great storm (erode.storm_event, `events`) trigger
    landslide swarms under its footprint, stronger on the wet windward than
    the dry lee? The slides lab's question on the infiltration cone (LAB_R,
    LAB_TOP, LAB_STEPS, LAB_CELL; starting bare, soil grows), the event clock
    on unless LAB_OFF=1. Real: rainfall-triggered swarms (Kaua'i April 2018,
    ~1.3 m in 24 h: hundreds of slides on the north shore; O'ahu's New Year's
    1988 storm); scars densest on the wettest steep slopes. Metrics: slid
    volume over the run, windward vs lee (wet / dry half); how episodic it
    is (the steps' slid volume: CV, the top 10% of steps' share); the
    correlation of a step's slid volume with its storm's peak; the last
    storms' centres on the map."""
    cell = float(os.environ.get('LAB_CELL', 60))
    steps = int(os.environ.get('LAB_STEPS', 150))
    R, top = float(os.environ.get('LAB_R', 10000)), float(os.environ.get('LAB_TOP', 2500))
    cfg['events']['enabled'] = os.environ.get('LAB_OFF', '0') != '1'
    cfg['soilInitialMeters'] = 0.0
    log_ = []
    erode.EVENT_LOG = log_
    t0 = time.time()
    ev, h0, r, n, c0 = _cone(cfg, R, top, cell, steps)
    erode.EVENT_LOG = None
    H, rain = ev['height'], ev['rain']
    land = H > 0
    wet = rain > np.median(rain[land])
    low, _, _ = _traced(ev, 'slide')
    sl_w, sl_l = low[land & wet].sum() * cell * cell / 1e6, low[land & ~wet].sum() * cell * cell / 1e6
    print(f'swarms ({"events on" if cfg["events"]["enabled"] else "OFF: the design storm everywhere"}): {time.time() - t0:.0f} s; '
          f'{steps} steps at {cell:.0f} m; slid {sl_w + sl_l:.1f} Mm3: windward {sl_w:.1f}, lee {sl_l:.1f} (ratio {sl_w / max(sl_l, 1e-9):.1f})')
    M('slid_mm3', sl_w + sl_l); M('slid_wind_lee', sl_w / max(sl_l, 1e-9))
    if log_:
        v = np.array([e[3] for e in log_]) / 1e6
        pk = np.array([e[2] for e in log_])
        top10 = np.sort(v)[::-1][:max(1, len(v) // 10)].sum() / max(v.sum(), 1e-9)
        cv = v.std() / max(v.mean(), 1e-9)
        cr = np.corrcoef(v, pk)[0, 1] if v.std() > 0 else 0
        print(f'  per step: slid p50 {np.median(v):.2f} Mm3, max {v.max():.2f}; CV {cv:.2f}; top 10% of steps {top10:.0%} of it; '
              f'peak day p50 {np.median(pk):.0f} mm, max {pk.max():.0f}; corr(slid, peak) {cr:.2f}')
        M('step_cv', cv); M('top10_share', top10); M('corr_peak', cr)
    plt = plt_()
    from matplotlib.colors import LightSource
    fig, axs = plt.subplots(1, 2, figsize=(14, 7))
    axs[0].imshow(LightSource(315, 35).shade(H, plt.cm.gist_earth, vert_exag=2, dx=cell, dy=cell, vmin=-200, vmax=top + 200))
    im = axs[1].imshow(np.where(land, low, np.nan), cmap='magma_r', vmax=np.percentile(low[land], 99) + 1e-9)
    fig.colorbar(im, ax=axs[1], shrink=0.7)
    for e in log_[-5:]:
        axs[1].plot(e[1][0] / cell, e[1][1] / cell, 'c+', ms=14)
    axs[1].set_title('slid depth over the run; + the last 5 storms')
    fig.tight_layout()
    fig.savefig('lab-swarms.png', dpi=60)


# ---------------------------------------------------------------- ridges (storm waves on the event clock)
def lab_ridges(cfg):
    """Do storm waves on the event clock (erode.storm_ridges, `stormWaves`)
    throw boulder ridges onto low exposed shores and leave blocks at cliff
    feet? The infiltration cone (LAB_R, LAB_TOP, LAB_STEPS, LAB_CELL) with its
    sea; LAB_OFF=1 for the averaged coast. Real: boulder ridges +3-6 m above
    the sea on Pacific basalt and atoll coasts, tens of m inland; none on
    sheltered shores. Metrics: blocks > 0.5 m deep within 500 m of the shore
    (km2), the ground's height there (crest p50/p90 above today's sea) and
    their distance inland, windward (exposed) vs lee; per step: the largest
    wave, m3 thrown, plucked from rock, left at cliff feet; the shore's
    exposure (to set fullExposure)."""
    cell = float(os.environ.get('LAB_CELL', 60))
    steps = int(os.environ.get('LAB_STEPS', 150))
    R, top = float(os.environ.get('LAB_R', 10000)), float(os.environ.get('LAB_TOP', 2500))
    cfg['stormWaves']['enabled'] = os.environ.get('LAB_OFF', '0') != '1'

    class _L(list):
        pass
    lg = _L()
    lg.waves = []
    erode.EVENT_LOG = lg
    t0 = time.time()
    ev, h0, r, n, c0 = _cone(cfg, R, top, cell, steps)
    erode.EVENT_LOG = None
    H, g = ev['height'], ev['coarse']
    sea = erode.drowned(H, ev['edge'], 0.0) | ev['edge']
    land = ~sea
    dist = nd.distance_transform_edt(land) * cell
    band = land & (dist <= 500)
    blk = band & (g > 0.5)
    ex = erode.broken_exposure(sea, -H, cell, cfg, cfg['seafloor'], raw_only=False)[0]
    shore = sea & nd.binary_dilation(land)
    print(f'ridges ({"storm waves on" if cfg["stormWaves"]["enabled"] else "OFF: the averaged coast"}): {time.time() - t0:.0f} s; {steps} steps at {cell:.0f} m')
    print(f'  shore exposure p10/50/90 {np.percentile(ex[shore], [10, 50, 90]).round(2)} (fullExposure {cfg["stormWaves"]["fullExposure"]})')
    exposed = np.zeros_like(land)
    if shore.any():
        _, (iy, ix) = nd.distance_transform_edt(~shore, return_indices=True)
        exposed = ex[iy, ix] >= np.median(ex[shore])
    for nm, m_ in (('exposed', blk & exposed), ('sheltered', blk & ~exposed)):
        a = m_.sum() * cell * cell / 1e6
        hh = H[m_]
        print(f'  blocks > 0.5 m within 500 m of the shore, {nm}: {a:.2f} km2; ground p50/p90 {np.percentile(hh, 50) if hh.size else 0:.1f}/{np.percentile(hh, 90) if hh.size else 0:.1f} m, '
              f'inland p50 {np.median(dist[m_]) if hh.size else 0:.0f} m, depth p90 {np.percentile(g[m_], 90) if hh.size else 0:.1f} m')
        M(f'blocks_km2_{nm}', a); M(f'crest_p50_{nm}', float(np.percentile(hh, 50)) if hh.size else 0.0)
    if lg.waves:
        w = np.array(lg.waves)
        print(f'  per step: largest wave p50 {np.median(w[:, 1]):.1f} m, max {w[:, 1].max():.1f}; thrown {w[:, 3].sum() / 1e6:.2f} Mm3, '
              f'plucked from rock {w[:, 2].sum() / 1e6:.2f} Mm3, left at cliff feet {w[:, 4].sum() / 1e6:.2f} Mm3')
        M('thrown_mm3', w[:, 3].sum() / 1e6); M('cliff_feet_mm3', w[:, 4].sum() / 1e6)
    plt = plt_()
    from matplotlib.colors import LightSource
    fig, ax = plt.subplots(1, 1, figsize=(8, 8))
    ax.imshow(LightSource(315, 35).shade(H, plt.cm.gist_earth, vert_exag=2, dx=cell, dy=cell, vmin=-200, vmax=top + 200))
    yy, xx = np.nonzero(blk)
    ax.scatter(xx, yy, s=3, c='r')
    ax.set_title('blocks > 0.5 m within 500 m of the shore (red)')
    fig.tight_layout()
    fig.savefig('lab-ridges.png', dpi=60)

if __name__ == '__main__':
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
            'makatea': lab_makatea, 'ecology': lab_ecology, 'rivers': lab_rivers, 'groundwater': lab_groundwater, 'memory': lab_memory,
            'slides': lab_slides, 'talus': lab_talus, 'soil': lab_soil, 'wind': lab_wind, 'duricrust': lab_duricrust, 'cement': lab_cement,
            'dunes': lab_dunes, 'deltas': lab_deltas, 'tidal': lab_tidal, 'mangal': lab_mangal, 'beaches': lab_beaches, 'lateral': lab_lateral, 'lips': lab_lips, 'gorge': lab_gorge,
            'rifts': lab_rifts, 'flexure': lab_flexure, 'farload': lab_farload, 'cones': lab_cones, 'stage': lab_stage, 'isle': lab_isle, 'canvas': lab_canvas, 'lavadelta': lab_lavadelta,
            'plateau': lab_plateau, 'geology': lab_geology, 'fog': lab_fog, 'lakes': lab_lakes, 'channels': lab_channels,
            'budget': lab_budget, 'sweeps': lab_sweeps,
            'riparian': lab_riparian, 'shoaling': lab_shoaling, 'provenance': lab_provenance, 'conduits': lab_conduits,
            'checks': lab_checks, 'canopy': lab_canopy, 'ground': lab_ground, 'iceage': lab_iceage, 'glacial': lab_glacial, 'periglacial': lab_periglacial, 'sapping': lab_sapping, 'wetlands': lab_wetlands, 'parrotfish': lab_parrotfish, 'flowfield': lab_flowfield, 'storms': lab_storms, 'perched': lab_perched, 'seagrass': lab_seagrass, 'succession': lab_succession, 'substrate': lab_substrate, 'caldera': lab_caldera, 'waterfalls': lab_waterfalls, 'stands': lab_stands, 'roots': lab_roots, 'pfts': lab_pfts, 'infiltration': lab_infiltration, 'floods': lab_floods, 'swarms': lab_swarms, 'ridges': lab_ridges}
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
