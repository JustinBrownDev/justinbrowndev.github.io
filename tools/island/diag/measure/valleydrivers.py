"""What makes a valley deeper than its drainage area predicts? (2026-12-10, after the fix pass)
Real islands' valleys of one area differ in depth far more than the model's (log residual sd 0.65-0.89 vs
0.31-0.56). For each valley (valleydepth.measure at 400 m) this reads its catchment: the highest ground draining
through it (head height), the catchment's mean height, its length (crossing to the farthest head), and its side
(windward / leeward), and prints how much of the depth residual about the log-area trend each explains (r and
the partial r2 after area).
usage: valleydrivers.py NAME|q-BAKE|PATH.npz ..."""
import os, sys, json, numpy as np
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', '..')); sys.path.insert(0, HERE)
import valleydepth as vd, valleyarea as va  # noqa: E402


@njit(cache=True)
def upmax(order, recv, v):
    out = v.copy()
    for t in range(order.shape[0] - 1, -1, -1):
        i = order[t]; r = recv[i]
        if r >= 0 and out[i] > out[r]:
            out[r] = out[i]
    return out


def drivers(h, c, m, wfrom):
    import hydro
    net = vd.network(h, c); v = vd.measure(h, c, m, 400., net=net)
    hz = net['h']; f = net['f']; recv = net['recv']
    out = hz <= 0; out[0, :] = out[-1, :] = out[:, 0] = out[:, -1] = True
    _, order = hydro.route(hz, out)
    A = net['A']
    hmax = upmax(order, recv, hz.ravel())
    hsum = hydro.accumulate(order, recv, hz.ravel() * c * c) / 1e6
    k = (v['pos'][:, 0] * hz.shape[1] + v['pos'][:, 1]).astype(int)
    sd = va.side(h, c, wfrom)[v['pos'][:, 0].astype(int), v['pos'][:, 1].astype(int)]
    return v['area'], v['depth'], hmax[k], hsum[k] / A[k], sd


if __name__ == '__main__':
    print('name          n  resid sd | r(resid, head height) r(resid, catchment mean h) | windward-leeward resid | partial r2 of head, mean h after area')
    for nm in sys.argv[1:]:
        h, c, m = vd.load(nm)
        if nm.startswith('q-'):
            wf = json.load(open(os.path.join(vd.rv.E, nm, 'settings.json'))).get('windFromDegrees', 60)
        elif nm.endswith('.npz'):
            wf = json.load(open(os.path.join(HERE, '..', '..', 'island.json')))['windFromDegrees']
        else:
            wf = va.WIND.get(nm.split('.')[0], 60)
        a, d, hm, hmean, sd = drivers(h, c, m, wf)
        la, ld = np.log(a), np.log(d)
        res = ld - np.polyval(np.polyfit(la, ld, 1), la)
        X0 = np.c_[np.ones_like(la), la]
        def r2(X):
            beta = np.linalg.lstsq(X, ld, rcond=None)[0]; e = ld - X @ beta; return 1 - e.var() / ld.var()
        base = r2(X0)
        p_head = (r2(np.c_[X0, np.log(hm)]) - base) / (1 - base)
        p_mean = (r2(np.c_[X0, np.log(np.maximum(hmean, 1))]) - base) / (1 - base)
        ww = res[sd == 'W'].mean() if np.any(sd == 'W') else np.nan; lw = res[sd == 'L'].mean() if np.any(sd == 'L') else np.nan
        print(f'{os.path.basename(nm)[:12]:12s} {len(a):3d}  {res.std():.2f}    | {np.corrcoef(res, np.log(hm))[0, 1]:5.2f} {np.corrcoef(res, np.log(np.maximum(hmean, 1)))[0, 1]:5.2f} | '
              f'W n {np.sum(sd == "W")} {ww:+.2f}  L n {np.sum(sd == "L")} {lw:+.2f} | {p_head:.2f} {p_mean:.2f} | head height p10/p50/p90 {np.percentile(hm, 10):.0f}/{np.median(hm):.0f}/{np.percentile(hm, 90):.0f} m')
