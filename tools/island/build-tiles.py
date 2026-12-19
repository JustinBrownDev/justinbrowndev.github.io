"""Package the baked island for the browser.

Input : tools/island/out/ (from bake-heightmap.py and bake-volume.py)
Output: assets/island/manifest.json
        assets/island/ground.bin.gz  (the island's surface and water: one
                                      set of meshes, see bake-volume.py)
        assets/island/rivers.json    (river courses: [x, z, surface, half width] per point)
        assets/island/tiles/<tx>_<ty>.bin.gz  (what lies on the ground, for
                                      what grows: loaded near the player)

The ground is drawn from ground.bin alone. The tiles carry the 2D maps at
full resolution, (tileCells + 3)^2 samples each: the tile's own
(tileCells + 1)^2 plus a one-sample apron on every side. Sample (i, j),
i,j in -1..tileCells+1, sits at sample (tx*tileCells + i, ty*tileCells + j).
    uint16 LE  height   (of the 2D landscape, under any rock the volume
                         stands above it: metres = minHeight + v/65535 * (maxHeight - minHeight))
    uint16 LE  water    (surface, same scale; 0 = no water)
    uint8      biomeA   (index into manifest.biomes; 255 = sea)
    uint8      biomeB   (second biome)
    uint8      biomeC   (third biome)
    uint8      weightB  (v / 255)
    uint8      weightC  (v / 255; biomeA gets the rest)
    uint8      moisture (v / 255: ground wetness, for what grows)
    uint8      soil     (depth over the bedrock: v * manifest.soilMetersPerStep m)
  then, when the ecology has been baked (out/ecology/ecology.npz, bake-ecology.py),
  per plant layer (tree, shrub, ground):
    uint8      <layer>Type    (dominant plant type: index into manifest.ecology.types; 255 = none)
    uint8      <layer>Cover   (share of the ground the layer covers: v / 255)
    uint8      <layer>Height  (stand height: v * manifest.ecology.heightMetersPerStep m)
Each block is a full (tileCells + 3)^2 array, in that order; the uint8 blocks
are named, in order, by manifest.channels. Tiles that are entirely deep sea
are skipped; the manifest lists every tile that exists.

Plus, when the ecology is baked, two island-wide images for the ground's
colour from afar (the plants seen from above), at manifest.ecology.texture.metersPerPixel
(pixel (i, j) centred on world (i, j) * metersPerPixel):
        assets/island/eco-color.png  RGB: the colour of the plants seen from above
                                     (trees over shrubs over the ground layer, by cover; sRGB)
        assets/island/eco-cover.png  RGBA: R = share of the ground the plants hide,
                                     G = tree cover, B = stand height / 32 m
        assets/island/eco-trees.png  RGBA: RGB = the colour of the tree layer alone (its types
                                     by cover; sRGB), A = the dominant tree type (index into
                                     manifest.ecology.types, 255 none): for crowns drawn far off
        assets/island/eco-shrubs.png RGBA: R = shrub cover, G = shrub height / shrubHeightMeters,
                                     B = the dominant shrub type (255 none): shrubs drawn near
        assets/island/eco-ground.png RGBA: the same for the ground layer (R cover, G height /
                                     groundHeightMeters, B the dominant type): its plants drawn near,
                                     and the ground's colour by layer (build-ground-layer.py makes
                                     the same image from tiles that are already built)

Usage: python tools/island/build-tiles.py [--src DIR]   (DIR: another bake folder, e.g. one
       bake-heightmap.py/bake-volume.py wrote with --out, to view an experiment)
"""
import gzip, hashlib, json, os, shutil, struct
import numpy as np
from PIL import Image
from scipy import ndimage as nd

import surface

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, 'assets', 'island')
TILE_CELLS = 64
SKIP_BELOW = -2.0  # a tile whose every sample is below this (metres) is open sea
ECO_HEIGHT_STEP = 0.25  # metres per step of the <layer>Height channels (bake-ecology.py's encoding)
ECO_TEXTURE_METERS = 30  # resolution of the island-wide plant images
SEA_DEPTH_METERS = 60  # resolution of the sea floor's depth image (sea-depth.png)


