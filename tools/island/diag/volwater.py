"""Water through the volume (catalog 'volwater', ISLAND step 8): rivers on
the lowest open floor, seeps where the water table meets a face, the 4 m
start of gullies.

  python diag/volwater.py BAKEDIR [--sites auto|slab,wall,valley,cliff|cx,cz;cx,cz]
                          [--block 3] [--png DIR] [--tag T]
  python diag/volwater.py BAKEDIR --scan        (once per bake: the overhang per chunk, for --sites auto)

The 2D model routes water over one surface per column: the top. The
volume has more than one: a slab over a gully, an arch, a cave, a notch
all hold floors under rock that the 2D water never sees, and a vertical
face that the 2D grid smears into a slope. This routes water through the
real 3D ground of a block of chunks (bake-volume.ground_field: the cached
rock in its final frame with the loose material on it; nothing is
recomputed, nothing is written into BAKEDIR):

  floors     every column's air gaps, each standing on solid ground (an
             interval: floor and ceiling, interpolated between voxels).
             Water moves from a gap to an overlapping gap in a neighbouring
             column (the passage is open between both floors and both
             ceilings), so it can run under a slab, through an arch, into a
             cave mouth, or fall off a lip onto a floor far below.
  rain       falls on floors open to the sky only (the ecology's climate,
             mm a year); rivers from outside the block come in at its edge
             (the 2D bake's own routing at its grid, Rho8, rain-weighted).
  routing    Priority-Flood over the gaps from the sea and the block's
             edge: each gap's water level (pools where it sits above the
             floor: lakes, plunge pools, sumps), then steepest descent on
             those levels with the diagonal distance taken as 2 - r (Rho8,
             r a hash of the gap: no grid lines, nothing random); flat
             water follows the flood.
  seeps      wherever a gap's floor is below the water table
             (groundwater.npz 'table'), groundwater comes out into it. On
             the top that is the 2D model's seepage; under rock (a cave, a
             notch, the floor under a slab) it is a seep the 2D model
             can't have: 'hidden'. Its face is the rock beside that gap up
             to the table: the seep line. (Flux: the 2D seepage where it
             is; hidden seeps are located, not yet given a flux.)
  falls      a step from one gap to the next that drops more than
             --fall-meters in one column's width: water leaving a lip.

Measured per block: channels (drainage >= --channel-km2) and how much of
their length runs under rock; the share of the 3D channel that leaves the
course routed over the top alone (the same routing, top gaps only: what a
4 m heightfield would do); falls (count, height, drainage, whether the lip
overhangs); seeps (top vs hidden, face area, by height); pools under
rock; gully heads at 4 m (drainage >= --gully-km2) per km2 against the 2D
grid's at the same threshold.
"""
import argparse, heapq, json, math, os, sys, time
import numpy as np
import numba as nb
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
ISL = os.path.dirname(HERE)
sys.path.insert(0, ISL)
sys.path.insert(0, HERE)
from volume_film import load_bake_volume  # noqa: E402

DI = np.array([-1, -1, -1, 0, 0, 1, 1, 1])
DJ = np.array([-1, 0, 1, -1, 1, -1, 0, 1])


# ------------------------------------------------------------------ the block

