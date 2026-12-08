"""Undercut banks (volume.banks) on a block: the air under rock beside the
streams, with banks on against off, in the volume's real ground
(bake-volume.ground_field, final frame, loose material on).

usage: python diag/measure/banks.py BAKE_OFF BAKE_ON CX0 CZ0 [NB] [--png FILE]

BAKE_ON's volume-prep/banks.npy gives the bank columns (the 2D cells the
floods cut: stage band and cut). Per bake, within the bank columns:
  under rock   air samples with solid ground above them in the column
  at stage     those within the floods' stage band
  reach        per layer, how far (m) under-rock air at stage lies from
               the nearest air open to the sky at that layer (the
               undercut's depth behind its lip)
and the 2D channel length with an undercut (>= 1 column under rock at
stage) beside it."""
import argparse, json, math, os, sys

import numpy as np
import scipy.ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
DIAG = os.path.dirname(HERE)
ISL = os.path.dirname(DIAG)
sys.path[:0] = [ISL, DIAG]
from volume_film import load_bake_volume  # noqa: E402
import volwater  # noqa: E402


def block(bake, cfg, cx0, cz0, nb_):
    bv = load_bake_volume()
    meta = json.load(open(os.path.join(bake, 'island.meta.json')))
    step = meta['metersPerSample']
    shape = np.load(os.path.join(bake, 'volume-prep', 'E.npy'), mmap_mode='r').shape
    bv._init(bake, cfg, step, shape)
    h, C, M = bv.chunk_cells(cfg)
    F, k0 = volwater.block_field(bv, cx0, cz0, nb_, h, C)
    return F, k0, h, C, step


def measure(F, k0, h, BKc, x0, z0):
    n, _, ny = F.shape
    y = (k0 + np.arange(ny)) * h
    solid = F < 0
    above = np.flip(np.logical_or.accumulate(np.flip(solid, 2), 2), 2)   # solid at or above
    under = ~solid & np.concatenate([above[:, :, 1:], np.zeros((n, n, 1), bool)], 2)   # air under rock
    sky = ~solid & ~under
    bank = BKc[:, :, 2] > 0
    st = (y[None, None, :] >= BKc[:, :, 0:1]) & (y[None, None, :] <= BKc[:, :, 1:2]) & bank[:, :, None]
    u_st = under & st
    reach = []
    for k in np.flatnonzero(u_st.any(axis=(0, 1))):
        d = nd.distance_transform_edt(~sky[:, :, k]) * h
        reach.append(d[u_st[:, :, k]])
    reach = np.concatenate(reach) if reach else np.zeros(0)
    cols = u_st.any(2)
    vox = h ** 3
    return dict(under_m3=float((under & bank[:, :, None]).sum() * vox), stage_m3=float(u_st.sum() * vox),
                cols=cols, reach=reach, under=under, solid=solid)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('off')
    ap.add_argument('on')
    ap.add_argument('cx0', type=int)
    ap.add_argument('cz0', type=int)
    ap.add_argument('nb', type=int, nargs='?', default=3)
    ap.add_argument('--png')
    a = ap.parse_args()
    cfg = json.load(open(os.path.join(ISL, 'island.json'), encoding='utf-8'))
    banks = np.load(os.path.join(a.on, 'volume-prep', 'banks.npy'), mmap_mode='r')
    res = {}
    for tag, bake in (('off', a.off), ('on', a.on)):
        F, k0, h, C, step = block(bake, cfg, a.cx0, a.cz0, a.nb)
        n = F.shape[0]
        x0, z0 = a.cx0 * C * h, a.cz0 * C * h
        xs, zs = x0 + np.arange(n) * h, z0 + np.arange(n) * h
        ii = np.clip(np.round(zs / step).astype(int), 0, banks.shape[0] - 1)
        jj = np.clip(np.round(xs / step).astype(int), 0, banks.shape[1] - 1)
        BKc = np.asarray(banks[ii[None, :], jj[:, None]], np.float64)   # [i (x), j (z)]
        r = measure(F, k0, h, BKc, x0, z0)
        r['F'], r['k0'] = F, k0
        res[tag] = r
    bank = BKc[:, :, 2] > 0
    print(f'block ({a.cx0},{a.cz0}) x{a.nb}: bank columns {bank.sum()} ({bank.sum() * h * h / 1e6:.3f} km2), '
          f'cut there p50/p90/max {np.percentile(BKc[:, :, 2][bank], [50, 90]).round(2)} / {BKc[:, :, 2].max():.1f} m, '
          f'stage depth p50/p90 {np.percentile((BKc[:, :, 1] - BKc[:, :, 0])[bank], [50, 90]).round(2)} m')
    for tag in ('off', 'on'):
        r = res[tag]
        rc = r['reach']
        print(f'  {tag:3s}: air under rock in bank columns {r["under_m3"]:.0f} m3, at stage {r["stage_m3"]:.0f} m3 '
              f'({r["cols"].sum()} columns); reach behind the lip p50/p90/max '
              f'{(np.percentile(rc, [50, 90]).round(1) if len(rc) else "-")} / {(rc.max() if len(rc) else 0):.0f} m')
    new = res['on']['cols'] & ~res['off']['cols']
    print(f'  new undercut columns {new.sum()}; under-rock air at stage on - off '
          f'{res["on"]["stage_m3"] - res["off"]["stage_m3"]:.0f} m3')
    if a.png and new.any():
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        # a section across the deepest new undercut, along x and along z
        on, off = res['on'], res['off']
        d = np.where(new, (on['under'].sum(2)), 0)
        i, j = np.unravel_index(np.argmax(d), d.shape)
        kk = np.flatnonzero(on['under'][i, j])
        kc = int(kk.mean()) if len(kk) else 0
        k_lo, k_hi = max(0, kc - 15), min(on['F'].shape[2], kc + 15)
        fig, ax = plt.subplots(2, 2, figsize=(12, 7))
        for col, (tag, r) in enumerate((('off', off), ('on', on))):
            for row, (sec, lab) in enumerate(((r['F'][max(0, i - 25):i + 25, j, k_lo:k_hi], 'x'),
                                              (r['F'][i, max(0, j - 25):j + 25, k_lo:k_hi], 'z'))):
                ax[row, col].imshow((sec < 0).T, origin='lower', cmap='Greys', interpolation='nearest',
                                    extent=[-25 * h, 25 * h, (r['k0'] + k_lo) * h, (r['k0'] + k_hi) * h])
                ax[row, col].set_title(f'{tag}: section along {lab} at ({x0 + i * h:.0f}, {z0 + j * h:.0f})')
        fig.tight_layout()
        fig.savefig(a.png, dpi=90)
        print('  ' + a.png)


if __name__ == '__main__':
    main()