def package_light(src, ground_bytes):
    """The 3D surface's plants and light (surface.py) for the browser, or None:
    surface.bin.gz: 'ISE1', uint32 bytes of ground.bin's ground meshes, uint32 ground mesh count,
      per ground mesh (uint32 index in ground.bin, uint32 vertex count), then
      per vertex in that order uint8 x4: plants (share of the ground they hide),
      tree cover, sky (share of the sky's light reaching it), sun (in the sun or
      in terrain shadow); all v / 255.
    eco-light.png: RGBA on the plant images' grid: R sky, G sun (for plants)."""
    sp, lp = os.path.join(src, 'ecology', 'surface.bin'), os.path.join(src, 'ecology', 'light.npz')
    if not (os.path.exists(sp) and os.path.exists(lp)):
        print('no surface light (run bake-ecology.py): the ground is lit without baked light')
        return None
    data = open(sp, 'rb').read()
    magic, size, count = struct.unpack_from('<4sII', data, 0)
    if magic != b'ISE1' or size != ground_bytes:
        print('warning: surface.bin is for another ground.bin (re-run bake-ecology.py): not packaged')
        return None
    with open(os.path.join(OUT, 'surface.bin.gz'), 'wb') as fh:
        fh.write(gzip.compress(data, 9, mtime=0))
    z = np.load(lp)
    sky, sun = z['sky'], z['sun']
    Image.fromarray(np.dstack([sky, sun, np.zeros_like(sky), np.full_like(sky, 255)])).save(os.path.join(OUT, 'eco-light.png'), optimize=True)
    return {'surface': 'surface.bin.gz', 'texture': 'eco-light.png', 'metersPerPixel': float(z['cellMeters']),
            'size': [sky.shape[1], sky.shape[0]], 'sunDirection': [float(v) for v in z['sunDir']],
            'sunAzimuth': float(z['sunAzimuth']), 'sunElevation': float(z['sunElevation'])}


