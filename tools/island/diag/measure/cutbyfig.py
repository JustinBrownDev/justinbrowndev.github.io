"""cutby.py as a figure: the share of the ground missing under the ridge tops by height (share of the summit), small multiples.

  python diag/measure/cutbyfig.py PANELS.json OUT.png [TITLE]
PANELS: [{"title": ..., "series": [{"label": ..., "path": NAME | PATH.npz ($X/ = $ISLAND_WORK/exp/), "reg": [x_km, z_km, r_km], "hi": 1, "ls": "--", "at": i}]}]"""
import os, sys, json
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coastshape, runaway

def prof(nm, reg=None, nb=10):
    h, c = coastshape.load(nm)
    o = runaway.measure(h, c, full=True)
    H, land, env, d = o['h'], o['land'], o['env'], o['d']
    sel = land & (H > 30)
    if reg:
        pad = int(round(7000 / c)); yy, xx = np.indices(H.shape)
        sel &= np.hypot((xx - pad) * c / 1000 - reg[0], (yy - pad) * c / 1000 - reg[1]) < reg[2]
    top = H[sel].max(); e = np.linspace(0, 1, nb + 1) * top
    x, y = [], []
    for lo, hi in zip(e[:-1], e[1:]):
        m = sel & (env >= lo) & (env < hi)
        if m.sum() * c * c / 1e6 >= 3:
            x.append((lo + hi) / 2 / top); y.append(100 * d[m].sum() / env[m].sum())
    return np.array(x), np.array(y), top

X = os.path.join(os.environ.get('ISLAND_WORK', 'work'), 'exp') + '/'
PANELS = json.load(open(sys.argv[1]))
INK, MUTE, GRID, HI = '#1f2328', '#6b7280', '#e5e7eb', '#1f6feb'
fig, axs = plt.subplots(1, len(PANELS), figsize=(4.6 * len(PANELS), 5.2), sharey=True, facecolor='white')
for ax, P in zip(axs, PANELS):
    ends = []
    for s in P['series']:
        x, y, top = prof(s['path'].replace('$X/', X), s.get('reg'))
        col = HI if s.get('hi') else MUTE
        ax.plot(x, y, color=col, lw=2.2 if s.get('hi') else 1.5, ls=s.get('ls', '-'), solid_capstyle='round')
        k = int(np.argmax(y)) if s.get('at', 'peak') == 'peak' else min(int(s['at']), len(y) - 1)
        ends.append((x[k], y[k], f"{s['label']} ({top:,.0f} m)", col))
        print(P['title'], s['label'], f'top {top:.0f}', ' '.join(f'{v:.0f}' for v in y), flush=True)
    for x, y, t, col in ends:
        ax.annotate(t, (x, y), xytext=(0, 5), textcoords='offset points', ha='center', fontsize=8.5, color=INK)
    ax.set_title(P['title'], fontsize=11, color=INK, loc='left')
    ax.set_xlim(0, 1); ax.set_ylim(0, 50)
    ax.grid(True, color=GRID, lw=0.8); ax.set_axisbelow(True)
    for sp in ax.spines.values(): sp.set_visible(False)
    ax.tick_params(colors=MUTE, length=0, labelsize=9)
    ax.set_xlabel("height of the ridge tops, share of the summit's", color=MUTE, fontsize=9)
axs[0].set_ylabel('ground missing under the ridge tops, % of the volume in that band', color=MUTE, fontsize=9)
fig.suptitle(sys.argv[3] if len(sys.argv) > 3 else 'Where on the mountain is the cut? Real islands beside ours', fontsize=13, color=INK, x=0.01, ha='left')
fig.tight_layout(rect=(0, 0, 1, 0.95))
fig.savefig(sys.argv[2], dpi=130)
