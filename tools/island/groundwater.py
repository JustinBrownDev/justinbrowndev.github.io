"""Groundwater: the water table under the island (roadmap step 5).

The island is a sponge: rain that isn't evaporated soaks in (recharge),
flows through the ground toward lower water (the sea, rivers, lakes) at a
rate set by how easily each material lets it through, and comes out again
where the water table meets the ground: springs, seep lines, marsh.

  climate(): rain and potential evaporation (mm a year), from the same
     model the ecology uses (ecology.json 'climate'), so the water table and
     what grows read one climate.
  recharge(): what soaks in: rain minus actual evaporation (Budyko's curve:
     dry places evaporate nearly all their rain, wet ones nearly all their
     potential), times the share that infiltrates rather than runs off
     (less on bare rock and steep ground).
  transmissivity(): how much water the ground passes sideways (m2 a year):
     each material's conductivity times its thickness. Fines (soil) little,
     blocks and gravel a lot, rotted saprolite little, the rock by its
     hardness: the soft volcanic pile (clinker between flows, joints) very
     permeable, the hard crystalline cores nearly tight, over an aquifer
     `aquiferMeters` deep.
  solve(): the steady water table (Dupuit, unconfined, linearised): the
     divergence of T grad H plus recharge is zero; the sea holds it at 0 m,
     rivers and lakes at their surface; wherever it would stand above the
     ground it is held at the ground and the water comes out there
     (seepage), found by repeating the solve.

Nothing random; the inputs are the landform model's outputs.
"""
import json, os
import numpy as np
from scipy import ndimage as nd
from scipy import sparse
from scipy.sparse import linalg as sla

import erode

HERE = os.path.dirname(os.path.abspath(__file__))


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def climate(h, rain_rel, eco_climate):
    """Rain P and potential evaporation PET, mm a year (as ecology.simulate,
    without the slope's sun: the ground-water scale is coarser)."""
    cl = eco_climate
    T = cl['seaLevelTemp'] - cl['lapseRate'] * np.maximum(h, 0) / 1000
    P = cl['rainBaseMm'] + rain_rel * cl['rainOrographicMm']
    import ecology
    pet = ecology.potential_evaporation(T, P, 1.0, cl).astype(np.float64)
    return P, pet


def recharge(P, pet, soil, slope, gw):
    """Recharge, m a year: (P - AET) * the infiltrating share. AET from
    Budyko's curve (Fu's form, `budykoW`)."""
    w = gw['budykoW']
    phi = pet / np.maximum(P, 1)
    aet = P * (1 + phi - (1 + phi ** w) ** (1 / w))
    surplus = np.maximum(P - aet, 0)
    # bare rock sheds more of it; steep ground too
    inf = gw['infiltration'] * (1 - gw['bareRunoff'] * (1 - smooth(0.03, 0.3, soil))) \
        * (1 - gw['steepRunoff'] * smooth(gw['steepSlope'][0], gw['steepSlope'][1], slope))
    return surplus * inf / 1000, surplus / 1000