def block_field(bv, cx0, cz0, nb_, h, C):
    """The solid ground of nb_ x nb_ chunks from (cx0, cz0): (f (n, n, ny),
    k0), f < 0 solid, final frame, columns [i, j] = (x, z). An uncached chunk
    is open sea: the sea floor's fill (volume.seaFloorMeters)."""
    parts = {}
    klo, khi = 10 ** 9, -10 ** 9
    for a in range(nb_):
        for b in range(nb_):
            g = bv.ground_field(cx0 + a, cz0 + b)
            if g is not None:
                f, k0, i0, j0, r, *_ = g
                core = f[r:r + C, r:r + C]
                parts[a, b] = (core, k0)
                klo, khi = min(klo, k0), max(khi, k0 + core.shape[2])
    sea_floor = bv.G['cfg']['volume']['seaFloorMeters']
    if not parts:
        return None, 0
    klo = min(klo, int(math.floor(sea_floor / h)) - 2)
    klo -= 1          # one solid layer under everything: every gap has a floor
    khi += 2          # air on top
    lim = 2 * h
    n = nb_ * C
    y = (klo + np.arange(khi - klo)) * h
    F = np.empty((n, n, khi - klo), np.float32)
    for a in range(nb_):
        for b in range(nb_):
            sl = (slice(a * C, a * C + C), slice(b * C, b * C + C))
            if (a, b) in parts:
                core, k0 = parts[a, b]
                F[sl] = lim
                F[sl][:, :, :k0 - klo] = -lim
                F[sl][:, :, k0 - klo:k0 - klo + core.shape[2]] = core
            else:
                F[sl] = np.clip(y - sea_floor, -lim, lim)[None, None, :]
    F[:, :, 0] = -lim
    return F, klo


@nb.njit(cache=True)
def gaps(F, k0, h):
    """Every column's air gaps: CSR start per column (n*n+1), and per gap
    its floor and ceiling (m, interpolated; ceiling 1e9 when open to the sky)."""
    n, m, ny = F.shape
    cnt = 0
    for i in range(n):
        for j in range(m):
            for k in range(1, ny):
                if F[i, j, k] >= 0 and F[i, j, k - 1] < 0:
                    cnt += 1
    start = np.zeros(n * m + 1, np.int64)
    flo = np.empty(cnt, np.float64)
    cei = np.empty(cnt, np.float64)
    g = 0
    for i in range(n):
        for j in range(m):
            start[i * m + j] = g
            k = 1
            while k < ny:
                if F[i, j, k] >= 0 and F[i, j, k - 1] < 0:
                    a, b = F[i, j, k - 1], F[i, j, k]
                    flo[g] = (k0 + k - 1) * h + h * a / (a - b)
                    kk = k + 1
                    while kk < ny and F[i, j, kk] >= 0:
                        kk += 1
                    if kk < ny:
                        a, b = F[i, j, kk - 1], F[i, j, kk]
                        cei[g] = (k0 + kk - 1) * h + h * a / (a - b)
                    else:
                        cei[g] = 1e9
                    g += 1
                    k = kk
                else:
                    k += 1
    start[n * m] = g
    return start, flo, cei


@nb.njit(cache=True)
def _hash01(a):
    x = np.uint64(a) * np.uint64(0x9E3779B97F4A7C15) + np.uint64(0x632BE59BD9B4E019)
    x ^= x >> np.uint64(31)
    x *= np.uint64(0xBF58476D1CE4E5B9)
    x ^= x >> np.uint64(29)
    return float(x >> np.uint64(11)) / 9007199254740992.0


