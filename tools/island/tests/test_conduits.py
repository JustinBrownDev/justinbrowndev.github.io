"""Tests of conduits.py (stream caves) on a small synthetic slope: a stream
off rock that doesn't dissolve onto a band of limestone, to the sea.
Run: python tests/test_conduits.py"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import conduits  # noqa: E402
import erode  # noqa: E402
import hydro  # noqa: E402

CFG = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'island.json')))['conduits']
step = 10.0


def _slope(lime_from=10, lime_to=60, valley=True):
    H, W = 40, 100
    Z, X = np.mgrid[0:H, 0:W].astype(float) * step
    E = (X - 100.0) * 0.1                                      # the sea west of x = 100 m
    if valley:
        E -= 8.0 * np.clip(1 - np.abs(Z - 200.0) / 60.0, 0, 1) * (X > 100)
    sea = E <= 0
    sol = np.where((X >= lime_from * step) & (X < lime_to * step), 40.0, 0.0)
    f, order = hydro.route(E, sea)
    r8, _ = hydro.receivers_rho8(f, sea, erode.rho8_field(f.shape, step))
    area = hydro.accumulate(order, r8, np.full(H * W, step * step / 1e6))
    return E, sea, sol, r8, area


def test_a_stream_sinks_and_runs_to_the_sea():
    E, sea, sol, r8, area = _slope()
    cfg = dict(CFG, sinkMinAreaKm2=0.01)
    out = conduits.conduits(E, sea, sol, r8, area, step, cfg, log=lambda *a: None)
    assert out, 'no conduit'
    T = max(out, key=len)
    assert T[:, 0].max() > 500 and T[:, 0].min() < 200, 'from the contact (x = 600 m) to the coast (the valley floor meets the sea at x = 180 m)'
    near = T[-10:]
    assert np.all(np.abs(near[:, 1] - near[:, 3]) < 3.0), 'at the coast its middle is a radius above sea level'
    assert np.all(T[:, 3] >= CFG['radiusMeters'][0]) and np.all(T[:, 3] <= CFG['radiusMeters'][1])


def test_none_without_soluble_rock():
    E, sea, sol, r8, area = _slope()
    out = conduits.conduits(E, sea, sol * 0, r8, area, step, dict(CFG, sinkMinAreaKm2=0.01), log=lambda *a: None)
    assert out == []


def test_deterministic():
    E, sea, sol, r8, area = _slope()
    cfg = dict(CFG, sinkMinAreaKm2=0.01)
    a = conduits.conduits(E, sea, sol, r8, area, step, cfg, log=lambda *a: None)
    b = conduits.conduits(E, sea, sol, r8, area, step, cfg, log=lambda *a: None)
    assert len(a) == len(b) and all((x == y).all() for x, y in zip(a, b))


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
