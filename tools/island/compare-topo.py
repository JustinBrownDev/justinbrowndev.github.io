"""Compare the baked island's terrain against a real elevation grid.

The reference is used only as a calibration target (nothing is copied):
slope and local relief are measured on both, at the island's resolution, and
printed per biome next to the reference's numbers.

Usage: python tools/island/compare-topo.py REFERENCE.f32 ROWS COLS METERS_PER_PIXEL [--hillshade OUT.png]
  e.g. the Carbondale 3DEP grid: T:/FieldlabCanonical/runs/<run>/layers/ground_elevation.f32 5575 3666 5
"""
import argparse, json, os
import numpy as np
from PIL import Image
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))


def stats(h, cell, mask):
    gy, gx = np.gradient(h, cell)
    slope = np.hypot(gx, gy)
    win = max(3, int(round(1000 / cell)))
    relief = nd.maximum_filter(h, win) - nd.minimum_filter(h, win)
    inner = nd.binary_erosion(mask, iterations=win // 2 + 1)  # windows fully inside
    if inner.sum() < 1000:
        return None
    s, r = slope[mask], relief[inner]
    return {'slope50': np.percentile(s, 50) * 100, 'slope90': np.percentile(s, 90) * 100,
            'relief1km50': np.percentile(r, 50), 'relief1km90': np.percentile(r, 90)}


def row(name, st):
    return (f'{name:<12} slope p50 {st["slope50"]:5.1f}%  p90 {st["slope90"]:5.1f}%   '
            f'relief/km p50 {st["relief1km50"]:6.0f} m  p90 {st["relief1km90"]:6.0f} m')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ref'); ap.add_argument('rows', type=int); ap.add_argument('cols', type=int)
    ap.add_argument('mpp', type=float)
    ap.add_argument('--hillshade')
    a = ap.parse_args()
    out = os.path.join(HERE, 'out')
    meta = json.load(open(os.path.join(out, 'island.meta.json')))
    cell = meta['metersPerSample']
    q = np.asarray(Image.open(os.path.join(out, 'height.png'))).astype(np.float64)
    h = meta['minHeight'] + q / 65535 * (meta['maxHeight'] - meta['minHeight'])
    bio = np.asarray(Image.open(os.path.join(out, 'biomeA.png')))

    ref = np.fromfile(a.ref, '<f4').reshape(a.rows, a.cols).astype(np.float64)
    ref = nd.zoom(nd.gaussian_filter(ref, 0.5 * cell / a.mpp), a.mpp / cell, order=1)
    print(row('REFERENCE', stats(ref, cell, np.ones(ref.shape, bool))))
    for i, n in enumerate(meta['biomes']):
        st = stats(h, cell, bio == i)
        if st:
            print(row(n, st))
    if a.hillshade:
        gy, gx = np.gradient(h, cell)
        n = np.dstack([-gx, -gy, np.ones_like(h)])
        n /= np.linalg.norm(n, axis=2, keepdims=True)
        l = np.array([-1, -1, 1.5]); l /= np.linalg.norm(l)
        Image.fromarray((np.clip(n @ l, 0, 1) * 255).astype(np.uint8)).save(a.hillshade)


if __name__ == '__main__':
    main()
