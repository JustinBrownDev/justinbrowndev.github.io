# The far canopy in one function ("one swoop"): tone of a block from its size in crowns and where it is. Mock of the GLSL.
import sys, numpy as np
from PIL import Image
def h2(ix, iy, salt):
    h = (ix.astype(np.uint32) * np.uint32(0x9E3779B1)) ^ (iy.astype(np.uint32) * np.uint32(0x85EBCA77)) ^ np.uint32((salt * 0xC2B2AE3D) & 0xffffffff)
    h ^= h >> 15; h = h * np.uint32(0x2C1B3C6D); h ^= h >> 12; h = h * np.uint32(0x297A2D39); h ^= h >> 15
    return h.astype(np.float64) / 4294967296.0
def vor(x, y, salt):   # nearest point of a jittered lattice: its own hash, and how near the border to the next one (0: on it)
    ix, iy = np.floor(x), np.floor(y)
    f1 = np.full(x.shape, 9.0); f2 = np.full(x.shape, 9.0); own = np.zeros(x.shape)
    for dj in (-1, 0, 1):
        for di in (-1, 0, 1):
            cx, cy = ix + di, iy + dj
            px = cx + 0.15 + 0.7 * h2(cx, cy, salt); py = cy + 0.15 + 0.7 * h2(cx, cy, salt + 1)
            d = np.hypot(x - px, y - py)
            nearer = d < f1
            f2 = np.where(nearer, f1, np.minimum(f2, d)); own = np.where(nearer, h2(cx, cy, salt + 2), own); f1 = np.where(nearer, d, f1)
    return own, f2 - f1
def sigma(s):   # measured (pix.py, Garajonay from above): relative spread of block brightness by block size in crowns
    return np.where(s <= 1, np.minimum(0.13 * s ** -0.37, 0.56), 0.13 * s ** -1.6)
def tone(x, y, s, P):   # x, y in crowns (block middles); s: block size in crowns
    own, edge = vor(x, y, 11)
    lown, ledge = vor(x / P['lobe'], y / P['lobe'], 23)
    wc = np.minimum(1.0, s ** -1.5)                       # a crown's own level: averaged away in blocks of several crowns
    wl = np.minimum(1.0, (P['lobe'] / s))                 # a lobe's
    t = P['crown'] * wc * (own - 0.5) * 3.46 + P['lobes'] * wl * (lown - 0.5) * 3.46
    used = (P['crown'] * wc) ** 2 + (P['lobes'] * wl) ** 2
    fine = np.sqrt(np.maximum(sigma(s) ** 2 - used, 0.0))  # what is left: leaves and twigs, block by block
    bx, by = np.floor(x / s), np.floor(y / s)
    t = t + fine * (h2(bx, by, 37 + int(round(np.log2(s) * 8))) - 0.5) * 3.46
    v = 1.0 + t
    # the seams between crowns (and, fainter, between lobes): dark where a block is small enough to sit in one
    seam = np.clip(1.0 - edge / (P['seam'] + 0.6 * s), 0, 1) * np.clip(1.0 - s / 0.5, 0, 1)
    lseam = np.clip(1.0 - ledge / (P['seam'] / P['lobe'] * 0.6 + 0.6 * s / P['lobe']), 0, 1) * np.clip(1.0 - s / 0.15, 0, 1)
    v = v * (1.0 - P['seamDark'] * seam) * (1.0 - 0.5 * P['seamDark'] * lseam)
    q = P['step']
    return np.maximum(np.round(v / q) * q, 0.05)
P = dict(lobe=0.22, crown=0.12, lobes=0.2, seam=0.05, seamDark=0.75, step=0.12)
if __name__ == '__main__':
    real, out = sys.argv[1], sys.argv[2]
    im = Image.open(real).convert('RGB'); W, H = im.size
    a = (np.asarray(im).astype(float) / 255.0) ** 2.2
    mean = a.reshape(-1, 3).mean(0); crown = 110.0
    rows = []
    for b in [4, 14, 28, 55]:
        h2_, w2_ = H // b * b, W // b * b
        blk = a[:h2_, :w2_].reshape(h2_ // b, b, w2_ // b, b, 3).mean((1, 3))
        L = blk @ np.array([0.2126, 0.7152, 0.0722]); r = L / L.mean()
        yy, xx = np.mgrid[0:h2_ // b, 0:w2_ // b]
        s = b / crown
        v = tone((xx + 0.5) * s, (yy + 0.5) * s, s, P)
        print(f'block {b:3d} px ({s:.2f} crown): real std {r.std():.3f} dark {float((r < 0.6).mean()):.3f} | ours std {(v / v.mean()).std():.3f} dark {float((v / v.mean() < 0.6).mean()):.3f}')
        syn = v[..., None] * mean
        up = lambda z: Image.fromarray((np.clip(z, 0, 1) ** (1 / 2.2) * 255).astype('uint8')).resize((w2_, h2_), Image.NEAREST).crop((0, 0, 660, 420))
        rows.append((up(blk), up(syn)))
    sheet = Image.new('RGB', (660 * 2 + 6, 426 * 4), 'white')
    for k, (x, y) in enumerate(rows): sheet.paste(x, (0, k * 426)); sheet.paste(y, (666, k * 426))
    sheet.save(out)
