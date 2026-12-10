"""Does a river's cut depend on its discharge? (audit 2026-12-10)
Rivers of one discharge each carve a 0.1 slope for 150 steps through erode._incise and erode's weathering
law (no uplift: the lab cone's and the old north's regime). Stream power with m 0.5 says 100x the
discharge cuts 10x deeper; prints the depth 10 km up at 0.5/2/10/50 km2 and the 50/0.5 ratio for:
  code      erode._incise as it stands: a soil film on the bed (weathering) makes it solve the step with the
            LOOSE rate, then take rock as (that cut - soil) x Kb/Ks: once K Q^m / dx > ~1 the loose solve
            saturates at the drop, so the rock cut stops growing with Q (worse on finer cells: dx in F)
  kernel    erode._incise with incisionRockImplicit (should match implicit)
  implicit  the loose layer first, then the rock solved implicitly with Kb for what is left of the step
and soil production on channel beds at x1 (as now) or x0.1.
usage: python diag/measure/arearesponse.py [P=1.2] [KbKs=0.2]   (P: soilProduction, m a step)"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
import erode  # noqa: E402


def carve(cell, qkm2, P, kr, steps, rule, bedP=1.0, K=0.03, m=0.5, slope=0.1, L=20000.0):
    n = int(L / cell); x = np.arange(n) * cell; Q = np.full(n, qkm2 * 1e6)
    b = slope * x; s = np.zeros(n); g = np.zeros(n); b0 = b.copy()
    recv = np.r_[-1, np.arange(n - 1)].astype(np.int64); order = np.arange(n).astype(np.int64)
    dist = np.full(n, cell); fixed = np.zeros(n, bool); fixed[0] = True
    Ks = np.full(n, K); Kb = np.full(n, K * kr); of, og = np.zeros(n), np.zeros(n)
    for _ in range(steps):
        if rule in ('code', 'kernel'):   # kernel: erode._incise with incisionRockImplicit
            erode._incise(b, s, g, order, recv, dist, Q, Ks, Kb, m, fixed, 0.05, 0.0, np.inf, 2.0, 1.0, 0.5, of, og, rule == 'kernel')
        else:
            for i in range(1, n):
                r = i - 1; hi, hr = b[i] + s[i], b[r] + s[r]
                if hi <= hr:
                    continue
                Fl = Ks[i] * Q[i] ** m / dist[i]; el = hi - (hi + Fl * hr) / (1 + Fl)
                if el <= s[i]:
                    s[i] -= el; continue
                tau = s[i] / el; hi2 = hi - s[i]; s[i] = 0.0
                Fb = Kb[i] * Q[i] ** m / dist[i] * (1 - tau)
                if hi2 > hr:
                    b[i] -= hi2 - (hi2 + Fb * hr) / (1 + Fb)
        Pw = P * np.exp(-s / 0.5) * bedP; Pw[0] = 0
        b -= Pw; s += Pw
    k = n // 2
    return b0[k] - (b[k] + s[k])


if __name__ == '__main__':
    kw = dict(a.split('=') for a in sys.argv[1:])
    P, kr = float(kw.get('P', 1.2)), float(kw.get('KbKs', 0.2))
    print(f'soilProduction {P} m a step, Kb/Ks {kr}; depth (m) 10 km up after 150 steps; stream power: x10')
    for cell in (120, 30):
        for rule, bedP in (('code', 1.0), ('implicit', 1.0), ('kernel', 1.0), ('code', 0.1), ('implicit', 0.1), ('kernel', 0.1), ('kernel', 0.0)):
            d = [carve(cell, q, P, kr, 150, rule, bedP) for q in (0.5, 2, 10, 50)]
            print(f'{cell:4d} m {rule:9s} bed weathering x{bedP:3.1f} | Q 0.5/2/10/50 km2: '
                  + ' '.join(f'{v:5.0f}' for v in d) + f' | x{d[-1] / d[0]:.1f}')
