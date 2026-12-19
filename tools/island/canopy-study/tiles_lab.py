# Pixel tiling lab: the ground as pixel art from what lives there. For each place the baked fields say what grows
# (tree / shrub / ground layer: kind, cover, height), the ground (biome, soil depth) and how wet it is; the picture
# is made of small pixel tiles and sprites chosen by those, seen from above at 1 m a pixel.
#
# Written so a fragment shader can do the same per pixel: every choice is a hash of a lattice cell (no state, no
# order of drawing but "the tallest thing that covers this pixel wins"):
#   ground:  4 px tiles, class from biome / soil / wetness / tree cover, one of 4 variants by the tile's hash
#   ground layer (grass, fern, ...): a motif per kind, in each tile as many of its pixels lit as the cover says
#            (each tile pixel has a rank in the motif: cover c lights ranks < c: density as dither, in the kind's marks)
#   shrubs:  2..4 px blobs on a 3 m jittered lattice, there as often as the cover says
#   trees:   a top-down sprite per kind (crown outline, lit side, shaded side, rim) on the 8 m jittered lattice of
#            forest.js, there as often as the cover says, its size from the stand height; kinds mix as in forest.js
# usage: tiles_lab.py out_prefix [x0 y0]   (window origin in 15 m cells of the loaded block)
import sys, os, numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fields
out = sys.argv[1]; X0, Y0 = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (168, 264)
man, F = fields.load(31, 53, 8, 8)
T = man['ecology']['types']; BIO = man['biomes']
CW, CH, M = 80, 54, 15                      # window in cells; metres a cell; picture at 1 m a pixel
W, H = CW * M, CH * M
win = {k: v[Y0:Y0 + CH + 1, X0:X0 + CW + 1] for k, v in F.items()}
yy, xx = np.mgrid[0:H, 0:W]
def near(a): return a[yy // M, xx // M]
def lin(a):
    a = a.astype(np.float32); fx, fy = (xx % M) / M, (yy % M) / M; i, j = xx // M, yy // M
    return (a[j, i] * (1 - fx) + a[j, i + 1] * fx) * (1 - fy) + (a[j + 1, i] * (1 - fx) + a[j + 1, i + 1] * fx) * fy
def h32(ix, iy, salt):
    ix = np.asarray(ix).astype(np.int64); iy = np.asarray(iy).astype(np.int64)
    h = ((ix * 0x9E3779B1) ^ (iy * 0x85EBCA77) ^ (salt * 0xC2B2AE3D)) & 0xffffffff
    h ^= h >> 15; h = (h * 0x2C1B3C6D) & 0xffffffff; h ^= h >> 12; h = (h * 0x297A2D39) & 0xffffffff; h ^= h >> 15
    return h / 4294967296.0
rgb = lambda hx: np.array([int(hx[k:k + 2], 16) for k in (0, 2, 4)], np.float32)
TONES = np.array([0.5, 0.72, 1.0, 1.28])       # the palette: every colour in four steps
def tone(col, t): return np.clip(col[None] * TONES[t][:, None] if np.ndim(t) else col * TONES[t], 0, 255)

# ---------- ground ----------
height = lin(win['height']); moist = lin(win['moisture']) / 255; soil = lin(win['soil']) * man['soilMetersPerStep']
tcov = lin(win['treeCover']) / 255; gcov = lin(win['groundCover']) / 255; scov = lin(win['shrubCover']) / 255
water = (near(win['water']) > height) | (height < 0.0)
bio = near(win['biomeA'])
GROUND = {'water': '2c6a9a', 'sand': 'd8c79a', 'rock': '7b6f63', 'mud': '4a3c2c', 'earth': '8a7350', 'litter': '5a4630'}
tx, ty = xx // 4, yy // 4                     # 4 px ground tiles; a class per tile (from its middle), a variant by hash
mid = (np.minimum(ty * 4 + 2, H - 1), np.minimum(tx * 4 + 2, W - 1))
sand = np.isin(bio[mid], [BIO.index('sand'), BIO.index('sandgrass')])
cls = np.where(water[mid], 0, np.where(sand, 1, np.where(soil[mid] < 0.12, 2, np.where(moist[mid] > 0.6, 3, np.where(tcov[mid] > 0.45, 5, 4)))))
names = list(GROUND)
var = (h32(tx, ty, 5) * 4).astype(int)
px, py = xx % 4, yy % 4
# each class's tile: a few darker and lighter pixels in its own manner (4 variants: where they fall)
r = h32(px + 7 * var, py + 13 * var, 20 + 0)   # (the same for every tile of a variant: a tile, not noise)
r2 = h32(px + 3 * var, py + 5 * var, 31)
t = np.full((H, W), 2)
t = np.where((cls == 0) & ((py + var) % 4 == 0) & (r < 0.5), 3, t)                       # water: short light dashes
t = np.where((cls == 1) & (r < 0.18), 1, np.where((cls == 1) & (r2 < 0.12), 3, t))        # sand: specks
t = np.where((cls == 2) & ((px == var) | (py == (var + 2) % 4)) & (r < 0.7), 1, np.where((cls == 2) & (r2 < 0.2), 3, t))  # rock: cracks, faces
t = np.where((cls == 3) & (r < 0.3), 0, np.where((cls == 3) & (r2 < 0.1), 3, t))          # mud: dark, a glint of water
t = np.where((cls == 4) & (r < 0.2), 1, np.where((cls == 4) & (r2 < 0.1), 3, t))          # earth
t = np.where((cls == 5) & (r < 0.35), 1, np.where((cls == 5) & (r2 < 0.15), 0, t))        # litter under trees
gcol = np.stack([rgb(GROUND[n]) for n in names])[cls]
wet = np.clip(moist * 1.2, 0, 1)[..., None]
img = gcol * (1 - 0.35 * wet * (cls >= 2)[..., None]) * TONES[t][..., None]              # wet ground is darker

# ---------- ground layer: the kind's marks, as many pixels of each tile as the cover says ----------
gk = near(win['groundType'])
MARK = {'grass': 0, 'herb': 1, 'fern': 2, 'reed': 3, 'moss': 4, 'lichen': 5}
gx, gy = xx // 6, yy // 6; qx, qy = xx % 6, yy % 6; gv = (h32(gx, gy, 41) * 4).astype(int)
rank = h32(qx + 11 * gv, qy + 17 * gv, 43)            # a pixel's rank in its tile (per variant)
for name, mk in MARK.items():
    k = next(i for i, tp in enumerate(T) if tp['name'] == name); col = rgb(T[k]['color'])
    here = (gk == k) & ~water
    if mk == 0: shape = (qx + gv) % 3 == 0                                   # grass: upright strokes
    elif mk == 1: shape = ((qx + qy + gv) % 3 == 0)                           # herb: diagonal dabs
    elif mk == 2: shape = (np.abs(qx - 2.5) + (qy + gv) % 3 < 2.6)            # fern: chevrons
    elif mk == 3: shape = (qx + 2 * gv) % 2 == 0                              # reed: dense upright lines
    elif mk == 4: shape = np.ones_like(here)                                  # moss: a full cushion
    else: shape = h32(qx + gv, qy, 47) < 0.5                                  # lichen: specks
    on = here & (rank < gcov * (1.6 if mk in (0, 1, 3, 5) else 1.0)) & shape
    tn = np.where(rank < 0.25 * gcov, 3, np.where((qy + gv) % 3 == 2, 1, 2))
    img = np.where(on[..., None], col[None, None] * TONES[tn][..., None] * (1 + 0.25 * (moist[..., None] - 0.3)), img)

# ---------- shrubs and trees: sprites ----------
SUN = np.array([-0.58, 0.58]); SUN /= np.linalg.norm(SUN)        # toward the sun, on the map (x east, y south)
SHAPE = {'laurel': (0.5, 'dome'), 'heath': (0.55, 'clump'), 'pine': (0.36, 'star'), 'thermophile': (0.9, 'flat'), 'palm': (0.55, 'fronds'),
         'willow': (0.7, 'weep'), 'mangrove': (0.95, 'clump')}
MATES = {'laurel': ['heath', 'thermophile'], 'heath': ['laurel', 'pine'], 'pine': ['heath', 'thermophile'], 'thermophile': ['palm', 'heath'],
         'palm': ['thermophile', 'willow'], 'willow': ['laurel', 'palm'], 'mangrove': []}
TALL = {'laurel': 15, 'heath': 6, 'pine': 23, 'thermophile': 8, 'palm': 14, 'willow': 12, 'mangrove': 7}
def sprite(kind, R, seed):
    """top-down crown of radius R px: (mask, tone 0..3) on a (2R+3)^2 grid"""
    n = int(np.ceil(R)) + 1; y, x = np.mgrid[-n:n + 1, -n:n + 1].astype(np.float32)
    d = np.hypot(x, y); a = np.arctan2(y, x); form = SHAPE[kind][1]
    lobes = 5 + int(seed * 4); ph = seed * 6.283
    if form == 'dome': edge = R * (0.82 + 0.18 * np.cos(lobes * a + ph) + 0.08 * np.cos((lobes + 3) * a - 2 * ph))
    elif form == 'star': edge = R * (0.55 + 0.45 * np.abs(np.cos((3 + int(seed * 2)) * a + ph)))
    elif form == 'fronds': edge = np.where(np.abs(np.sin(3.5 * a + ph)) > 0.62, R * 1.05, R * 0.3)
    elif form == 'flat': edge = R * (0.7 + 0.3 * np.cos(3 * a + ph)) * (1 + 0.25 * np.cos(a - ph))
    elif form == 'weep': edge = R * (0.9 + 0.1 * np.cos(9 * a + ph))
    else: edge = R * (0.6 + 0.4 * np.abs(np.cos(2 * a + ph)) + 0.2 * np.cos(5 * a - ph))
    mask = d <= np.maximum(edge, 0.6)
    lit = (x * SUN[0] + y * SUN[1]) / max(R, 1)                      # toward the sun: + (the crown is a dome: its sun side is lit)
    tn = np.where(lit > 0.25, 3, np.where(lit > -0.3, 2, 1))
    tn = np.where(d > edge - 1.0, np.minimum(tn, 1 if R > 2.5 else 2), tn)          # the rim: a tone down (the seam between crowns)
    if form == 'star': tn = np.where(d < 1.0, 3, np.where((d.astype(int) % 2 == 1), np.minimum(tn, 1), tn))   # pine: tiers as rings, the leader a light point
    if form == 'fronds': tn = np.where(d < 1.2, 0, tn)                               # palm: the dark heart
    if form == 'weep': tn = np.where((np.floor(a * 9 / 6.283 * 2 + seed * 7) % 2 == 0) & (d > 0.45 * R), np.minimum(tn, 1), tn)   # willow: streaks
    return mask, tn
order = []
def lattice(sp, salt, cover, typ, hgt, layer):
    nx, ny = W // sp + 2, H // sp + 2
    cj, ci = np.mgrid[-1:ny, -1:nx]
    x = (ci + 0.1 + 0.8 * h32(ci + X0 * M // sp, cj + Y0 * M // sp, salt)) * sp; y = (cj + 0.1 + 0.8 * h32(ci + X0 * M // sp, cj + Y0 * M // sp, salt + 1)) * sp
    for xi, yi, a, b in zip(x.ravel(), y.ravel(), ci.ravel(), cj.ravel()):
        if not (0 <= xi < W and 0 <= yi < H): continue
        gi, gj = a + X0 * M // sp, b + Y0 * M // sp
        c = cover[int(yi), int(xi)]
        if water[int(yi), int(xi)] or h32(gi, gj, salt + 3) >= c: continue
        # the kind: from the bake up to 40 m off (kinds mix across a boundary), a fifth of the trees a companion
        ox, oy = (h32(gi, gj, salt + 50) - 0.5) * 80, (h32(gi, gj, salt + 51) - 0.5) * 80
        k = typ[int(np.clip(yi + oy, 0, H - 1)) // M, int(np.clip(xi + ox, 0, W - 1)) // M]
        if k == 255: k = typ[int(yi) // M, int(xi) // M]
        if k == 255: continue
        name = T[k]['name']; hm = hgt[int(yi), int(xi)] * (1 + 0.35 * (h32(gi, gj, salt + 4) - 0.5))
        if layer == 'tree' and h32(gi, gj, salt + 52) < 0.2 and MATES.get(name):
            m = MATES[name][0 if h32(gi, gj, salt + 53) < 0.66 else 1]; hm *= (TALL[m] / TALL[name]) ** 0.43; name = m
        order.append((hm, xi, yi, name, h32(gi, gj, salt + 6), layer))
thgt = lin(win['treeHeight']) * 0.25; shgt = lin(win['shrubHeight']) * 0.25
lattice(3, 900, scov, win['shrubType'], shgt, 'shrub')
lattice(8, 100, tcov, win['treeType'], thgt, 'tree')
order.sort(key=lambda o: o[0])                                         # the tallest on top
shadow = np.zeros((H, W), np.float32)
COL = {tp['name']: rgb(tp['color']) for tp in T}
count = {}
for hm, xi, yi, name, seed, layer in order:
    if hm < 0.5: continue
    R = max(0.5 * SHAPE[name][0] * hm, 1.5) if layer == 'tree' else float(np.clip(0.5 * hm, 1.0, 2.2))
    kind = name if layer == 'tree' else 'heath'
    mask, tn = sprite(kind, R, seed); n = mask.shape[0] // 2
    x0, y0 = int(round(xi)) - n, int(round(yi)) - n
    xs, ys = max(x0, 0), max(y0, 0); xe, ye = min(x0 + 2 * n + 1, W), min(y0 + 2 * n + 1, H)
    if xe <= xs or ye <= ys: continue
    m = mask[ys - y0:ye - y0, xs - x0:xe - x0]; t = tn[ys - y0:ye - y0, xs - x0:xe - x0]
    # its shadow on what is below: away from the sun, as far as it is tall (sun 35 degrees up: 1.4 x its height; shown shorter)
    sx, sy = int(round(-SUN[0] * 0.5 * hm)), int(round(-SUN[1] * 0.5 * hm))
    a0, b0 = max(ys + sy, 0), max(xs + sx, 0); a1, b1 = min(ye + sy, H), min(xe + sx, W)
    if a1 > a0 and b1 > b0: shadow[a0:a1, b0:b1] = np.maximum(shadow[a0:a1, b0:b1], m[a0 - ys - sy:a1 - ys - sy, b0 - xs - sx:b1 - xs - sx])
    col = COL[name] * (0.88 + 0.24 * seed)
    region = img[ys:ye, xs:xe]; sh = shadow[ys:ye, xs:xe]
    region[m] = (col[None] * TONES[t][..., None])[m]; sh[m] = 0
    count[name] = count.get(name, 0) + 1
img = img * (1 - 0.38 * shadow[..., None])
print('drawn', count)
res = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
res.save(out + '-1m.png')
for name, (cx, cy) in {'a': (W // 4, H // 3), 'b': (W * 3 // 5, H * 2 // 3)}.items():
    res.crop((cx - 150, cy - 100, cx + 150, cy + 100)).resize((1200, 800), Image.NEAREST).save(f'{out}-zoom-{name}.png')
# the fields the picture was made from, for reading it against
def show(a, lo=0, hi=1): return Image.fromarray((np.clip((a - lo) / (hi - lo), 0, 1) * 255).astype(np.uint8)).resize((W // 3, H // 3))
tk = near(win['treeType']); kc = np.zeros((H, W, 3), np.uint8)
for i, tp in enumerate(T):
    kc[tk == i] = rgb(tp['color'])
sheet = Image.new('RGB', (W // 3 * 4 + 18, H // 3), 'white')
for k, im in enumerate([Image.fromarray(kc).resize((W // 3, H // 3)), show(tcov), show(moist), show(soil, 0, 3)]): sheet.paste(im.convert('RGB'), (k * (W // 3 + 6), 0))
sheet.save(out + '-fields.png')
