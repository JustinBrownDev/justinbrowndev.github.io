"""Tests of bake-volume's face_warp (volume.falls.wall): the volume reads its
fields through a warp near each fall, so a 2D link's drop (a slope when
interpolated) stands as a wall at the face, and nothing moves elsewhere.
Run: python tests/test_facewarp.py"""
import importlib.util
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ISL = os.path.join(HERE, '..')
sys.path.insert(0, ISL)
spec = importlib.util.spec_from_file_location('bake_volume', os.path.join(ISL, 'bake-volume.py'))
bv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bv)

STEP = 15.0


def _setup(r=0.0, diag=False):
    """A 2D grid at 15 m: a plateau at 100 m east of a fall onto a floor at
    50 m, the lip at column 10 (x 150 m), the foot at column 9 (or the foot
    one row down too: a diagonal link)."""
    n = 21
    S = np.full((n, n), 50.0)
    S[:, 10:] = 100.0
    if diag:
        S = np.full((n, n), 50.0)
        i, j = np.indices((n, n))
        S[(j - 10) - (i - 10) >= 0] = 100.0   # (rows i, columns j: the plateau north-east of a diagonal edge)
    bv.G.clear()
    bv.G.update(step=STEP, S=S)
    lip = (150.0, 150.0)
    foot = (135.0, 165.0) if diag else (135.0, 150.0)
    falls = np.array([[lip[0], lip[1], foot[0], foot[1], 50.0, 0.0, 0.0, r, 100.0]])
    bv.G['faces'] = bv.fall_faces(falls, {'faceMeters': 30})
    return lip, foot


def test_off_is_identity():
    _setup()
    bv.G['faces'] = None
    X = np.linspace(100, 200, 41)
    Z = np.full_like(X, 150.0)
    X2, Z2 = bv.face_warp(X, Z)
    assert np.array_equal(X2, X) and np.array_equal(Z2, Z)


def test_wall_at_the_face():
    lip, foot = _setup()
    X = np.arange(130.0, 156.0, 1.0)
    Z = np.full_like(X, 150.0)
    off = bv.G['faces']
    bv.G['faces'] = None
    s0 = bv._sample('S', X, Z, 1)
    bv.G['faces'] = off
    s1 = bv._sample('S', X, Z, 1)
    # without the warp: a ramp from 50 to 100 over the 15 m link (73 deg)
    assert np.all(np.diff(s0) >= -1e-9) and np.diff(s0).max() < 4
    # with it: the foot's 50 m up to the face (x 142.5), the lip's 100 m behind it; one step
    face = 0.5 * (lip[0] + foot[0])
    assert np.allclose(s1[(X > foot[0]) & (X < face)], 50.0)
    assert np.allclose(s1[(X > face) & (X <= lip[0])], 100.0)
    assert np.allclose(s1[X <= foot[0]], s0[X <= foot[0]]) and np.allclose(s1[X >= lip[0]], s0[X >= lip[0]])


def test_face_steps_back():
    lip, foot = _setup(r=6.0)
    X = np.arange(136.0, 150.0, 0.5)
    Z = np.full_like(X, 150.0)
    s1 = bv._sample('S', X, Z, 1)
    face = foot[0] + (0.5 + 6.0 / 15.0) * 15.0   # (the face 6 m back into the lip's cell: x 148.5)
    assert np.allclose(s1[X < face - 0.1], 50.0) and np.allclose(s1[X > face + 0.1], 100.0)


def test_fades_off_the_stream():
    _setup()
    X = np.arange(136.0, 150.0, 1.0)
    for dz, full in ((0.0, True), (75.0, False)):
        Z = np.full_like(X, 150.0 + dz)
        X2, Z2 = bv.face_warp(X, Z)
        moved = np.abs(X2 - X).max()
        assert (moved > 1.0) == full, (dz, moved)
        assert np.array_equal(Z2, Z)   # (the warp moves points along the stream only)


def test_diagonal_link():
    lip, foot = _setup(diag=True)
    t = np.linspace(0.02, 0.98, 49)
    X = lip[0] + t * (foot[0] - lip[0])
    Z = lip[1] + t * (foot[1] - lip[1])
    s1 = bv._sample('S', X, Z, 1)
    assert np.allclose(s1[t < 0.5], bv._sample('S', np.array([lip[0]]), np.array([lip[1]]), 1)[0])
    assert np.allclose(s1[t > 0.5], 50.0)


if __name__ == '__main__':
    for k, v in list(globals().items()):
        if k.startswith('test_'):
            v()
            print('ok', k)
