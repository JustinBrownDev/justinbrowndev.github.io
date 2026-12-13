"""Canvas against the real islands, for the eye: two sheets at one scale and one light, each panel with the same few numbers.

  python diag/canvas/canvascmp.py OUT_PREFIX LABEL=PATH.npz [LABEL=PATH.npz ...] [--real=reunion.cop,tahiti.cop,...]

OUT_PREFIX-whole.png: every island whole, one scale (WHOLE km window).
OUT_PREFIX-close.png: a CLOSE km window on each island's most cut ground (found by rule: where the relief under 2 km is largest).
Numbers (diag/measure/tellapart.py's battery; the real ones from real-band.json): gone = share of the volcano removed under
the envelope; top1 = the largest valley's share of the cut; width / d:w = the giants' width (m) and depth over width;
indent = sea inside the shore closed at 3 km; hyps = mean height / summit. $ISLAND_DEM holds the real DEMs."""
import os, sys, json
import numpy as np
from scipy import ndimage as nd
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'measure'))
import tellapart
D = os.environ.get('ISLAND_DEM') or os.path.join(os.environ.get('ISLAND_WORK', 'work'), 'dem')
WHOLE, CLOSE = 90.0, 26.0
KEYS = [('gone', 'gone', '{:.0%}'), ('top1', 'top1', '{:.0%}'), ('giants.width', 'width', '{:.0f}'), ('giants.depthWidth', 'd:w', '{:.2f}'),
        ('coast.indent0', 'indent', '{:.1%}'), ('hyps', 'hyps', '{:.2f}')]


def coarsen(a, f):
    if f <= 1:
        return a
    H, W = a.shape[0] // f * f, a.shape[1] // f * f
    return a[:H, :W].reshape(H // f, f, W // f, f).mean((1, 3))


def line(m):
    return '   '.join(f'{lab} ' + (fmt.format(m[k]) if k in m else '-') for k, lab, fmt in KEYS)


def most_cut(h, c):
    """Centre (row, col) of the land with the most relief under 2 km within CLOSE / 2."""
    land = h > 0
    r = np.abs(h - nd.gaussian_filter(h, 1000.0 / c)) * land
    s = nd.uniform_filter(r, int(CLOSE * 500.0 / c) | 1) * nd.uniform_filter(land.astype(float), int(CLOSE * 500.0 / c) | 1)
    return np.unravel_index(np.argmax(s), s.shape)


def panel(ax, h, c, centre, win, title, sub):
    ls = LightSource(315, 35)
    top = max(float(h.max()), 1.0)
    rgb = ls.shade(np.maximum(h, -30.0), cmap=plt.cm.gist_earth, vert_exag=2.0, dx=c, dy=c, blend_mode='soft', vmin=-0.25 * top, vmax=1.05 * top)
    rgb[h <= 0] = [0.80, 0.87, 0.93, 1]
    H, W = h.shape
    ax.imshow(rgb, extent=[0, W * c / 1e3, H * c / 1e3, 0], interpolation='bilinear')
    cy, cx = centre[0] * c / 1e3, centre[1] * c / 1e3
    ax.set_facecolor((0.80, 0.87, 0.93))
    step = 10 if win > 40 else 2
    ax.set_xticks(np.arange(0, W * c / 1e3 + 1, step)); ax.set_yticks(np.arange(0, H * c / 1e3 + 1, step))
    ax.grid(color='k', alpha=0.15, lw=0.5); ax.tick_params(labelsize=6)
    ax.set_xlim(cx - win / 2, cx + win / 2); ax.set_ylim(cy + win / 2, cy - win / 2)      # (after the ticks: they widen the view)
    ax.set_title(title, fontsize=12, loc='left'); ax.set_xlabel(sub, fontsize=9)


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    real = 'reunion.cop,tahiti.cop,kauai.cop,nuku_hiva.cop,moorea.cop,hiva_oa.cop'
    for a in sys.argv[1:]:
        if a.startswith('--real='):
            real = a[7:]
    out = args[0]
    R = json.load(open(tellapart.BAND))['islands']
    P = []
    for nm in real.split(','):
        h = np.nan_to_num(np.load(f'{D}/{nm}.npy').astype(float)); c = float(json.load(open(f'{D}/{nm}.json'))['res'])
        f = max(1, int(round(60.0 / c)))
        P.append((nm.replace('.cop', '') + ' (real)', coarsen(h, f), c * f, R.get(nm, {})))
    for a in args[1:]:
        lab, p = a.split('=', 1)
        d = np.load(p); h = d['height'].astype(float); c = float(d['cell'])
        P.append((lab, h, c, tellapart.battery(h, c)))
        print(lab, line(P[-1][3]))
    n = len(P); cols = (n + 1) // 2
    for kind, win in (('whole', WHOLE), ('close', CLOSE)):
        fig, ax = plt.subplots(2, cols, figsize=(6.2 * cols, 13.2))
        for a_ in ax.flat[n:]:
            a_.axis('off')
        for a_, (lab, h, c, m) in zip(ax.flat, P):
            if kind == 'whole':
                ys, xs = np.nonzero(h > 0); ctr = (ys.mean(), xs.mean())
            else:
                ctr = most_cut(h, c)
            panel(a_, h, c, ctr, win, lab + (f'   [{c:.0f} m cells]' if kind == 'close' else ''), line(m))
        fig.suptitle(f'{os.path.basename(out)}-{kind}: canvas against real islands, one scale ({win:.0f} km windows, grid {"10" if win > 40 else "2"} km), one light', fontsize=14)
        fig.tight_layout(rect=(0, 0, 1, 0.96)); fig.subplots_adjust(hspace=0.16); fig.savefig(f'{out}-{kind}.png', dpi=75); plt.close(fig)