def eco_textures(src, meta):
    """The island-wide plant images (see the module doc), or None."""
    path = os.path.join(src, 'ecology', 'ecology.npz')
    if not os.path.exists(path):
        return None
    try:
        z = np.load(path)
        cfg = json.load(open(os.path.join(HERE, 'ecology.json')))
        types = [str(t) for t in z['types']]
        cell = float(z['cellMeters'])
        f = max(1, int(round(ECO_TEXTURE_METERS / cell)))
        pal = np.array([[int(c[i:i + 2], 16) for i in (0, 2, 4)] for c in
                        ([str(c) for c in z['colors']] if 'colors' in z.files
                         else [next(p['color'] for p in cfg['pfts'] if p['name'] == t) for t in types])], np.float32)
        pal = (pal / 255) ** 2.2   # mix in linear light
        layer_of = {p['name']: p['layer'] for p in cfg['pfts']}
        shape = z['tree_cover'][::f, ::f].shape
        col = np.zeros(shape + (3,), np.float32)
        seen = np.zeros(shape, np.float32)       # share of the ground hidden by plants so far
        tree_col = None
        for L in ('tree', 'shrub', 'ground'):    # from the top down
            lc = np.zeros(shape, np.float32)
            lcol = np.zeros(shape + (3,), np.float32)
            for k, t in enumerate(types):
                if layer_of.get(t) != L:
                    continue
                c = z['cover_' + t][::f, ::f].astype(np.float32) / 255
                lc += c
                lcol += c[..., None] * pal[k]
            lcol /= np.maximum(lc, 1e-6)[..., None]
            if L == 'tree':
                tree_col = lcol.copy()
            lc = np.minimum(lc, 1)
            vis = (1 - seen) * lc
            col += vis[..., None] * lcol
            seen += vis
        col /= np.maximum(seen, 1e-6)[..., None]
        rgb = np.clip(np.round(col ** (1 / 2.2) * 255), 0, 255).astype(np.uint8)
        # where nothing grows, carry the nearest plant colour (so filtering never blends in black)
        empty = seen < 1e-3
        if empty.any() and (~empty).any():
            iy, ix = nd.distance_transform_edt(empty, return_distances=False, return_indices=True)
            rgb = rgb[iy, ix]
        tc = z['tree_cover'][::f, ::f].astype(np.float32) / 255
        th = z['tree_height'][::f, ::f].astype(np.float32) * ECO_HEIGHT_STEP
        cov = np.dstack([seen, tc, np.clip(th / 32, 0, 1), np.ones(shape, np.float32)])
        # the tree layer alone, and its dominant type (crowns drawn far off)
        trgb = np.clip(np.round(tree_col ** (1 / 2.2) * 255), 0, 255).astype(np.uint8)
        tdom = z['tree_dominant'][::f, ::f].astype(np.uint8)
        noTree = tc <= 0
        if noTree.any() and (~noTree).any():
            iy, ix = nd.distance_transform_edt(noTree, return_distances=False, return_indices=True)
            trgb = trgb[iy, ix]
        tdom = np.where(noTree, 255, tdom).astype(np.uint8)
        Image.fromarray(np.dstack([trgb, tdom])).save(os.path.join(OUT, 'eco-trees.png'), optimize=True)
        # the shrub layer: cover, height, dominant type (shrubs drawn near: home/forest.js)
        sc = z['shrub_cover'][::f, ::f]
        sh = np.clip(np.round(z['shrub_height'][::f, ::f].astype(np.float32) * ECO_HEIGHT_STEP / 8 * 255), 0, 255).astype(np.uint8)
        sdom = np.where(sc > 0, z['shrub_dominant'][::f, ::f], 255).astype(np.uint8)
        Image.fromarray(np.dstack([sc, sh, sdom, np.full(sc.shape, 255, np.uint8)])).save(os.path.join(OUT, 'eco-shrubs.png'), optimize=True)
        gc = z['ground_cover'][::f, ::f]
        gh = np.clip(np.round(z['ground_height'][::f, ::f].astype(np.float32) * ECO_HEIGHT_STEP / 8 * 255), 0, 255).astype(np.uint8)
        gdom = np.where(gc > 0, z['ground_dominant'][::f, ::f], 255).astype(np.uint8)
        Image.fromarray(np.dstack([gc, gh, gdom, np.full(gc.shape, 255, np.uint8)])).save(os.path.join(OUT, 'eco-ground.png'), optimize=True)
        Image.fromarray(rgb).save(os.path.join(OUT, 'eco-color.png'), optimize=True)
        Image.fromarray(np.clip(np.round(cov * 255), 0, 255).astype(np.uint8)).save(os.path.join(OUT, 'eco-cover.png'), optimize=True)
        return {'color': 'eco-color.png', 'cover': 'eco-cover.png', 'trees': 'eco-trees.png', 'shrubs': 'eco-shrubs.png',
                'ground': 'eco-ground.png', 'groundHeightMeters': 8, 'shrubHeightMeters': 8, 'metersPerPixel': cell * f, 'size': [shape[1], shape[0]],
                'heightMeters': 32}
    except Exception as e:
        print(f'warning: ecology images not built ({e})')
        return None


