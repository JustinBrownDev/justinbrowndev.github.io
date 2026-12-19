# usage: pix2.py picture crown_px x0 y0 x1 y1 out.png   (the crop: canopy only, no sky or captions)
import sys, numpy as np
from PIL import Image
src, crown, x0, y0, x1, y1, out = sys.argv[1], float(sys.argv[2]), *map(int, sys.argv[3:7]), sys.argv[7]
im = Image.open(src).convert('RGB').crop((x0, y0, x1, y1)); W, H = im.size
a = (np.asarray(im).astype(float) / 255.0) ** 2.2
wl = np.array([0.2126, 0.7152, 0.0722])
print(src[-12:], 'crop', W, H, 'crown', crown, 'px  mean rgb(lin)', np.round(a.reshape(-1, 3).mean(0), 3))
tiles = [im]
for f in [0.03, 0.06, 0.13, 0.25, 0.5, 1.0, 2.0]:
    b = max(1, int(round(f * crown)))
    h2, w2 = H // b * b, W // b * b
    if h2 // b < 3 or w2 // b < 3: continue
    blk = a[:h2, :w2].reshape(h2 // b, b, w2 // b, b, 3).mean((1, 3))
    L = blk @ wl; r = L / L.mean()
    cx = np.corrcoef(r[:, :-1].ravel(), r[:, 1:].ravel())[0, 1]; cy = np.corrcoef(r[:-1].ravel(), r[1:].ravel())[0, 1]
    q = np.percentile(r, [5, 50, 95])
    sat = (blk.max(2) - blk.min(2)) / np.maximum(blk.max(2), 1e-4)
    print(f'  block {b:3d} px = {b / crown:4.2f} crown: spread {r.std():.3f}  p5/50/95 {np.round(q, 2)}  dark(<0.6) {(r < 0.6).mean():.3f}  bright(>1.5) {(r > 1.5).mean():.3f}  corr across {cx:.2f} up-down {cy:.2f}  R/G spread {(blk[..., 0] / np.maximum(blk[..., 1], 1e-4)).std():.3f}')
    if f in (0.13, 0.25, 0.5): tiles.append(Image.fromarray((np.clip(blk, 0, 1) ** (1 / 2.2) * 255).astype('uint8')).resize((w2, h2), Image.NEAREST))
sheet = Image.new('RGB', ((W + 6) * len(tiles), H), 'white')
for k, t in enumerate(tiles): sheet.paste(t, (k * (W + 6), 0))
sheet.save(out)