def transmissivity(soil, coarse, sap, hard, gw, alluvium=0.0, dikes=None):
    """m2 a year: sum of conductivity (m a year) x thickness (m). Fines the
    water laid down (alluvium: silt and clay settle where water slows) pass
    water far less than the soil weathered in place. Dikes (0..1: the dense
    dike complex of the rift zones and summits, construct.core) wall the
    permeable flows into compartments (Hawai'i's dike-intruded rock ~0.03-0.3
    m a day against ~300-1500 m a day between dikes: high-level water
    hundreds of metres above the sea, Ko'olau, Waiahole; Kilauea's summit
    ~600 m). The water crosses flows and dikes in series: the harmonic mean
    over a dike share f = dikeShare x dikes, so a few per cent of dikes
    already walls the flows in (the dikes' own conductivity `dike` sets the
    bulk)."""
    K = gw['conductivity']
    fines = np.maximum(soil - coarse - alluvium, 0)
    krock = np.exp(np.log(K['rockSoft']) + (np.log(K['rockHard']) - np.log(K['rockSoft'])) * np.clip(hard, 0, 1))
    kalong = None
    if dikes is not None and K.get('dikeShare', 0) > 0:
        f = K['dikeShare'] * np.clip(dikes, 0, 1)
        if K.get('dikeAnisotropy'):
            fc = f * K.get('dikeCrossShare', 0.1)            # along the strike only the dikes that cross it stand in the way
            kalong = 1 / ((1 - fc) / krock + fc / K['dike'])
        krock = 1 / ((1 - f) / krock + f / K['dike'])
    rest = K['fines'] * fines + K['alluvium'] * alluvium + K['coarse'] * coarse + K['saprolite'] * sap
    T = np.maximum(rest + krock * gw['aquiferMeters'], gw['minTransmissivity'])
    if kalong is None:
        return T
    # `dikeAnisotropy`: a rift zone's dikes are parallel sheets: water moves freely ALONG them inside each
    # compartment and hardly ACROSS them. The strike is read from the dike field itself: its structure tensor
    # (the smoothed outer product of its gradient) points across the rift; where the field has no one direction
    # (the summit's crossing swarms: coherence 0) the dikes wall the water in every way. The full tensor
    # T = T across x I + (T along - T across) x coherence x u u' (u the strike) goes to the solver as
    # (Txx, Tyy, Txy): the cross term keeps a rift at any angle to the grid the same (the lab's rotation check).
    from scipy import ndimage as nd
    d = nd.gaussian_filter(np.clip(dikes, 0, 1).astype(float), 1.0)
    gy, gx = np.gradient(d)
    sg = float(K.get('dikeStrikeCells', 3))
    jxx, jyy, jxy = (nd.gaussian_filter(v, sg) for v in (gx * gx, gy * gy, gx * gy))
    tr = jxx + jyy
    root = np.sqrt((jxx - jyy) ** 2 + 4 * jxy ** 2)
    coh = np.where(tr > 1e-12, root / np.maximum(tr, 1e-12), 0.0)
    th = 0.5 * np.arctan2(2 * jxy, jxx - jyy)                # the direction ACROSS the rift (largest gradient), x = columns
    ux, uy = -np.sin(th), np.cos(th)                         # the strike
    Ta = np.maximum(rest + kalong * gw['aquiferMeters'], gw['minTransmissivity'])
    D = (Ta - T) * coh
    return np.stack([T + D * ux * ux, T + D * uy * uy, D * ux * uy])


def _system_iso(T, fixed, cell):
    """Sparse matrix of div(T grad .) on the grid (harmonic-mean faces), with
    fixed cells as identity rows."""
    H, W = T.shape
    n = H * W
    idx = np.arange(n).reshape(H, W)
    rows, cols, vals = [], [], []
    diag = np.zeros(n)
    for dy, dx in ((0, 1), (1, 0)):
        a = idx[:H - dy, :W - dx].ravel()
        b = idx[dy:, dx:].ravel()
        ta, tb = T.ravel()[a], T.ravel()[b]
        c = 2 * ta * tb / (ta + tb) / (cell * cell)
        for p, q in ((a, b), (b, a)):
            free = ~fixed.ravel()[p]
            rows.append(p[free]); cols.append(q[free]); vals.append(c[free])
            np.add.at(diag, p[free], -c[free])
    f = fixed.ravel()
    diag[f] = 1.0
    rows.append(np.arange(n)); cols.append(np.arange(n)); vals.append(diag)
    return sparse.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n))


