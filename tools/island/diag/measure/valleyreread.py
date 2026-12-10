"""Re-read every valley set with the fixed measure (valleydepth.py) beside the old one (valleystats.py's closing),
at the 400 m contour and at a quarter of the edifice's summit: the real DEMs, the q-* bakes (60 m), the erosion
labs (their own cell). Writes a TSV and prints it. (measures fix pass, item 6; LABS 'Instruments fixed')
usage: valleyreread.py OUT.tsv [NAME ...]   (default: every DEM, q-bake and sc-/sh-/cw- lab found)"""
import os, sys, glob, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', '..')); sys.path.insert(0, HERE)
import valleydepth as vd, valleystats as vs, realvalleys as rv  # noqa: E402


def names():
    real = sorted(os.path.basename(p)[:-4] for p in glob.glob(f'{rv.D}/*.npy'))
    bakes = sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(rv.E, 'q-*', 'evolution.npz')))
    labs = sorted(p for p in glob.glob(os.path.join(rv.E, 'labs', '*', 'lab-erosion.npz'))
                  if os.path.basename(os.path.dirname(p)).split('-')[0] in ('sc', 'sh') or os.path.basename(os.path.dirname(p)).startswith('cw'))
    return real + bakes + labs


def fmt(b):
    return f'{b[0]:.2f}\t{b[1]:.2f}\t{b[2]:.2f}'


if __name__ == '__main__':
    out = sys.argv[1]; todo = sys.argv[2:] or names()
    cols = ['name', 'kind', 'cell', 'z', 'summit', 'n', 'per10km', 'depth_p50', 'depth_p90', 'p90p50', 'p90p50_lo', 'p90p50_hi',
            'tail10', 'tail10_lo', 'tail10_hi', 'cv', 'cv_lo', 'cv_hi', 'width_p50', 'old_n', 'old_p90p50', 'old_tail10', 'old_p50']
    with open(out, 'w') as fo:
        fo.write('\t'.join(cols) + '\n'); print('\t'.join(cols), flush=True)
        for nm in todo:
            kind = 'bake' if nm.startswith('q-') else 'lab' if nm.endswith('.npz') else 'real'
            try:
                h, c, m = vd.load(nm)
            except Exception as e:   # noqa: BLE001
                print(f'{nm}: {e}', flush=True); continue
            label = os.path.basename(os.path.dirname(nm)) if kind == 'lab' else nm
            net = vd.network(h, c); S = vd.summit(h, m)
            for z in (400., 0.25 * S):
                v = vd.measure(h, c, m, z, net=net); a, d = v['area'], v['depth']
                oa, od = vs.areas(h, c, m, z=z)
                old = (len(oa), vs.pp(oa, od), vs.tail(oa, od), np.median(od)) if len(oa) >= 6 else (len(oa), np.nan, np.nan, np.nan)
                if len(a) >= 6:
                    row = [label, kind, f'{c:.0f}', f'{z:.0f}', f'{S:.0f}', str(len(a)), f'{v["per10km"]:.2f}', f'{np.median(d):.0f}',
                           f'{np.percentile(d, 90):.0f}', fmt(vd.band(vd.pp, a, d)), fmt(vd.band(vd.tail, a, d)), fmt(vd.cvband(v['gaps'])),
                           f'{np.median(v["width"]):.0f}']
                else:
                    row = [label, kind, f'{c:.0f}', f'{z:.0f}', f'{S:.0f}', str(len(a))] + ['nan'] * 13
                row += [str(old[0]), f'{old[1]:.2f}', f'{old[2]:.2f}', f'{old[3]:.0f}']
                line = '\t'.join(row); fo.write(line + '\n'); fo.flush(); print(line, flush=True)
