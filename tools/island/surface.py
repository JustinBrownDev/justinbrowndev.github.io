"""The ecology and the light on the island's real 3D surface (the volume's mesh).

The 2D ecology (ecology.py) works on the landform's grid. The surface the
browser draws is the volume's mesh (bake-volume.py's ground.bin): cliffs the
rock weathered back, ledges, overhangs. Here, for every vertex of that mesh:

  Light. Each vertex's horizon in `azimuths` directions (and the sun's),
  marched over the mesh's top surface (rasterised to the landform's grid):
  - sky:  the share of the sky's light that reaches it (cosine-weighted
          sky visibility: 1 on open flat ground, ~0.5 on a free-standing
          wall, little in a slot ravine or under an overhang);
  - sun:  whether the render sun (`lighting` settings, shared with the
          browser through the manifest) sees it: terrain shadows;
  - year: direct sun through the year (latitude, three seasons, the hours
          of the day) relative to open flat ground, horizons included: what
          plants get. The same is done on a 30 m grid for the 2D ecology
          and for plants placed in the browser.
  Plants. The 2D fields (climate, water, ground) sampled at the vertex,
  with what the 3D surface changes redone there: temperature from the
  vertex's own height, slope from its own normal, sun from its own horizon,
  evaporation, water balance and drought from those, bare rock where the
  volume's rock is bare (soil and its water store go with it), and nothing
  on faces that lean out over air. Then the same plant layers (ecology.grow).

Out: per vertex: share of the ground the plants hide, tree cover, sky, sun.
"""
import math, struct
import numpy as np
from numba import njit, prange
from scipy import ndimage as nd

import ecology

F = np.float32


# ------------------------------------------------------------------ the mesh

def load_ground(path):
    """ground.bin -> [{'index': mesh number in the file, 'pos': (n, 3) float32,
    'tri': (m, 3) int64, 'facet': (n,) float32 0..1}] for the ground meshes,
    and the key surface.bin carries: the bytes of the ground meshes (not
    the whole file: its water can be rebuilt on its own, bake-volume.py
    --water-only, and the light at the ground's vertices still holds)."""
    buf = open(path, 'rb').read()
    magic, count = struct.unpack_from('<II', buf, 0)
    if magic != 0x324C5349:
        raise ValueError('ground.bin: not ISL2')
    o, out, gbytes = 8, [], 0
    pad = lambda n: (n + 3) & ~3
    for m in range(count):
        start = o
        kind, nv, nt, ib = struct.unpack_from('<4I', buf, o)
        org = np.array(struct.unpack_from('<3f', buf, o + 16), np.float64)
        size = np.array(struct.unpack_from('<3f', buf, o + 28), np.float64)
        o += 40
        q = np.frombuffer(buf, np.uint16, nv * 3, o).reshape(nv, 3)
        o += pad(nv * 6)
        facet = None
        if kind == 0:
            o += pad(nv * 3)  # colours
            facet = np.frombuffer(buf, np.uint8, nv, o).astype(F) / 255
            o += pad(nv)
        tri = np.frombuffer(buf, np.uint16 if ib == 2 else np.uint32, nt * 3, o).reshape(nt, 3).astype(np.int64)
        o += pad(nt * 3 * ib)
        if kind == 0:
            gbytes += o - start
            pos = (org + q / 65535.0 * size).astype(F)
            out.append({'index': m, 'pos': pos, 'tri': tri, 'facet': facet})
    return out, gbytes


def ground_bytes(path):
    """The key surface.bin carries for a ground.bin (see load_ground)."""
    return load_ground(path)[1]


def vertex_normals(pos, tri):
    a, b, c = pos[tri[:, 0]], pos[tri[:, 1]], pos[tri[:, 2]]
    fn = np.cross(b - a, c - a).astype(np.float64)   # area-weighted (counter-clockwise from outside)
    n = np.zeros((len(pos), 3))
    for k in range(3):
        for j in range(3):
            n[:, j] += np.bincount(tri[:, k], fn[:, j], len(pos))
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    return n.astype(F)