def _system(T, fixed, cell):
    """Sparse matrix of div(T grad .) on the grid (harmonic-mean faces), with
    fixed cells as identity rows. T: one field, or (Txx, Tyy, Txy) for an
    anisotropic ground (`dikeAnisotropy`): the cross term's flux over a face
    takes the gradient along the face as the mean of the two cells' central
    differences (left out on the grid's outermost rows and columns)."""
    if T.ndim == 2:
        return _system_iso(T, fixed, cell)                   # (the isotropic assembly, untouched: the same numbers as before)
    Tx, Ty, Txy = T[0], T[1], T[2]
    H, W = Tx.shape
    n = H * W
    idx = np.arange(n).reshape(H, W)
    rows, cols, vals = [], [], []
    ff = fixed.ravel()

    def add(p, q, v):
        free = ~ff[p]
        rows.append(p[free]); cols.append(q[free]); vals.append(v[free])

    for dy, dx in ((0, 1), (1, 0)):
        a = idx[:H - dy, :W - dx].ravel()
        b = idx[dy:, dx:].ravel()
        Tf = Tx if dx else Ty
        ta, tb = Tf.ravel()[a], Tf.ravel()[b]
        c = 2 * ta * tb / (ta + tb) / (cell * cell)
        # flux a -> b over the face: c (H[b] - H[a]); it enters a's row as +, b's as -
        add(a, b, c); add(a, a, -c); add(b, a, c); add(b, b, -c)
        if Txy is not None:
            # the cross term: Txy x d/d(along the face), from the four cells beside the face's two
            if dx:
                A, B = idx[1:H - 1, :W - 1].ravel(), idx[1:H - 1, 1:].ravel()
                up, dn = (idx[:H - 2, :W - 1].ravel(), idx[:H - 2, 1:].ravel()), (idx[2:, :W - 1].ravel(), idx[2:, 1:].ravel())
            else:
                A, B = idx[:H - 1, 1:W - 1].ravel(), idx[1:, 1:W - 1].ravel()
                up, dn = (idx[:H - 1, :W - 2].ravel(), idx[1:, :W - 2].ravel()), (idx[:H - 1, 2:].ravel(), idx[1:, 2:].ravel())
            cx = 0.5 * (Txy.ravel()[A] + Txy.ravel()[B]) * 0.25 / (cell * cell)
            for k in dn:
                add(A, k, cx); add(B, k, -cx)
            for k in up:
                add(A, k, -cx); add(B, k, cx)
    f = ff
    rows.append(np.nonzero(f)[0]); cols.append(np.nonzero(f)[0]); vals.append(np.ones(int(f.sum())))
    return sparse.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n))


def solve(ground, T, R, held, held_level, cell, iterations, log=print, full=False):
    """Steady water table H (m) on the grid. held: cells whose water level is
    given (sea, rivers, lakes: held_level). Where H would stand above the
    ground it is held there (seepage); a seepage cell the water flows into
    instead of out of is released again. Returns H and the seepage (m a
    year of water coming out per unit area, >= 0)."""
    seep = np.zeros(ground.shape, bool)
    H = None
    for it in range(iterations):
        fixed = held | seep
        A = _system(T, fixed, cell)
        b = np.where(fixed, np.where(held, held_level, ground), -R).ravel()
        H = sla.spsolve(A.tocsc(), b).reshape(ground.shape)
        # discharge at the fixed cells: what the neighbours send in, plus recharge
        q = (_system(T, np.zeros_like(fixed), cell) @ H.ravel()).reshape(ground.shape) + R
        over = (H > ground + 1e-3) & ~fixed
        release = seep & (q < 0)        # (q > 0: more water arrives than flows on: it comes out, a spring;
                                        # q < 0: the ground would draw water in: not a spring, released)
        n_over, n_rel = int(over.sum()), int(release.sum())
        log(f'  groundwater pass {it + 1}: {n_over} cells over the ground, {n_rel} released, '
            f'seeping {seep.sum()} cells')
        if n_over == 0 and n_rel == 0:
            break
        seep = (seep & ~release) | over
    q = (_system(T, np.zeros(ground.shape, bool), cell) @ H.ravel()).reshape(ground.shape) + R
    out = np.where(seep, np.maximum(q, 0), 0.0)
    if full:
        return H, out, q   # (q: the net outflow everywhere: > 0 at the held cells the water leaves by)
    return H, out