@nb.njit(cache=True)
def route(start, flo, cei, n, m, sky_only, sea_level):
    """Priority-Flood over the gaps, then Rho8 steepest descent on the levels.
    sky_only: only each column's top gap (routing over the top surface).
    Returns level, receiver (-1 outlet), order (lowest first), active."""
    G = flo.shape[0]
    col = np.empty(G, np.int64)
    for c in range(n * m):
        for g in range(start[c], start[c + 1]):
            col[g] = c
    act = np.ones(G, np.bool_)
    if sky_only:
        for g in range(G):
            act[g] = cei[g] > 1e8
    lev = flo.copy()
    done = np.zeros(G, np.bool_)
    frecv = -np.ones(G, np.int64)
    order = np.empty(G, np.int64)
    no = 0
    heap = [(0.0, np.int64(0))]
    heap.pop()
    for g in range(G):
        if not act[g]:
            continue
        c = col[g]
        i, j = c // m, c % m
        edge = i == 0 or j == 0 or i == n - 1 or j == m - 1
        if edge or (cei[g] > 1e8 and flo[g] < sea_level):
            done[g] = True
            lev[g] = max(flo[g], sea_level)
            heapq.heappush(heap, (lev[g], np.int64(g)))
    while heap:
        w, g = heapq.heappop(heap)
        order[no] = g
        no += 1
        c = col[g]
        i, j = c // m, c % m
        for d in range(8):
            ii, jj = i + DI[d], j + DJ[d]
            if ii < 0 or jj < 0 or ii >= n or jj >= m:
                continue
            cc = ii * m + jj
            for q in range(start[cc], start[cc + 1]):
                if done[q] or not act[q]:
                    continue
                if max(flo[q], flo[g]) >= min(cei[q], cei[g]):
                    continue   # no open passage between the two gaps
                done[q] = True
                lev[q] = max(w, flo[q])
                frecv[q] = g
                heapq.heappush(heap, (lev[q], np.int64(q)))
    # steepest descent on the levels (Rho8), the flood's receiver on flat water
    recv = frecv.copy()
    for t in range(no):
        g = order[t]
        if frecv[g] < 0:
            continue
        c = col[g]
        i, j = c // m, c % m
        rr = _hash01(g)
        best = 0.0
        for d in range(8):
            ii, jj = i + DI[d], j + DJ[d]
            if ii < 0 or jj < 0 or ii >= n or jj >= m:
                continue
            cc = ii * m + jj
            dd = 1.0 if (DI[d] == 0 or DJ[d] == 0) else 2.0 - rr
            for q in range(start[cc], start[cc + 1]):
                if not done[q] or not act[q]:
                    continue
                if max(flo[q], flo[g]) >= min(cei[q], cei[g]):
                    continue
                s = (lev[g] - lev[q]) / dd
                if s > best:
                    best = s
                    recv[g] = q
    return lev, recv, order[:no], col, done


@nb.njit(cache=True)
def accumulate(order, recv, w):
    A = w.copy()
    for t in range(order.shape[0] - 1, -1, -1):
        g = order[t]
        r = recv[g]
        if r >= 0:
            A[r] += A[g]
    return A


# ------------------------------------------------------------------ the 2D side

def flow2d(bake, cfg, cache):
    """The 2D grid's own routing (Rho8 on the filled ground, rain-weighted, as
    the bake routes), cached: receiver and the water (m3 a year) and area (m2)
    through every cell."""
    if os.path.exists(cache):
        d = np.load(cache)
        return d['recv'], d['water'], d['area']
    import hydro, groundwater
    t0 = time.time()
    d = np.load(os.path.join(bake, 'volume.npz'))
    H = d['height'].astype(np.float64)
    sea = d['sea']
    step = json.load(open(os.path.join(bake, 'island.meta.json')))['metersPerSample']
    eco = json.load(open(os.path.join(ISL, 'ecology.json')))
    P, _ = groundwater.climate(H, d['rain'].astype(np.float64), eco['climate'])
    fill, order = hydro.route(H, sea)
    yy, xx = np.indices(H.shape)
    r = ((yy * 73856093 ^ xx * 19349663) % 1000003) / 1000003.0
    recv, _ = hydro.receivers_rho8(fill, sea, r)
    water = hydro.accumulate(order, recv, np.where(sea, 0.0, P / 1000 * step * step).ravel())
    area = hydro.accumulate(order, recv, np.where(sea, 0.0, step * step).ravel())
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    np.savez(cache, recv=recv.astype(np.int64), water=water.astype(np.float32), area=area.astype(np.float32))
    print(f'2D routing: {time.time() - t0:.0f} s, cached in {cache}', flush=True)
    return recv, water.astype(np.float32), area.astype(np.float32)


# ------------------------------------------------------------------ scan

