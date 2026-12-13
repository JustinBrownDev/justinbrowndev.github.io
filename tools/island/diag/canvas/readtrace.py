import numpy as np, glob, sys
sys.path.insert(0, '.')
from bands import measure, SC
O = 'S:/jweb-island/exp/smooth1/'
d = np.load(O + 'build.npz'); tr = d['trace']; kyr = float(d['kyr']); h = d['height']; age = d['age']; cnt = d['count']; gap = d['gap']
print('window (kyr)   land km2   repaved/step km2   share/step   => a patch is repaved every ... kyr   lava on land km3   m/kyr on land')
for a, b in [(0, 100), (100, 300), (300, 1400), (1400, 1700), (1700, 1900), (1900, 2100), (2100, 2300), (2300, 2600), (2600, 3000), (3000, 3600)]:
    s = slice(int(a / kyr), int(b / kyr)); land = tr[s, 0].mean(); rp = tr[s, 1].mean()
    sh = rp / max(land, 1e-9)
    print(f'{a:5d}-{b:5d}  {land:7.0f}  {rp:9.1f}  {sh:8.3f}   {kyr / sh if sh > 0 else float("inf"):10.1f}   {tr[s, 2].sum():8.0f}   {tr[s, 2].sum() * 1e9 / max(land * 1e6, 1) / (b - a):6.2f}')
land = h > 0
print(f'end: land {land.sum() * 240 * 240 / 1e6:.0f} km2 top {h.max():.0f}')
print('surface age on land (kyr) p10/25/50/75/90:', np.percentile(age[land], [10, 25, 50, 75, 90]).round(0))
print('times repaved while land (steps with new lava) p10/50/90:', np.percentile(cnt[land], [10, 50, 90]))
print('longest quiet gap between two repavings while land (kyr), p50/90/99:', np.percentile(gap[land], [50, 90, 99]).round(1),
      '; share of land that ever lay quiet > 10 / 30 / 100 kyr and was then buried:', [round(float((gap[land] > v).mean()), 3) for v in (10, 30, 100)])
print(f"{'':16s} {'km2':>6s} {'top':>5s} {'slope':>5s}  " + '  '.join(f'{s:>5d}-{2 * s:<5d}' for s in SC))
for f in sorted(glob.glob(O + 'snap-*.npz'))[::2] + [O + 'build.npz']:
    q = np.load(f); hh = q['height'].astype(float)
    if (hh > 20).sum() < 500:
        continue
    km2, top, sl, rows = measure(hh, 240.0)
    a = q['age'][hh > 0]
    print(f'{f[-13:-4]:16s} {km2:6.0f} {top:5.0f} {sl:5.1f}  ' + '  '.join(f'{r[0]:5.1f}/{r[1]:<5.1f}' for r in rows) + f'   age p50 {np.median(a):.0f} kyr, under 4 kyr {np.mean(a < 4):.0%}, under 100 {np.mean(a < 100):.0%}')
