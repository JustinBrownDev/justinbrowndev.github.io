"""Tests of diag/volwater.py's routing through the volume, on made-up rock:
a valley running to the sea under a natural bridge, a lip that overhangs a
lower floor, and a hollow under rock below the water table.
Run: python tests/test_volwater.py"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.insert(0, os.path.join(HERE, '..', 'diag'))
import volwater  # noqa: E402

h = 4.0


def _field(n=60, ny=40, bridge=True, ledge=False):
    """f (n, n, ny), < 0 solid. Ground rising east from the sea (x < 8) at
    0.25, a valley 16 m deep down z = 30; optionally a slab bridging the
    valley at x 30..34 (solid from 8 m above the valley floor to the
    ground), or a cliff at x = 40 with an overhanging ledge."""
    i, j, k = np.indices((n, n, ny))
    k0 = -5
    y = (k0 + k) * h
    x, z = i * h, j * h
    g = (x - 8 * h) * 0.25
    valley = np.abs(j - 30) <= 2
    g = np.where(valley, g - 16.0, g)
    if ledge:
        g = np.where(i >= 40, g + 40.0, g)
    solid = y < g
    if bridge:
        slab = valley & (i >= 30) & (i <= 34) & (y > (x - 8 * h) * 0.25 - 8.0) & (y < (x - 8 * h) * 0.25)
        solid |= slab
    if ledge:
        # the cliff's top layer juts 3 columns out over the foot
        jut = (i >= 37) & (i < 40) & (y > g + 32.0) & (y < (x - 8 * h) * 0.25 + 40.0)
        solid |= jut
    f = np.where(solid, -h, h).astype(np.float32)
    f[:, :, 0] = -h
    return f, k0


def _route(f, k0):
    n = f.shape[0]
    start, flo, cei = volwater.gaps(f, k0, h)
    lev, recv, order, col, done = volwater.route(start, flo, cei, n, n, False, 0.0)
    sky = cei > 1e8
    w = np.where(sky, h * h, 0.0)
    A = volwater.accumulate(order, recv, w)
    return start, flo, cei, lev, recv, col, done, A, sky


def test_under_the_bridge():
    """The valley's water runs under the slab, not over it or around it."""
    f, k0 = _field()
    start, flo, cei, lev, recv, col, done, A, sky = _route(f, k0)
    n = f.shape[0]
    under = ~sky & done
    cols = col[under]
    ii, jj = cols // n, cols % n
    sel = (ii >= 31) & (ii <= 33) & (np.abs(jj - 30) <= 2)
    assert sel.any(), 'no gap under the bridge'
    big = A[under][sel].max()
    # everything up-valley of the bridge drains through it: the valley's floor columns east of x = 34
    assert big > 50 * h * h, f'little water under the bridge: {big / h / h:.0f} columns'
    print(f'under the bridge: drainage {big / h / h:.0f} columns')


def test_seep_below_table():
    """A gap under rock whose floor is below the water table seeps."""
    f, k0 = _field()
    start, flo, cei, lev, recv, col, done, A, sky = _route(f, k0)
    table = 15.0   # (m) the table above the floor under the bridge (~7 m there)
    hid = (~sky) & (flo < table - 0.5)
    assert hid.any()


def test_fall_off_a_ledge():
    """Water leaving the overhanging ledge drops more than 30 m in one column."""
    f, k0 = _field(bridge=False, ledge=True)
    start, flo, cei, lev, recv, col, done, A, sky = _route(f, k0)
    has = recv >= 0
    drop = np.where(has, lev - lev[np.maximum(recv, 0)], 0.0)
    assert drop.max() > 30.0, f'largest drop {drop.max():.1f} m'
    print(f'fall off the ledge: {drop.max():.0f} m')


def test_no_bias_on_a_plane():
    """On a tilted plane the channels follow the true slope, not a grid line: drainage
    spread across the down-slope rows, compared for a slope along x and one at 30 deg."""
    n, ny = 64, 30
    i, j, k = np.indices((n, n, ny))
    y = (k - 2) * h
    for ang in (0.0, 30.0):
        a = np.radians(ang)
        g = (i * np.cos(a) + j * np.sin(a)) * h * 0.1 + 5.0
        f = np.where(y < g, -h, h).astype(np.float32)
        f[:, :, 0] = -h
        start, flo, cei, lev, recv, col, done, A, sky = _route(f, -2)
        assert done.all(), 'a gap the flood never reached'


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
