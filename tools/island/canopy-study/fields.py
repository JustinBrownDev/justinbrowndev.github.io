# The baked fields of a block of ground tiles (assets/island/tiles): what the browser has per 15 m.
import gzip, json, os, numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'assets', 'island')
def load(tx0, ty0, nx, ny):
    man = json.load(open(os.path.join(ROOT, 'manifest.json')))
    N = man['tileCells']; V = N + 3; ch = man['channels']
    out = {c: np.zeros((ny * N, nx * N), np.uint8) for c in ch}
    out['height'] = np.zeros((ny * N, nx * N), np.float32); out['water'] = np.zeros((ny * N, nx * N), np.float32)
    hs = (man['maxHeight'] - man['minHeight']) / 65535.0
    for j in range(ny):
        for i in range(nx):
            p = os.path.join(ROOT, 'tiles', f'{tx0 + i}_{ty0 + j}.bin.gz')
            if not os.path.exists(p): continue
            raw = gzip.open(p).read()
            h = np.frombuffer(raw, '<u2', V * V, 0).reshape(V, V); w = np.frombuffer(raw, '<u2', V * V, 2 * V * V).reshape(V, V)
            sl = np.s_[j * N:(j + 1) * N, i * N:(i + 1) * N]
            out['height'][sl] = man['minHeight'] + h[1:N + 1, 1:N + 1] * hs
            out['water'][sl] = np.where(w[1:N + 1, 1:N + 1] > 0, man['minHeight'] + w[1:N + 1, 1:N + 1] * hs, -1e9)
            for k, c in enumerate(ch):
                out[c][sl] = np.frombuffer(raw, np.uint8, V * V, 4 * V * V + k * V * V).reshape(V, V)[1:N + 1, 1:N + 1]
    return man, out
if __name__ == '__main__':
    man, f = load(31, 53, 8, 8)
    T = man['ecology']['types']
    for L in ('tree', 'shrub', 'ground'):
        t = f[L + 'Type']; c = f[L + 'Cover']
        print(L, {T[k]['name']: int((t == k).sum()) for k in np.unique(t) if k != 255}, 'mean cover', round(float(c.mean() / 255), 2))
    for b in ('biomeA',): print(b, {man['biomes'][k] if k < len(man['biomes']) else int(k): int((f[b] == k).sum()) for k in np.unique(f[b])})
    print('moisture', np.percentile(f['moisture'], [5, 50, 95]), 'soil', np.percentile(f['soil'], [5, 50, 95]), 'step', man['soilMetersPerStep'])
    # windows of 1.2 km x 0.8 km with the most kinds
    best = []
    for y in range(0, f['treeType'].shape[0] - 54, 8):
        for x in range(0, f['treeType'].shape[1] - 80, 8):
            w = np.s_[y:y + 54, x:x + 80]
            kinds = sum(((f[L + 'Type'][w] == k) & (f[L + 'Cover'][w] > 40)).mean() > 0.04 for L in ('tree', 'shrub', 'ground') for k in range(len(T)))
            sea = (f['height'][w] < 0.3).mean()
            best.append((kinds - 6 * abs(sea - 0.1), x, y, kinds, round(float(sea), 2)))
    best.sort(reverse=True); print(best[:6])
