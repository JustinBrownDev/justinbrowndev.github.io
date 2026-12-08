"""The 3D lab: the volume pass on a few chunks, measured from the voxels.

  python diag/lab3d.py BAKEDIR [--sites auto|cliff,tubes,karst,wall|x,z;x,z]
                       [--set volume.key=json ...] [--png DIR] [--tag T]

The volume pass (bake-volume.py: the weathering front, the waves' notches
from the waterline history, lava tubes and flank-margin caves carved, the
collapse rule) takes hours over the whole island. Its forms are local: a
sea notch is a few chunks of one coast, a tube a strip of one flank. This
runs exactly that pass (rock_chunk, as diag/volume_film.py does) on one
chunk per site, from a prepared bake (BAKEDIR/volume-prep, read only:
nothing is written into BAKEDIR), with settings from island.json and
--set, and measures the rock it makes:

  overhang   air with rock above it in its column (a notch, a shelter, a
             cave): its volume, the share of columns that have any, and
             how deep it reaches in from open air (the deepest point's
             horizontal distance to air with open sky above)
  caves      air pockets with no path to the sky inside the chunk and its
             margin (tube runs, flank-margin caves, closed karst): count,
             volume, the largest
  at sea     the overhang within 15 m of sea level (wave notches, sea caves)
  fallen     the collapse rule's work (voxels that fell)

Sites: auto picks one chunk of each kind from the bake: cliff (the shore
with the steepest rise within 150 m), tubes (the most tube path), karst
(soluble rock with the most waterline record), wall (the steepest high
ground: an amphitheatre headwall). Or give metres x,z (east, south).
--png: a cross-section, an overhang-depth map and the voids seen along the
coast (x against height) per site; printed: the voids by height.
"""
import argparse, json, math, os, sys, time
import numpy as np
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
ISL = os.path.dirname(HERE)
sys.path.insert(0, ISL)
sys.path.insert(0, HERE)
from volume_film import load_bake_volume  # noqa: E402


def measure_falls(f, k0, h, X, Z, falls, reach=30.0):
    """Each fall (BAKEDIR/falls.npy) inside the chunk, read off the rock:
    the rock top along the stream's line, lip to foot and a voxel beyond
    each, sampled every half voxel from the nearest column: the steepest
    voxel-to-voxel slope (deg), the wall (the drop taken by steps steeper
    than 70 deg) against the fall's drop, and the overhung air within reach
    m of the face's point (m3; the deepest reach in from open air)."""
    solid = f < 0
    nk = solid.shape[2]
    top = np.where(solid.any(2), nk - 1 - np.argmax(np.flip(solid, 2), 2), -1)
    topm = (k0 + top + 0.5) * h
    # overhung air: air with rock above it in its column
    above = np.flip(np.maximum.accumulate(np.flip(solid, 2), 2), 2)
    ov = ~solid & np.concatenate([above[:, :, 1:], np.zeros_like(above[:, :, :1])], 2)
    x0, z0 = float(X[0, 0]), float(Z[0, 0])
    n = f.shape[0]
    rows = []
    for rec in falls:
        lx, lz, fx, fz, hd = rec[:5]
        L = float(np.hypot(fx - lx, fz - lz))
        if L <= 0:
            continue
        dx, dz = (fx - lx) / L, (fz - lz) / L
        ts = np.arange(-h, L + h + 1e-9, h / 2)        # (lip to foot and a voxel beyond each: this fall's drop only)
        ii = np.round((lx + ts * dx - x0) / h).astype(int)
        jj = np.round((lz + ts * dz - z0) / h).astype(int)
        if ii.min() < 0 or jj.min() < 0 or ii.max() >= n or jj.max() >= n:
            continue
        prof = topm[ii, jj]
        # voxel to voxel: the profile at one voxel's run
        d = prof[:-2] - prof[2:]
        sl = np.degrees(np.arctan2(np.abs(d), h))      # (samples half a voxel apart: two make a voxel's run)
        # the wall: the drop down the profile's steps steeper than 70 deg (each voxel step once)
        # (over a voxel's run, every other sample: each step counted once)
        st = prof[2::2] - prof[:-2:2]
        wall = float(-st[(st < 0) & (np.degrees(np.arctan2(-st, h)) > 70)].sum())
        mx, mz = 0.5 * (lx + fx), 0.5 * (lz + fz)
        I, J = np.mgrid[0:n, 0:n]
        near = (((I * h + x0) - mx) ** 2 + ((J * h + z0) - mz) ** 2) <= reach * reach
        ovm = float(ov[near].sum() * h ** 3)
        rows.append(dict(h=float(hd), slope=float(sl.max()), wall=wall, over=ovm))
    if ov.any():
        oi, oj = np.nonzero(ov.any(2))
        print(f'   overhung columns at x {(oi * h + x0).min():.0f}-{(oi * h + x0).max():.0f}, z {(oj * h + z0).min():.0f}-{(oj * h + z0).max():.0f} m')
    return rows