def scan(bake, bv, cfg, out):
    """Per cached chunk: columns with air under rock (overhung) and the
    overhung air's volume. Column-wise, so the rock's offset doesn't matter."""
    h, C, M = bv.chunk_cells(cfg)
    r = bv._ring(cfg)
    rows = []
    t0 = time.time()
    names = sorted(os.listdir(os.path.join(bake, 'volume-cache')))
    for nm in names:
        cx, cz = map(int, nm[:-4].split('_'))
        q = np.load(os.path.join(bake, 'volume-cache', nm))['q'][r:r + C, r:r + C]
        rock = q < 0
        above = np.flip(np.logical_or.accumulate(np.flip(rock, 2), 2), 2)
        over = ~rock[:, :, :-1] & above[:, :, 1:]
        rows.append((cx, cz, int(over.any(2).sum()), int(over.sum())))
    a = np.array(rows, np.int64)
    np.save(out, a)
    print(f'scan: {len(a)} chunks in {time.time() - t0:.0f} s -> {out}; most overhung columns: '
          + ', '.join(f'({x},{z}) {c}' for x, z, c, _ in a[np.argsort(-a[:, 2])[:8]]), flush=True)
    return a


# ------------------------------------------------------------------ main

def run_block(name, why, cx0, cz0, a, bv, cfg, step, flow, gw, P2, png):
    import ledger
    h, C, M = bv.chunk_cells(cfg)
    nbk = a.block
    t0 = time.time()
    F, k0 = block_field(bv, cx0, cz0, nbk, h, C)
    if F is None:
        print(f'{a.tag}{name}: open sea'); return
    n = F.shape[0]
    start, flo, cei = gaps(F, k0, h)
    sky = cei > 1e8
    G = len(flo)
    # column centres (m) and the 2D fields there
    ii, jj = np.indices((n, n))
    X = (cx0 * C + ii + 0.5) * h
    Z = (cz0 * C + jj + 0.5) * h
    smp = lambda A: nd.map_coordinates(A, [Z.ravel() / step, X.ravel() / step], order=1, mode='nearest').reshape(n, n)
    r0, r1 = int(Z.min() / step) - 2, int(Z.max() / step) + 3
    c0, c1 = int(X.min() / step) - 2, int(X.max() / step) + 3
    sub = lambda A: np.asarray(A[r0:r1, c0:c1], np.float64)
    smp_sub = lambda A: nd.map_coordinates(sub(A), [Z.ravel() / step - r0, X.ravel() / step - c0], order=1, mode='nearest').reshape(n, n)
    P = smp_sub(P2)              # rain, mm a year
    table = smp_sub(gw['table'])  # water table, m
    seep2 = smp_sub(gw['seep'])   # 2D seepage, m a year
    ncol = np.diff(start)
    colg = np.repeat(np.arange(n * n), ncol)
    # water in: rain on the sky gaps, the 2D seepage on them; rivers from outside at the edge
    w = np.where(sky, (P.ravel()[colg] / 1000 + seep2.ravel()[colg]) * h * h, 0.0)
    area_w = np.where(sky, h * h, 0.0)
    recv2, water2, area2 = flow
    H2, W2 = gw['table'].shape
    # 2D cells outside the block whose receiver is inside: their water enters there
    x0m, z0m, x1m, z1m = cx0 * C * h, cz0 * C * h, (cx0 + nbk) * C * h, (cz0 + nbk) * C * h
    R0, R1 = max(0, int(z0m / step) - 2), min(H2, int(z1m / step) + 3)
    C0, C1 = max(0, int(x0m / step) - 2), min(W2, int(x1m / step) + 3)
    rr_, cc_ = np.mgrid[R0:R1, C0:C1]
    idx = (rr_ * W2 + cc_).ravel()
    cxm, czm = (cc_.ravel() + 0.5) * step, (rr_.ravel() + 0.5) * step
    inside = lambda x, z: (x >= x0m) & (x < x1m) & (z >= z0m) & (z < z1m)
    rv = recv2[idx]
    ok = rv >= 0
    rx = np.where(ok, (rv % W2 + 0.5) * step, -1e9)
    rz = np.where(ok, (rv // W2 + 0.5) * step, -1e9)
    enter = ok & ~inside(cxm, czm) & inside(rx, rz)
    inflow = 0.0
    for e in np.nonzero(enter)[0]:
        i_ = min(n - 1, max(1, int((rx[e] - x0m) / h)))
        j_ = min(n - 1, max(1, int((rz[e] - z0m) / h)))
        i_, j_ = min(i_, n - 2), min(j_, n - 2)
        c = i_ * n + j_
        g = start[c + 1] - 1          # the column's top gap
        w[g] += water2[idx[e]]
        area_w[g] += area2[idx[e]]
        inflow += water2[idx[e]]
    lev, recv, order, col, done = route(start, flo, cei, n, n, False, 0.0)
    Q = accumulate(order, recv, w)
    A = accumulate(order, recv, area_w)
    # the same over the top alone
    lev_t, recv_t, order_t, _, done_t = route(start, flo, cei, n, n, True, 0.0)
    A_t = accumulate(order_t, recv_t, area_w)
    t_route = time.time() - t0
    core = np.zeros((n, n), bool)
    e_ = 2   # (skip the block's own edge columns in the measures)
    core[e_:n - e_, e_:n - e_] = True
    gcore = core.ravel()[colg] & done & (flo > 0)
    ch_m2 = a.channel_km2 * 1e6
    chan = gcore & (A >= ch_m2)
    under = chan & ~sky
    chan_t = sky & gcore & (A_t >= ch_m2)
    colchan = np.zeros(n * n, bool); colchan[colg[chan]] = True
    colchan_t = np.zeros(n * n, bool); colchan_t[colg[chan_t]] = True
    near_t = nd.binary_dilation(colchan_t.reshape(n, n), iterations=2).ravel()
    off_top = colchan & ~near_t
    L_ch = colchan.sum() * h
    # falls: a step to the receiver that drops more than fall-meters in one column
    has_r = recv >= 0
    drop = np.where(has_r, lev - lev[np.maximum(recv, 0)], 0.0)
    fall = gcore & has_r & (drop >= a.fall_meters) & (A >= a.fall_km2 * 1e6)
    # the lip overhangs when the receiver's column has rock above the lip's floor (water falls clear of a face
    # undercut beneath it) -- or the landing is under rock: a fall into a cave or behind a curtain
    rc = colg[np.maximum(recv, 0)]
    lip_over = fall & (cei[np.maximum(recv, 0)] < flo)   # landing gap's ceiling under the lip: the water falls past a ledge
    # seeps: gaps whose floor is under the water table
    tb = table.ravel()[colg]
    seep = gcore & (flo < tb - 0.5)
    seep_top = seep & sky
    seep_hid = seep & ~sky
    # hidden seeps under ground the 2D model sees dry (the table under the top)
    topflo = flo[start[1:] - 1][colg] if G else flo
    hid_dry = seep_hid & (topflo >= tb)
    face_hid = np.minimum(tb, cei) - flo
    face_hid = np.where(seep_hid, np.maximum(face_hid, 0), 0)
    # pools: water above the floor; under rock
    depth = lev - flo
    pool = gcore & (depth > 0.5)
    pool_hid = pool & ~sky
    sump = pool & (lev > cei)
    # gully heads at 4 m vs the 2D grid's at the same threshold (heads: channel gaps with no channel donor)
    gk = a.gully_km2 * 1e6
    gch = gcore & sky & (A >= gk)
    donor_ch = np.zeros(G, bool)
    src = np.nonzero(gch & (recv >= 0))[0]
    donor_ch[recv[src]] = True
    heads4 = int((gch & ~donor_ch).sum())
    sub2 = area2.reshape(H2, W2)[int(z0m / step) + 1:int(z1m / step) - 1, int(x0m / step) + 1:int(x1m / step) - 1]
    rsub = recv2.reshape(H2, W2)[int(z0m / step) + 1:int(z1m / step) - 1, int(x0m / step) + 1:int(x1m / step) - 1]
    g2 = sub2 >= gk
    hasdonor = np.zeros(H2 * W2, bool)
    rv2 = recv2.reshape(H2, W2)
    blk = (slice(int(z0m / step) - 1, int(z1m / step) + 1), slice(int(x0m / step) - 1, int(x1m / step) + 1))
    srcm = (area2.reshape(H2, W2)[blk] >= gk) & (rv2[blk] >= 0)
    hasdonor[rv2[blk][srcm]] = True
    heads2 = int((g2 & ~hasdonor.reshape(H2, W2)[int(z0m / step) + 1:int(z1m / step) - 1, int(x0m / step) + 1:int(x1m / step) - 1]).sum())
    km2 = ((n - 2 * e_) * h) ** 2 / 1e6
    land_km2 = (gcore & sky).sum() * h * h / 1e6
    fl = np.nonzero(fall)[0]
    fh = drop[fl]
    msg = (f'{a.tag}{name} chunks ({cx0},{cz0}) x{nbk} [{why}], {time.time() - t0:.0f} s ({G} gaps, {(~sky).sum()} under rock): '
           f'land {land_km2:.2f} km2, rivers in at the edge {inflow / 1e6:.1f} Mm3/yr\n'
           f'   channels (>= {a.channel_km2} km2): {L_ch / 1e3:.2f} km, under rock {under.sum() * h:.0f} m '
           f'(max drainage there {A[under].max() / 1e6 if under.any() else 0:.2f} km2), off the top-only course {off_top.sum() * h:.0f} m '
           f'({off_top.sum() / max(colchan.sum(), 1):.1%})\n'
           f'   falls (>= {a.fall_meters:.0f} m in a column, >= {a.fall_km2} km2): {len(fl)}'
           + (f', height p50/max {np.median(fh):.0f}/{fh.max():.0f} m, past an overhang {lip_over.sum()}' if len(fl) else '') + '\n'
           f'   seeps: top {seep_top.sum() * h * h / 1e3:.1f}k m2 (2D seepage), hidden under rock {seep_hid.sum()} gaps '
           f'({hid_dry.sum()} where the 2D ground is dry), face {face_hid.sum() * h / 1e3:.1f}k m2'
           + (f', heights p10/p50/p90 {np.percentile(flo[seep_hid], 10):.0f}/{np.median(flo[seep_hid]):.0f}/{np.percentile(flo[seep_hid], 90):.0f} m' if seep_hid.any() else '') + '\n'
           f'   pools: {pool.sum() * h * h / 1e3:.1f}k m2, under rock {pool_hid.sum() * h * h / 1e3:.1f}k m2, sumps (water over the roof) {sump.sum()}\n'
           f'   gully heads (>= {a.gully_km2} km2): 4 m {heads4 / max(land_km2, 1e-9):.1f}/km2, the 2D {step:.0f} m grid {heads2 / max(land_km2, 1e-9):.1f}/km2')
    print(msg, flush=True)
    for k_, v_ in (('channel_km', L_ch / 1e3), ('under_rock_m', under.sum() * h), ('off_top_share', off_top.sum() / max(colchan.sum(), 1)),
                   ('falls', len(fl)), ('falls_overhang', int(lip_over.sum())), ('seep_hidden_gaps', int(seep_hid.sum())),
                   ('seep_hidden_dry2d', int(hid_dry.sum())), ('pool_under_rock_m2', pool_hid.sum() * h * h),
                   ('gully_heads_4m_km2', heads4 / max(land_km2, 1e-9)), ('gully_heads_2d_km2', heads2 / max(land_km2, 1e-9))):
        ledger.metric(f'{name}_{k_}', v_)
    if png:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        top = flo[start[1:] - 1].reshape(n, n)
        gx, gz = np.gradient(top, h)
        shade = np.clip(0.6 + (gx - gz) * 0.5, 0, 1)
        fig, ax = plt.subplots(1, 3, figsize=(27, 9))
        ax[0].imshow(shade.T, cmap='gray', origin='upper', extent=(0, n * h, n * h, 0))
        # every gap's drainage drawn at its column, under-rock in red over the top in blue
        def drawq(axx, mask, A_, cmap, lo):
            img = np.zeros(n * n)
            np.maximum.at(img, colg[mask], np.log10(np.maximum(A_[mask], 1)))
            img = np.ma.masked_less(img.reshape(n, n), lo)
            axx.imshow(img.T, cmap=cmap, origin='upper', extent=(0, n * h, n * h, 0), vmin=lo, vmax=8, alpha=0.9)
        drawq(ax[0], gcore & sky & (A >= gk), A, 'Blues', math.log10(gk))
        drawq(ax[0], gcore & ~sky & (A >= gk), A, 'autumn', math.log10(gk))
        hx, hz = colg[seep_hid] // n, colg[seep_hid] % n
        ax[0].scatter(hx * h, hz * h, s=2, c='orange', label='hidden seep')
        fx, fz = colg[fall] // n, colg[fall] % n
        ax[0].scatter(fx * h, fz * h, s=30, c='white', edgecolors='k', marker='v', label='fall')
        ax[0].legend(loc='lower right')
        ax[0].set_title(f'{name}: drainage >= {a.gully_km2} km2 (blue over the top, red under rock), seeps, falls')
        ax[1].imshow(shade.T, cmap='gray', origin='upper', extent=(0, n * h, n * h, 0))
        dif = np.zeros((n, n, 3))
        dif[..., 2] = colchan_t.reshape(n, n)
        dif[..., 0] = colchan.reshape(n, n)
        dif[..., 1] = (colchan & colchan_t).reshape(n, n)
        ax[1].imshow(np.transpose(dif, (1, 0, 2)), origin='upper', extent=(0, n * h, n * h, 0), alpha=0.7)
        ax[1].set_title(f'channels >= {a.channel_km2} km2: 3D red, top only blue, both white')
        # the section through the deepest under-rock channel (or the biggest fall)
        pick = np.nonzero(under)[0]
        if len(pick):
            g0 = pick[np.argmax(A[pick])]
        elif len(fl):
            g0 = fl[np.argmax(A[fl])]
        else:
            g0 = int(np.argmax(np.where(gcore, A, 0)))
        ci, cj = colg[g0] // n, colg[g0] % n
        sec = (F[:, cj, :] < 0).astype(float)
        ys = (k0 + np.arange(F.shape[2])) * h
        ax[2].imshow(1 - sec.T, origin='lower', cmap='gray', aspect='auto', extent=(0, n * h, ys[0], ys[-1]))
        on = np.nonzero((colg % n == cj) & (A >= gk) & done)[0]
        ax[2].scatter((colg[on] // n) * h, lev[on], s=6, c=np.where(sky[on], 'b', 'r'))
        sp = np.nonzero((colg % n == cj) & seep_hid)[0]
        ax[2].scatter((colg[sp] // n) * h, flo[sp], s=6, c='orange')
        ax[2].axhline(0, color='c', lw=0.5)
        ax[2].set_ylim(max(ys[0], lev[on].min() - 60) if len(on) else ys[0], min(ys[-1], top[:, cj].max() + 40))
        ax[2].set_title(f'section along x at z={cj * h:.0f} m: rock black, water (blue top, red under rock), hidden seeps orange')
        fig.tight_layout()
        fig.savefig(os.path.join(png, f'{a.tag}{name}.png'), dpi=55)
        plt.close(fig)


def main():
    import ledger
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('bake')
    ap.add_argument('--sites', default='auto')
    ap.add_argument('--block', type=int, default=3)
    ap.add_argument('--channel-km2', type=float, default=0.1)
    ap.add_argument('--gully-km2', type=float, default=0.01)
    ap.add_argument('--fall-meters', type=float, default=12.0)
    ap.add_argument('--fall-km2', type=float, default=0.01)
    ap.add_argument('--scan', action='store_true')
    ap.add_argument('--png')
    ap.add_argument('--tag', default='')
    ap.add_argument('--work', default='S:/jweb-island/exp/labs/volwater')
    a = ap.parse_args()
    import procutil
    procutil.background()
    ledger.start('volwater', sys.argv[1:], outdir=a.png)
    bv = load_bake_volume()
    cfg = json.load(open(os.path.join(ISL, 'island.json'), encoding='utf-8'))
    meta = json.load(open(os.path.join(a.bake, 'island.meta.json')))
    step = meta['metersPerSample']
    prep = os.path.join(a.bake, 'volume-prep')
    shape = np.load(os.path.join(prep, 'E.npy'), mmap_mode='r').shape
    bv._init(a.bake, cfg, step, shape)
    h, C, M = bv.chunk_cells(cfg)
    tagb = os.path.basename(os.path.normpath(a.bake))
    scan_path = os.path.join(a.work, f'{tagb}-scan.npy')
    if a.scan or (a.sites == 'auto' and not os.path.exists(scan_path)):
        os.makedirs(a.work, exist_ok=True)
        sc = scan(a.bake, bv, cfg, scan_path)
        if a.scan:
            return
    flow = flow2d(a.bake, cfg, os.path.join(a.work, f'{tagb}-flow2d.npz'))
    g = np.load(os.path.join(a.bake, 'groundwater.npz'))
    gw = {'table': g['table'], 'seep': g['seep']}
    import groundwater
    d = np.load(os.path.join(a.bake, 'volume.npz'))
    eco = json.load(open(os.path.join(ISL, 'ecology.json')))
    P2, _ = groundwater.climate(d['height'].astype(np.float64), d['rain'].astype(np.float64), eco['climate'])
    del d
    half = a.block // 2
    sites = {}
    kinds = a.sites.split(',') if a.sites != 'auto' else ['slab', 'valley', 'tubes', 'wall', 'cliff']
    if all(k.isalpha() for k in kinds):
        sc = np.load(scan_path)
        if 'slab' in kinds:
            # the chunk with the most overhung columns away from the shore (a slab, an arch, a cave: not a notch)
            H = np.load(os.path.join(prep, 'height.npy'), mmap_mode='r')
            best = None
            for x, z, c, v in sc[np.argsort(-sc[:, 2])[:60]]:
                hc = float(H[min(H.shape[0] - 1, int((z + 0.5) * C * h / step)), min(H.shape[1] - 1, int((x + 0.5) * C * h / step))])
                if hc > 60:
                    best = (x, z, c, hc); break
            if best:
                sites['slab'] = ((best[0], best[1]), f'{best[2]} overhung columns, ground {best[3]:.0f} m')
        if 'valley' in kinds:
            # the biggest 2D river that runs through a chunk with overhangs
            recv2, water2, area2 = flow
            W2 = gw['table'].shape[1]
            ov = {(int(x), int(z)): int(c) for x, z, c, _ in sc}
            ar = area2.reshape(gw['table'].shape)
            best = None
            taken = [xy for xy, _ in sites.values()]
            for (x, z), c in sorted(ov.items(), key=lambda t: -t[1])[:300]:
                if any(abs(x - tx) <= a.block and abs(z - tz) <= a.block for tx, tz in taken):
                    continue
                r0, c0 = int(z * C * h / step), int(x * C * h / step)
                blk = ar[r0:r0 + int(C * h / step), c0:c0 + int(C * h / step)]
                Hc = np.load(os.path.join(prep, 'height.npy'), mmap_mode='r')[r0:r0 + int(C * h / step), c0:c0 + int(C * h / step)]
                land = Hc > 20
                if not land.any():
                    continue
                amax = float(blk[land].max())
                if best is None or amax * c > best[2]:
                    best = (x, z, amax * c, amax, c)
            if best:
                sites['valley'] = ((best[0], best[1]), f'river {best[3] / 1e6:.1f} km2 through {best[4]} overhung columns')
        import lab3d
        more = lab3d.pick_sites(a.bake, step, C, h, [k for k in kinds if k in ('wall', 'cliff', 'tubes')])
        sites.update(more)
    else:
        for i, s in enumerate(a.sites.split(';')):
            x, z = map(int, s.split(','))
            sites[f'site{i}'] = ((x, z), f'chunk {x},{z}')
    if a.png:
        os.makedirs(a.png, exist_ok=True)
    for name, ((cx, cz), why) in sites.items():
        run_block(name, why, cx - half, cz - half, a, bv, cfg, step, flow, gw, P2, a.png)


if __name__ == '__main__':
    main()
