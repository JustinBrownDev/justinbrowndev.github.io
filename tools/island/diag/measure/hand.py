import os; ISL = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')  # tools/island
import sys, json, numpy as np
sys.path.insert(0, ISL)
import hydro, ecology
z = np.load(sys.argv[1]); h = z['height'].astype(float); cell = 90.0
sea = h <= 0
fill, order = hydro.route(h, sea)
recv, dist = hydro.receivers(fill, sea)
dep = fill.reshape(h.shape) - h
wc = json.load(open(os.path.join(ISL, 'ecology.json')))['water']
As = hydro.accumulate_spread(fill, order, np.full(h.size, cell * cell), wc['spreadExponent']).reshape(h.shape) / 1e6
A = hydro.accumulate(order, recv, np.full(h.size, cell * cell)).reshape(h.shape) / 1e6
for b0 in range(0, 3500, 500):
    m = ~sea & (h >= b0) & (h < b0 + 500)
    print(b0, 'filled>0.1m %.0f%%' % (100 * np.mean(dep[m] > 0.1)), 'fill depth p90 %.1f' % np.percentile(dep[m], 90),
          'spread chan %.0f%%' % (100 * np.mean(As[m] >= wc['channelKm2'])), 'D8 chan %.0f%%' % (100 * np.mean(A[m] >= wc['channelKm2'])))