@njit(cache=True)
def _raster(H, cell, pos, tri):
    """Highest surface in each grid cell (cell centres hit by triangles, plus every vertex)."""
    Hh, Ww = H.shape
    for t in range(tri.shape[0]):
        a, b, c = tri[t, 0], tri[t, 1], tri[t, 2]
        ax, ay, az = pos[a, 0], pos[a, 1], pos[a, 2]
        bx, by, bz = pos[b, 0], pos[b, 1], pos[b, 2]
        cx, cy, cz = pos[c, 0], pos[c, 1], pos[c, 2]
        d = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz)
        if d == 0:
            continue
        i0 = max(0, int(math.ceil(min(ax, bx, cx) / cell)))
        i1 = min(Ww - 1, int(math.floor(max(ax, bx, cx) / cell)))
        j0 = max(0, int(math.ceil(min(az, bz, cz) / cell)))
        j1 = min(Hh - 1, int(math.floor(max(az, bz, cz) / cell)))
        for j in range(j0, j1 + 1):
            z = j * cell
            for i in range(i0, i1 + 1):
                x = i * cell
                u = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / d
                v = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / d
                if u < -1e-6 or v < -1e-6 or u + v > 1 + 1e-6:
                    continue
                y = u * ay + v * by + (1 - u - v) * cy
                if y > H[j, i]:
                    H[j, i] = y
    for k in range(pos.shape[0]):
        i, j = int(round(pos[k, 0] / cell)), int(round(pos[k, 2] / cell))
        if 0 <= i < Ww and 0 <= j < Hh and pos[k, 1] > H[j, i]:
            H[j, i] = pos[k, 1]


def raster_top(meshes, shape, cell):
    H = np.full(shape, -1e9)
    for m in meshes:
        _raster(H, cell, m['pos'].astype(np.float64), m['tri'])
    empty = H < -1e8
    if empty.any():
        iy, ix = nd.distance_transform_edt(empty, return_distances=False, return_indices=True)
        H = H[iy, ix]
    return H


@njit(cache=True)
def _raster_values(H, A, cell, pos, tri, val):
    """Like _raster, and the values `val` (n, k) of the topmost surface in
    each cell (interpolated across its triangle) into A (rows, cols, k)."""
    Hh, Ww = H.shape
    for t in range(tri.shape[0]):
        a, b, c = tri[t, 0], tri[t, 1], tri[t, 2]
        ax, ay, az = pos[a, 0], pos[a, 1], pos[a, 2]
        bx, by, bz = pos[b, 0], pos[b, 1], pos[b, 2]
        cx, cy, cz = pos[c, 0], pos[c, 1], pos[c, 2]
        d = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz)
        if d == 0:
            continue
        i0 = max(0, int(math.ceil(min(ax, bx, cx) / cell)))
        i1 = min(Ww - 1, int(math.floor(max(ax, bx, cx) / cell)))
        j0 = max(0, int(math.ceil(min(az, bz, cz) / cell)))
        j1 = min(Hh - 1, int(math.floor(max(az, bz, cz) / cell)))
        for j in range(j0, j1 + 1):
            z = j * cell
            for i in range(i0, i1 + 1):
                x = i * cell
                u = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / d
                v = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / d
                if u < -1e-6 or v < -1e-6 or u + v > 1 + 1e-6:
                    continue
                y = u * ay + v * by + (1 - u - v) * cy
                if y > H[j, i]:
                    H[j, i] = y
                    for q in range(val.shape[1]):
                        A[j, i, q] = u * val[a, q] + v * val[b, q] + (1 - u - v) * val[c, q]


def raster_top_values(meshes, values, shape, cell):
    """The top surface's height and per-vertex values on a grid: values is
    a list (one (n, k) array per mesh, in the meshes' order). Returns
    (H, A (rows, cols, k)); cells no triangle covers take the nearest."""
    k = values[0].shape[1]
    H = np.full(shape, -1e9)
    A = np.zeros(shape + (k,))
    for m, v in zip(meshes, values):
        _raster_values(H, A, cell, m['pos'].astype(np.float64), m['tri'], np.ascontiguousarray(v, np.float64))
    empty = H < -1e8
    if empty.any():
        iy, ix = nd.distance_transform_edt(empty, return_distances=False, return_indices=True)
        H, A = H[iy, ix], A[iy, ix]
    return H, A


def load_ground_state(path, meshes):
    """ground-state.npz (bake-volume.py): the ground at every vertex of the
    ground meshes -> list of per-mesh dicts {loose, coarse, rock}, checked
    against the meshes' vertex counts (the two files must be one bake)."""
    d = np.load(path)
    counts = d['counts']
    if len(counts) != len(meshes) or any(int(c) != len(m['pos']) for c, m in zip(counts, meshes)):
        raise ValueError(f'{path} does not match ground.bin (rebake the volume)')
    offs = np.r_[0, np.cumsum(counts)]
    return [{k: d[k][a:b].astype(F) for k in ('loose', 'coarse', 'rock')} for a, b in zip(offs[:-1], offs[1:])]


# ------------------------------------------------------------------ light

def _dir(az, el):
    """compass azimuth (0 north, clockwise), elevation -> world (x east, y up, z south)"""
    return np.array([math.sin(az) * math.cos(el), math.sin(el), -math.cos(az) * math.cos(el)])


