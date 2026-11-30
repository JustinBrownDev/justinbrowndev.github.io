"""Cut the baked island into a tile pyramid the browser streams progressively.

Input : tools/island/out/ (from bake-heightmap.py)
Output: assets/island/manifest.json
        assets/island/rivers.json   (river courses: [x, z, surface, half width] per point)
        assets/island/tiles/<level>/<tx>_<ty>.bin.gz   (gzip; the browser inflates it)

Level 0 is full resolution; each level up halves the resolution, until one
tile covers the whole map. Every tile is the same grid of cells
(`tileCells` x `tileCells`); a level-L tile spans tileCells * 2^L samples.

A tile file holds (tileCells + 3)^2 vertices: the tile's own
(tileCells + 1)^2 plus a one-vertex apron on every side, so the browser can
compute seamless normals. Vertex (i, j), i,j in -1..tileCells+1, sits at
sample (tx*tileCells + i, ty*tileCells + j) * 2^L.
    uint16 LE  height   (metres = minHeight + v/65535 * (maxHeight - minHeight))
    uint16 LE  water    (surface, same scale; 0 = no water)
    uint8      biomeA   (index into manifest.biomes; 255 = sea)
    uint8      biomeB   (second biome)
    uint8      biomeC   (third biome)
    uint8      weightB  (v / 255)
    uint8      weightC  (v / 255; biomeA gets the rest)
    uint8      moisture (v / 255: ground wetness, for what grows)
    uint8      soil     (depth over the bedrock: v * manifest.soilMetersPerStep m)
Each block is a full (tileCells + 3)^2 array, in that order.
Level-0 tiles then list the bedrock outcrops standing in them (centre inside
the tile): uint32 count n, then arrays of n, in this order:
    uint16 x, z   (position in the tile: v / 65535 * tile span, metres)
    uint16 cy     (centre height, same scale as height)
    uint8  r      (radius, v * 0.25 m)
    uint8  sx, sy, sz (axis scales, v / 100)
    uint8  yaw    (v / 256 * 2 pi)
    uint8  shape
Coarser levels are filtered, not point-sampled: each level is the one below
blurred [1 2 1] and halved, for heights, water and every biome's weight, so
distant tiles show smooth coasts, rivers and biome edges too.
Tiles that are entirely deep sea are skipped below the top level; the
manifest lists every tile that exists.

Usage: python tools/island/build-tiles.py
"""
import gzip, hashlib, json, os, shutil
import numpy as np
from scipy import ndimage as nd
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, 'assets', 'island')
TILE_CELLS = 64
SKIP_BELOW = -2.0  # a tile whose every vertex is below this (metres) is open sea
UNDER_BANK = 2  # vertices
WATER_FRACTION = 0.05  # coarse vertex carries water if this much of its area is wet; the
                       # surface then reaches past the shore and the terrain cuts the edge


def halve(a):
    """[1 2 1] blur, then keep every other sample (vertex k of the next level = vertex 2k)."""
    a = nd.correlate1d(a, [0.25, 0.5, 0.25], axis=0, mode='nearest')
    a = nd.correlate1d(a, [0.25, 0.5, 0.25], axis=1, mode='nearest')
    return a[::2, ::2]


def top3(weights):
    """weights: list of 2D arrays (one per biome) -> (idx[3], w[3]) normalised."""
    w = np.stack(weights)
    order = np.argsort(-w, axis=0)[:3]
    tw = np.take_along_axis(w, order, 0)
    tw = tw / np.maximum(tw.sum(0), 1e-6)
    return order.astype(np.uint8), tw


def outcrop_block(oc, okey, tx, ty, span, q):
    """The outcrops whose centre lies in level-0 tile (tx, ty), packed."""
    k = (ty << 20) + tx
    a, b = np.searchsorted(okey, k), np.searchsorted(okey, k, side='right')
    o = {n: v[a:b] for n, v in oc.items()}
    u16 = lambda v: np.clip(np.round(v), 0, 65535).astype('<u2').tobytes()
    u8 = lambda v: np.clip(np.round(v), 0, 255).astype(np.uint8).tobytes()
    return (np.uint32(b - a).astype('<u4').tobytes()
            + u16((o['x'] - tx * span) / span * 65535) + u16((o['z'] - ty * span) / span * 65535)
            + q(o['cy']).astype('<u2').tobytes()
            + u8(o['r'] * 4) + u8(o['sx'] * 100) + u8(o['sy'] * 100) + u8(o['sz'] * 100)
            + u8(o['yaw'] / (2 * np.pi) * 256 % 256) + u8(o['shape']))


