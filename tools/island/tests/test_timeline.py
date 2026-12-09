"""Tests of the timeline's pieces (timeline.py) on small synthetic grids, so
each can be checked (and trusted) alone. Run: python tests/test_timeline.py
(from tools/island). Each test names the behaviour it pins down."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import timeline as tl  # noqa: E402

CFG = {'seaLevel': {'lowMeters': -60}, 'timeline': {'coolingAtLowStand': 5}}


def test_cooling_follows_the_sea():
    assert tl.cooling(0.0, CFG) == 0.0
    assert abs(tl.cooling(-60.0, CFG) - 5.0) < 1e-9
    assert abs(tl.cooling(-30.0, CFG) - 2.5) < 1e-9
    assert tl.cooling(-30.0, {'seaLevel': {'lowMeters': -60}}) == 0.0   # off without the block


VC = {'startShare': 0.1, 'endShare': 0.7, 'activeShare': 0.1, 'background': 0.3, 'subsidenceMeters': 100,
      'resurfaceShare': 0.05, 'fillShare': 0.01, 'fillMeters': 1000}


def _volc(total=200):
    Z = np.repeat(np.arange(50)[:, None] * 100.0, 4, axis=1)   # 50 rows, north (0) to south (4900 m)
    return tl.Volcanism(VC, Z, np.ones_like(Z, bool), total), Z, total


def test_volcanism_front_moves_south():
    v, Z, total = _volc()
    tn, ts = v.t_pass(Z[2, 0]), v.t_pass(Z[47, 0])
    assert tn < ts, 'the north is built before the south'
    peak_n = max(range(total), key=lambda t: v.activity(Z[2, 0], t))
    peak_s = max(range(total), key=lambda t: v.activity(Z[47, 0], t))
    assert peak_n < peak_s


def test_volcanism_keeps_each_columns_total():
    v, Z, total = _volc()
    tot = sum(v.build_factor(Z[:, 0], t) for t in range(total)) / total
    assert np.allclose(tot, 1.0, atol=0.03), tot


def test_subsidence_only_after_the_front():
    v, Z, total = _volc()
    z = Z[25, 0]
    t0 = v.t_pass(z)
    assert v.subsidence(np.array([z]), int(t0) - 1)[0] == 0
    sub = sum(v.subsidence(np.array([z]), t)[0] for t in range(total))
    assert 0 < sub < VC['subsidenceMeters']
    assert sum(v.subsidence(np.array([Z[2, 0]]), t)[0] for t in range(total)) > sub, 'old ground sinks most'


def test_lava_buries_loose_and_fills_valleys():
    shape = (5, 5)
    b = np.zeros(shape); s = np.full(shape, 2.0); g = np.full(shape, 0.5); w = np.full(shape, 10.0)
    a = np.full(shape, 1.0); sa = np.full(shape, 0.5)
    st = tl.Stack(shape)
    st.deposit(tl.MID['limestone'], np.full(shape, 4.0))
    A = np.ones(shape)
    level = np.full(shape, 10.0)
    added = tl.lava(b, s, g, w, st, a, sa, A, level, VC)
    assert np.allclose(s, 2.0 * 0.95) and np.allclose(g, 0.5 * 0.95)
    assert np.allclose(w, 10.0 * 0.95)
    assert np.allclose(added, 2.0 * 0.05 + 0.01 * 8.0)
    assert (st.mat[0] == tl.MID['lava']).all() and (st.mat[1] == tl.MID['limestone']).all()
    assert np.allclose(st.thk[1], 4.0 * 0.95)


def test_stack_erodes_from_the_top():
    st = tl.Stack((1, 1), K=3)
    st.deposit(1, np.array([[3.0]]))
    st.deposit(2, np.array([[2.0]]))
    st.erode(np.array([[3.0]]))
    assert st.mat[0, 0, 0] == 1 and abs(st.thk[0, 0, 0] - 2.0) < 1e-9 and st.thk[1, 0, 0] == 0


def test_stack_same_material_merges_and_full_stack_drops_the_deepest():
    st = tl.Stack((1, 1), K=2)
    st.deposit(1, np.array([[1.0]]))
    st.deposit(1, np.array([[1.0]]))
    assert st.thk[0, 0, 0] == 2.0 and st.thk[1, 0, 0] == 0
    st.deposit(2, np.array([[1.0]]))
    st.deposit(3, np.array([[1.0]]))
    assert list(st.mat[:, 0, 0]) == [3, 2]


def test_stack_top_run_and_property():
    st = tl.Stack((1, 1), K=3)
    st.deposit(3, np.array([[5.0]]))   # duricrust under
    st.deposit(1, np.array([[1.0]]))   # limestone over it
    assert st.top_run([1, 4, 5])[0, 0] == 1.0
    vals = np.array([0.0, 0.4, 0.8, 0.9, 0.6, 0.3])
    p = st.top_property(vals, 2.0, np.array([[0.5]]))
    assert abs(p[0, 0] - (0.4 * 0.5 + 0.9 * 0.5)) < 1e-9


def test_stack_resize_keeps_material():
    st = tl.Stack((4, 4), K=2)
    st.deposit(1, np.where(np.arange(4)[None, :] < 2, 3.0, 0.0) * np.ones((4, 1)))
    from scipy import ndimage as nd
    big = st.resize((8, 8), lambda x, sh: nd.zoom(x, (sh[0] / x.shape[0], sh[1] / x.shape[1]), order=1))
    assert big.mat.shape == (2, 8, 8)
    assert set(np.unique(big.mat[0])) <= {0, 1}
    assert (big.thk[0][big.mat[0] == 0] == 0).all()


HC = {'bandMeters': 4, 'bareMeters': 1.0}


def test_waterline_work_on_bare_rock_only():
    b = np.array([[-5.0, 5.0, 5.0, 5.0]])
    s = np.array([[0.0, 0.0, 0.0, 0.0]])
    sea = np.array([[True, False, False, False]])
    edge = np.zeros_like(sea)
    expo = np.ones_like(b)
    work, lvl = tl.waterline_work(b, s, sea, edge, expo, -2.0, np.full_like(b, 3.0), HC)
    assert work[0, 1] > 0.99 and work[0, 2] == 0, 'only the cell beside the sea'
    assert lvl[0, 1] == -5.0, 'level in the rock frame: L - uplift'
    s[0, 1] = 5.0
    work2, _ = tl.waterline_work(b, s, sea, edge, expo, -2.0, np.zeros_like(b), HC)
    assert work2[0, 1] < 0.01, 'a beach shields the rock'
    work3, _ = tl.waterline_work(np.array([[-5.0, -10.0]]), np.zeros((1, 2)), np.array([[True, False]]),
                                 np.zeros((1, 2), bool), np.ones((1, 2)), 0.0, np.zeros((1, 2)), HC)
    assert work3[0, 1] == 0, 'rock below the band is not at the waterline'


def test_history_splats_coarse_cells_and_sums():
    h = tl.History(bin_m=1.0)
    w = np.array([[0.0, 1.0]])
    lv = np.array([[0.0, -3.2]])
    h.add(w, lv, 120.0, 30.0)
    h.add(w, lv, 120.0, 30.0)
    d = h.aggregate(30.0, 1.0)
    assert len(d['work']) == 16, 'one 120 m cell covers 16 cells of 30 m'
    assert np.allclose(d['work'], 2.0)
    assert np.allclose(d['level'], -3.5)
    assert d['x'].min() == 135.0 and d['x'].max() == 225.0


def test_history_compaction_keeps_the_sums():
    h = tl.History(bin_m=2.0)
    for i in range(3):
        h.add(np.ones((2, 2)), np.full((2, 2), float(i)), 30.0, 30.0)
    before = h.aggregate(30.0, 2.0)
    h._compact(30.0)
    after = h.aggregate(30.0, 2.0)
    assert np.isclose(before['work'].sum(), after['work'].sum()) and len(before['work']) == len(after['work'])


RC = {'growthMeters': 0.4, 'depthOptMeters': 10, 'depthMaxMeters': 40, 'tempMin': 18, 'tempOpt': 23,
      'mudMeters': 0.1, 'smotherMeters': 0.5}


def test_reef_grows_in_light_warm_clear_water_to_low_tide():
    b = np.array([[-5.0, -25.0, -50.0, -0.6, 5.0]])
    sea = np.array([[True, True, True, True, False]])
    edge = np.zeros_like(sea)
    g = tl.reef_growth(b, np.zeros_like(b), 0.0, sea, edge, np.zeros_like(b), 26.0, RC, 1.5)
    assert abs(g[0, 0] - 0.4) < 1e-9, 'full growth in the shallows'
    assert 0 < g[0, 1] < 0.4, 'less in dimmer water'
    assert g[0, 2] == 0, 'none below the light'
    assert g[0, 3] == 0, 'none above low water'
    assert g[0, 4] == 0, 'none on land'
    cold = tl.reef_growth(b, np.zeros_like(b), 0.0, sea, edge, np.zeros_like(b), 17.0, RC, 1.5)
    assert cold.max() == 0, 'none in cold water'
    muddy = tl.reef_growth(b, np.zeros_like(b), 0.0, sea, edge, np.full_like(b, 0.5), 26.0, RC, 1.5)
    assert muddy[0, 0] < 0.01, 'mud kills it (gaps at river mouths)'
    sandy = tl.reef_growth(b, np.full_like(b, 3.0), 0.0, sea, edge, np.zeros_like(b), 26.0, RC, 1.5)
    assert sandy[0, 0] < 0.01, 'sand smothers it'
    g2 = tl.reef_growth(np.array([[-0.85]]), np.zeros((1, 1)), 0.0, np.array([[True]]), np.zeros((1, 1), bool),
                        np.zeros((1, 1)), 26.0, RC, 1.5)
    assert abs(g2[0, 0] - 0.1) < 1e-9, 'never past low water'


KC = {'rateMeters': 0.01, 'bareMeters': 0.5, 'soilShare': 0.5, 'sinkShare': 0.6, 'fullMeters': 5}


def test_karst_dissolves_only_limestone_on_land():
    lime = np.array([[3.0, 0.0, 3.0, 0.005]])
    s = np.array([[0.0, 0.0, 2.0, 0.0]])
    sea = np.array([[False, False, False, False]])
    d = tl.dissolve(lime, s, sea, np.ones_like(lime), KC)
    assert d[0, 0] == 0.01 and d[0, 1] == 0 and d[0, 2] == 0.005 and d[0, 3] == 0.005
    assert tl.dissolve(lime, s, ~sea, np.ones_like(lime), KC).max() == 0, 'not under the sea'
    inf = tl.infiltration(np.array([[0.0, 2.5, 10.0]]), None, KC)
    assert list(inf[0]) == [0.0, 0.3, 0.6]


CC = {'rateMeters': 0.005, 'sapMeters': 15, 'rainMin': 0.4, 'rainOpt': 0.8, 'stableMeters': 0.05}


def test_duricrust_needs_deep_saprolite_stable_ground_and_rain():
    w = np.array([20.0, 2.0, 20.0, 20.0])
    rain = np.array([1.0, 1.0, 0.2, 1.0])
    low = np.array([0.0, 0.0, 0.0, 0.1])
    d = tl.duricrust(w, rain, low, CC)
    assert d[0] == 0.005 and d[1] == 0 and d[2] == 0 and d[3] == 0


def test_provenance_mixes_sources_along_the_coast():
    carb = np.zeros((1, 60)); terr = np.zeros((1, 60))
    carb[0, 5] = 1.0
    terr[0, 55] = 1.0
    share = tl.provenance(carb, terr, np.ones((1, 60), bool), 30.0, 300.0)
    assert share[0, 5] > 0.99 and share[0, 55] < 0.01 and 0.3 < share[0, 30] < 0.7


def test_cement_needs_carbonate():
    sand = np.array([1.0, 1.0, 1.0])
    zone = np.array([True, True, False])
    c = tl.cement(sand, zone, np.array([1.0, 0.0, 1.0]), 0.02)
    assert list(c) == [0.02, 0.0, 0.0]


def test_material_table():
    cfg = {'materials': {'limestone': {'hardness': 0.45, 'soluble': 1}, 'lava': {'hardness': 0.8}}}
    v = tl.material_values(cfg, 'hardness', 0.5)
    assert v[tl.MID['limestone']] == 0.45 and v[tl.MID['lava']] == 0.8 and v[0] == 0.5
    assert tl.soluble_kinds(cfg) == [tl.MID['limestone']]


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