def perch_capacity(sap, pc):
    """How fast water can leak down through the ground (m a year): the
    weathered rock (saprolite, standing for the weathered flow tops, ash
    beds and buried soils of an old pile) passes `weatheredKv`, fresh
    layered lava `rockKv` (its vertical conductivity: Hawaiian lava passes
    water hundreds of times less across its layers than along them, still
    far more than any rain); log-blended by 1 - exp(-sap / weatheredMeters)."""
    r = 1 - np.exp(-np.maximum(sap, 0) / pc['weatheredMeters'])
    return np.exp(np.log(pc['rockKv']) * (1 - r) + np.log(pc['weatheredKv']) * r)


def _perch_route(order, recv, excess, spare, chan, area):
    """The perched water's path (in place on nothing; returns deep, springs,
    coast in m3 a year per cell): each cell's excess joins what flows in
    from upslope; a channel takes it all (the valley has cut the perching
    layer: springs); elsewhere the ground below takes what it can (spare
    capacity: it leaks down to the deep water) and the rest flows on; what
    leaves the map or reaches the sea seeps at the coast."""
    n = order.shape[0]
    F = excess * area
    deep = np.zeros(n)
    spring = np.zeros(n)
    coast = np.zeros(n)
    for t in range(n - 1, -1, -1):
        i = order[t]
        f = F[i]
        if f <= 0:
            continue
        if chan[i]:
            spring[i] += f
            continue
        lk = min(f, spare[i] * area)
        deep[i] += lk
        f -= lk
        r = recv[i]
        if r >= 0:
            F[r] += f
        else:
            coast[i] += f
    return deep, spring, coast


try:
    from numba import njit as _njit
    _perch_route = _njit(cache=True)(_perch_route)
except ImportError:   # (pure Python works, slowly)
    pass


def perched(R, sap, chan, order, recv, cell, pc, h=None):
    """Perched water (`groundwater.perched`): where the rain soaks in faster
    than the weathered rock lets it down (perch_capacity), the excess runs
    downslope on the weathered layer (the surface's drainage: the layers
    follow the ground), leaks down where the ground has room, and comes out
    as springs where a stream has cut into it (Pololu's spring-fed
    tributaries, Kohala; East Maui's Haiku: perched water over the lens).
    The perching beds are the old pile's buried soils and weathered flow
    tops, not only the skin on top: a valley stripped to fresh rock still
    has them in its walls, so the ground's weathering is read over the
    neighbourhood (saprolite smoothed over `regionMeters`), and the water
    comes out wherever the ground is cut more than `depthMeters` below its
    neighbourhood (h: valley walls and floors, a seepage face) as well as
    in the channels.
    R: recharge, m a year. Returns (the deep recharge, m a year: what
    reaches the main water table; springs and coast seeps, m3 a year per
    cell)."""
    rg = pc.get('regionMeters', 0) / cell
    sap_r = nd.gaussian_filter(np.asarray(sap, np.float64), rg, mode='nearest') if rg > 0 else sap
    Lc = perch_capacity(sap_r, pc)
    if h is not None and rg > 0:
        cut = nd.gaussian_filter(np.asarray(h, np.float64), rg, mode='nearest') - h > pc.get('depthMeters', 20.0)
        chan = np.asarray(chan, bool) | cut
    Rf = np.maximum(R, 0).ravel()
    ex = np.maximum(Rf - Lc.ravel(), 0)
    sp = np.maximum(Lc.ravel() - Rf, 0)
    area = cell * cell
    deep, spring, coast = _perch_route(order, recv, ex, sp, chan.ravel().astype(np.bool_), area)
    Rd = (Rf - ex) + deep / area
    return Rd.reshape(R.shape), spring.reshape(R.shape), coast.reshape(R.shape)