def load_ecology(src, shape):
    """The ecology's per-layer channels on the landform grid, or None (not baked,
    or unreadable). A coarser ecology grid (bake-ecology.py --cell) is brought up
    to full resolution: types nearest, cover and height linear."""
    path = os.path.join(src, 'ecology', 'ecology.npz')
    if not os.path.exists(path):
        print('no ecology (run bake-ecology.py): tiles without plant channels')
        return None
    try:
        z = np.load(path)
        layers = [str(l) for l in z['layers']]
        cfg = json.load(open(os.path.join(HERE, 'ecology.json')))
        about = {p['name']: p for p in cfg['pfts']}
        types = [str(t) for t in z['types']]
        colors = ([str(c) for c in z['colors']] if 'colors' in z.files
                  else [about[t]['color'] if t in about else '808080' for t in types])
        H, W = shape
        chans, names = [], []
        for L in layers:
            for kind in ('dominant', 'cover', 'height'):
                a = z[f'{L}_{kind}']
                if a.shape != shape:
                    f = H / a.shape[0]
                    if kind == 'dominant':
                        iy = np.minimum((np.arange(H) / f).astype(int), a.shape[0] - 1)
                        ix = np.minimum((np.arange(W) / f).astype(int), a.shape[1] - 1)
                        a = a[np.ix_(iy, ix)]
                    else:
                        a = np.clip(np.round(nd.zoom(a.astype(np.float32), f, order=1)), 0, 255).astype(np.uint8)
                        a = np.pad(a, ((0, max(0, H - a.shape[0])), (0, max(0, W - a.shape[1]))), mode='edge')[:H, :W]
                chans.append(a.astype(np.uint8))
                names.append(L + {'dominant': 'Type', 'cover': 'Cover', 'height': 'Height'}[kind])
        if os.path.getmtime(path) < os.path.getmtime(os.path.join(src, 'volume.npz')):
            print('warning: the ecology is older than the landform (re-run bake-ecology.py)')
        info = {'layers': layers, 'heightMetersPerStep': ECO_HEIGHT_STEP, 'cellMeters': float(z['cellMeters']),
                'types': [{'name': t, 'layer': about[t]['layer'] if t in about else None, 'color': c}
                          for t, c in zip(types, colors)]}
        return chans, names, info
    except Exception as e:  # never break the landform pipeline over the ecology
        print(f'warning: ecology not packaged ({e})')
        return None


