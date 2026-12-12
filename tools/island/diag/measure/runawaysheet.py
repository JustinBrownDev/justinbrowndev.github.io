"""The acceptance sheets for runaway: real islands beside ours, drawn and measured the same way (runaway.py).

  python diag/measure/runawaysheet.py OUTDIR [LABEL=PATH.npz ...]     (extra labs; LABEL@STEPS=PATH joins a time series)

Writes atlas.png (each island: its five largest valleys coloured, the rest of the cut ground grey-blue, the 0.2-summit
contour), walk.png (metres below the uncut surface along a walk round the volcano at 0.35 of its height) and math.png
(share of the cut by valley rank; gone against Neff with the acceptance box; the five largest valleys' share of the
whole volcano).
"""
import os, sys
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coastshape, runaway

REAL = [('Kaua‘i', 'kauai.cop'), ('Tahiti', 'tahiti.cop'), ('Réunion', 'reunion.cop'), ('East Moloka‘i', 'molokai_e'),
        ('West Maui', 'w_maui.cop'), ('Pohnpei', 'pohnpei.cop'), ('Moorea', 'moorea.cop'), ('Nuku Hiva', 'nuku_hiva.cop'),
        ('Tutuila', 'tutuila.cop'), ('Hiva Oa', 'hiva_oa.cop')]
YOUNG = [('Kohala (young)', 'kohala'), ('Tenerife (dry, young cover)', 'tenerife.cop')]
OURS = [('bake q-bl-sea', 'q-bl-sea'), ('bake q-w6', 'q-w6')]
E = os.path.join(os.environ.get('ISLAND_WORK', 'work'), 'exp')
LABS = [('lab w1 (2.4 Myr, plain cone)', os.path.join(E, 'compose', 'wide1', 'w1-twice-the-time', 'lab-erosion.npz'))]
C_REAL, C_OURS, C_YOUNG, INK, MUTE = '#b4520f', '#2a6fb0', '#8a8a8a', '#222222', '#6b6b6b'
RANK = ['#d62828', '#f08c00', '#e8c400', '#3aa655', '#7b4fc9']       # valley 1..5 (identity inside one panel; labelled in the key)
REAL_BAND = dict(gone=(0.16, 0.38), neff=(5.7, 11.6), top5v=(0.117, 0.269))    # Kaua'i, Tahiti, Reunion, E Moloka'i, W Maui, Pohnpei
ACCEPT = dict(gone=0.20, neff=10.0, top5v=0.12, giant=0.05, reach=0.9, deep=0.10, indent=0.08)


def crop(o, m=8):
    ys, xs = np.nonzero(o['land'])
    return slice(max(ys.min() - m, 0), ys.max() + m), slice(max(xs.min() - m, 0), xs.max() + m)


def panel(ax, lbl, o, col):
    s = crop(o); h = o['h'][s]; c = o['cell']
    img = LightSource(315, 40).shade(h, plt.cm.Greys_r, vert_exag=1.5, dx=c, dy=c, vmin=-o['top'] * 0.6, vmax=o['top'] * 1.5, blend_mode='soft')
    img[~o['land'][s]] = (0.86, 0.91, 0.95, 1.0)
    d = o['d'][s]; r = o['rank'][s]
    ov = np.zeros(h.shape + (4,))
    cut = d > 100.0
    ov[cut] = (0.25, 0.35, 0.50, 0.45)
    for k, hexc in enumerate(RANK):
        m = cut & (r == k + 1)
        ov[m] = matplotlib.colors.to_rgba(hexc, 0.72)
    ax.imshow(img); ax.imshow(ov)
    ax.contour(o['up'][s].astype(float), [0.5], colors=[INK], linewidths=0.7)
    from skimage.morphology import convex_hull_image
    ax.contour(convex_hull_image(o['land'][s]).astype(float), [0.5], colors=['#d62828'], linewidths=0.9, linestyles='dashed')
    H = h.shape[0]
    n = 10000 / c
    ax.plot([6, 6 + n], [H - 6, H - 6], color=INK, lw=2.5, solid_capstyle='butt'); ax.text(6 + n / 2, H - 9, '10 km', ha='center', va='bottom', fontsize=8, color=INK)
    ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values(): sp.set_color(col); sp.set_linewidth(2.2)
    ax.set_title(f"{lbl}\n{o['gone']*100:.0f}% of the volcano gone, as if by {o['neff']:.0f} equal valleys\n"
                 f"five largest hold {o['top5']*100:.0f}% of the cut; the largest is {o['giant_km2']:.0f} km², {o['giant_depth']:.0f} m deep",
                 fontsize=9, color=INK, loc='left')