def light_setup(cfg):
    lc = cfg['lighting']
    naz = lc['azimuths']
    sky, sw, sa, st = [], [], [], []
    ne = lc['skyElevations']
    for a in range(naz):
        for e in range(ne):
            el = (e + 0.5) / ne * math.pi / 2
            sky.append(_dir(2 * math.pi * a / naz, el)); sw.append(math.cos(el)); sa.append(a); st.append(math.tan(el))
    sky, sw = np.array(sky), np.array(sw)
    sw /= (sw * sky[:, 1]).sum()        # open flat ground = 1
    # the sun through the year (as ecology.radiation)
    lat = math.radians(cfg['latitude'])
    yd, yw, ya, yt = [], [], [], []
    for decl, wd in ((-23.44, 0.25), (0.0, 0.5), (23.44, 0.25)):
        dl = math.radians(decl)
        for hour in range(-6, 7):
            ha = math.radians(hour * 15)
            up = math.sin(lat) * math.sin(dl) + math.cos(lat) * math.cos(dl) * math.cos(ha)
            if up <= 0.02:
                continue
            east = -math.cos(dl) * math.sin(ha)
            north = math.cos(lat) * math.sin(dl) - math.sin(lat) * math.cos(dl) * math.cos(ha)
            v = np.array([east, up, -north]); v /= np.linalg.norm(v)
            az = math.atan2(v[0], -v[2]) % (2 * math.pi)
            yd.append(v); yw.append(wd); ya.append(int(round(az / (2 * math.pi) * naz)) % naz)
            yt.append(v[1] / max(math.hypot(v[0], v[2]), 1e-6))
    yd, yw = np.array(yd), np.array(yw)
    yw /= (yw * yd[:, 1]).sum()
    saz, sel = math.radians(lc['sunAzimuth']), math.radians(lc['sunElevation'])
    return dict(naz=naz, sky=sky.astype(np.float64), sw=sw, sa=np.array(sa, np.int64), st=np.array(st),
                yd=yd, yw=yw, ya=np.array(ya, np.int64), yt=np.array(yt),
                sun_az=saz, sun_tan=math.tan(sel), sun_dir=_dir(saz, sel).tolist(), sun_soft=lc['sunSoftTan'],
                dmax=lc['horizonMeters'], growth=lc['stepGrowth'], bias=lc['biasMeters'])


@njit(parallel=True, cache=True)
def _light(Hg, cell, px, py, pz, nx, ny, nz, naz, dmax, d0, growth, bias,
           sky, sw, sa, st, yd, yw, ya, yt, sun_az, sun_tan, sun_soft):
    n = px.shape[0]
    Hh, Ww = Hg.shape
    svf = np.zeros(n, np.float32)
    sunv = np.zeros(n, np.float32)
    year = np.zeros(n, np.float32)
    for i in prange(n):
        hor = np.empty(naz + 1)
        for a in range(naz + 1):
            ang = sun_az if a == naz else 2.0 * np.pi * a / naz
            dx, dz = np.sin(ang), -np.cos(ang)
            best = -1e9
            d = d0
            while d < dmax:
                fx = (px[i] + dx * d) / cell
                fz = (pz[i] + dz * d) / cell
                if fx < 0 or fz < 0 or fx >= Ww - 1 or fz >= Hh - 1:
                    break
                ix, iz = int(fx), int(fz)
                tx, tz = fx - ix, fz - iz
                h = (Hg[iz, ix] * (1 - tx) + Hg[iz, ix + 1] * tx) * (1 - tz) + (Hg[iz + 1, ix] * (1 - tx) + Hg[iz + 1, ix + 1] * tx) * tz
                t = (h - py[i] - bias) / d
                if t > best:
                    best = t
                d = d * growth + cell * 0.5
            hor[a] = best
        s = 0.0
        for k in range(sky.shape[0]):
            c = sky[k, 0] * nx[i] + sky[k, 1] * ny[i] + sky[k, 2] * nz[i]
            if c > 0 and st[k] > hor[sa[k]]:
                s += sw[k] * c
        svf[i] = s
        sunv[i] = min(1.0, max(0.0, 0.5 + (sun_tan - hor[naz]) / sun_soft))
        r = 0.0
        for k in range(yd.shape[0]):
            c = yd[k, 0] * nx[i] + yd[k, 1] * ny[i] + yd[k, 2] * nz[i]
            if c > 0 and yt[k] > hor[ya[k]]:
                r += yw[k] * c
        year[i] = r
    return svf, sunv, year


