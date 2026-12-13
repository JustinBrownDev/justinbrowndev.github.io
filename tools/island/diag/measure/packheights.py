"""Carry a batch's ground between machines in a few hundred KB a run: the heights alone, as 0.2 m integers.

  python diag/measure/packheights.py pack   COMPOSE_DIR OUT.npz [--snaps]   every run's lab-erosion.npz / lab-isle.npz (and, with --snaps, its lab-snap-*.npz)
  python diag/measure/packheights.py unpack IN.npz OUT_DIR                  OUT_DIR/RUN/lab-erosion.npz (height, cell), OUT_DIR/RUN/lab-snap-*.npz

The unpacked files read as the originals do in runaway.py, tellapart.py and runawaysheet.py (height and cell only)."""
import glob
import os
import sys

import numpy as np

SCALE = 0.2


def pack(src, out, snaps=False):
    d = {}
    for run in sorted(glob.glob(os.path.join(src, '*', ''))):
        files = [os.path.join(run, 'lab-erosion.npz'), os.path.join(run, 'lab-isle.npz')] + (sorted(glob.glob(os.path.join(run, 'lab-snap-*.npz'))) if snaps else [])
        for f in files:
            if not os.path.exists(f):
                continue
            z = np.load(f)
            key = os.path.basename(os.path.dirname(run)) + '|' + os.path.basename(f)
            d[key] = np.clip(np.round(z['height'] / SCALE), -32768, 32767).astype(np.int16)
            d[key + '|cell'] = np.float32(z['cell'])
    np.savez_compressed(out, **d)
    print(f'{len(d) // 2} grounds -> {out} ({os.path.getsize(out) / 1e6:.1f} MB)')


def unpack(src, out):
    z = np.load(src)
    for key in z.files:
        if key.endswith('|cell'):
            continue
        run, f = key.split('|')
        os.makedirs(os.path.join(out, run), exist_ok=True)
        np.savez_compressed(os.path.join(out, run, f), height=z[key].astype(np.float32) * SCALE, cell=float(z[key + '|cell']))
    print(f'{sum(1 for k in z.files if not k.endswith("|cell"))} grounds -> {out}')


if __name__ == '__main__':
    if len(sys.argv) < 4 or sys.argv[1] not in ('pack', 'unpack'):
        sys.exit(__doc__)
    if sys.argv[1] == 'pack':
        pack(sys.argv[2], sys.argv[3], '--snaps' in sys.argv)
    else:
        unpack(sys.argv[2], sys.argv[3])