def main():
    import procutil
    procutil.background()   # below-normal priority, line-buffered logs
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default=os.path.join(HERE, 'out'), help='bake folder to build from (default tools/island/out)')
    src = ap.parse_args().src
    meta = json.load(open(os.path.join(src, 'island.meta.json')))
    load = lambda n: np.asarray(Image.open(os.path.join(src, n)))
    lo, hi = meta['minHeight'], meta['maxHeight']
    hq, wq = load('height.png').astype(np.uint16), load('water.png').astype(np.uint16)
    rest = [load(n).astype(np.uint8) for n in ('biomeA.png', 'biomeB.png', 'biomeC.png', 'weightB.png',
                                                'weightC.png', 'moisture.png', 'soil.png')]
    H, W = hq.shape
    channels = ['biomeA', 'biomeB', 'biomeC', 'weightB', 'weightC', 'moisture', 'soil']
    eco = load_ecology(src, (H, W))
    if eco:
        rest += eco[0]
        channels += eco[1]
    skip_q = (SKIP_BELOW - lo) / (hi - lo) * 65535

    for d in ('tiles',):
        if os.path.isdir(os.path.join(OUT, d)):
            shutil.rmtree(os.path.join(OUT, d))
    os.makedirs(os.path.join(OUT, 'tiles'))
    digest = hashlib.sha1()
    with open(os.path.join(src, 'ground.bin'), 'rb') as f:
        ground = gzip.compress(f.read(), 9, mtime=0)
    with open(os.path.join(OUT, 'ground.bin.gz'), 'wb') as f:
        f.write(ground)
    digest.update(ground)

    nx, ny = -(-(W - 1) // TILE_CELLS), -(-(H - 1) // TILE_CELLS)
    have, total = [], 0
    for ty in range(ny):
        for tx in range(nx):
            idx = np.arange(-1, TILE_CELLS + 2)
            ix = np.ix_(np.clip(ty * TILE_CELLS + idx, 0, H - 1), np.clip(tx * TILE_CELLS + idx, 0, W - 1))
            h = hq[ix]
            if h.max() < skip_q:
                continue
            raw = h.astype('<u2').tobytes() + wq[ix].astype('<u2').tobytes() + b''.join(a[ix].tobytes() for a in rest)
            data = gzip.compress(raw, 9, mtime=0)
            with open(os.path.join(OUT, 'tiles', f'{tx}_{ty}.bin.gz'), 'wb') as f:
                f.write(data)
            total += len(data)
            digest.update(data)
            have.append(f'{tx}_{ty}')

    manifest = {
        'version': 10,
        'build': digest.hexdigest()[:12],  # files are fetched with ?b=<build>, so a rebuild never mixes with cached ones
        'metersPerSample': meta['metersPerSample'],
        'samples': [W, H],
        'tileCells': TILE_CELLS,
        'minHeight': lo, 'maxHeight': hi,
        'biomes': meta['biomes'],
        'biomeSea': meta['biomeSea'],
        'lakes': meta['lakes'],
        'spawn': meta.get('spawn'),
        'soilMetersPerStep': meta['soilMetersPerStep'],
        'windFromDegrees': meta['windFromDegrees'],
        'channels': channels,  # the uint8 blocks of a data tile, in order (after height and water)
        'ecology': eco[2] if eco else None,
        'tiles': have,
    }
    for n in ('eco-color.png', 'eco-cover.png', 'eco-trees.png', 'eco-shrubs.png', 'eco-ground.png', 'eco-light.png', 'surface.bin.gz'):
        if os.path.exists(os.path.join(OUT, n)):
            os.remove(os.path.join(OUT, n))
    tex = eco_textures(src, meta) if eco else None
    if tex:
        eco[2]['texture'] = tex
        for n in (tex['color'], tex['cover']):
            with open(os.path.join(OUT, n), 'rb') as fh:
                digest.update(fh.read())
    lit = package_light(src, surface.ground_bytes(os.path.join(src, 'ground.bin')))
    if lit:
        manifest['lighting'] = lit
        for n in (lit['surface'], lit['texture']):
            with open(os.path.join(OUT, n), 'rb') as fh:
                digest.update(fh.read())
    # where the sea is (the bake's own: flooded from the ocean at 0 m), so the browser draws its water
    # only there: ground below 0 m behind a rim above it is land or a lake, not sea.
    # Pixel (i, j) is the sample at world (i, j) * metersPerSample; 255 sea.
    sea = np.load(os.path.join(src, 'volume.npz'))['sea']
    Image.fromarray(np.where(sea, 255, 0).astype(np.uint8)).save(os.path.join(OUT, 'sea.png'), optimize=True)
    manifest['sea'] = {'mask': 'sea.png', 'metersPerPixel': meta['metersPerSample'], 'size': [W, H]}
    with open(os.path.join(OUT, 'sea.png'), 'rb') as fh:
        digest.update(fh.read())
    # the sea floor's depth (m, 0..255; the mean over `seaDepthMeters` squares), for the deep water past
    # the meshed ground (which stops at volume.seaFloorMeters): the browser draws it through the same
    # water as the meshed bed, at its true depth, so the two meet where the mesh ends
    f = max(1, int(round(SEA_DEPTH_METERS / meta['metersPerSample'])))
    hh = np.load(os.path.join(src, 'volume.npz'))['height']
    Hd, Wd = -(-hh.shape[0] // f), -(-hh.shape[1] // f)
    dep = np.zeros((Hd * f, Wd * f), np.float32)
    dep[:hh.shape[0], :hh.shape[1]] = np.where(sea, np.clip(-hh, 0, 255), 0)
    dep = dep.reshape(Hd, f, Wd, f).mean(axis=(1, 3))
    Image.fromarray(np.round(dep).astype(np.uint8)).save(os.path.join(OUT, 'sea-depth.png'), optimize=True)
    manifest['sea']['depth'] = {'file': 'sea-depth.png', 'metersPerPixel': meta['metersPerSample'] * f, 'size': [Wd, Hd]}
    with open(os.path.join(OUT, 'sea-depth.png'), 'rb') as fh:
        digest.update(fh.read())
    manifest['build'] = digest.hexdigest()[:12]
    shutil.copy(os.path.join(src, 'rivers.json'), os.path.join(OUT, 'rivers.json'))
    json.dump(manifest, open(os.path.join(OUT, 'manifest.json'), 'w'), separators=(',', ':'))
    print(f'ground.bin.gz {len(ground) / 1e6:.1f} MB; {len(have)} data tiles, {total / 1e6:.1f} MB -> {os.path.relpath(OUT, ROOT)}')


if __name__ == '__main__':
    main()