def run(out_dir, cfg, log=print):
    """From the landform bake's outputs (volume.npz, rivers.json,
    hardness.png): the water table on cfg['groundwater']['cellMeters'], saved
    to out/groundwater.npz at the bake's grid (depth to the water table m,
    seepage m a year, recharge m a year)."""
    from PIL import Image
    gw = cfg['groundwater']
    eco = json.load(open(os.path.join(HERE, 'ecology.json')))
    d = np.load(os.path.join(out_dir, 'volume.npz'))
    meta = json.load(open(os.path.join(out_dir, 'island.meta.json')))
    step = meta['metersPerSample']
    f = max(1, int(round(gw['cellMeters'] / step)))
    cell = step * f
    co = lambda a: erode._coarsen(np.asarray(a, np.float64), f) if f > 1 else np.asarray(a, np.float64)
    h, soil, coarse = co(d['height']), co(d['soil']), co(d['coarse'])
    sap = co(d['saprolite'])
    allu = co(d['alluvium']) if 'alluvium' in d.files else 0.0
    rain = co(d['rain'])
    sea = co(d['sea']) > 0.5
    water = d['water'].astype(np.float64)
    hard = np.asarray(Image.open(os.path.join(out_dir, 'hardness.png'))).astype(np.float64)
    if hard.ndim == 3:
        hard = hard[..., 0]
    hard = co(hard / (65535.0 if hard.max() > 255 else 255.0))
    # rivers: the cells their courses cross
    riv = np.zeros(h.shape, bool)
    for pts in json.load(open(os.path.join(out_dir, 'rivers.json'))):
        p = np.asarray(pts, np.float64)
        r = np.clip((p[:, 1] / cell).astype(int), 0, h.shape[0] - 1)
        c = np.clip((p[:, 0] / cell).astype(int), 0, h.shape[1] - 1)
        riv[r, c] = True
    lake = co(np.isfinite(water) & ~d['sea']) > 0.5
    lake_lvl = co(np.nan_to_num(water, nan=0.0))
    # (rivers drain only where the table reaches their bed, unless riversHeld: see island.json)
    held = sea | lake | (riv if gw.get('riversHeld', False) else False)
    level = np.where(sea, 0.0, np.where(lake, lake_lvl, h))
    low = (h <= 0) & ~held   # land at or below the sea: the table at the sea's level (held at its own ground the sea would pour in as a 'spring')
    held = held | low
    level = np.where(low, 0.0, level)
    gy, gx = np.gradient(h, cell)
    slope = np.hypot(gx, gy)
    P, pet = climate(h, rain, eco['climate'])
    R, surplus = recharge(P, pet, soil, slope, gw)
    R = np.where(held, 0.0, R)
    dikes = co(d['dikes']) if 'dikes' in d.files else None
    T = transmissivity(soil, coarse, sap, hard, gw, allu, dikes)
    log(f'groundwater: {h.shape[1]}x{h.shape[0]} @ {cell:.0f} m; recharge p50 on land {np.median(R[~sea]) * 1000:.0f} mm/yr; '
        f'T p10/50/90 {np.percentile((T[0] if T.ndim == 3 else T)[~sea], [10, 50, 90]).round(0)} m2/yr')
    H, seep = solve(h, T, R, held, level, cell, gw['iterations'], log)
    depth = np.where(sea, 0.0, np.maximum(h - H, 0))
    land = ~sea
    log(f'groundwater: depth to the water table p10/50/90 on land {np.percentile(depth[land], [10, 50, 90]).round(1)} m; '
        f'seeping {(seep[land] > 0).mean() * 100:.1f}% of the land')
    shape = d['height'].shape
    up = lambda a: nd.zoom(a, (shape[0] / a.shape[0], shape[1] / a.shape[1]), order=1)[:shape[0], :shape[1]] if f > 1 else a
    np.savez_compressed(os.path.join(out_dir, 'groundwater.npz'), depth=up(depth).astype(np.float32),
                        seep=up(seep).astype(np.float32), recharge=up(R).astype(np.float32),
                        table=up(H).astype(np.float32), cellMeters=cell)
    return depth, seep, R


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(HERE, 'out'))
    a = ap.parse_args()
    cfg = json.load(open(os.path.join(HERE, 'island.json')))
    run(a.out, cfg)
