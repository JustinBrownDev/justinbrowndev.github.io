"""Are two bakes the same? Compares every output two bake directories share:
.npz by array (names, dtypes, shapes, bytes: the zip's own timestamps don't
count), .npy, .png by pixels, .json by parsed value, everything else (.bin,
.gz, ...) by bytes. Logs, settings and diagnostics are skipped.

    python diag/same.py out/exp/A out/exp/B [--sub ecology]

Exit 0 when everything both have is identical; lists what differs, with the
largest absolute difference per array, and what only one of them has."""
import argparse
import hashlib
import json
import os
import sys

import numpy as np

SKIP_EXT = {'.log', '.txt', '.pkl', '.jsonl'}
SKIP = {'settings.json', 'metrics.json', 'island.meta.json', 'check.log'}


def arrays(path):
    ext = os.path.splitext(path)[1]
    if ext == '.npz':
        with np.load(path, allow_pickle=False) as d:
            return {k: d[k] for k in d.files}
    if ext == '.npy':
        return {'': np.load(path, allow_pickle=False)}
    if ext == '.png':
        from PIL import Image
        return {'': np.asarray(Image.open(path))}
    return None


def diff_arrays(a, b):
    out = []
    for k in sorted(set(a) | set(b)):
        if k not in a or k not in b:
            out.append(f'{k or "(array)"}: only in {"B" if k not in a else "A"}')
            continue
        x, y = a[k], b[k]
        if x.dtype != y.dtype or x.shape != y.shape:
            out.append(f'{k or "(array)"}: {x.dtype}{x.shape} vs {y.dtype}{y.shape}')
        elif x.tobytes() != y.tobytes():
            if np.issubdtype(x.dtype, np.number):
                d = np.abs(x.astype(np.float64) - y.astype(np.float64))
                d = d[np.isfinite(d)]
                out.append(f'{k or "(array)"}: {(x != y).sum()} of {x.size} differ, max |d| {d.max() if d.size else float("nan"):.4g}')
            else:
                out.append(f'{k or "(array)"}: {(x != y).sum()} of {x.size} differ')
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('a')
    ap.add_argument('b')
    ap.add_argument('--sub', action='append', default=[], help='subdirectory to compare too (e.g. ecology)')
    args = ap.parse_args()
    bad = 0
    for sub in [''] + args.sub:
        da, db = os.path.join(args.a, sub), os.path.join(args.b, sub)
        fa = {f for f in os.listdir(da) if os.path.isfile(os.path.join(da, f))}
        fb = {f for f in os.listdir(db) if os.path.isfile(os.path.join(db, f))}
        for f in sorted(fa | fb):
            if f in SKIP or os.path.splitext(f)[1] in SKIP_EXT:
                continue
            name = os.path.join(sub, f)
            if f not in fa or f not in fb:
                print(f'{name}: only in {"A" if f in fa else "B"}')
                continue
            pa, pb = os.path.join(da, f), os.path.join(db, f)
            arr_a = arrays(pa)
            if arr_a is not None:
                d = diff_arrays(arr_a, arrays(pb))
            elif f.endswith('.json'):
                d = [] if json.load(open(pa)) == json.load(open(pb)) else ['values differ']
            else:
                ha = hashlib.sha256(open(pa, 'rb').read()).hexdigest()
                hb = hashlib.sha256(open(pb, 'rb').read()).hexdigest()
                d = [] if ha == hb else [f'bytes differ ({os.path.getsize(pa)} vs {os.path.getsize(pb)})']
            if d:
                bad += 1
                print(f'{name}: ' + '; '.join(d))
            else:
                print(f'{name}: same')
    print('IDENTICAL' if not bad else f'{bad} files differ')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