def pick_sites(bake, step, C, h, kinds):
    prep = os.path.join(bake, 'volume-prep')
    H = np.load(os.path.join(prep, 'height.npy')).astype(np.float64)
    land = H > 0
    cw = C * h
    out = {}

    def chunk_of(r, c):
        return int(c * step // cw), int(r * step // cw)
    if 'cliff' in kinds:
        shore = land & ~nd.binary_erosion(land, border_value=1)
        rr = max(1, int(round(150 / step)))
        rise = nd.maximum_filter(np.where(land, H, -1e9), 2 * rr + 1)
        sc = np.where(shore, rise, -1e9)
        r, c = np.unravel_index(np.argmax(sc), sc.shape)
        out['cliff'] = (chunk_of(r, c), f'rise {sc[r, c]:.0f} m within 150 m')
    if 'tubes' in kinds:
        tp = os.path.join(prep, 'tubes.npz')
        if os.path.exists(tp):
            cnt = {}
            for T in np.load(tp).values():
                for x, z in zip(T[:, 0], T[:, 2]):
                    k = (int(x // cw), int(z // cw))
                    cnt[k] = cnt.get(k, 0) + 1
            if cnt:
                k = max(cnt, key=cnt.get)
                out['tubes'] = (k, f'{cnt[k]} tube points')
    if 'karst' in kinds:
        sol = np.zeros_like(land)
        for k in range(3):
            fp = os.path.join(prep, f'stk_s{k}.npy')
            if os.path.exists(fp):
                sol |= np.load(fp) > 0.5
        hp = os.path.join(prep, 'hist.npy')
        if sol.any() and os.path.exists(hp):
            rec = np.load(hp, mmap_mode='r')
            r_ = np.clip((np.asarray(rec[:, 0]) / step).astype(int), 0, H.shape[0] - 1)
            c_ = np.clip((np.asarray(rec[:, 1]) / step).astype(int), 0, H.shape[1] - 1)
            ok = sol[r_, c_]
            if ok.any():
                kk = (np.asarray(rec[:, 1])[ok] // cw).astype(int) * 100000 + (np.asarray(rec[:, 0])[ok] // cw).astype(int)
                u, n = np.unique(kk, return_counts=True)
                k = u[np.argmax(n)]
                out['karst'] = ((int(k // 100000), int(k % 100000)), f'{n.max()} waterline records on soluble rock')
    if 'wall' in kinds:
        gy, gx = np.gradient(H, step)
        s = np.hypot(gx, gy)
        s = np.where(H > 300, nd.uniform_filter(s, 3), 0)
        r, c = np.unravel_index(np.argmax(s), s.shape)
        out['wall'] = (chunk_of(r, c), f'slope {math.degrees(math.atan(s[r, c])):.0f} deg at {H[r, c]:.0f} m')
    return out


def measure(f, k0, h, M, C, bias_mean):
    """f: the chunk's field (n, n, ny), rock < 0. Metrics over the core columns."""
    rock = f < 0
    air = ~rock
    # rock above, per voxel: any rock higher in the column
    above = np.flip(np.logical_or.accumulate(np.flip(rock, 2), 2), 2)
    above = np.concatenate([above[:, :, 1:], np.zeros_like(above[:, :, :1])], 2)
    over = air & above
    sky = air & ~above
    # caves: air not connected to the sky (6-connected) within the whole field
    lab, n = nd.label(air)
    open_ids = np.unique(lab[sky])
    closed = air & ~np.isin(lab, open_ids)
    core = (slice(M, M + C), slice(M, M + C))
    ov, cl, sk = over[core], closed[core], sky[core]
    v = h ** 3
    res = {}
    res['overhang_m3'] = float(ov.sum() * v)
    res['overhang_cols'] = float(ov.any(2).mean())
    # how far in from open air an overhang reaches: per level, the horizontal distance to air with sky
    depth = 0.0
    dmap = np.zeros(ov.shape[:2])
    for k in np.nonzero(ov.any((0, 1)))[0]:
        if not sk[:, :, k].any():
            continue
        d = nd.distance_transform_edt(~sk[:, :, k]) * h
        dk = np.where(ov[:, :, k], d, 0)
        dmap = np.maximum(dmap, dk)
    depth = float(dmap.max())
    res['overhang_reach_m'] = depth
    res['overhang_reach_p90_m'] = float(np.percentile(dmap[dmap > 0], 90)) if (dmap > 0).any() else 0.0
    # at sea: overhang within 15 m of sea level (the pass's frame is offset by the bias: y_final = y - bias)
    ys = (k0 + np.arange(f.shape[2])) * h - bias_mean
    band = np.abs(ys) < 15
    res['sea_overhang_m3'] = float(ov[:, :, band].sum() * v)
    clab, cn = nd.label(cl)
    if cn:
        sizes = nd.sum(cl, clab, range(1, cn + 1)) * v
        sizes = sizes[sizes >= 2 * v]
    else:
        sizes = np.zeros(0)
    res['caves'] = int(len(sizes))
    res['cave_m3'] = float(sizes.sum())
    res['cave_max_m3'] = float(sizes.max()) if len(sizes) else 0.0
    res['rock_m3'] = float(rock[core].sum() * v)
    return res, dmap, ov, cl


def seams(bv, bake, step, C, h, M, where):
    """The seams lab (catalog 'seams'): the volume is built chunk by chunk, each
    with a margin of M voxels so its core sees its neighbours' rock. If the
    margin is enough, a chunk computes its neighbour's first core columns the
    same as the neighbour does; where they differ, the mesh shows a seam (tech
    debt 6: the margin ignores speedFactor, so soluble and rotted rock can
    outrun it). Compares rock/air in the columns either side of the shared
    edge, east and south, aligned by height."""
    import ledger
    if where == 'auto':
        sites = pick_sites(bake, step, C, h, ['cliff', 'karst'])
        pairs = [xy for xy, _ in sites.values()]
    else:
        pairs = [tuple(map(int, where.split(',')))]
    worst = 0.0
    for cx, cz in pairs:
        t0 = time.time()
        A = bv.rock_chunk((cx, cz, True, False))
        out = []
        for nm, (dx, dz) in (('east', (1, 0)), ('south', (0, 1))):
            B = bv.rock_chunk((cx + dx, cz + dz, True, False))
            if A is None or B is None:
                out.append(f'{nm}: open sea'); continue
            fa, _, ka, _, _ = A
            fb, _, kb, _, _ = B
            fa, fb = np.asarray(fa) < 0, np.asarray(fb) < 0          # rock (as measure(): negative = rock)
            k0 = max(ka, kb)
            k1 = min(ka + fa.shape[2], kb + fb.shape[2])
            # the shared edge: A's local C+M is B's local M (along x for east, z for south); 3 columns each side
            sa = slice(C + M - 3, C + M + 3)
            sb = slice(M - 3, M + 3)
            core = slice(M, M + C)
            if dx:
                pa, pb = fa[sa, core, k0 - ka:k1 - ka], fb[sb, core, k0 - kb:k1 - kb]
            else:
                pa, pb = fa[core, sa, k0 - ka:k1 - ka], fb[core, sb, k0 - kb:k1 - kb]
            diff = float(np.mean(pa != pb))
            rock = max(float(np.mean(pa | pb)), 1e-9)
            worst = max(worst, diff / rock)
            out.append(f'{nm}: rock/air differ on {diff:.3%} of voxels ({diff / rock:.2%} of the rock)')
            ledger.metric(f'seam_{cx}_{cz}_{nm}', diff / rock)
        print(f'seams chunk ({cx},{cz}), {time.time() - t0:.0f} s: ' + '; '.join(out), flush=True)
    ledger.metric('worst_seam_share', worst)


def main():
    import ledger
    ledger.start('seams' if '--seams' in sys.argv else 'lab3d', sys.argv[1:])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('bake')
    ap.add_argument('--sites', default='auto')
    ap.add_argument('--set', action='append', default=[])
    ap.add_argument('--png')
    ap.add_argument('--tag', default='')
    ap.add_argument('--seams', help="cx,cz|auto: the seams lab (a chunk and its east and south neighbours: does each "
                                    "compute the other's first core columns the same?)")
    a = ap.parse_args()
    bv = load_bake_volume()
    cfg = json.load(open(os.path.join(ISL, 'island.json')))
    for kv in a.set:
        k, v = kv.split('=', 1)
        d = cfg
        *path, last = k.split('.')
        for p_ in path:
            d = d[p_]
        d[last] = json.loads(v)
    meta = json.load(open(os.path.join(a.bake, 'island.meta.json')))
    step = meta['metersPerSample']
    prep = os.path.join(a.bake, 'volume-prep')
    shape = np.load(os.path.join(prep, 'E.npy'), mmap_mode='r').shape
    bv._init(a.bake, cfg, step, shape)
    bv.G['film'] = True
    h, C, M = bv.chunk_cells(cfg)
    if a.seams:
        return seams(bv, a.bake, step, C, h, M, a.seams)
    if a.sites in ('auto',) or all(s.isalpha() for s in a.sites.split(',')):
        kinds = ['cliff', 'tubes', 'karst', 'wall'] if a.sites == 'auto' else a.sites.split(',')
        sites = pick_sites(a.bake, step, C, h, kinds)
    else:
        sites = {}
        for i, s in enumerate(a.sites.split(';')):
            x, z = map(float, s.split(','))
            sites[f'site{i}'] = ((int(x // (C * h)), int(z // (C * h))), f'at {x:.0f},{z:.0f}')
    bias = np.load(os.path.join(prep, 'bias.npy'), mmap_mode='r')
    if a.png:
        os.makedirs(a.png, exist_ok=True)
    for name, ((cx, cz), why) in sites.items():
        t0 = time.time()
        res = bv.rock_chunk((cx, cz, True, False))
        if res is None:
            print(f'{a.tag}{name} ({cx},{cz}): open sea'); continue
        f, fallen, k0, X, Z = res
        # into the final frame, as the bake does (surface_chunk): each column moved by the rock's offset
        f = bv.shift_columns(np.asarray(f), bv._sample('bias', X, Z, 1) / h, 2 * h)
        bm = 0.0
        m, dmap, ov, cl = measure(f, k0, h, M, C, bm)
        fl = float(np.asarray(fallen)[M:M + C, M:M + C].sum() * h ** 2)   # (fallen: metres per column)
        print(f'{a.tag}{name} chunk ({cx},{cz}) [{why}], {time.time() - t0:.0f} s: '
              f'overhang {m["overhang_m3"] / 1e3:.1f}k m3 on {m["overhang_cols"] * 100:.1f}% of columns, reach max/p90 '
              f'{m["overhang_reach_m"]:.0f}/{m["overhang_reach_p90_m"]:.0f} m; at sea level {m["sea_overhang_m3"] / 1e3:.1f}k m3; '
              f'caves {m["caves"]} ({m["cave_m3"] / 1e3:.1f}k m3, largest {m["cave_max_m3"] / 1e3:.1f}k); fallen {fl / 1e3:.1f}k m3', flush=True)
        # the voids (overhung air and caves) by height: tiers at the old stands?
        vk = (ov | cl).sum((0, 1)) * h ** 3
        ysk = (k0 + np.arange(len(vk))) * h - bm
        tiers = [(y_, v_) for y_, v_ in zip(ysk, vk) if v_ > 0.02 * vk.max()] if vk.max() > 0 else []
        print('   voids by height (m: k m3): ' + ', '.join(f'{y_:.0f}: {v_ / 1e3:.1f}' for y_, v_ in tiers))
        fp = os.path.join(a.bake, 'falls.npy')
        if os.path.exists(fp):
            for q in measure_falls(f, k0, h, X, Z, np.load(fp)):
                print(f'   fall {q["h"]:.0f} m: steepest {q["slope"]:.0f} deg, wall {q["wall"]:.0f} m of the drop, '
                      f'overhung air within 30 m {q["over"]:.0f} m3')
                ledger.metric(f'{a.tag}{name}_fall{q["h"]:.0f}_wall', q['wall'])
        if a.png:
            import matplotlib
            matplotlib.use('Agg')
            import matplotlib.pyplot as plt
            fig, ax = plt.subplots(1, 4, figsize=(24, 6))
            core = f[M:M + C, M:M + C]
            top = np.where((core < 0).any(2), ((core < 0).shape[2] - 1 - np.argmax(np.flip(core < 0, 2), 2)), 0)
            ax[0].imshow(top.T, cmap='terrain', origin='upper')
            ax[0].set_title(f'{name}: rock top (voxels), chunk {cx},{cz}')
            ax[1].imshow(dmap.T, cmap='magma', origin='upper')
            ax[1].set_title('overhang reach from open air (m)')
            # the section through the deepest overhang, along x and along z
            i, j = np.unravel_index(np.argmax(dmap), dmap.shape)
            sec = np.where(core[:, j, :] < 0, 0, 1).astype(float)
            sec[ov[:, j, :]] = 0.5
            sec[cl[:, j, :]] = 0.25
            ys = (k0 + np.arange(core.shape[2])) * h - bm
            ax[2].imshow(sec.T, origin='lower', cmap='gray', aspect='equal',
                         extent=(0, C * h, ys[0], ys[-1]))
            ax[2].axhline(0, color='b', lw=0.5)
            ax[2].set_title(f'section along x at row {j} (rock black, overhung air grey, caves dark)')
            # every void seen from the sea's side: summed along z (x against height)
            pv = (ov | cl).sum(1).astype(float)
            ax[3].imshow(np.log1p(pv).T, origin='lower', cmap='magma', aspect='equal', extent=(0, C * h, ys[0], ys[-1]))
            ax[3].axhline(0, color='c', lw=0.5)
            ax[3].set_title('voids along the coast (x against height, log count)')
            fig.tight_layout()
            fig.savefig(os.path.join(a.png, f'{a.tag}{name}.png'), dpi=60)
            plt.close(fig)


if __name__ == '__main__':
    main()
