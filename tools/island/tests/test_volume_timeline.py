"""Tests of the volume's timeline kernels (volume._notch, _karst_caves, the
stack in _speed) on small synthetic chunks with fixed rock speeds (V set,
so the pile's geology doesn't enter). Run: python tests/test_volume_timeline.py"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import volume  # noqa: E402

nx = nz = 12
ny = 12
h = 4.0
k0 = -3                      # layer k at y = (k - 3) * 4: -12 .. 32


def _chunk():
    T = np.full(nx * nz * ny, 1e9)                    # rock everywhere ...
    thr = np.ones((nx, nz))
    for i in range(5):                                # ... but the first five columns of i: open air
        for j in range(nz):
            for k in range(ny):
                T[(i * nz + j) * ny + k] = 0.0
    V = np.ones(nx * nz * ny)                         # the rock's speed, fixed: 1
    LG = np.zeros((nx, nz, 3))
    LG[:, :, 1] = -100.0                              # the 2D ground far below: all the air is open
    z2 = np.zeros((nx, nz))
    X = np.repeat(np.arange(nx)[:, None] * h, nz, axis=1)
    Z = np.repeat(np.arange(nz)[None, :] * h, nx, axis=0)
    return T, thr, V, LG, z2, X, Z


def _notch(T, thr, V, LG, HW, NP, z2, X, Z, E=None, BK=None):
    R = np.zeros((nx, nz, 3))
    P = np.zeros(64)
    NP = np.concatenate([NP, np.ones(max(0, 8 - len(NP)))])   # (quarryContrast 1: none)
    BK = np.zeros((nx, nz, 3)) if BK is None else BK
    volume._notch(T, V, thr, HW, NP, LG, z2 if E is None else E, h, k0, nx, nz, ny, X, Z, z2, z2,
                  z2.astype(np.bool_), z2, z2, z2, z2, z2, P, 1.0, 1.0, R, BK, np.full((nx, nz), -1e9))   # base level far below: nothing held open


def cut_at(T, i, j, k):
    return T[(i * nz + j) * ny + k] <= 0.0          # 0: air; -2: a band's cut, kept open


def test_notch_cuts_at_its_waterline_as_deep_as_its_work():
    T, thr, V, LG, z2, X, Z = _chunk()
    y0 = -12.0
    HW = np.zeros((nx, nz, 12))
    HW[:, :, 3] = 10.0                                # work 10 at y = 0 (q = 3), nowhere else
    NP = np.array([1.0, 40.0, 1.0, y0, 0.0, 6.0])      # 1 m per unit of work, at most 40
    _notch(T, thr, V, LG, HW, NP, z2, X, Z)
    k = 3                                             # layer at y = 0
    assert cut_at(T, 5, 4, k) and cut_at(T, 6, 4, k), 'two cells (8 m of travel) within 10 m'
    assert not cut_at(T, 7, 4, k), 'not past the work'
    assert not cut_at(T, 5, 4, k + 2) and not cut_at(T, 5, 4, k - 2), 'only at that height'


def test_notch_capped():
    T, thr, V, LG, z2, X, Z = _chunk()
    HW = np.zeros((nx, nz, 12))
    HW[:, :, 3] = 1000.0
    NP = np.array([1.0, 9.0, 1.0, -12.0, 0.0, 6.0])
    _notch(T, thr, V, LG, HW, NP, z2, X, Z)
    assert cut_at(T, 6, 4, 3) and not cut_at(T, 7, 4, 3)


def test_notch_not_through_the_loose_layers_place():
    T, thr, V, LG, z2, X, Z = _chunk()
    LG[:, :, 1] = 20.0                                # the 2D ground stands above: the air there is sand
    HW = np.zeros((nx, nz, 12))
    HW[:, :, 3] = 10.0
    NP = np.array([1.0, 40.0, 1.0, -12.0, 0.0, 6.0])
    _notch(T, thr, V, LG, HW, NP, z2, X, Z)
    assert not cut_at(T, 5, 4, 3), 'a beach shields the rock'


def test_notch_follows_the_rocks_offset():
    T, thr, V, LG, z2, X, Z = _chunk()
    LG[:, :, 2] = -8.0                                # this pass's frame is 8 m lower than today's
    HW = np.zeros((nx, nz, 12))
    HW[:, :, 3] = 10.0
    NP = np.array([1.0, 40.0, 1.0, -12.0, 0.0, 6.0])
    _notch(T, thr, V, LG, HW, NP, z2, X, Z)
    assert cut_at(T, 5, 4, 1) and not cut_at(T, 5, 4, 3), 'cut at y = -8 in the pass frame (0 today)'


def test_bank_cuts_at_the_flood_stage_only():
    T, thr, V, LG, z2, X, Z = _chunk()
    HW = np.zeros((nx, nz, 1))
    NP = np.array([0.0, 0.0, 1.0, 0.0, 0.0, 6.0])
    BK = np.zeros((nx, nz, 3))
    BK[:, :, 0], BK[:, :, 1], BK[:, :, 2] = 2.0, 6.0, 9.0     # stage 2..6 m, 9 m of cut
    _notch(T, thr, V, LG, HW, NP, z2, X, Z, BK=BK)
    assert cut_at(T, 5, 4, 4) and cut_at(T, 6, 4, 4) and not cut_at(T, 7, 4, 4), 'y = 4: two cells within 9 m'
    assert not cut_at(T, 5, 4, 3) and not cut_at(T, 5, 4, 6), 'not below or above the stage'


def test_bank_off_identical():
    T1, thr, V, LG, z2, X, Z = _chunk()
    T2 = T1.copy()
    HW = np.zeros((nx, nz, 12))
    HW[:, :, 3] = 10.0
    NP = np.array([1.0, 40.0, 1.0, -12.0, 0.0, 6.0])
    _notch(T1, thr, V, LG, HW, NP, z2, X, Z)
    _notch(T2, thr, V, LG, HW, NP, z2, X, Z, BK=np.zeros((nx, nz, 3)))
    assert (T1 == T2).all()


def test_bank_and_waves_deeper_wins():
    T, thr, V, LG, z2, X, Z = _chunk()
    HW = np.zeros((nx, nz, 12))
    HW[:, :, 3] = 5.0                                 # waves at y = 0: 5 m
    NP = np.array([1.0, 40.0, 1.0, -12.0, 0.0, 6.0])
    BK = np.zeros((nx, nz, 3))
    BK[:, :, 0], BK[:, :, 1], BK[:, :, 2] = -1.0, 1.0, 13.0
    _notch(T, thr, V, LG, HW, NP, z2, X, Z, BK=BK)
    assert cut_at(T, 7, 4, 3) and not cut_at(T, 8, 4, 3), "the bank's 13 m, not the waves' 5"


def _caves(sol):
    T, thr, V, LG, z2, X, Z = _chunk()
    E = np.full((nx, nz), 40.0)
    R = np.zeros((nx, nz, 6))
    R[:, :, 3] = 100.0                                # one layer, 100 m thick from E down
    R[:, :, 4] = 0.45
    R[:, :, 5] = sol
    CW = np.ones((nx, nz, 12))
    NP = np.array([1.0, 40.0, 1.0, -12.0, 0.35, 6.0, 0.01])     # (the work saturated: p = 0.35)
    n = volume._karst_caves(T, V, thr, CW, NP, LG, E, R, h, k0, nx, nz, ny, X, Z)
    return n, T, V


def test_karst_caves_only_in_soluble_rock():
    n, T, V = _caves(1.0)
    rock = (nx - 5) * nz * ny
    assert 0.1 * rock < n < 0.6 * rock, n
    assert ((T == -1.0) == (V == 2.0)).all(), 'caves are voids from before'
    n0, _, _ = _caves(0.0)
    assert n0 == 0


def test_karst_caves_deterministic():
    a = _caves(1.0)[1]
    b = _caves(1.0)[1]
    assert (a == b).all()


def test_speed_reads_the_stack():
    # a sample 3 m under the 2D bedrock in a 5 m layer of hardness 1, soluble: vsoft * vratio, whatever the pile
    X = Z = np.zeros((1, 1))
    E = np.full((1, 1), 3.0)
    R = np.zeros((1, 1, 6))
    R[0, 0, 3], R[0, 0, 4], R[0, 0, 5] = 5.0, 1.0, 1.0
    V = np.full(1, -1.0)
    P = np.zeros(64)
    z = np.zeros((1, 1))
    # (k0 = 0, k = 0: y = 0, depth 3)
    import json
    import geology
    P = geology.rock_params(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'island.json')))['geology'])
    v = volume._speed(0, 0, 0, 0, 0, 1.0, X, Z, z, z, z.astype(np.bool_), z, z, z, z, z, P, 1.0, 10.0, V, E, R)
    assert abs(v - 10.0) < 1e-9, v


if __name__ == '__main__':
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            try:
                fn()
                print('ok  ', name)
            except Exception as e:  # noqa: BLE001
                fails += 1
                print('FAIL', name, repr(e))
    print(f'{fails} failed')
    sys.exit(1 if fails else 0)
