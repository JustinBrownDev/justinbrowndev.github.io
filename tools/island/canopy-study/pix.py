import sys, numpy as np
from PIL import Image
src = sys.argv[1]; out = sys.argv[2]
im = Image.open(src).convert('RGB'); W, H = im.size
a = (np.asarray(im).astype(float) / 255.0) ** 2.2          # linear
lum = a @ np.array([0.2126, 0.7152, 0.0722])
crown = 110.0   # px: a crown in this picture (measured by eye: the big cauliflower crowns are 90..140 px across)
print('picture', W, H, 'crown ~', crown, 'px; mean lum', round(lum.mean(), 4))
tiles = []
for b in [2, 4, 7, 14, 28, 55, 110, 220]:
    h2, w2 = H // b * b, W // b * b
    blk = a[:h2, :w2].reshape(h2 // b, b, w2 // b, b, 3).mean((1, 3))
    L = blk @ np.array([0.2126, 0.7152, 0.0722]); r = L / L.mean()
    # neighbour correlation, and shares of 5 tones about the mean
    c = np.corrcoef(r[:, :-1].ravel(), r[:, 1:].ravel())[0, 1] if r.shape[1] > 2 else float('nan')
    q = np.percentile(r, [5, 25, 50, 75, 95])
    dark = (r < 0.6).mean()
    print(f'block {b:4d} px = {b / crown:5.2f} crown: rel.std {r.std():.3f}  p5..p95 {np.round(q, 2)}  dark(<0.6) {dark:.3f}  neighbour r {c:.2f}  skew {((r - 1) ** 3).mean() / r.std() ** 3:+.2f}')
    if b in (4, 14, 28, 55):
        t = Image.fromarray((np.clip(blk, 0, 1) ** (1 / 2.2) * 255).astype('uint8')).resize((w2, h2), Image.NEAREST)
        tiles.append(t.crop((0, 0, 660, 420)))
sheet = Image.new('RGB', (660 * 2 + 6, 420 * 2 + 6), 'white')
for k, t in enumerate(tiles): sheet.paste(t, ((k % 2) * 666, (k // 2) * 426))
sheet.save(out)
# hue: green/red ratio spread at crown scale
b = 55; h2, w2 = H // b * b, W // b * b
blk = a[:h2, :w2].reshape(h2 // b, b, w2 // b, b, 3).mean((1, 3))
print('colour at half-crown blocks: mean rgb(lin)', np.round(blk.reshape(-1, 3).mean(0), 3), ' R/G std', round((blk[..., 0] / blk[..., 1]).std(), 3), ' B/G std', round((blk[..., 2] / blk[..., 1]).std(), 3))
