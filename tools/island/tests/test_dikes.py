"""Tests of the dikes' sampling footprint (geology.dikes), on a synthetic
grid. Run: python tests/test_dikes.py (from tools/island). Each test names
the behaviour it pins down."""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import geology  # noqa: E402

GEO = json.load(open(os.path.join(HERE, '..', 'island.json')))['geology']


def _crest_ripple(h, footprint, angle):
    """A grid of h-metre points over 3 x 3 km: the strongest sample of each crossing of a sheet
    (per row of the grid), its weakest (p5) as a share of its strongest (p95): 1 = an even crest."""
    geo = dict(GEO, dikeAngle=angle, dikeWarpMeters=0.0, dikeContinuity=1.0, dikeWidthSpread=0.0)   # (sheets all one width)
    n = int(3000 / h)
    X, Z = np.meshgrid(np.arange(n) * h, np.arange(n) * h)
    dk = geology.dikes(X, Z, geo, footprint)
    # walk each row: the local maxima along x are the sheets' crossings
    mx = (dk[:, 1:-1] >= dk[:, :-2]) & (dk[:, 1:-1] > dk[:, 2:]) & (dk[:, 1:-1] > 0.02)
    peaks = dk[:, 1:-1][mx]
    return float(np.percentile(peaks, 5) / np.percentile(peaks, 95))


def test_point_samples_of_a_thin_sheet_bead():
    # (the defect: 4 m points on 3 m sheets catch between two thirds and all of the sheet from row to row)
    assert _crest_ripple(4.0, 0.0, 18) < 0.75


def test_a_footprint_of_one_cell_evens_the_crest():
    for angle in (0.5, 18, 45):
        assert _crest_ripple(4.0, 4.0, angle) > 0.8, angle


def test_the_footprint_conserves_the_rock_in_the_sheet():
    geo = dict(GEO, dikeAngle=0.0, dikeWarpMeters=0.0, dikeContinuity=1.0)
    x = np.arange(0, 4000, 0.05)
    z = np.zeros_like(x)
    a = geology.dikes(x, z, geo).sum()
    b = geology.dikes(x, z, geo, 6.0).sum()
    assert abs(a - b) / a < 1e-3


def test_no_footprint_is_the_sheet_itself():
    x = np.arange(0, 2000, 1.7)
    z = 0.3 * x
    assert np.array_equal(geology.dikes(x, z, GEO), geology.dikes(x, z, GEO, 0.0))


if __name__ == '__main__':
    for k, f in list(globals().items()):
        if k.startswith('test_'):
            f()
            print('ok', k)
