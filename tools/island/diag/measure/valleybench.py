"""Ground truth for the valley instruments (audit 2026-12-10): A the depth read-out on valleys of known depth
and width; C the scatter statistic's bias and noise against n. (The whole-pipeline cone, D, is in LABS.)"""
"""Depth instrument (750 m grey closing minus height): one straight valley of known depth D and top width W cut
down a planar 0.15 slope, V or U (flat floor = half the width). Reads the measured depth at the thalweg mid-slope."""
import numpy as np
from scipy import ndimage as nd
def measure(c, D, W, shape='V', slope=0.15, win=375):
    n = int(12000 / c); y, x = np.mgrid[0:n, 0:n] * c
    z = 2000 - slope * y
    d = np.abs(x - 6000.0)
    if shape == 'V': cut = D * np.clip(1 - d / (W / 2), 0, 1)
    else: cut = D * np.clip((W / 2 - d) / (W / 4), 0, 1)   # walls over the outer quarter each side, flat floor W/2
    h = z - cut
    k = int(round(win / c)) * 2 + 1
    dep = nd.grey_closing(h, size=(k, k)) - h
    return dep[n // 2, n // 2]
for c in (30, 60, 120):
    for shape in ('V', 'U'):
        rows = []
        for W in (300, 600, 900, 1500, 2500):
            rows.append(' '.join(f'{measure(c, D, W, shape) / D:4.2f}' for D in (50, 200, 600)))
        print(f'{c:4d} m {shape}: read/true depth for D 50/200/600 at W 300|600|900|1500|2500 m: ' + ' | '.join(rows))
print('baseline on bare surfaces (should be 0):')
for c in (30, 60, 120):
    n = int(40000 / c); y, x = np.mgrid[0:n, 0:n] * c; r = np.hypot(y - 20000, x - 20000)
    for name, h in (('straight cone', 2500 - 0.125 * r), ('concave-up shield', 2500 * np.exp(-r / 8000.0))):
        k = int(round(375 / c)) * 2 + 1; dep = nd.grey_closing(h, size=(k, k)) - h
        ring = (np.abs(h - 400) < 50)
        print(f'  {c:4d} m {name:18s}: depth at the 400 m contour p50/p99/max {np.percentile(dep[ring], 50):5.1f}/{np.percentile(dep[ring], 99):5.1f}/{dep[ring].max():5.1f} m')


"""The scatter statistic (p90/p10 of log depth about a fitted log-log area trend): bias and spread vs n,
for a known lognormal scatter; and what share of 'scatter' a width-dependent depth read-out adds."""
import numpy as np
rng = np.random.default_rng(7)
def scat(la, ld):
    res = ld - np.polyval(np.polyfit(la, ld, 1), la)
    return np.exp(np.percentile(res, 90) - np.percentile(res, 10))
for true in (2.0, 3.0, 4.5, 6.4):
    sig = np.log(true) / (2 * 1.2816)
    out = []
    for n in (20, 40, 60, 90, 200):
        v = [scat(la := rng.normal(0, 1.2, n), 0.25 * la + rng.normal(0, sig, n)) for _ in range(2000)]
        p = np.percentile(v, [10, 50, 90])
        out.append(f'n={n}: {p[1]:.2f} [{p[0]:.2f}-{p[2]:.2f}]')
    print(f'true x{true}: ' + '  '.join(out))
# heavy tail: a few giants among normal valleys
print('a few giants (5%, x3 deeper) on true x2.5 lognormal:')
for n in (40, 90):
    v = []
    for _ in range(2000):
        la = rng.normal(0, 1.2, n); e = rng.normal(0, np.log(2.5) / 2.563, n); e[: max(1, n // 20)] += np.log(3)
        v.append(scat(la, 0.25 * la + e))
    print(f'  n={n}: {np.percentile(v, 50):.2f} [{np.percentile(v, 10):.2f}-{np.percentile(v, 90):.2f}]  (p90/p10 is blind to a top 5%)')
