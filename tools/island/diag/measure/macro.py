"""The macro scale of the cutting: how much of an old volcano is gone, and is it gone in wide valleys or in slots?
(Justin, 2026-12-11: nothing carves deep enough to let the valleys widen; smooth uncut flank between same-y valleys.)

  python diag/measure/macro.py NAME[:MINAGE] ...   (real: kauai.cop ...; bakes: q-NAME, q-NAME:300 = ground older than 300 kyr; labs: PATH.npz)

On a 120 m grid, land above 30 m. The uncut surface is read as the ridge tops' envelope: the ground closed (grey
closing) with a disk of 3 km (valleys up to 6 km across are bridged) and, for the slots alone, of 0.75 km.
  gone: the volume under the 3 km envelope that is missing, as a share of the envelope's volume above the sea
  depth: metres below the 3 km envelope, mean / p50 / p90 / max
  cut: share of the ground > 30 / 100 / 300 m below the envelope;  relict: share within 10 m of it (the uncut flank left)
  wide: share of the missing volume that the 0.75 km closing does NOT fill (what is in valleys wider than 1.5 km: 0 = slots only)
  ridge: slope p50 of the ground within 10 m of the 0.75 km envelope (flat-topped interfluves ~ the flank's slope; knife ridges steep)
"""
import os, sys
import numpy as np
from scipy import ndimage as nd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coastshape

E = os.path.join(os.environ.get('ISLAND_WORK', 'work'), 'exp')


def disk(r):
    y, x = np.ogrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r


def split(nm):
    """NAME:MINAGE -> (NAME, MINAGE or ''); a drive letter's colon is not one."""
    a, _, b = nm.rpartition(':')
    return (a, b) if a and b.replace('.', '').isdigit() else (nm, '')


def age_mask(nm, shape, c):
    nm, a = split(nm)
    if not a:
        return None
    d = np.load(os.path.join(E, nm, 'evolution.npz'))
    f = max(1, int(round(120.0 / float(d['cellMeters']))))
    g = d['surfaceAge'].astype(float)
    H, W = g.shape[0] // f * f, g.shape[1] // f * f
    return g[:H, :W].reshape(H // f, f, W // f, f).min((1, 3)) >= float(a)   # (min: a block with any younger lava is young)


def measure(h, c, m=None):
    h = np.maximum(h, 0.0)
    env = nd.grey_closing(h, footprint=disk(int(round(3000 / c))))
    slot = nd.grey_closing(h, footprint=disk(int(round(750 / c))))
    ok = h > 30.0
    if m is not None:
        ok &= m
    d = (env - h)[ok]
    ds = (slot - h)[ok]
    gy, gx = np.gradient(h, c)
    sl = np.degrees(np.arctan(np.hypot(gy, gx)))
    top = ok & (slot - h < 10.0)
    return dict(km2=ok.sum() * c * c / 1e6, gone=d.sum() / max(env[ok].sum(), 1e-9), mean=d.mean(), q=np.percentile(d, [50, 90]), mx=d.max(),
                cut=[(d > t).mean() for t in (30, 100, 300)], relict=(d < 10).mean(), wide=1 - ds.sum() / max(d.sum(), 1e-9),
                ridge=np.percentile(sl[top], 50) if top.any() else 0.0, flank=np.percentile(sl[ok], 50))


def line(lbl, o):
    return (f"{lbl:22} {o['km2']:6.0f} | gone {o['gone']*100:5.1f}% | depth {o['mean']:4.0f} / {o['q'][0]:4.0f} / {o['q'][1]:4.0f} / {o['mx']:5.0f} | "
            f"cut {o['cut'][0]*100:3.0f}% {o['cut'][1]*100:3.0f}% {o['cut'][2]*100:3.0f}% | relict {o['relict']*100:3.0f}% | wide {o['wide']*100:3.0f}% | ridge {o['ridge']:4.1f} deg (all ground {o['flank']:4.1f})")


if __name__ == '__main__':
    print(f"{'':22}    km2 |  volume    | depth mean / p50 / p90 / max m  | >30 >100 >300 m  | within 10 m | in wide valleys | ridge-top slope")
    for nm in sys.argv[1:]:
        h, c = coastshape.load(split(nm)[0])
        print(line((os.path.basename(os.path.dirname(nm)) if nm.endswith('.npz') else nm), measure(h, c, age_mask(nm, h.shape, c))))
