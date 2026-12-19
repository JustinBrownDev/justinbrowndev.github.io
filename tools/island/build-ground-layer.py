"""The ground layer as an island-wide image, made from the data tiles already built (no bake needed):

    assets/island/eco-ground.png  RGBA: R = the ground layer's cover, G = its height / groundHeightMeters,
                                  B = its dominant type (index into manifest.ecology.types, 255 none)

the same make as eco-shrubs.png, at the plant images' metersPerPixel. The page places the ground layer's plants
from it (home/woods.js through home/forest.js) and colours the ground with it where they are no longer drawn
(home/terrain.js). build-tiles.py writes the same image when it runs on a bake; this is for tiles that are
already built. Adds texture.ground / groundHeightMeters to the manifest.

Usage: python tools/island/build-ground-layer.py
"""
import gzip, json, os
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', '..', 'assets', 'island')
GROUND_HEIGHT_METERS = 8

man = json.load(open(os.path.join(OUT, 'manifest.json')))
tex = man['ecology']['texture']
N, V = man['tileCells'], man['tileCells'] + 3
f = int(round(tex['metersPerPixel'] / man['metersPerSample']))
W, H = tex['size']
names = man['channels']
at = {n: 4 * V * V + k * V * V for k, n in enumerate(names)}   # (two uint16 blocks first)
img = np.zeros((H, W, 4), np.uint8)
img[..., 2] = 255; img[..., 3] = 255
step = man['ecology']['heightMetersPerStep']
for key in man['tiles']:
    tx, ty = (int(v) for v in (key if isinstance(key, str) else key['key'] if isinstance(key, dict) else '_'.join(map(str, key))).split('_'))
    raw = np.frombuffer(gzip.open(os.path.join(OUT, 'tiles', f'{tx}_{ty}.bin.gz')).read(), np.uint8)
    blk = lambda n: raw[at[n]:at[n] + V * V].reshape(V, V)[1:N + 1, 1:N + 1]   # the tile's own samples
    i0, j0 = tx * N, ty * N
    ii = np.arange(-(-i0 // f) * f, i0 + N, f); jj = np.arange(-(-j0 // f) * f, j0 + N, f)
    ii = ii[ii // f < W]; jj = jj[jj // f < H]
    if not len(ii) or not len(jj):
        continue
    sel = np.ix_(jj - j0, ii - i0)
    cover, height, kind = blk('groundCover')[sel], blk('groundHeight')[sel], blk('groundType')[sel]
    dst = np.ix_(jj // f, ii // f)
    img[..., 0][dst] = cover
    img[..., 1][dst] = np.clip(np.round(height.astype(np.float32) * step / GROUND_HEIGHT_METERS * 255), 0, 255)
    img[..., 2][dst] = np.where(cover > 0, kind, 255)
Image.fromarray(img).save(os.path.join(OUT, 'eco-ground.png'), optimize=True)
tex['ground'] = 'eco-ground.png'; tex['groundHeightMeters'] = GROUND_HEIGHT_METERS
json.dump(man, open(os.path.join(OUT, 'manifest.json'), 'w'), separators=(',', ':'))
types = man['ecology']['types']
print('eco-ground.png', img.shape, 'covered', round(float((img[..., 0] > 0).mean()), 3))
for k, t in enumerate(types):
    m = img[..., 2] == k
    if m.any():
        print(f"  {t['name']:10s} {m.mean() * 100:6.2f}% of the map, cover {img[..., 0][m].mean() / 255:.2f}, height {img[..., 1][m].mean() / 255 * GROUND_HEIGHT_METERS:.2f} m (to {img[..., 1][m].max() / 255 * GROUND_HEIGHT_METERS:.2f})")