def light(Hg, cell, P, N, L):
    """P, N: (n, 3) positions and unit normals -> sky, sun, year (n,) float32."""
    P, N = np.ascontiguousarray(P, np.float64), np.ascontiguousarray(N, np.float64)
    return _light(Hg, cell, P[:, 0], P[:, 1], P[:, 2], N[:, 0], N[:, 1], N[:, 2], L['naz'], L['dmax'], 1.5 * cell,
                  L['growth'], L['bias'], L['sky'], L['sw'], L['sa'], L['st'], L['yd'], L['yw'], L['ya'], L['yt'],
                  L['sun_az'], L['sun_tan'], L['sun_soft'])


def grid_light(Hg, cell, f, L):
    """Light on the top surface every f cells (a grid of cell * f metres)."""
    Hs = nd.gaussian_filter(Hg, 1.0)[::f, ::f]
    gz, gx = np.gradient(Hs, cell * f)
    N = np.dstack([-gx, np.ones_like(Hs), -gz])
    N /= np.linalg.norm(N, axis=2, keepdims=True)
    zz, xx = np.mgrid[0:Hs.shape[0], 0:Hs.shape[1]] * (cell * f)
    P = np.dstack([xx, Hg[::f, ::f], zz]).reshape(-1, 3)
    sky, sun, year = light(Hg, cell, P, N.reshape(-1, 3), L)
    return sky.reshape(Hs.shape), sun.reshape(Hs.shape), year.reshape(Hs.shape)


# ------------------------------------------------------------------ plants on the surface

def vertex_ecology(res, cfg, cell, P, N, ground, year, log=print):
    """The plant layers at the surface's vertices (see module doc).
    res: ecology.simulate's result on the grid of `cell` metres; ground: the
    volume's own ground at every vertex (ground-state.npz: loose depth,
    coarse depth, rock = how bare), the same answer the colours use. The
    soil's water store is worked out from that ground; the climate and
    water supply come from the 2D fields."""
    fl, parts = res['fields'], res['parts']
    cl, wc = cfg['climate'], cfg['water']
    coords = np.vstack([P[:, 2] / cell, P[:, 0] / cell])
    at = lambda a: nd.map_coordinates(np.asarray(a, F), coords, order=1, mode='nearest').astype(F)
    y = P[:, 1].astype(F)
    fields = {k: at(fl[k]) for k in ('rain', 'fog', 'salt', 'wind', 'hand', 'area', 'wet', 'flood', 'coarse', 'disturb', 'tidal', 'wave')}
    temp = F(cl['seaLevelTemp']) - F(cl['lapseRate']) * np.maximum(y, 0) / 1000
    rad = year * (1 - F(cl['fog']['shade']) * np.clip(fields['fog'] * 2, 0, 1))
    pet = F(cl['petAt20Mm']) * np.exp(F(cl['petPerDegree']) * (temp - 20)) * rad
    rock = ground['rock'].astype(F)
    loose = np.maximum(ground['loose'], 0).astype(F)
    coarse = np.clip(ground['coarse'], 0, loose).astype(F)
    fines = loose - coarse
    sap = res.get('saprolite')
    awc = ecology.water_store(fines, coarse, None if sap is None else at(sap) * (1 - rock), wc)
    fields['coarse'] = coarse / np.maximum(loose, F(1e-3))
    supply, ssup, gw = at(parts['supply']), at(parts['summerSupply']), at(parts['gw'])
    su = cl['summer']
    water = supply / np.maximum(pet, 1)
    drought = np.clip(1 - (ssup + awc) / np.maximum(F(su['petShare']) * pet, 1), 0, 1) * (1 - gw)
    ny = N[:, 1].astype(F)
    slope = np.sqrt(np.maximum(1 - ny * ny, 0)) / np.maximum(ny, 1e-3)
    fields.update(temp=temp, rad=rad, pet=pet, water=water.astype(F), drought=drought.astype(F), awc=awc.astype(F),
                  fines=fines.astype(F), rock=rock.astype(F), slope=slope.astype(F))
    lake = nd.map_coordinates(res['lake'].astype(F), coords, order=0, mode='nearest') > 0.5
    lean = cfg['surface']['leanNormalY']
    land = ((y > 0.3) & ~lake).astype(F) * ecology.smoothstep(lean[0], lean[1], ny)
    noise = lambda p, salt: ecology.noise_at(P[:, 0], P[:, 2], p, salt)
    cover, layers = ecology.grow(fields, land, cfg, noise, log)
    layer_of = {p['name']: p['layer'] for p in cfg['pfts']}
    plants = ecology.visible_cover(cover, layer_of, cfg['layers'])
    return plants.astype(F), layers['tree']['cover'].astype(F)