def main():
    src = os.path.join(HERE, 'out')
    meta = json.load(open(os.path.join(src, 'island.meta.json')))
    load = lambda n, t: np.asarray(Image.open(os.path.join(src, n))).astype(t)
    lo, hi = meta['minHeight'], meta['maxHeight']
    hq, wq = load('height.png', np.uint16), load('water.png', np.uint16)
    ba, bb, bc = load('biomeA.png', np.uint8), load('biomeB.png', np.uint8), load('biomeC.png', np.uint8)
    wb, wc = load('weightB.png', np.uint8), load('weightC.png', np.uint8)
    mo = load('moisture.png', np.uint8)
    so = load('soil.png', np.uint8)
    oc = dict(np.load(os.path.join(src, 'outcrops.npz')))
    span0 = TILE_CELLS * meta['metersPerSample']
    okey = (np.floor(oc['z'] / span0).astype(np.int64) << 20) + np.floor(oc['x'] / span0).astype(np.int64)
    oorder = np.argsort(okey, kind='stable')
    okey = okey[oorder]
    oc = {k: v[oorder] for k, v in oc.items()}
    H, W = hq.shape
    nb = len(meta['biomes'])
    sea_b = meta['biomeSea']
    q = lambda a: np.clip(np.round((a - lo) / (hi - lo) * 65535), 0, 65535).astype(np.uint16)

    levels = 0
    while TILE_CELLS * 2 ** levels < max(W, H):
        levels += 1

    # Per-level vertex grids: level L vertex (i, j) = full-res sample (i, j) * 2^L.
    grids = [(hq, wq, ba, bb, bc, wb, wc, mo, so)]
    moist, soil = mo.astype(np.float32), so.astype(np.float32)
    height = lo + hq.astype(np.float32) / 65535 * (hi - lo)
    has = (wq > 0).astype(np.float32)
    surf = (lo + wq.astype(np.float32) / 65535 * (hi - lo)) * has
    sea = (ba == sea_b).astype(np.float32)
    fb, fc = wb / 255.0, wc / 255.0
    fa = 1 - fb - fc
    bw = [((ba == i) * fa + (bb == i) * fb + (bc == i) * fc).astype(np.float32) for i in range(nb)]
    for L in range(1, levels + 1):
        height, has, surf, sea, moist, soil = halve(height), halve(has), halve(surf), halve(sea), halve(moist), halve(soil)
        bw = [halve(w) for w in bw]
        idx, tw = top3(bw)
        wet = has > WATER_FRACTION
        level_h = height
        surf_l = np.where(wet, surf / np.maximum(has, 1e-6), 0)
        # As in the bake: water reaches a little under the banks (only where the
        # ground hides it), so the terrain, not the grid, draws the shoreline.
        if wet.any():
            dd, (wy, wx) = nd.distance_transform_edt(~wet, return_indices=True)
            ext = surf_l[wy, wx]
            hidden = (dd > 0) & (dd <= UNDER_BANK) & (level_h >= ext) & (sea < 0.5)
            surf_l = np.where(hidden, ext, surf_l); wet = wet | hidden
        s_ = sea > 0.5
        a = np.where(s_, sea_b, idx[0]).astype(np.uint8)
        tw[1:, s_] = 0
        grids.append((q(height), np.where(wet, np.maximum(q(surf_l), 1), 0).astype(np.uint16),
                      a, idx[1], idx[2], np.round(tw[1] * 255).astype(np.uint8), np.round(tw[2] * 255).astype(np.uint8),
                      np.round(moist).astype(np.uint8), np.round(soil).astype(np.uint8)))
    skip_q = (SKIP_BELOW - lo) / (hi - lo) * 65535

    if os.path.isdir(os.path.join(OUT, 'tiles')):
        shutil.rmtree(os.path.join(OUT, 'tiles'))
    tiles = {}
    total = 0
    digest = hashlib.sha1()
    for L in range(levels + 1):
        g = grids[L]
        gh, gw = g[0].shape
        nx, ny = -(-(gw - 1) // TILE_CELLS) or 1, -(-(gh - 1) // TILE_CELLS) or 1
        os.makedirs(os.path.join(OUT, 'tiles', str(L)), exist_ok=True)
        have = []
        for ty in range(ny):
            for tx in range(nx):
                idx = np.arange(-1, TILE_CELLS + 2)
                ix = np.ix_(np.clip(ty * TILE_CELLS + idx, 0, gh - 1), np.clip(tx * TILE_CELLS + idx, 0, gw - 1))
                h = g[0][ix]
                if L < levels and h.max() < skip_q:
                    continue
                raw = h.astype('<u2').tobytes() + g[1][ix].astype('<u2').tobytes() +                     b''.join(a[ix].tobytes() for a in g[2:])
                if L == 0:
                    raw += outcrop_block(oc, okey, tx, ty, span0, q)
                data = gzip.compress(raw, 9, mtime=0)
                with open(os.path.join(OUT, 'tiles', str(L), f'{tx}_{ty}.bin.gz'), 'wb') as f:
                    f.write(data)
                total += len(data)
                digest.update(data)
                have.append(f'{tx}_{ty}')
        tiles[L] = have
        print(f'level {L}: {2 ** L * meta["metersPerSample"]:>5} m/cell, {len(have)} tiles')

    manifest = {
        'version': 7,
        'build': digest.hexdigest()[:12],  # tiles are fetched with ?b=<build>, so a rebuild never mixes with cached tiles
        'metersPerSample': meta['metersPerSample'],
        'samples': [W, H],
        'tileCells': TILE_CELLS,
        'levels': levels + 1,
        'minHeight': lo, 'maxHeight': hi,
        'biomes': meta['biomes'],
        'biomeSea': meta['biomeSea'],
        'lakes': meta['lakes'],
        'spawn': meta.get('spawn'),
        'soilMetersPerStep': meta['soilMetersPerStep'],
        'geology': meta['geology'],
        'windFromDegrees': meta['windFromDegrees'],
        'tiles': tiles,
    }
    shutil.copy(os.path.join(src, 'rivers.json'), os.path.join(OUT, 'rivers.json'))
    json.dump(manifest, open(os.path.join(OUT, 'manifest.json'), 'w'), separators=(',', ':'))
    print(f'{sum(len(t) for t in tiles.values())} tiles, {total / 1e6:.1f} MB -> {os.path.relpath(OUT, ROOT)}')


if __name__ == '__main__':
    main()