def walk(o):
    """Metres below the envelope along the envelope's own contour at 0.35 of the summit (the longest loop), km along it."""
    from skimage import measure as sk
    cs = sk.find_contours(o['env'], 0.35 * o['top'])
    if not cs:
        return np.zeros(1), np.zeros(1)
    p = max(cs, key=len)
    from scipy import ndimage as nd
    d = nd.map_coordinates(o['d'], p.T, order=1)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))] * o['cell'] / 1000.0
    return s, d


if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    labs, series = list(LABS), {}
    for a in sys.argv[2:]:
        lbl, p = a.split('=', 1)
        if not os.path.exists(p):
            continue
        labs.append((lbl.replace('@', ' at '), p))
        if '@' in lbl:
            series.setdefault(lbl.split('@')[0], []).append((float(lbl.split('@')[1].split()[0]), lbl.replace('@', ' at ')))
    groups = [(REAL, C_REAL), (YOUNG, C_YOUNG), (OURS + labs, C_OURS)]
    M = {}
    for items, col in groups:
        for lbl, nm in items:
            try:
                h, c = coastshape.load(nm)
            except OSError:
                print('missing, skipped:', nm); continue
            M[lbl] = runaway.measure(h, c, full=True); M[lbl]['col'] = col
            print(runaway.line(lbl[:22], M[lbl]), flush=True)

    # --- atlas
    show = [x for x in REAL + [YOUNG[0]] + OURS + labs if x[0] in M]
    n = len(show); cols = 4; rows = -(-n // cols)
    fig, ax = plt.subplots(rows, cols, figsize=(4.6 * cols, 5.0 * rows), squeeze=False)
    for a in ax.ravel(): a.axis('off')
    for a, (lbl, _) in zip(ax.ravel(), show):
        a.axis('on'); panel(a, lbl, M[lbl], M[lbl]['col'])
    fig.suptitle('Who cut the island? Each valley is one drainage basin; ground more than 100 m under the ridge-top surface is tinted.
'
                 'Red, orange, yellow, green, violet: the five largest valleys. Grey-blue: all the others.
'
                 'Black line: the contour at 0.2 of the summit. Dashed red: the shore’s convex hull (a round island fills it).
'
                 'Brown frame: real. Grey frame: real, young. Blue frame: ours.', fontsize=12, x=0.01, ha='left', color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.94)); fig.savefig(os.path.join(out, 'atlas.png'), dpi=95); plt.close(fig)

    # --- walk
    wk = [x for x in REAL[:5] + OURS[:1] + labs if x[0] in M]
    fig, ax = plt.subplots(len(wk), 1, figsize=(15, 1.55 * len(wk) + 0.8), sharex=True, sharey=True, squeeze=False)
    for a, (lbl, _) in zip(ax[:, 0], wk):
        s, d = walk(M[lbl])
        a.fill_between(s, 0, d, color=M[lbl]['col'], lw=0, alpha=0.85)
        a.set_ylim(1300, 0); a.set_xlim(0, 130)
        a.text(0.995, 0.12, lbl, transform=a.transAxes, ha='right', va='bottom', fontsize=10, color=INK)
        a.grid(axis='y', color='#dddddd', lw=0.6); a.set_axisbelow(True)
        for k in ('top', 'right'): a.spines[k].set_visible(False)
        a.set_yticks([0, 500, 1000])
    ax[-1, 0].set_xlabel('km along a walk round the volcano, at the level where the uncut surface stood at 0.35 of the summit', color=INK)
    ax[len(wk) // 2, 0].set_ylabel('metres below the uncut surface', color=INK)
    fig.suptitle('The same walk on every island: how far below the old surface is the ground? Real: a few troughs 2-6 km wide and 600-1100 m deep between uncut ground. Ours: a comb.',
                 fontsize=11, x=0.01, ha='left', color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.96)); fig.savefig(os.path.join(out, 'walk.png'), dpi=95); plt.close(fig)

    # --- math
    fig, ax = plt.subplots(1, 3, figsize=(19, 6.2))
    a = ax[0]
    ends = []
    for lbl, o in M.items():
        cum = np.r_[0, np.cumsum(o['shares'][:30])] * o['gone'] * 100
        a.plot(np.arange(len(cum)), cum, color=o['col'], lw=2, alpha=0.9)
        ends.append([cum[-1], lbl.split(' (')[0]])
    ends.sort(); y = -9
    for e, lbl in ends:                                      # end labels, spread so none overlap
        y = max(e, y + 1.25); a.text(30.5, y, lbl, fontsize=8, color=INK, va='center')
    a.axhline(ACCEPT['top5v'] * 100, color=MUTE, lw=0.8, ls=(0, (4, 3))); a.axvline(5, color=MUTE, lw=0.8, ls=(0, (4, 3)))
    a.text(5.3, ACCEPT['top5v'] * 100 + 0.5, 'accept: the curve passes above this point\n(five valleys have removed 12% of the volcano)', fontsize=8.5, color=INK, va='bottom')
    a.set_xlim(0, 37); a.set_ylim(0, 40)
    a.set_xlabel('valleys, largest first'); a.set_ylabel('% of the whole volcano removed by them (cumulative)')
    a.set_title('A. How much of the volcano the largest valleys took', loc='left', fontsize=11)
    a = ax[1]
    a.fill_between([ACCEPT['gone'] * 100, 45], 3, ACCEPT['neff'], color='#000000', alpha=0.07, lw=0)
    a.text(44.5, 3.25, 'ACCEPT\n20% or more gone,\nby 10 or fewer valleys', ha='right', va='bottom', fontsize=9.5, color=INK)
    for lbl, o in M.items():
        a.scatter(o['gone'] * 100, o['neff'], s=70, color=o['col'], edgecolor='white', lw=1.5, zorder=3)
        a.annotate(lbl.split(' (')[0], (o['gone'] * 100, o['neff']), textcoords='offset points', xytext=(7, 4), fontsize=8.5, color=INK)
    for nm, pts in series.items():
        pts = sorted(pts)
        xs = [M[l]['gone'] * 100 for _, l in pts]; ys = [M[l]['neff'] for _, l in pts]
        a.plot(xs, ys, color=C_OURS, lw=2, zorder=2)
        if len(xs) > 1:
            a.annotate('', (xs[-1], ys[-1]), (xs[-2], ys[-2]), arrowprops=dict(arrowstyle='->', color=C_OURS, lw=2))
    a.set_yscale('log'); a.set_ylim(3, 60); a.set_xlim(0, 45)
    a.set_yticks([3, 5, 10, 20, 40]); a.set_yticklabels(['3', '5', '10', '20', '40'])
    a.set_xlabel('gone: % of the volcano’s volume missing under its ridge-top surface')
    a.set_ylabel('Neff: the number of equal valleys that would share the cut the same way')
    a.set_title('B. Runaway is a path on this chart: right AND down (more gone, by fewer valleys)', loc='left', fontsize=11)
    a = ax[2]
    names = sorted(M, key=lambda l: -M[l]['gone'] * M[l]['top5'])
    v = [M[l]['gone'] * M[l]['top5'] * 100 for l in names]
    a.barh(np.arange(len(names)), v, color=[M[l]['col'] for l in names], height=0.62)
    for i, x in enumerate(v): a.text(x + 0.3, i, f'{x:.1f}', va='center', fontsize=9, color=INK)
    a.axvline(ACCEPT['top5v'] * 100, color=MUTE, lw=0.8, ls=(0, (4, 3))); a.text(ACCEPT['top5v'] * 100 + 0.2, len(names) - 0.4, 'accept: 12', fontsize=9, color=INK)
    a.set_yticks(np.arange(len(names))); a.set_yticklabels([l.split(' (')[0] for l in names], fontsize=9); a.invert_yaxis()
    a.set_xlabel('% of the whole volcano removed by its five largest valleys')
    a.set_title('C. The headline number', loc='left', fontsize=11)
    for a in ax:
        for k in ('top', 'right'): a.spines[k].set_visible(False)
        a.grid(color='#e4e4e4', lw=0.6); a.set_axisbelow(True)
    fig.text(0.01, 0.01, 'Brown: real islands, the target.  Grey: real, young or dry.  Blue: ours (bakes and labs); the blue line joins one lab at successive times.', fontsize=9.5, color=INK)
    fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig(os.path.join(out, 'math.png'), dpi=95); plt.close(fig)

    # --- time: one lab at successive times
    for nm, pts in series.items():
        pts = sorted(pts)
        if len(pts) < 2:
            continue
        t = [x for x, _ in pts]; O = [M[l] for _, l in pts]
        fig, ax = plt.subplots(1, 4, figsize=(21, 5.6))
        for a, key, ttl, acc, fmt in ((ax[0], 'gone', 'Gone: % of the volcano missing', ACCEPT['gone'], 100), (ax[1], 'neff', 'Neff: equal valleys sharing the cut', ACCEPT['neff'], 1),
                                      (ax[2], 'top5v', '% of the volcano removed by the five largest', ACCEPT['top5v'], 100)):
            y = [(o['gone'] * o['top5'] if key == 'top5v' else o[key]) * fmt for o in O]
            a.plot(t, y, color=C_OURS, lw=2, marker='o', ms=8, mec='white', mew=1.5)
            for x, v in zip(t, y): a.annotate(f'{v:.1f}', (x, v), textcoords='offset points', xytext=(0, 9), ha='center', fontsize=9.5, color=INK)
            lo = min(REAL_BAND[key]) * fmt; hi = max(REAL_BAND[key]) * fmt
            a.axhspan(lo, hi, color=C_REAL, alpha=0.13, lw=0); a.text(t[0], hi, ' real mature islands', va='top', fontsize=9, color=INK)
            a.set_ylim(0, max(hi, max(y)) * 1.15); a.set_xlabel('steps'); a.set_title(ttl, loc='left', fontsize=11); a.set_xticks(t)
        a = ax[3]
        for i in range(len(O) - 1):
            g = runaway.growth(O[i], O[i + 1]); r = g['rows']
            sh = ['o', 's', '^'][i % 3]
            a.scatter(r[:, 0], r[:, 1] / r[:, 0], s=34, marker=sh, color=C_OURS, alpha=0.35 + 0.5 * i / max(len(O) - 2, 1), edgecolor='white', lw=0.8,
                      label=f'{t[i]:.0f} to {t[i+1]:.0f} steps: p {g["p"]:+.2f}, stalled {g["stalled"]}, beheaded {g["beheaded"]} of {g["n"]}')
            xs = np.array([r[:, 0].min(), r[:, 0].max()])
            k = np.polyfit(np.log(r[:, 0]), np.log(r[:, 1] / r[:, 0]), 1)
            a.plot(xs, np.exp(k[1]) * xs ** k[0], color=C_OURS, lw=1.5)
        a.set_xscale('log'); a.set_yscale('log'); a.axhline(1, color=MUTE, lw=0.8)
        a.set_xlabel('a valley’s cut at the earlier time, km³'); a.set_ylabel('its growth to the later time (x)')
        a.set_title('Do the big grow faster? Runaway: the line rises to the right (p > 0),\nwith losers on or under the x1 line', loc='left', fontsize=11)
        a.legend(frameon=False, fontsize=9, loc='best')
        for a in ax:
            for k in ('top', 'right'): a.spines[k].set_visible(False)
            a.grid(color='#e4e4e4', lw=0.6); a.set_axisbelow(True)
        fig.suptitle(f'{nm}: the same lab at successive times. Accept: gone and the five largest valleys’ share climb into the real band while Neff FALLS into it.', fontsize=11.5, x=0.01, ha='left', color=INK)
        fig.tight_layout(rect=(0, 0, 1, 0.94)); fig.savefig(os.path.join(out, f'time-{nm.strip().replace(" ", "-")}.png'), dpi=95); plt.close(fig)
    print(out)
