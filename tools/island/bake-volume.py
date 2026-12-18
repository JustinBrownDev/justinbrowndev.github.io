"""Build the island as one solid volume and its surface: one mesh.

Input : tools/island/out/ (from bake-heightmap.py: volume.npz, the biome,
        moisture and water maps, rivers.json) + island.json ('volume',
        'ground', 'geology').
Output: tools/island/out/ground.bin  (the meshes; format below)

The 2D landscape evolution decides the broad shape: valleys, ridges, where
soil lies and how deep. The rock is 3D (geology.py: beds, intrusions,
joints, all fixed in the rock and carried up by uplift), and so is its
shape here:

  1. Where the rock started. The 2D bedrock surface E (height minus soil),
     raised by how far the rock there weathers back (`weatherMeters` at
     the region's mean speed, along the slope's normal): S. Everywhere,
     under soil too (that is how saprolite forms); what is loosened stays
     or goes by the loose material's own settling (3).
  2. Weathering (volume.weather). From S a front moves into the rock at a
     speed set by how weak the rock is at every point in 3D (`weatherSpeed`
     soft .. hard): soft beds are cut back under hard ones (overhangs,
     cliff bands, ledges), open joints are followed in as slots, sheeting
     joints peel the crystalline cores, hard rock stands proud. It runs for
     `weatherMeters` of travel, never below the base level
     (`baseLevel` 'drainage'): the surface of the first channel or water
     its water reaches downstream (spreading to every lower neighbour, so
     the highest such outlet), since debris is carried off no lower than
     that (walls are not cut below the river or lake beside them).
     Waves (`waves`, `fromHistory`): notches at every waterline of the run
     (timeline.History: the waves' work on bare rock, spread over
     `spreadMeters` of the coast's rock), each a front from the open air
     sideways into the rock at its own speed (weak beds and open joints
     followed in) for `metersPerWork` x the work, at most `meters`. (The old
     band at today's waterline only, `level` and `reachMeters`, is gone.)
     The collapse rule then drops a roof
     that reaches too far (the cliff retreats); strong rock keeps it: sea
     caves, arches. (A speed-up did nothing; extra time per column cut
     slots under roofs with no way in for the water.)
     Saprolite: within the 2D bake's saprolite depth under E the rock is
     rotted (1 - exp(-depth / saprolite.thinMeters)) and weathers like
     rock of saprolite.strength.
     Collapse (`collapse.cantileverMeters`, soft .. hard): rock reaching
     out over air further than it can span from rock held up from below
     falls (layer by layer from the bottom); its volume joins the debris.
     The offset: the 2D bake decides how much rock is gone, the volume its
     form. The rock's mean top (over `biasSmoothMeters`) is moved onto E,
     the whole column at once (ledges and overhangs kept): soil depth or
     region draws no edges in it.
  3. Loose material (`loose`): the rock is weathered alone (cached in
     volume-cache, so --loose-only redoes only what follows), then the 2D
     bake's loose layer, the weathered rock where the ground is gentle
     enough to hold it (`keepSlope`: all below the first slope, none above
     the second; rotted rock as fines, the rest as blocks) and the fallen
     rock (blocks) are poured on the rock's top and settle at their angle
     of repose (talusSlope fines .. coarse.reposeSlope): off cliffs, into
     hollows, carried away where they reach a channel, lake or the sea. It
     lies as a layer on the rock's top; overhangs and caves under it stay
     open. Below `seaFloorMeters` all
     is solid (the opaque sea hides it). Sea within `edgeMeters` of the
     map's edge is left empty (the 2D bake's edge ramps up to 0 m).
  4. Surface (volume.surface): surface nets on `voxelMeters` voxels, in
     chunks of `chunkCells` columns (in parallel). Vertices are keyed by
     their voxel cell, so chunks join exactly.
  5. Every polygon counts (volume.decimate): each chunk is simplified with
     its borders held, then chunks are merged 2 x 2 and simplified again
     (the seams between them now free), up to the whole island: error
     under `simplify.toleranceMeters`, no edge above the sea longer than
     `simplify.maxEdgeMeters`, the shore (where the ground crosses 0 m) held
     at a point every `simplify.shoreHoldMeters` (colour is per vertex).
  6. Colour per vertex ('ground' settings): soil by how wet it is, stony
     where the loose ground is mostly blocks and gravel (screeShare), rock by
     its hardness at that point in 3D (so beds show as bands on a cliff),
     snow by height except on steep faces; rock wherever the loose layer
     at the vertex is thinner than `bareLoose` (written with the loose and
     coarse depth per vertex to ground-state.npz: the ecology reads it). Rock is drawn
     flat-faced (`facet`).
  7. Water: lake surfaces from the water map, rivers as ribbons along their
     courses (simplified to `riverToleranceMeters`).

ground.bin (little-endian; every section padded to 4 bytes):
  uint32 'ISL2', uint32 mesh count, then per mesh:
    uint32 kind (0 ground, 1 lake surface, 2 river ribbon), uint32 nv, uint32 nt, uint32 index bytes (2 or 4)
    float32 x0, y0, z0, sx, sy, sz   (position = origin + uint16 / 65535 * size)
                                     (origin on a shared grid of step size / 65535, so seams match)
    uint16 position[nv][3]
    ground only: uint8 color[nv][3] (sRGB), uint8 facet[nv] (0..255)
    uint16|uint32 triangles[nt][3]   (counter-clockwise seen from outside)

Usage: python tools/island/bake-volume.py [--out DIR] [--region x0,z0,x1,z1] [--workers N] [--set key.path=json ...]
  --region bakes only that rectangle (m), for tuning (writes ground.bin all the same);
  --set overrides a setting for this bake (e.g. --set volume.weatherMeters=50).
"""
import argparse, json, math, os, struct, time
from multiprocessing import Pool
import numpy as np
from PIL import Image
from scipy import ndimage as nd

import erode
import geology
import volume

HERE = os.path.dirname(os.path.abspath(__file__))
STACK_K = 3   # the stack's top layers the volume reads


def smooth(a, b, x):
    return geology.smooth(a, b, x)


# ------------------------------------------------------------------ prepare

def prepare(out, cfg):
    """The 2D fields the volume is built from, at the bake's grid, saved as
    .npy in out/volume-prep (workers memory-map them)."""
    vol, geo = cfg['volume'], cfg['geology']
    meta = json.load(open(os.path.join(out, 'island.meta.json')))
    step = meta['metersPerSample']
    d = np.load(os.path.join(out, 'volume.npz'))
    height, soil, up, roof = d['height'].astype(np.float64), d['soil'].astype(np.float64), d['uplift'], d['roof']
    coarse = d['coarse'].astype(np.float64) if 'coarse' in d else np.zeros_like(soil)
    pile = d['pile'].astype(np.float64) if 'pile' in d else np.zeros_like(soil)
    water, sea = d['water'], d['sea']
    H, W = height.shape
    E = height - soil
    # how far from open water (lakes, the sea, rivers: their courses and widths)
    wet = ~np.isnan(water) & (water > height) | sea
    rivers = json.load(open(os.path.join(out, 'rivers.json')))
    rmask = np.zeros((H, W), bool)
    rsurf = np.full((H, W), -1e9)   # the rivers' water surface over their width
    for pts in rivers:
        p = np.array(pts)
        for x, z, ys, hw in p:
            r = int(math.ceil(hw / step))
            cy, cx = int(round(z / step)), int(round(x / step))
            y0, y1, x0, x1 = max(0, cy - r), min(H, cy + r + 1), max(0, cx - r), min(W, cx + r + 1)
            yy, xx = np.mgrid[y0:y1, x0:x1]
            inr = (yy * step - z) ** 2 + (xx * step - x) ** 2 <= hw * hw
            rmask[y0:y1, x0:x1] |= inr
            rsurf[y0:y1, x0:x1] = np.where(inr, np.maximum(rsurf[y0:y1, x0:x1], ys), rsurf[y0:y1, x0:x1])
    # the slope of the bedrock surface (smoothed a little)
    gz, gx = np.gradient(nd.gaussian_filter(E, vol['slopeSmoothMeters'] / step), step)
    sec = np.sqrt(1 + gx * gx + gz * gz)
    # the region's mean weathering speed: of the intact rock at E, smoothed
    vs, vh = vol['weatherSpeed']
    Hint = np.zeros((H, W))
    xs = np.arange(W, dtype=np.float64)[None, :] * step
    for y0 in range(0, H, 128):
        sl = slice(y0, min(H, y0 + 128))
        zs = np.arange(sl.start, sl.stop, dtype=np.float64)[:, None] * step
        X, Z = np.broadcast_to(xs, (sl.stop - sl.start, W)), np.broadcast_to(zs, (sl.stop - sl.start, W))
        fr = erode.rock_frame(X, Z, geo, pile[sl])
        Hint[sl] = erode.hardness(E[sl] - up[sl], X, Z, roof[sl], erode.intact(fr), geo)
    # the saprolite under the 2D bedrock surface: depth, how fully rotted
    # (as in the landform model: 1 - exp(-depth / thinMeters)), its strength
    sp = cfg['saprolite']
    sap = np.maximum(d['saprolite'].astype(np.float64), 0) if 'saprolite' in d else np.zeros((H, W))
    rotted = 1 - np.exp(-sap / sp['thinMeters'])
    # The speed the front starts with is the speed volume._speed gives the rock at E: the top layer of
    # the stack (its hardness) where the run laid one, rotted where there is saprolite.
    # (The rock above E is weathered as that top material; with the intact rock's speed here, the front
    # crossed reef limestone or saprolite up to 3x faster than S assumed and spent the rest of its time
    # below E: an offset of tens of metres that grew with the frame meant to take it out.)
    if 'stackMat' in d and d['stackThk'][0].max() > 0:
        import timeline
        m0 = d['stackMat'][0]
        top = (m0 > 0) & (d['stackThk'][0] > 0)
        Hint = np.where(top, timeline.material_values(cfg, 'hardness', 0.5)[m0], Hint)
    Hint = np.where(rotted > 0, Hint * (1 - (1 - sp['strength']) * rotted), Hint)
    vref = nd.gaussian_filter(vs * (vh / vs) ** Hint, vol['weatherRefMeters'] / step)
    # The rock weathers everywhere, under soil too (that is how saprolite
    # forms): the front runs weatherMeters of travel in every column. Whether
    # what it loosens stays (gentle ground: regolith) or goes (steep ground) is
    # decided by the loose material's own settling (settle_loose), and the
    # rock's form is kept centred on the 2D bedrock surface (the offset
    # measured after pass 1), so soil depth draws no edges.
    A = vol['weatherMeters']
    thr = np.full((H, W), float(A))
    S = E + thr * vref * sec
    # Base level: weathering loosens rock, but it is gone only where its debris is carried off, and
    # nothing is carried below the channel the ground drains into. So each cell's rock weathers down at
    # most to the surface of the first channel (channelMinAreaKm2 draining through, or less on steep ground: as in the landform
    # model) or water (river, lake: its surface; the sea: sea level) its water reaches downstream
    # (spreading to every lower neighbour: the highest outlet any of them reaches). Walls
    # beside a river or lake are not cut below the water; no fins carrying the water, no chasms beside
    # it. Only rock the 2D bake had (below E) is held. volume.baseLevel 'none': no limit.
    import hydro
    f, order = hydro.route(height, sea)
    recv, dist = hydro.receivers(f, sea)
    area = hydro.accumulate(order, recv, np.full(H * W, step * step / 1e6))
    # channels as in the landform model: enough area, or on steep ground
    # area * slope^channelSlopeExponent past the same at channelHeadSlope
    fr = f.ravel()
    sl = np.where(recv >= 0, (fr - fr[np.maximum(recv, 0)]) / (dist * step), 0.0)
    sk = cfg['channelSlopeExponent']
    steep = area * np.maximum(sl, 0) ** sk >= cfg['channelMinAreaKm2'] * cfg['channelHeadSlope'] ** sk if cfg['channelHeadSlope'] > 0 else False
    chan = (area >= cfg['channelMinAreaKm2']) | steep | (wet | rmask).ravel()
    if vol['baseLevel'] == 'drainage':
        lvl = np.where(rmask, np.maximum(height, rsurf), height)
        lvl = np.where(wet & ~sea, np.fmax(lvl, np.nan_to_num(water, nan=-1e9)), lvl)
        lvl = np.where(sea, 0.0, lvl)
        base = _drain_level(order, recv, chan, lvl.ravel(), f.ravel(), W).reshape(H, W)
        base = np.minimum(base, E)
    else:
        base = np.full((H, W), -1e9)
    # nothing at the map's edge (open sea): just under the sea floor, not far
    # under it (a deep step rings in the cubic sampling and stands up a wall)
    # (the 2D bake ramps the sea up to 0 m over its last few hundred metres:
    # sea within edgeMeters of the map's edge is dropped too)
    e = max(2, int(round(vol['edgeMeters'] / step)))
    edge = np.ones((H, W), bool)
    edge[2:-2, 2:-2] = False
    ring = np.ones((H, W), bool)
    ring[e:-e, e:-e] = False
    edge |= ring & (height < 0)
    floor = vol['seaFloorMeters'] - 4 * vol['voxelMeters']
    S = np.where(edge, np.minimum(S, floor), S)
    # where loose material is carried away: channels, rivers, lakes, the sea, the map's edge
    sink = chan.reshape(H, W) | sea | edge
    prep = os.path.join(out, 'volume-prep')
    os.makedirs(prep, exist_ok=True)
    for name, a in (('S', S), ('cosT', 1 / sec), ('thr', thr), ('up', up), ('roof', roof),
                    ('height', height), ('soil', soil), ('coarse', coarse), ('pile', pile),
                    ('base', base), ('E', E), ('sink', sink), ('sap', sap), ('rotted', rotted)):
        np.save(os.path.join(prep, name + '.npy'), np.asarray(a, np.float32))
    # the layers the run laid on the rock (timeline.Stack), the top STACK_K: per layer its thickness,
    # hardness and whether it dissolves (soluble 0/1: karst caves), as 2D fields
    for fn in os.listdir(prep):
        if fn.startswith('stk_') or fn == 'hist.npy':
            os.remove(os.path.join(prep, fn))
    if 'stackMat' in d and d['stackThk'][0].max() > 0:
        import timeline
        hv = timeline.material_values(cfg, 'hardness', 0.5)
        sv = (timeline.material_values(cfg, 'soluble', 0.0) > 0).astype(np.float32)
        mats, thks = d['stackMat'], d['stackThk'].astype(np.float32)
        for k in range(min(STACK_K, mats.shape[0])):
            np.save(os.path.join(prep, f'stk_t{k}.npy'), np.where(mats[k] > 0, thks[k], 0).astype(np.float32))
            np.save(os.path.join(prep, f'stk_h{k}.npy'), hv[mats[k]].astype(np.float32))
            np.save(os.path.join(prep, f'stk_s{k}.npy'), sv[mats[k]].astype(np.float32))
        print('stack: ' + ', '.join(f'{n} {np.where(mats == timeline.MID[n], thks, 0).sum() * step * step / 1e9:.3f} km3'
                                    for n in timeline.MATERIALS[1:]))
    # the waves' work at every waterline of the run (timeline.History): each record at its height today
    # (its level in the rock's frame plus the column's uplift), sorted south-ward for the chunks
    hp = os.path.join(out, 'history.npz')
    if os.path.exists(hp) and vol['waves'].get('fromHistory'):
        hs = np.load(hp)
        if len(hs['work']):
            r = np.clip(np.round(hs['z'] / step).astype(np.int64), 0, H - 1)
            c = np.clip(np.round(hs['x'] / step).astype(np.int64), 0, W - 1)
            yn = hs['level'] + up[r, c]
            rec = np.stack([hs['z'], hs['x'], yn, hs['work'], np.full(len(yn), float(hs['cellMeters']))], axis=1).astype(np.float64)
            rec = rec[np.argsort(rec[:, 0], kind='stable')]
            np.save(os.path.join(prep, 'hist.npy'), rec)
            print(f'history: {len(rec)} records, heights today p1/50/99 {np.percentile(yn, [1, 50, 99]).round(1)} m, '
                  f'work {rec[:, 3].sum():.0f}')
    # lava tubes (tubes.py): caves in the volcanic pile, carved before the rock weathers and collapses
    import tubes
    tb = tubes.tubes(pile, up, E, roof, step, cfg.get('tubes'), log=print)
    # stream caves (conduits.py): where streams off the volcanic rock sink into soluble rock; carved as tubes are
    if cfg.get('conduits', {}).get('enabled') and 'stackMat' in d:
        import conduits, timeline
        solm = timeline.material_values(cfg, 'soluble', 0.0) > 0
        mats, thks = d['stackMat'], d['stackThk'].astype(np.float64)
        sol = np.zeros((H, W))
        on = np.ones((H, W), bool)
        for k in range(mats.shape[0]):
            on &= solm[mats[k]] & (thks[k] > 0)
            sol += np.where(on, thks[k], 0.0)
        # (the streams' way on without the grid's bias: Rho8, as the 2D bake's rivers. With the steepest of
        # eight, a conduit on an even slope ran dead straight at 45 degrees)
        r8, _ = hydro.receivers_rho8(f, sea, erode.rho8_field(f.shape, step))
        a8 = hydro.accumulate(order, r8, np.full(H * W, step * step / 1e6))
        tb = list(tb) + conduits.conduits(E, sea, sol, r8, a8, step, cfg['conduits'], log=print)
    tcc = (cfg.get('tubes') or {}).get('capture') or {}
    if os.path.exists(os.path.join(prep, 'captured.npy')):
        os.remove(os.path.join(prep, 'captured.npy'))   # (a stale mask must not outlive the setting)
    if tcc.get('enabled'):
        # streams fall into the thin-roofed tubes under them: the rock comes down to the tube's floor
        # (tubes.capture), and every field read from E follows
        E0 = E.copy()
        cap, slots, floor = tubes.capture(tb, E, soil, coarse, chan.reshape(H, W), step, tcc, log=print)
        tb = list(tb) + slots
        # the stream's outlet is the tube now: the base level comes down to its floor
        base = np.where(cap, np.minimum(base, floor), base)
        np.save(os.path.join(prep, 'captured.npy'), cap)
        dE = E0 - E
        height = E + soil
        S = S - dE
        base = np.minimum(base, E)
        for name, a in (('height', height), ('soil', soil), ('coarse', coarse), ('base', base), ('E', E), ('S', S)):
            np.save(os.path.join(prep, name + '.npy'), np.asarray(a, np.float32))
    np.savez(os.path.join(prep, 'tubes.npz'), *[x.astype(np.float64) for x in tb])
    # undercut banks: the floods cut sideways into the rock of the banks at their stage, most on the
    # outside of bends (bank_field; volume._notch cuts them as the waves' notches)
    bk = vol.get('banks') or {}
    if os.path.exists(os.path.join(prep, 'banks.npy')):
        os.remove(os.path.join(prep, 'banks.npy'))   # (a stale field must not outlive the setting)
    banks = None
    if bk.get('enabled'):
        rain = d['rain'].astype(np.float64) if 'rain' in d else np.ones((H, W))
        banks = bank_field(height, f, wet, rain, order, recv, chan.reshape(H, W), step, bk, log=print)
    # the hollow behind a fall's face (volume.falls: fall_field): its pool undercuts the face, into the same field
    fc = vol.get('falls') or {}
    fp = os.path.join(out, 'falls.npy')
    if os.path.exists(os.path.join(prep, 'faces.npy')):
        os.remove(os.path.join(prep, 'faces.npy'))   # (as the banks: no stale walls)
    if fc.get('enabled') and os.path.exists(fp):
        banks = fall_field(height, wet, np.load(fp), step, fc, cfg['lips']['blockMeters'], banks, log=print,
                           voxel=vol['voxelMeters'])
        if fc.get('wall'):
            fw = fall_faces(np.load(fp), fc)
            np.save(os.path.join(prep, 'faces.npy'), fw)
            print(f'falls: {len(fw)} faces stand as walls in the volume (the fields read through face_warp)')
    if banks is not None:
        np.save(os.path.join(prep, 'banks.npy'), banks)
    print(f'prepared {W}x{H}: saprolite p50/p90 on land {np.percentile(sap[~sea], [50, 90]).round(1)} m, '
          f'held by the base level {np.mean((base > E - thr * vref * sec) & ~sea) * 100:.1f}% of the land')
    return step, (H, W)


def _last(a):
    """(the distinct values of a, the index of each one's last occurrence)"""
    u, first = np.unique(a[::-1], return_index=True)
    return u, len(a) - 1 - first


def fall_field(height, water, falls, step, fc, block, into=None, log=None, voxel=0.0):
    """The hollow behind a fall (volume.falls): the falls standing at the end
    of the run (falls.npy: erode.falls_records, from lips) each scour a
    plunge pool at the foot of their face; the pool undercuts the face as far
    as it is deep (a bowl as wide as deep: poolCut x P, m at speed 1,
    so a soft bed under the lip is hollowed further: Rainbow Falls' cave on
    the Wailuku), from the pool's floor (the foot's ground - P) up through the
    splash zone (max(P, splashShare x the drop)). The face: every cell within
    faceMeters of the point between lip and foot, not under standing water.
    The pool deepens to a block (lips.blockMeters), the face falls into it and
    its rubble refills it: at the end of the run most pools are 0 (just
    fallen), so P is the cycle's mean, half a block, or the pool's own depth
    where deeper. Merged into into (bank_field's (H, W, 3)) as the deeper cut per cell."""
    H, W = height.shape
    out = np.zeros((H, W, 3), np.float32) if into is None else into
    r = fc['faceMeters']
    n = 0
    spray = fc.get('sprayMetersPerKyr', 0.0)
    ages = []
    for rec in falls:
        lx, lz, fx, fz, hd, P, B = rec[:7]
        back = rec[7] if len(rec) > 7 else 0.0
        age = rec[8] if len(rec) > 8 else 0.0
        P = max(P, 0.5 * block)
        fi, fj = int(np.clip(round(fz / step), 0, H - 1)), int(np.clip(round(fx / step), 0, W - 1))
        foot = float(height[fi, fj])
        # (the band reaches at least a voxel above the foot: the notch's front starts from open air above
        # the ground, and a band thinner than a voxel's layer is never sampled: no fall was ever cut)
        lo, hi = foot - P, foot + max(P, fc['splashShare'] * hd, voxel)
        # the pool's undercut, and the spray's: the splash zone weathers for as long as the face has stood
        # (since it last fell; the rock's speed in the volume makes a soft bed under a hard lip go furthest)
        cut = min(fc['poolCut'] * P + spray * age / 1000.0, fc['maxMeters'])
        ages.append(age)
        # (the face: between the samples, stepped back by r, where face_warp stands the wall)
        L = max(np.hypot(fx - lx, fz - lz), 1e-9)
        tf = max(0.5 - back / L, 0.05) if fc.get('wall') else 0.5
        mx, mz = lx + tf * (fx - lx), lz + tf * (fz - lz)
        i0, i1 = max(0, int((mz - r) / step)), min(H, int((mz + r) / step) + 2)
        j0, j1 = max(0, int((mx - r) / step)), min(W, int((mx + r) / step) + 2)
        yy, xx = np.mgrid[i0:i1, j0:j1]
        m = ((yy * step - mz) ** 2 + (xx * step - mx) ** 2 <= r * r) & ~water[i0:i1, j0:j1] & (out[i0:i1, j0:j1, 2] < cut)
        blk = out[i0:i1, j0:j1]
        blk[m] = (lo, hi, cut)
        n += 1
    if log:
        log(f'falls: {n} of {len(falls)} with a pool undercut their faces; pools p50/max '
            f'{np.median(falls[:, 5]) if len(falls) else 0:.1f} / {falls[:, 5].max() if len(falls) else 0:.1f} m, drops p50/max '
            f"{np.median(falls[:, 4]) if len(falls) else 0:.0f} / {falls[:, 4].max() if len(falls) else 0:.0f} m; the faces' ages p50/max "
            f'{np.median(ages) if ages else 0:.0f} / {max(ages) if ages else 0:.0f} yr')
    return out


def bank_field(height, f, water, rain, order, recv, chan, step, bk, log=None):
    """Undercut banks (volume.banks): where a stream's floods cut sideways
    into the rock of its banks. A stream cuts down and sideways at once;
    under steady incision its water stands at any one height for as long as
    the bed takes to cut a flood's depth, so the notch the floods leave at
    that height is (lateral rate / vertical rate) x the flood's depth deep
    (lateralRatio), most on the outside of a bend: the lateral attack goes
    as 1 - cos of the turn (Langston & Tucker 2018), straightShare of it on
    a straight reach. The flood: floodRatio x the mean flow (rain-weighted
    area) in the channel the mean flow keeps (width widthPerSqrtCms x
    sqrt(mean Q), at least minWidth), its depth
    by Manning (manningN, the slope over bendMeters up and down the stream).
    Per 2D cell (H, W, 3) float32: (the stage band's bottom, its top, metres
    of cut at speed 1): the channel cell and its eight neighbours, each
    neighbour by how far it lies on the bend's outer side; where two
    channels reach a cell the deeper cut. Channels: chan and at least
    minAreaKm2 draining, not under standing water (lakes, the sea)."""
    H, W = height.shape
    import hydro
    N = H * W
    Q = hydro.accumulate(order, recv, (np.maximum(rain, 0) * step * step).ravel()) / 3.15576e7   # m3/s, mean
    area = hydro.accumulate(order, recv, np.full(N, step * step / 1e6))
    on = chan.ravel() & ~water.ravel() & (area >= bk['minAreaKm2']) & (recv >= 0)
    # the main donor of each cell (its largest upstream neighbour): the way up the stream
    idx = np.flatnonzero(on)
    idx = idx[np.argsort(area[idx], kind='stable')]
    md = np.full(N, -1, np.int64)
    r_, l_ = _last(recv[idx])
    md[r_] = idx[l_]   # (ascending area: the largest donor)
    c = np.flatnonzero(on)
    k = max(1, int(round(bk['bendMeters'] / step)))
    up, dn = c.copy(), c.copy()
    for _ in range(k):
        nu = md[up]
        up = np.where(nu >= 0, nu, up)
        nd_ = recv[dn]
        dn = np.where(nd_ >= 0, nd_, dn)
    cy, cx = (c // W).astype(np.float64), (c % W).astype(np.float64)
    ay, ax = cy - up // W, cx - up % W   # in: from upstream to here
    by, bx = dn // W - cy, dn % W - cx   # out: from here downstream
    la, lb = np.hypot(ay, ax), np.hypot(by, bx)
    ok = (la > 0) & (lb > 0)
    la, lb = np.maximum(la, 1e-9), np.maximum(lb, 1e-9)
    ay, ax, by, bx = ay / la, ax / la, by / lb, bx / lb
    bend = np.where(ok, 1 - (ay * by + ax * bx), 0.0)
    # the outer side: away from the turn (the out direction minus the in points to the inside)
    oy, ox = -(by - ay), -(bx - ax)
    lo_ = np.maximum(np.hypot(oy, ox), 1e-9)
    oy, ox = oy / lo_, ox / lo_
    fr = f.ravel()
    slope = np.maximum((fr[up] - fr[dn]) / (np.maximum(la + lb, 1) * step), 1e-4)
    Qf = bk['floodRatio'] * Q[c]
    # the channel is as wide as its usual flow makes it (as the run's floods: erode.flood_factor); a
    # flood rises in it (a gorge's walls hold it). (A width for the flood itself spread it as a sheet
    # over an alluvial plain: 0.1 m deep on a 5 km2 stream, nothing a voxel could hold)
    w = np.maximum(bk['widthPerSqrtCms'] * np.sqrt(Q[c]), bk['minWidth'])
    D = (Qf * bk['manningN'] / (w * np.sqrt(slope))) ** 0.6
    cut = bk['lateralRatio'] * D
    bed = height.ravel()[c]
    out = np.zeros((H, W, 3), np.float32)
    rows = []
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            yy, xx = (c // W) + dy, (c % W) + dx
            inb = (yy >= 0) & (yy < H) & (xx >= 0) & (xx < W)
            if dy == 0 and dx == 0:
                side = np.ones(len(c))
            else:
                side = np.maximum(0.0, (dy * oy + dx * ox) / math.hypot(dy, dx))
            m = cut * (bk['straightShare'] + bend * side)
            sel = inb & (m > 0)
            rows.append((yy[sel] * W + xx[sel], bed[sel], bed[sel] + D[sel], m[sel]))
    tgt = np.concatenate([r[0] for r in rows])
    lo = np.concatenate([r[1] for r in rows])
    hi = np.concatenate([r[2] for r in rows])
    m = np.concatenate([r[3] for r in rows])
    keep = ~water.ravel()[tgt]
    tgt, lo, hi, m = tgt[keep], lo[keep], hi[keep], np.minimum(m[keep], bk['maxMeters'])
    o = np.lexsort((tgt, m))   # (ascending cut: the deepest written last; ties by cell, deterministic)
    flat = out.reshape(N, 3)
    t_, l_ = _last(tgt[o])
    o = o[l_]
    flat[t_, 0], flat[t_, 1], flat[t_, 2] = lo[o], hi[o], m[o]
    if log:
        log(f'banks: {len(c)} channel cells; flood depth p50/p90/max {np.percentile(D, [50, 90]).round(2)} / {D.max():.1f} m, '
            f'bend p50/p90 {np.percentile(bend, [50, 90]).round(2)}; cut p50/p90/max on cells '
            f'{np.percentile(flat[:, 2][flat[:, 2] > 0], [50, 90]).round(2)} / {flat[:, 2].max():.1f} m')
    return out


def _drain_level(order, recv, chan, lvl, f, W):
    """Per cell: the level of the channel its water reaches. Water spreads to
    every lower neighbour (not only the steepest), so a cell's outlet is the
    highest channel any of them reaches: a slope beside a river drains into
    the river even where its steepest path runs alongside it to a junction far
    below. Lowest first, so every lower neighbour is done before the cell."""
    from numba import njit

    @njit(cache=False)
    def run(order, recv, chan, lvl, f, W):
        n = order.shape[0]
        out = lvl.copy()
        done = np.zeros(n, np.bool_)
        for t in range(n):
            i = order[t]
            done[i] = True
            if chan[i] or recv[i] < 0:
                continue
            best = out[recv[i]]
            y, x = i // W, i % W
            for dy in range(-1, 2):
                for dx in range(-1, 2):
                    yy, xx = y + dy, x + dx
                    if (dy == 0 and dx == 0) or yy < 0 or xx < 0 or xx >= W or yy * W + xx >= n:
                        continue
                    j = yy * W + xx
                    if done[j] and f[j] < f[i] and out[j] > best:
                        best = out[j]
            out[i] = best
        return out
    return run(order, recv, chan, lvl, f, W)


# ------------------------------------------------------------------ chunks

G = {}


def _init(out, cfg, step, shape):
    prep = os.path.join(out, 'volume-prep')
    G.update(cfg=cfg, step=step, shape=shape, out=out,
             **{n: np.load(os.path.join(prep, n + '.npy'), mmap_mode='r') for n in ('S', 'cosT', 'thr', 'up', 'roof', 'pile', 'base', 'height', 'E', 'sap', 'rotted')})
    G['P'] = geology.rock_params(cfg['geology'])
    G['cfg_pre'] = prepass_cfg(cfg)
    for k in range(STACK_K):
        for q in 'ths':
            fp = os.path.join(prep, f'stk_{q}{k}.npy')
            if os.path.exists(fp):
                G[f'stk_{q}{k}'] = np.load(fp, mmap_mode='r')
    hp = os.path.join(prep, 'hist.npy')
    G['hist'] = np.load(hp, mmap_mode='r') if os.path.exists(hp) else None   # (shared, not copied per worker)
    tp = os.path.join(prep, 'tubes.npz')
    G['tubes'] = list(np.load(tp).values()) if os.path.exists(tp) else []
    cp = os.path.join(prep, 'captured.npy')
    G['captured'] = np.load(cp, mmap_mode='r').astype(np.float32) if os.path.exists(cp) else None
    bp = os.path.join(prep, 'banks.npy')
    G['banks'] = np.load(bp, mmap_mode='r') if os.path.exists(bp) else None
    fp = os.path.join(prep, 'faces.npy')
    G['faces'] = np.load(fp) if os.path.exists(fp) else None
    if G['banks'] is not None:
        for q in range(3):
            G[f'banks{q}'] = G['banks'][:, :, q]


def fall_faces(falls, fc):
    """The falls' faces as walls (volume.falls.wall): (n, 7) float64 rows of
    lip x, z, the unit vector lip -> foot, the link's length L (m), where
    along it the face stands (tf, 0..1) and the half-width of full warp (m)."""
    rows = []
    for rec in falls:
        lx, lz, fx, fz, hd = rec[:5]
        r = rec[7] if len(rec) > 7 else 0.0
        L = float(np.hypot(fx - lx, fz - lz))
        if L <= 0:
            continue
        # the face between the two samples (the cells' shared edge), stepped back by what its falls took
        tf = max(0.5 - r / L, 0.05)
        rows.append([lx, lz, (fx - lx) / L, (fz - lz) / L, L, tf, fc['faceMeters']])
    return np.array(rows, np.float64).reshape(-1, 7)


def face_warp(X, Z):
    """Where the 2D grid has a fall, the ground between its lip and its foot
    is the grid's guess: interpolated, a 2D link's drop is a slope (a 50 m
    fall over a 15 m link: ~73 deg in the samples, 17-58 deg at a lab's
    30 m), but a fall is a wall. So the volume reads its fields through a
    warp: a point between the two samples on the lip's side of the face
    reads the ground at the lip's cross-line (the lip's rock carried to the
    face), on the foot's side the ground at the foot's; the face stands where
    the two meet. Full within halfWidth of the stream's line, fading to
    none at twice that (the warp moves points only along the stream)."""
    Fw = G.get('faces')
    if Fw is None or not len(Fw):
        return X, Z
    X = np.array(X, np.float64)
    Z = np.array(Z, np.float64)
    x0, x1, z0, z1 = X.min(), X.max(), Z.min(), Z.max()
    # (where two falls' bands overlap, two lips side by side in one head, the nearer stream's warp: warps
    # applied one after the other would move a point twice)
    best, bestv = np.zeros(X.shape), np.full(X.shape, np.inf)
    sx, sz = np.zeros(X.shape), np.zeros(X.shape)
    for lx, lz, dx, dz, L, tf, R in Fw:
        if lx < x0 - L - 2 * R or lx > x1 + L + 2 * R or lz < z0 - L - 2 * R or lz > z1 + L + 2 * R:
            continue
        px, pz = X - lx, Z - lz
        t = (px * dx + pz * dz) / L
        v = np.abs(-px * dz + pz * dx)
        w = np.clip((2 * R - v) / R, 0, 1) * ((t > 0) & (t < 1))
        # (nearer: the larger weight, then the smaller distance off the stream's line)
        m = (w > 0) & ((w > best) | ((w == best) & (v < bestv)))
        if not m.any():
            continue
        sh = np.where(t < tf, -t, 1 - t) * L * w     # (to the lip's line behind the face, to the foot's ahead of it)
        best = np.where(m, w, best)
        bestv = np.where(m, v, bestv)
        sx = np.where(m, sh * dx, sx)
        sz = np.where(m, sh * dz, sz)
    return X + sx, Z + sz


def _sample(name, X, Z, order):
    a = G[name]
    step = G['step']
    X, Z = face_warp(X, Z)
    r0 = max(0, int(Z.min() / step) - 3); r1 = min(a.shape[0], int(Z.max() / step) + 5)
    c0 = max(0, int(X.min() / step) - 3); c1 = min(a.shape[1], int(X.max() / step) + 5)
    sub = np.asarray(a[r0:r1, c0:c1], np.float64)
    at = [Z / step - r0, X / step - c0]
    v = nd.map_coordinates(sub, at, order=order, mode='nearest')
    if order > 1:
        # cubic, but never past the samples around it: at a step (the soil
        # apron at the shore drops ~200 m in one sample) a cubic rings, and
        # stood a row of spikes up to 45 m out of the sea along every coast
        lo = nd.map_coordinates(nd.minimum_filter(sub, 3), at, order=0, mode='nearest')
        hi = nd.map_coordinates(nd.maximum_filter(sub, 3), at, order=0, mode='nearest')
        v = np.clip(v, lo, hi)
    return v


def chunk_cells(cfg):
    vol = cfg['volume']
    h = vol['voxelMeters']
    margin = int(math.ceil((vol['weatherMeters'] + vol['waves']['meters']) * vol['weatherSpeed'][0] / h)) + 3
    return h, vol['chunkCells'], margin


def prepass_cfg(cfg):
    """The settings of the offset pre-pass (`volume.offsetPrepassMeters`: its
    voxel size; chunks as wide in metres as the main pass's), or None."""
    pm = cfg['volume'].get('offsetPrepassMeters')
    if not pm:
        return None
    import copy
    c = copy.deepcopy(cfg)
    v = c['volume']
    v['chunkCells'] = max(8, int(round(v['chunkCells'] * v['voxelMeters'] / pm)))
    v['voxelMeters'] = pm
    return c


def _cache(out, cx, cz):
    return os.path.join(out, 'volume-cache', f'{cx}_{cz}.npz')


def _ring(cfg):
    """Columns cached around a chunk's core: enough for the fissure fill
    (a closing over fissureMeters) to come out the same on both sides of a
    chunk border, plus one for the surface."""
    vol = cfg['volume']
    return 2 * int(math.ceil(vol['loose']['fissureMeters'] / (2 * vol['voxelMeters']))) + 1


def history_fields(X, Z, h, cfg, ylo, yhi, soluble):
    """The waves' work at every waterline of the run around a chunk: HW
    (n, n, nw) per column and height today (y0 + q h), each record over its
    evolution cell, its height spread by the band (Gaussian, bandMeters),
    and spread over spreadMeters as a maximum (the rock behind the shore
    cell the work was recorded on: a square, separable max filter); CW the
    work summed and faded inland over the lens margin (karstCaves.marginMeters,
    Gaussian), only where the chunk has soluble rock. float32. None where no
    record is near."""
    rec = G.get('hist')
    if rec is None:
        return None
    wv, kc = cfg['volume']['waves'], cfg['volume'].get('karstCaves') or {}
    lens = kc.get('marginMeters', 0) if (kc.get('enabled') and soluble) else 0
    pad = max(wv['spreadMeters'], 3 * lens) + 60
    x0, x1, z0, z1 = X.min() - pad, X.max() + pad, Z.min() - pad, Z.max() + pad
    a, b = np.searchsorted(rec[:, 0], [z0, z1])
    r = np.asarray(rec[a:b])
    r = r[(r[:, 1] >= x0) & (r[:, 1] <= x1)]
    band = wv['bandMeters']
    r = r[(r[:, 2] > ylo - 3 * band) & (r[:, 2] < yhi + 3 * band)]
    if not len(r):
        return None
    y0 = math.floor((r[:, 2].min() - 3 * band) / h) * h
    nw = int(math.ceil((r[:, 2].max() + 3 * band - y0) / h)) + 1
    n = X.shape[0]
    pc = int(math.ceil(pad / h))
    N = n + 2 * pc
    Wp = np.zeros((N, N, nw), np.float32)
    volume.splat_history(Wp, np.ascontiguousarray(r), float(X[0, 0]), float(Z[0, 0]), float(h), pc, float(y0), float(band))

    def spread(rad):
        out = nd.maximum_filter1d(Wp, 2 * rad + 1, axis=0, mode='constant')
        out = nd.maximum_filter1d(out, 2 * rad + 1, axis=1, mode='constant')
        return np.ascontiguousarray(out[pc:pc + n, pc:pc + n])
    HW = spread(int(round(wv['spreadMeters'] / h)))
    CW = (np.ascontiguousarray(nd.gaussian_filter(Wp, (lens / h, lens / h, 0), mode='constant', truncate=3.0)[pc:pc + n, pc:pc + n])
          if lens > 0 else np.zeros((n, n, 1), np.float32))
    del Wp
    return HW, CW, float(y0)


def rock_chunk(args):
    """Pass 1: the rock of one chunk, weathered (volume.weather), with no
    loose material on it. Its field (core columns and a ring of one) is
    cached as int8; returns the rock's top per core column. The pass runs in
    its own frame: the front, attacking from the sides too, ends below the
    2D bedrock by the rock's offset (bias, from the pre-pass), and the rock
    is moved up by it afterwards (shift_columns). So everything the pass
    compares heights with is put in that frame first: the 2D bedrock (the
    layers and saprolite under it), the base level, the sea floor, the
    waterlines and the 2D ground (the waves' notch). With pre (the offset
    pre-pass, coarser voxels): no offset yet, no waves, nothing cached."""
    cx, cz, waves, pre = args
    cfg = G['cfg_pre'] if pre else G['cfg']
    vol, geo = cfg['volume'], cfg['geology']
    h, C, M = chunk_cells(cfg)
    i0, j0 = cx * C - M, cz * C - M
    n = C + 2 * M + 1
    X = np.broadcast_to(((i0 + np.arange(n)) * h)[:, None], (n, n)).copy()   # [i, j]
    Z = np.broadcast_to(((j0 + np.arange(n)) * h)[None, :], (n, n)).copy()
    S = _sample('S', X, Z, 3)
    sea_floor = vol['seaFloorMeters']
    if pre:
        bias = np.zeros_like(S)
    else:
        if 'bias' not in G:
            G['bias'] = np.load(os.path.join(G['out'], 'volume-prep', 'bias.npy'), mmap_mode='r')
        bias = _sample('bias', X, Z, 1)
    if S.max() < sea_floor and _sample('height', X, Z, 1).max() < sea_floor:
        # open sea: nothing but the sea floor, hidden under the sea. (The ground, not just the rock: a delta
        # built out over a deep bay stands as land on rock far below the sea floor, and with the rock alone
        # its chunks were skipped as open sea: holes in the land, square, a chunk wide.)
        return None
    cosT = np.clip(_sample('cosT', X, Z, 1), 0.05, 1)
    thr = np.maximum(_sample('thr', X, Z, 1), 0) * G.get('thrScale', 1.0)   # (a share of the time: diag/volume_film.py)
    up, roof = _sample('up', X, Z, 1), _sample('roof', X, Z, 1)
    vs, vh = vol['weatherSpeed']
    wv = vol['waves']
    lo = (S - (thr.max() + wv['meters']) * vs / cosT).min()
    if waves and G.get('hist') is not None and wv.get('fromHistory'):
        # down to the lowest waterline of the run near this chunk (and the rock's offset: tens of metres)
        rec = G['hist']
        a_, b_ = np.searchsorted(rec[:, 0], [Z.min() - 400, Z.max() + 400])
        loc = rec[a_:b_]
        loc = loc[(loc[:, 1] >= X.min() - 400) & (loc[:, 1] <= X.max() + 400)]
        if len(loc):
            lo = min(lo, loc[:, 2].min() - 3 * wv['bandMeters'] - 60)
    lo = max(lo, sea_floor + bias.min()) - 3 * h
    # room above for the loose material (its surface can stand above the rock it rests on)
    hi = max(_sample('height', X, Z, 1).max(), S.max()) + vol['loose']['headroomMeters'] + 3 * h
    k0 = int(math.floor(lo / h))
    ny = int(math.ceil(hi / h)) - k0 + 1
    folded, vj, und, opn, blk = erode.rock_frame(X, Z, geo, _sample('pile', X, Z, 1), vol.get('dikeFootprintVoxels', 0) * h)
    rch = [_sample('sap', X, Z, 1), _sample('rotted', X, Z, 1), np.full((n, n), cfg['saprolite']['strength'])]
    for k in range(STACK_K):
        if f'stk_t{k}' in G:
            rch += [_sample(f'stk_t{k}', X, Z, 1), _sample(f'stk_h{k}', X, Z, 0), _sample(f'stk_s{k}', X, Z, 0)]
    R = np.ascontiguousarray(np.stack(rch, axis=-1))
    # lava tubes by their depth under the rock's top (the rock pass weathers
    # from above the 2D bedrock and is moved onto it afterwards: a tube keeps
    # its depth below the top, whatever the offset): index k is y - top = (k - nd) h
    nd_ = int(math.ceil(cfg['tubes']['maxDepthMeters'] / h)) if cfg.get('tubes') else 1
    air = np.zeros((n, n, nd_), np.bool_)
    if G['tubes']:
        import tubes
        if 'tubes_rel' not in G:
            # (the same for every chunk: once per worker. Converting the whole grid to float64 per tube
            # per chunk was ~0.9 s of every chunk, half of each pre-pass chunk)
            E64 = np.asarray(G['E'], np.float64)
            tl = []
            for T_ in G['tubes']:
                T_ = T_.copy()
                T_[:, 1] -= nd.map_coordinates(E64, [T_[:, 2] / G['step'], T_[:, 0] / G['step']], order=1)
                tl.append(T_)
            G['tubes_rel'] = tl
        tubes.carve(air, G['tubes_rel'], float(X[0, 0]), float(Z[0, 0]), -nd_, h)
    HW = CW = np.zeros((n, n, 1), np.float32)
    NP = np.zeros(6)
    if waves:
        LG = np.ascontiguousarray(np.stack([np.zeros_like(bias), _sample('height', X, Z, 1) + bias, bias], axis=-1))
        sol = R.shape[2] > 3 and bool((R[:, :, 5::3] > 0.5).any())
        hf = history_fields(X, Z, h, cfg, (k0 * h) - bias.max(), (k0 + ny) * h - bias.min(), sol) if wv.get('fromHistory') else None
        if hf is not None:
            HW, CW, y0 = hf
            kc = vol.get('karstCaves') or {}
            NP = np.array([wv['metersPerWork'], wv['meters'], 1.0, y0,
                           kc.get('maxShare', 0.0) if kc.get('enabled') else 0.0, kc.get('cellMeters', 6.0),
                           kc.get('workScale', 1.0), wv.get('quarryContrast', 1.0)], np.float64)
    else:
        LG = np.zeros((n, n, 3))
    # undercut banks (volume.banks: bank_field): the floods' stage and cut beside each column, by the 2D cell
    BK = np.zeros((n, n, 3), np.float32)
    if waves and G.get('banks') is not None:
        BK = np.ascontiguousarray(np.stack([_sample(f'banks{q}', X, Z, 0) for q in range(3)], axis=-1), np.float32)
        if BK[:, :, 2].max() * vs >= 0.5 * h:   # (a cut the softest rock reaches a voxel with)
            if NP[2] == 0:
                NP = np.array([0.0, 0.0, 1.0, 0.0, 0.0, 6.0, 1.0, 1.0])   # (no waves here: the banks alone)
        else:
            BK[:] = 0
    # (the sea floor's solid fill and the base level per column, in the pass's frame; the scalar floor under all)
    base_p = np.maximum(_sample('base', X, Z, 1), sea_floor) + bias
    f, fallen = volume.weather(X, Z, S, cosT, thr, np.full((n, n), -1e9), up, folded, vj, und, opn, blk, roof, G['P'],
                               float(h), k0, ny, float(vs), float(vh), float(sea_floor + bias.min()),
                               LG,
                               np.array(vol['collapse']['cantileverMeters'], np.float64), base_p,
                               _sample('E', X, Z, 1) + bias, R, air, HW, CW, NP, BK)
    if pre:
        top = volume.rock_top(np.ascontiguousarray(f), k0, h)[M:M + C, M:M + C]
        return (X[M:M + C, M:M + C].ravel(), Z[M:M + C, M:M + C].ravel(), top.ravel(), f.size,
                fallen[M:M + C, M:M + C].ravel())
    if G.get('film'):   # (diag/volume_film.py: the field itself, nothing cached)
        return f, fallen, k0, X, Z
    r = _ring(cfg)
    core = f[M - r:M + C + r + 1, M - r:M + C + r + 1]
    lim = 2 * h
    np.savez_compressed(_cache(G['out'], cx, cz), q=np.round(np.clip(core / lim, -1, 1) * 127).astype(np.int8), k0=k0)
    top = volume.rock_top(np.ascontiguousarray(f), k0, h)
    # a slot narrower than fissureMeters is jammed with blocks from its walls
    # (as in the surface pass): the loose material rests on that, not in it
    if vol['loose']['fissureMeters'] > 0:
        k = _ring(cfg)
        top = np.where(top > -1e8, nd.grey_closing(top, size=(k, k)), top)
    top = top[M:M + C, M:M + C]
    return (X[M:M + C, M:M + C].ravel(), Z[M:M + C, M:M + C].ravel(), top.ravel(), f.size,
            fallen[M:M + C, M:M + C].ravel())


def surface_chunk(args):
    """Pass 3: the cached rock with the settled loose material on it
    (between just under the rock's top and the loose surface L), as a mesh."""
    cx, cz, NX, NZ = args
    g = ground_field(cx, cz)
    if g is None:
        return None
    f, k0, i0, j0, r, L, depth, share = g
    cfg = G['cfg']
    vol = cfg['volume']
    h, C, M = chunk_cells(cfg)
    keys, pos, tris = volume.surface(f, i0, j0, k0, r, r, C, float(h), NX, NZ)
    if not len(tris):
        return None
    attr = vertex_ground(pos, i0, j0, h, L, depth, share)
    gi, gj = keys % NX, (keys // NX) % NZ
    edge = lambda g, c: (g == c * C - 1) | (g == c * C + C - 1)
    sim = vol['simplify']
    locked = edge(gi, cx) | edge(gj, cz) | waterline(pos, tris, gi, gj, (sim.get('shoreHoldMeters') or 0) / vol['voxelMeters'])
    tris = volume.decimate(pos, tris, locked, sim['toleranceMeters'], sim['maxEdgeMeters'], vol['seaFloorMeters'] + 0.5, sim['iterations'])
    if not len(tris):
        return None   # (all of it the sea floor's fill, dropped by the simplifier)
    return compact(keys, pos, tris, attr) + (f.size,)


def ground_field(cx, cz):
    """The solid ground of one chunk in the final frame: the cached rock
    (moved by the rock's offset, never below the base level) with the loose
    material on it, as a field (rock and loose < 0), for the surface pass and
    for anything that reads the volume (diag/volwater.py). Returns (f, k0,
    i0, j0, r, L, depth, share) or None where nothing was cached (open sea)."""
    path = _cache(G['out'], cx, cz)
    if not os.path.exists(path):
        return None
    cfg = G['cfg']
    vol = cfg['volume']
    h, C, M = chunk_cells(cfg)
    d = np.load(path)
    lim = 2 * h
    f = d['q'].astype(np.float32) / 127 * lim
    k0 = int(d['k0'])
    if 'L' not in G:
        for name in ('L', 'mantle', 'loose', 'looseCoarse', 'bias'):
            G[name] = np.load(os.path.join(G['out'], 'volume-prep', name + '.npy'), mmap_mode='r')
    r = _ring(cfg)
    i0, j0 = cx * C - r, cz * C - r
    n = f.shape[0]
    X = np.broadcast_to(((i0 + np.arange(n)) * h)[:, None], (n, n))
    Z = np.broadcast_to(((j0 + np.arange(n)) * h)[None, :], (n, n))
    # the rock's form centred on the 2D bedrock surface (rock_offset), never below the base level
    f = shift_columns(f, _sample('bias', X, Z, 1) / h, lim)
    yk = (k0 + np.arange(f.shape[2])) * h
    held = np.clip(yk[None, None, :] - _sample('base', X, Z, 1)[:, :, None], -lim, lim)
    if vol.get('baseLevelVoids', 'keep') == 'fill':
        f = np.minimum(f, held).astype(np.float32)
    else:
        # the base level holds the open ground (no column's top below the channel it drains to), not the
        # voids under rock: a lava tube, a notch, the space under a ledge were never cut by the weathering
        # front the base level limits, and filling them took ~85% of the tubes' void out of the ground
        top0 = volume.rock_top(np.ascontiguousarray(f), k0, h)
        f = np.where(yk[None, None, :] >= top0[:, :, None] - h, np.minimum(f, held), f).astype(np.float32)
    L = _sample('L', X, Z, 1)
    # a stream captured by the tube under it (tubes.capture) flushes the fallen roof: no loose layer
    # there, no fill to the old ground, no jammed slot
    capc = _sample('captured', X, Z, 0) > 0.5 if G.get('captured') is not None else None
    L0 = L
    if capc is not None:
        L = np.where(capc, -1e9, L)
    settled = L
    top = volume.rock_top(f, k0, h)
    rock = top > -1e8
    # the mantle on each column's rock, but not where the rock is steeper
    # than loose material can rest (it slides off: bare faces)
    gx, gz = np.gradient(np.where(rock, top, L), h)
    tan = cfg['talusSlope']
    rest = np.clip((1.25 * tan - np.hypot(gx, gz)) / (0.5 * tan), 0, 1)
    mantled = np.where(rock, top + _sample('mantle', X, Z, 1) * rest, L)
    if capc is not None:
        mantled = np.where(capc & rock, top, mantled)
    L = np.maximum(L, mantled)
    if capc is not None:
        L = np.where(capc & ~rock, L0, L)   # (no rock in the column: its loose surface as it was)
    # fissures: a slot in the rock narrower than fissureMeters (an open joint
    # weathered in) is jammed full of the blocks that fall from its walls
    jammed = L
    if vol['loose']['fissureMeters'] > 0:
        k = 2 * int(math.ceil(vol['loose']['fissureMeters'] / (2 * h))) + 1
        jammed = nd.grey_closing(np.where(rock, top, L), size=(k, k))
        if capc is not None:
            jammed = np.where(capc, L, jammed)
        L = np.maximum(L, jammed)
    # the ground in each column (the hand-off to what grows and the colours):
    # how deep the loose material is over the rock, and how much of it is
    # blocks and gravel. The settled layer has its own mix; the mantle is soil
    # formed in place (fines); a jammed fissure is blocks.
    depth = np.where(rock, np.maximum(L - top, 0.0), np.maximum(L - k0 * h, 0.0))
    mix = np.clip(_sample('looseCoarse', X, Z, 1) / np.maximum(_sample('loose', X, Z, 1), 1e-6), 0, 1)
    share = np.where(L <= settled + 1e-3, mix, np.where(L <= mantled + 1e-3, 0.0, 1.0))
    ny = f.shape[2]
    need = int(math.ceil(L.max() / h)) - k0 + 3
    if need > ny:   # (headroom too small: more air on top)
        f = np.concatenate([f, np.full((n, n, need - ny), lim, np.float32)], axis=2)
        ny = need
    y = (k0 + np.arange(ny)) * h
    # the loose material, from just under the rock's top up to L (or the
    # mantle on it), is solid;
    # under the rock's top the rock decides (overhangs and caves stay open)
    band = np.maximum(y[None, None, :] - L[:, :, None], (top[:, :, None] - 2 * h) - y[None, None, :])
    f = np.ascontiguousarray(np.clip(np.minimum(f, band), -lim, lim), np.float32)
    return f, k0, i0, j0, r, L, depth, share


def shift_columns(f, s, lim):
    """The field with each column's content moved down by s (n, n) samples
    (up where s < 0): new f(k) = old f(k + s), linear between samples; past
    the top it is air, past the bottom rock."""
    ny = f.shape[2]
    kf = np.arange(ny)[None, None, :] + s[:, :, None]
    k0 = np.floor(kf).astype(np.int64)
    t = (kf - k0).astype(np.float32)
    a = np.take_along_axis(f, np.clip(k0, 0, ny - 1), axis=2)
    b = np.take_along_axis(f, np.clip(k0 + 1, 0, ny - 1), axis=2)
    out = a * (1 - t) + b * t
    out = np.where(kf > ny - 1, lim, out)
    out = np.where(kf < 0, -lim, out)
    return out.astype(np.float32)


def vertex_ground(pos, i0, j0, h, L, depth, share):
    """The ground at each vertex of a chunk's surface (before it is
    simplified: a vertex keeps its voxel cell's values wherever it moves).
    Of the four columns around the vertex, the one whose ground surface L is
    nearest the vertex's height decides: within a voxel of it, the vertex is
    that column's ground (its loose depth, and coarse share); further off
    (a face, an overhang's underside) it is the rock. Returns (n, 2) float32:
    loose depth (m), coarse depth (m)."""
    fi, fj = pos[:, 0] / h - i0, pos[:, 2] / h - j0
    n0, n1 = L.shape
    best = np.full(len(pos), np.inf)
    out = np.zeros((len(pos), 2), np.float32)
    for di in (0, 1):
        for dj in (0, 1):
            ii = np.clip(np.floor(fi).astype(np.int64) + di, 0, n0 - 1)
            jj = np.clip(np.floor(fj).astype(np.int64) + dj, 0, n1 - 1)
            off = np.abs(pos[:, 1] - L[ii, jj])
            take = off < best
            best = np.where(take, off, best)
            d = depth[ii, jj]
            out[take, 0] = d[take]
            out[take, 1] = (d * share[ii, jj])[take]
    out[best > h] = 0.0
    return out


def rock_offset(E, Rmean, has, step, meters):
    """How far the weathered rock's mean top stands from the 2D bedrock
    surface (Rmean - E), smoothed over `meters` (a normalised Gaussian over
    the cells `has`), 0 where there are none near."""
    w = has.astype(np.float64)
    s = meters / step
    num = nd.gaussian_filter(np.where(has, Rmean - E, 0.0), s)
    den = nd.gaussian_filter(w, s)
    return np.where(den > 1e-3, num / np.maximum(den, 1e-3), 0.0) * (den > 1e-3)


def settle_loose(out, cfg, step, Rmin, Rmean):
    """Pass 2: the loose material on the weathered rock. The 2D bake's loose
    layer (its soil and blocks), what the weathering loosened where the
    ground is too gentle to shed it (`loose.keepSlope`), the rock that
    steep ground sheds as blocks (`loose.shedFall`), and the rock that
    collapsed are poured on the rock's top (the
    lowest of each cell's columns: what lies in a cell gathers in its
    lowest part) and settle at their angle of repose (talusSlope fines ..
    coarse.reposeSlope); what reaches a channel, lake or the sea is carried
    away (volume.settle). Saves L (the loose surface), loose and
    looseCoarse (its depth and how much of it is blocks)."""
    lc = cfg['volume']['loose']
    prep = os.path.join(out, 'volume-prep')
    ld = lambda n: np.load(os.path.join(prep, n + '.npy')).astype(np.float64)
    E, soil, coarse, sink = ld('E'), np.maximum(ld('soil'), 0), np.maximum(ld('coarse'), 0), ld('sink') > 0.5
    # below seaFloorMeters the volume is solid fill, so the 2D bake's loose layer that lay below
    # that level is inside it: only what stood above it is poured. (All of it was poured on the
    # fill: a deep basin's 80 m of sediment stood 50 m out of the sea as land, 12 km2 of phantom
    # islands with straight edges.)
    hidden = np.minimum(soil, np.maximum(cfg['volume']['seaFloorMeters'] - E, 0))
    coarse = coarse * (1 - hidden / np.maximum(soil, 1e-9))
    soil = soil - hidden
    # and the rock the loose material lies on is no lower than that fill's top (poured on the
    # true rock top far below it, a deep basin's sediment sat 100+ m under the sea bed it
    # formed: holes in the mesh along the lagoons)
    Rmin = np.maximum(Rmin, cfg['volume']['seaFloorMeters'])
    # what the weathering loosened below the 2D bedrock surface stays where
    # the ground is too gentle to shed it (regolith in place) and is washed
    # out where it is steep (keepSlope: kept fully below the first, none above
    # the second); rock that collapsed lands as blocks
    sec = 1 / np.clip(ld('cosT'), 0.05, 1)
    keep = 1 - smooth(lc['keepSlope'][0], lc['keepSlope'][1], np.sqrt(sec * sec - 1))
    fallen = ld('fallen') if os.path.exists(os.path.join(prep, 'fallen.npy')) else 0.0
    # (rotted in place: it fills the cell from its lowest rock up to the 2D
    # bedrock surface, so trenches the front cut under gentle ground are full)
    kept = keep * np.maximum(E - Rmin, 0)
    # on steep ground the weathered rock isn't held: it falls (`shedFall` of
    # it as blocks, the rest washed off as fines) and is poured with the rest,
    # so it settles at the foot (scree cones and aprons below cliffs and gullies)
    shed = (1 - keep) * np.maximum(E - Rmin, 0) * lc.get('shedFall', 0.0)
    # a channel keeps the bed it flows on (alluvium, valley fill); debris that
    # lands in it, or slides into it, is carried away
    kept, fallen, shed = np.where(sink, 0.0, kept), np.where(sink, 0.0, fallen), np.where(sink, 0.0, shed)
    fallen = fallen + shed
    print(f'scree: {shed.sum() * step * step / 1e9:.3f} km3 of weathered rock shed off steep ground as blocks')
    debris = kept + fallen
    t = soil + debris
    # rotted rock loosens to fines, fresh rock to blocks; what fell is blocks
    rotted = ld('rotted') if os.path.exists(os.path.join(prep, 'rotted.npy')) else 0.0
    g = np.minimum(coarse, soil) + kept * (1 - rotted) + fallen
    t0, d0 = t.sum(), debris.sum()
    tv = time.time()
    gone, moves = volume.settle(Rmin, t, g, sink, cfg['talusSlope'], cfg['coarse']['reposeSlope'], step,
                                int(lc['maxMovesPerCell'] * t.size))
    a = step * step / 1e9
    print(f'loose: {t0 * a:.2f} km3 ({d0 * a:.2f} km3 of it debris of the weathered rock), '
          f'{gone * a:.2f} km3 carried off by the water, {moves / 1e6:.1f} M moves ({time.time() - tv:.0f} s)')
    L = np.where(t > 1e-3, Rmin + t, Rmin)
    # the soil that stayed where it formed lies on each column's own rock (a
    # thin mantle over rough rock); what moved gathers in the low parts (L)
    mantle = np.minimum(t, soil)
    for name, v in (('L', L), ('loose', t), ('looseCoarse', g), ('mantle', mantle)):
        np.save(os.path.join(prep, name + '.npy'), v.astype(np.float32))


def waterline(pos, tris, gi, gj, every):
    """The vertices on an edge that crosses the sea's level (0 m), held through the
    simplifying where they lie on a voxel line every `every` voxels
    (simplify.shoreHoldMeters): the shore is where the ground crosses the water, kept
    to a point at least every shoreHoldMeters along it. Left free, a tidal flat a few
    tenths of a metre in relief went to planes within the tolerance, and the 0 m line
    across a plane is straight: the shore ran in ruled lines hundreds of metres long
    wherever it crossed a flat. (Holding every crossing kept the shore at the voxels'
    4 m: +18% triangles.)"""
    if not every:
        return np.zeros(len(pos), bool)
    k = max(int(round(every)), 1)
    lattice = (gi % k == 0) | (gj % k == 0)
    held = np.zeros(len(pos), bool)
    for a, b in ((0, 1), (1, 2), (2, 0)):
        ya, yb = pos[tris[:, a], 1], pos[tris[:, b], 1]
        x = (ya >= 0) != (yb >= 0)
        held[tris[x, a]] = True
        held[tris[x, b]] = True
    return held & lattice


def compact(keys, pos, tris, attr):
    used = np.unique(tris)
    remap = np.full(len(keys), -1, np.int64)
    remap[used] = np.arange(len(used))
    return keys[used], pos[used], remap[tris].astype(np.int32), attr[used]


def merge_group(args):
    """Join meshes (keys, pos, tris, owner range, per-vertex ground) and
    simplify with the group's outer borders held."""
    parts, G_cells, NX, NZ, cfg, top = args
    keys = np.concatenate([p[0] for p in parts])
    pos = np.concatenate([p[1] for p in parts])
    own = np.concatenate([p[3] for p in parts])
    attr = np.concatenate([p[4] for p in parts])
    offs = np.cumsum([0] + [len(p[0]) for p in parts])
    tris = np.concatenate([p[2] + o for p, o in zip(parts, offs[:-1])])
    if not len(keys):
        return keys, pos, tris.reshape(-1, 3).astype(np.int32), attr
    order = np.lexsort((~own, keys))   # per key, the owner's copy first
    k_sorted = keys[order]
    first = np.r_[True, k_sorted[1:] != k_sorted[:-1]]
    uniq = order[first]
    idx_of = np.empty(len(keys), np.int64)
    grp = np.cumsum(first) - 1
    idx_of[order] = grp
    keys, pos, attr = keys[uniq], pos[uniq].copy(), attr[uniq]
    tris = idx_of[tris].astype(np.int32)
    gi, gj = keys % NX, (keys // NX) % NZ
    locked = np.zeros(len(keys), bool) if top else ((gi + 1) % G_cells == 0) | ((gj + 1) % G_cells == 0)
    vol = cfg['volume']
    sim = vol['simplify']
    locked |= waterline(pos, tris, gi, gj, (sim.get('shoreHoldMeters') or 0) / vol['voxelMeters'])
    tris = volume.decimate(pos, tris, locked, sim['toleranceMeters'], sim['maxEdgeMeters'],
                           vol['seaFloorMeters'] + 0.5, sim['iterations'])
    return compact(keys, pos, tris, attr)


# ------------------------------------------------------------------ colour

def hex_rgb(v):
    return np.array([int(v[i:i + 2], 16) for i in (0, 2, 4)], np.float64) / 255


def colours(pos, nrm, out, cfg, step, prep, attr):
    """Colour (0..1 RGB), facet (0..1) and bareness (0..1) per vertex, from
    the ground at the vertex (attr: loose depth, coarse depth; vertex_ground)
    and the landform's own fields: no drawn biomes. Soil by how wet it is
    (the moisture map), stone where the loose ground is mostly blocks and
    gravel, rock by its 3D hardness and bed where the loose layer is too thin
    to cover it, snow by height. What grows is drawn over this in the
    browser (the ecology), so this is the ground under the plants."""
    gcfg, vol, geo = cfg['ground'], cfg['volume'], cfg['geology']
    x, y, z = pos[:, 0], pos[:, 1], pos[:, 2]
    at = [z / step, x / step]
    bil = lambda a: nd.map_coordinates(np.asarray(a, np.float64), at, order=1, mode='nearest')
    up, roof, bias = (np.load(os.path.join(prep, n + '.npy')) for n in ('up', 'roof', 'bias'))
    soil_v, coarse_v = attr[:, 0].astype(np.float64), attr[:, 1].astype(np.float64)
    moist = bil(np.asarray(Image.open(os.path.join(out, 'moisture.png'))).astype(np.float64) / 255)
    # under the sea the ground shows what it is made of (mud, sand, gravel,
    # rock), wet; the browser lays the water over it
    sea = (bil(np.load(os.path.join(prep, 'height.npy')) < 0) > 0.5) & (y < 0.5)
    moist = np.where(sea, 1.0, moist)
    ny_ = np.clip(nrm[:, 1], 1e-3, 1)
    slope = np.sqrt(1 - ny_ * ny_) / ny_
    # soil: drier to wetter
    col = hex_rgb(gcfg['soilColor']) + (hex_rgb(gcfg['soilWetColor']) - hex_rgb(gcfg['soilColor'])) * moist[:, None]
    # loose ground that is mostly blocks and gravel (scree, talus, debris
    # fans, gravel bars, jammed fissures) shows as stone
    sc = gcfg['screeShare']
    scree = smooth(sc[0], sc[1], coarse_v / np.maximum(soil_v, 1e-6))
    col += (hex_rgb(gcfg['screeColor']) - col) * scree[:, None]
    # beach sand (shore.py): the share of the loose ground at the vertex that is sand
    vz = np.load(os.path.join(out, 'volume.npz'))
    if 'sand' in vz.files:
        sand_v = bil(vz['sand'])
        sandy = smooth(gcfg['sandShare'][0], gcfg['sandShare'][1], sand_v / np.maximum(soil_v, 1e-6)) * (soil_v > 0.05)
        if 'carbonateShare' in vz.files and 'sandBasaltColor' in gcfg and vz['carbonateShare'].max() > 0:
            # the beach is made of what feeds it: the reef's white carbonate, the rivers' dark basalt
            cs = np.clip(bil(vz['carbonateShare']), 0, 1)[:, None]
            sandc = hex_rgb(gcfg['sandBasaltColor']) + (hex_rgb(gcfg['sandCarbonateColor']) - hex_rgb(gcfg['sandBasaltColor'])) * cs
        else:
            sandc = hex_rgb(gcfg['sandColor'])[None, :]
        col += (sandc - col) * sandy[:, None]
        # tidal mud: below high water, mud laid down by the water (alluvium
        # that isn't sand) settles last, in the quiet places the waves leave
        # it, and drapes what is under it: a few tens of cm hide the sand
        # (mud flats, mangal floors), whatever the column's average
        if 'alluvium' in vz.files and 'mudColor' in gcfg:
            mud_v = np.minimum(bil(vz['alluvium']), np.maximum(soil_v - coarse_v - sand_v, 0))
            hw = cfg['seaLevel']['tideMeters']
            mc = gcfg['mudCoverMeters']
            muddy = smooth(mc[0], mc[1], mud_v) * (y < hw)
            col += (hex_rgb(gcfg['mudColor']) - col) * muddy[:, None]
    # rock: where the loose layer at the vertex is too thin to cover it (the
    # one answer for the colours and what grows: ground-state.npz)
    bl = gcfg['bareLoose']
    rock = 1 - smooth(bl[0], bl[1], soil_v)
    P = geology.rock_params(geo)
    folded, vj, und, _, _ = erode.rock_frame(x, z, geo, bil(np.load(os.path.join(prep, 'pile.npy'))),
                                             vol.get('dikeFootprintVoxels', 0) * vol['voxelMeters'])
    dk = np.minimum(vj, 0.0)   # dikes show in the rock's colour; open joints don't
    b = y + bil(bias) - bil(up)   # (the rock at y came from y + bias: rock_offset)
    roof_v = bil(roof)
    hard = np.array([geology.hardness_at(b[i], b[i], x[i], z[i], folded[i], dk[i], und[i], 0.0, -1.0, roof_v[i], P) for i in range(len(x))])
    rc = gcfg['rockHardness']
    rockc = hex_rgb(gcfg['rockSoftColor']) + (hex_rgb(gcfg['rockHardColor']) - hex_rgb(gcfg['rockSoftColor'])) * smooth(rc[0], rc[1], hard)[:, None]
    # each bed its own colour (from bedColors, by a fixed hash of the bed);
    # the crystalline cores granite
    beds = np.array([hex_rgb(c) for c in gcfg['bedColors']])
    k = np.array([geology.bed_at(b[i], x[i], z[i], folded[i], P) for i in range(len(x))])
    pick = ((geology.hash01(k, 0, 60) + 1) / 2 * len(beds)).astype(int).clip(0, len(beds) - 1)
    ig = np.clip((roof_v - b) / geo['intrusionContactMeters'] + 0.5, 0, 1)[:, None]
    bedc = beds[pick] * (1 - ig) + hex_rgb(gcfg['graniteColor']) * ig
    rockc = rockc + (bedc - rockc) * gcfg['bedColorShare']
    if 'stackMat' in vz.files:
        # the layers the run laid on the rock (timeline.Stack): their own colour where the rock is theirs
        # (by depth under the 2D bedrock surface at the vertex)
        import timeline
        H_, W_ = vz['stackMat'].shape[1:]
        r_ = np.clip(np.round(z / step).astype(np.int64), 0, H_ - 1)
        c_ = np.clip(np.round(x / step).astype(np.int64), 0, W_ - 1)
        E_ = bil(np.load(os.path.join(prep, 'E.npy')))
        depth = np.maximum(E_ - y, 0.0)
        mc = cfg.get('materials') or {}
        mcol = np.array([[0.0, 0.0, 0.0]] + [hex_rgb((mc.get(n) or {}).get('color', '808080')) for n in timeline.MATERIALS[1:]])
        cum = np.zeros(len(x))
        found = np.zeros(len(x), np.int64)
        for k in range(vz['stackMat'].shape[0]):
            t = vz['stackThk'][k][r_, c_].astype(np.float64)
            m = vz['stackMat'][k][r_, c_].astype(np.int64)
            hit = (found == 0) & (m > 0) & (t > 0) & (depth < cum + t)
            found = np.where(hit, m, found)
            cum += np.where(m > 0, t, 0.0)
        rockc = np.where((found > 0)[:, None], mcol[found], rockc)
    col += (rockc - col) * rock[:, None]
    # snow lies high up (cold enough), but not on steep faces
    sm = gcfg['snowMeters']
    snow = smooth(sm[0], sm[1], y) * (1 - smooth(gcfg['snowSlope'][0], gcfg['snowSlope'][1], slope))
    col += (hex_rgb(gcfg['snowColor']) - col) * snow[:, None]
    # the solid floor the volume ends in (below seaFloorMeters): seabedColor
    floor = y < vol['seaFloorMeters'] + 0.5
    col = np.where(floor[:, None], hex_rgb(gcfg['seabedColor']), col)
    facet = gcfg['rockFacets'] * rock * (1 - (1 - gcfg['snowFacets']) * snow) * ~floor
    return col, facet, rock


def vertex_normals(pos, tris):
    a, b, c = pos[tris[:, 0]], pos[tris[:, 1]], pos[tris[:, 2]]
    fn = np.cross(b - a, c - a)
    n = np.zeros_like(pos)
    for k in range(3):
        np.add.at(n, tris[:, k], fn)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


# ------------------------------------------------------------------ water

def simplify_line(p, tol):
    """Douglas-Peucker on rows of p (all columns count)."""
    keep = np.zeros(len(p), bool)
    keep[0] = keep[-1] = True
    stack = [(0, len(p) - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        seg = p[b] - p[a]
        L2 = max(seg @ seg, 1e-12)
        t = np.clip((p[a + 1:b] - p[a]) @ seg / L2, 0, 1)
        d = np.linalg.norm(p[a + 1:b] - (p[a] + t[:, None] * seg), axis=1)
        m = int(np.argmax(d))
        if d[m] > tol:
            keep[a + 1 + m] = True
            stack += [(a, a + 1 + m), (a + 1 + m, b)]
    return p[keep]


def water_meshes(out, cfg, step, prep):
    vol = cfg['volume']
    d = np.load(os.path.join(out, 'volume.npz'))
    water, height = d['water'], np.load(os.path.join(prep, 'height.npy'))
    H, W = water.shape
    pos, tris = [], []
    # lakes: every cell whose four corners have water at one level (where two
    # lakes at different levels touch, no sheet of water ramps between them).
    # The sheet reaches one sample past the wet ones, at the lake's level (not
    # over the sea): the ground standing above it there hides it, so the shore
    # is where the flat water meets the ground, as at the sea, not the
    # staircase of whole wet cells.
    near = np.where(np.isnan(water), -np.inf, water)
    ring = nd.maximum_filter(near, size=3)
    water = np.where(np.isnan(water) & np.isfinite(ring) & ~d['sea'], ring, water)
    has = ~np.isnan(water)
    cell = has[:-1, :-1] & has[1:, :-1] & has[:-1, 1:] & has[1:, 1:]
    q = np.stack([water[:-1, :-1], water[1:, :-1], water[:-1, 1:], water[1:, 1:]])
    with np.errstate(invalid='ignore'):
        cell &= (q.max(0) - q.min(0)) < vol['lakeStepMeters']   # NaN (no water) compares False
    vid = -np.ones((H, W), np.int64)
    cy, cx = np.nonzero(cell)
    corners = np.unique(np.r_[cy * W + cx, (cy + 1) * W + cx, cy * W + cx + 1, (cy + 1) * W + cx + 1])
    vid.ravel()[corners] = np.arange(len(corners))
    vy, vx = corners // W, corners % W
    pos.append(np.c_[vx * step, water[vy, vx], vy * step])
    a, b, c, e = vid[cy, cx], vid[cy, cx + 1], vid[cy + 1, cx], vid[cy + 1, cx + 1]
    tris.append(np.r_[np.c_[a, c, b], np.c_[b, c, e]])
    nv = len(corners)
    nlake = len(tris[0])
    # rivers: ribbons, draped no lower than the ground
    lift, tol = vol['riverLiftMeters'], vol['riverToleranceMeters']
    for pts in json.load(open(os.path.join(out, 'rivers.json'))):
        p = simplify_line(np.array(pts, np.float64), tol)
        if len(p) < 2:
            continue
        t = np.gradient(p[:, :2], axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
        nrm = np.c_[-t[:, 1], t[:, 0]]
        side = [p[:, :2] + nrm * p[:, 3:4] * s for s in (1, -1)]
        v = np.empty((2 * len(p), 3))
        for s in range(2):
            gx, gz = side[s][:, 0], side[s][:, 1]
            g = nd.map_coordinates(height, [gz / step, gx / step], order=1, mode='nearest')
            v[s::2] = np.c_[gx, np.maximum(p[:, 2], g + lift), gz]
        k = np.arange(len(p) - 1) * 2 + nv
        tris.append(np.r_[np.c_[k, k + 2, k + 1], np.c_[k + 1, k + 2, k + 3]])
        pos.append(v)
        nv += len(v)
    return np.vstack(pos), np.vstack(tris).astype(np.int64), nlake


# ------------------------------------------------------------------ write

def split(gidx, tris, pos, x0, z0, size, max_v, out):
    """Cut a mesh (tris index gidx, which index pos) into square quarters
    (by triangle centroid), recursively, until each has at most max_v
    vertices. Appends (gidx, tris) pieces to out."""
    if len(gidx) <= max_v or size < 16:
        out.append((gidx, tris))
        return
    c = pos[gidx[tris]].mean(1)
    half = size / 2
    qx = np.clip(np.floor((c[:, 0] - x0) / half), 0, 1)
    qz = np.clip(np.floor((c[:, 2] - z0) / half), 0, 1)
    for a in range(2):
        for b in range(2):
            m = (qx == a) & (qz == b)
            if not m.any():
                continue
            t = tris[m]
            u = np.unique(t)
            remap = np.full(len(gidx), -1, np.int64)
            remap[u] = np.arange(len(u))
            split(gidx[u], remap[t], pos, x0 + a * half, z0 + b * half, half, max_v, out)


def pack(kind, pos, tris, col=None, facet=None):
    # One quantisation grid for all pieces: a power-of-two step (1/16 m unless a piece spans more than
    # 65535 steps) and origins on that grid, so a vertex shared by two pieces decodes to the same float in
    # both (each piece's own min/max grid rounded it differently: hairline cracks along the seams)
    lo, hi = pos.min(0), pos.max(0)
    step = max(1 / 16, 2.0 ** np.ceil(np.log2(max(float((hi - lo).max()), 1e-3) / 65000)))
    lo = np.floor(lo / step) * step
    size = np.full(3, 65535 * step)
    q = np.round((pos - lo) / step).astype('<u2')
    ib = 2 if len(pos) <= 65535 else 4
    pad = lambda b: b + b'\0' * (-len(b) % 4)
    blob = struct.pack('<4I6f', kind, len(pos), len(tris), ib, *lo, *size) + pad(q.tobytes())
    if kind == 0:
        blob += pad(np.round(np.clip(col, 0, 1) * 255).astype(np.uint8).tobytes())
        blob += pad(np.round(np.clip(facet, 0, 1) * 255).astype(np.uint8).tobytes())
    blob += pad(tris.astype('<u2' if ib == 2 else '<u4').tobytes())
    return blob


# ------------------------------------------------------------------ main

def main():
    import procutil
    procutil.background()   # below-normal priority, line-buffered logs
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(HERE, 'out'))
    ap.add_argument('--region', default=None)
    ap.add_argument('--workers', type=int, default=os.cpu_count() or 2)   # all cores: it runs at below-normal priority
    ap.add_argument('--set', action='append', default=[], help='key.path=json, e.g. volume.weatherMeters=50')
    ap.add_argument('--water-only', action='store_true', help='keep the ground in ground.bin, rebuild only its water')
    ap.add_argument('--loose-only', action='store_true',
                    help='keep the weathered rock (volume-cache) and settle the loose material and mesh again')
    args = ap.parse_args()
    cfg = json.load(open(os.path.join(HERE, 'island.json')))
    for kv in args.set:
        k, v = kv.split('=', 1)
        d = cfg
        *path, last = k.split('.')
        for p_ in path:
            d = d[p_]
        d[last] = json.loads(v)
    vol = cfg['volume']
    t0 = time.time()
    if args.water_only:
        step = json.load(open(os.path.join(args.out, 'island.meta.json')))['metersPerSample']
        write_ground_bin(args.out, cfg, step, read_blobs(args.out, kind=0), t0)
        return
    if args.loose_only:
        meta = json.load(open(os.path.join(args.out, 'island.meta.json')))
        step = meta['metersPerSample']
        shape = np.load(os.path.join(args.out, 'volume-prep', 'E.npy'), mmap_mode='r').shape
    else:
        step, shape = prepare(args.out, cfg)
        print(f'prepare {time.time() - t0:.0f} s')
    h, C, M = chunk_cells(cfg)
    Hh, Ww = shape
    NX, NZ = int(math.ceil(Ww * step / h)), int(math.ceil(Hh * step / h))
    ncx, ncz = -(-NX // C), -(-NZ // C)
    todo = [(cx, cz) for cz in range(ncz) for cx in range(ncx)]
    if args.region:
        x0, z0, x1, z1 = map(float, args.region.split(','))
        todo = [(cx, cz) for cx, cz in todo
                if (cx + 1) * C * h > x0 and cx * C * h < x1 and (cz + 1) * C * h > z0 and cz * C * h < z1]
    print(f'{len(todo)} chunks of {C * h:.0f} m ({h} m voxels), {args.workers} workers')
    meshes = {}
    tv = time.time()
    prep = os.path.join(args.out, 'volume-prep')
    cache = os.path.join(args.out, 'volume-cache')
    with Pool(args.workers, initializer=_init, initargs=(args.out, cfg, step, shape)) as pool:
        if not args.loose_only:
            # pass 1: the rock, weathered (cached); its top per cell (lowest and mean of the columns in it)
            if os.path.isdir(cache) and not args.region:
                for fn in os.listdir(cache):
                    os.remove(os.path.join(cache, fn))
            os.makedirs(cache, exist_ok=True)
            E = np.load(os.path.join(prep, 'E.npy')).astype(np.float64)

            def tops():
                return dict(Rmin=E.copy(), Rsum=np.zeros(shape), Rn=np.zeros(shape), Fall=np.zeros(shape),
                            first=np.ones(shape, bool))

            def add(A, res):
                xs, zs, top, ncell, fallen = res
                r = np.clip(np.round(zs / step).astype(np.int64), 0, shape[0] - 1)
                c = np.clip(np.round(xs / step).astype(np.int64), 0, shape[1] - 1)
                np.add.at(A['Fall'].ravel(), r * shape[1] + c, fallen * (h * h) / (step * step))
                ok = top > -1e8
                r, c, top = r[ok], c[ok], top[ok]
                idx = r * shape[1] + c
                fresh = A['first'].ravel()[idx]
                A['Rmin'].ravel()[idx[fresh]] = np.inf
                A['first'].ravel()[idx] = False
                np.minimum.at(A['Rmin'].ravel(), idx, top)
                np.add.at(A['Rsum'].ravel(), idx, top)
                np.add.at(A['Rn'].ravel(), idx, 1)

            # the chunks with water in reach of the waves (2D ground below the waterline, in the chunk or its
            # margin, a few cells to spare): only they are weathered again with the waves; elsewhere the
            # waves' front has nowhere to start and the rock comes out the same
            wv = vol['waves']
            coast = set()
            hp = os.path.join(prep, 'hist.npy')
            if wv['meters'] > 0 and wv.get('fromHistory') and os.path.exists(hp):
                rec = np.load(hp)
                kc = vol.get('karstCaves') or {}
                pad = max(wv['spreadMeters'], 3 * kc.get('marginMeters', 0) if kc.get('enabled') else 0) + 60
                for cx, cz in todo:
                    xa, xb = (cx * C - M) * h - pad, ((cx + 1) * C + M + 1) * h + pad
                    za, zb = (cz * C - M) * h - pad, ((cz + 1) * C + M + 1) * h + pad
                    a_, b_ = np.searchsorted(rec[:, 0], [za, zb])
                    if b_ > a_ and ((rec[a_:b_, 1] >= xa) & (rec[a_:b_, 1] <= xb)).any():
                        coast.add((cx, cz))
            # The rock's form centred on the 2D bedrock surface: the front, coming at the rock from the side
            # too (joints, soft beds, both flanks of a crest), ends below where the 2D bake's erosion left
            # the rock. That offset, over biasSmoothMeters, is taken out of every column (the rock moves as a
            # whole, its ledges and overhangs kept): the 2D bake decides how much rock is gone, the volume
            # its shape. It is measured first, by a pre-pass on coarser voxels (offsetPrepassMeters), so the
            # main pass can put everything it compares heights with in its own frame.
            land_ = np.load(os.path.join(prep, 'height.npy')) > 0
            base_ = np.load(os.path.join(prep, 'base.npy')).astype(np.float64)

            def offset(A):
                Rmean_ = np.where(A['Rn'] > 0, A['Rsum'] / np.maximum(A['Rn'], 1), E)
                # (measured where the front ran free, not where the base level held it; and never lifting rock
                # above the 2D bedrock surface: a channel bed the base level held stays where it is)
                b_ = rock_offset(E, Rmean_, (A['Rn'] > 0) & land_ & (A['Rmin'] > base_ + h), step, vol['biasSmoothMeters'])
                room = nd.gaussian_filter(np.maximum(E - Rmean_, 0.0), 2 * h / step + 1)
                return np.where(b_ < 0, -np.minimum(-b_, room), b_)

            cpre = prepass_cfg(cfg)
            if cpre is not None:
                t1 = time.time()
                hp_, Cp, _ = chunk_cells(cpre)
                tp = [(cx, cz) for cz in range(int(math.ceil(NZ * h / (Cp * hp_)))) for cx in range(int(math.ceil(NX * h / (Cp * hp_))))]
                if args.region:
                    tp = [(cx, cz) for cx, cz in tp
                          if (cx + 1) * Cp * hp_ > x0 and cx * Cp * hp_ < x1 and (cz + 1) * Cp * hp_ > z0 and cz * Cp * hp_ < z1]
                P_ = tops()
                for res in pool.imap(rock_chunk, [(cx, cz, False, True) for cx, cz in tp], chunksize=2):
                    if res is not None:
                        add(P_, res)
                bias = offset(P_)
                print(f'offset pre-pass ({hp_} m voxels, {len(tp)} chunks): {time.time() - t1:.0f} s; offset p10/50/90 '
                      f'{np.percentile(bias[land_ & (P_["Rn"] > 0)], [10, 50, 90]).round(1)} m')
            else:
                bias = np.zeros(shape)
            np.save(os.path.join(prep, 'bias.npy'), bias.astype(np.float32))
            B = tops()
            cells = 0
            for res in pool.imap(rock_chunk, [(cx, cz, (cx, cz) in coast, False) for cx, cz in todo], chunksize=2):
                if res is None:
                    continue
                cells += res[3]
                add(B, res)
            Rmin, Rsum, Rn, Fall = B['Rmin'], B['Rsum'], B['Rn'], B['Fall']
            Rmean = np.where(Rn > 0, Rsum / np.maximum(Rn, 1), E)
            # what the pre-pass missed: the main pass's own offset beyond it (reported, not taken out)
            resid = offset({**B, 'Rsum': Rsum - bias * Rn, 'Rmin': Rmin - bias})
            print(f'offset left after the pre-pass p10/50/90 {np.percentile(resid[land_ & (Rn > 0)], [10, 50, 90]).round(1)} m')
            Rmin, Rmean = Rmin - bias, Rmean - bias
            for name, a in (('Rmin', Rmin), ('Rmean', Rmean), ('fallen', Fall)):   # (bias saved above)
                np.save(os.path.join(prep, name + '.npy'), a.astype(np.float32))
            print(f'rock: {time.time() - tv:.0f} s, {cells / 1e6:.0f} M voxels; offset to the 2D bedrock '
                  f'p10/50/90 {np.percentile(bias[land_ & (Rn > 0)], [10, 50, 90]).round(1)} m; '
                  f'collapsed {Fall[land_].sum() * step * step / 1e9:.3f} km3')
        # pass 2: the loose material settles on it
        Rmin = np.load(os.path.join(prep, 'Rmin.npy')).astype(np.float64)
        Rmean = np.load(os.path.join(prep, 'Rmean.npy')).astype(np.float64)
        settle_loose(args.out, cfg, step, Rmin, Rmean)
        # pass 3: rock and loose material as one surface, per chunk
        tv = time.time()
        for (cx, cz), res in zip(todo, pool.imap(surface_chunk, [(cx, cz, NX, NZ) for cx, cz in todo], chunksize=2)):
            if res is None:
                continue
            keys, pos, tris, attr, ncell = res
            gi, gj = keys % NX, (keys // NX) % NZ
            own = (gi // C == cx) & (gj // C == cz)
            meshes[(cx, cz)] = (keys, pos, tris, own, attr)
        n0 = sum(len(m[2]) for m in meshes.values())
        print(f'surface: {time.time() - tv:.0f} s, {n0 / 1e6:.2f} M triangles after simplifying each')
        # merge 2 x 2, simplify, until one mesh
        L = 0
        while len(meshes) > 1 or L == 0:
            L += 1
            Gc = C * 2 ** L
            top = len({(cx >> 1, cz >> 1) for cx, cz in meshes}) == 1
            groups = {}
            for (cx, cz), m in meshes.items():
                groups.setdefault((cx >> 1, cz >> 1), []).append(m)
            keys_ = list(groups)
            jobs = [(groups[k], Gc, NX, NZ, cfg, top) for k in keys_]
            res = pool.map(merge_group, jobs, chunksize=1)
            meshes = {}
            for k, (keys, pos, tris, attr) in zip(keys_, res):
                gi, gj = keys % NX, (keys // NX) % NZ
                own = (gi // Gc == k[0]) & (gj // Gc == k[1])
                meshes[k] = (keys, pos, tris, own, attr)
            print(f'level {L} ({Gc * h / 1000:.1f} km): {len(meshes)} meshes, '
                  f'{sum(len(m[2]) for m in meshes.values()) / 1e6:.2f} M triangles  ({time.time() - tv:.0f} s)')
            if top:
                break
    (keys, pos, tris, _, attr), = meshes.values()
    prep = os.path.join(args.out, 'volume-prep')
    nrm = vertex_normals(pos, tris)
    col, facet, rock = colours(pos, nrm, args.out, cfg, step, prep, attr)
    a, b, c = pos[tris[:, 0]], pos[tris[:, 1]], pos[tris[:, 2]]
    fn = np.cross(b - a, c - a)
    area = 0.5 * np.linalg.norm(fn, axis=1)
    down = fn[:, 1] < -1e-6 * np.linalg.norm(fn, axis=1)
    print(f'ground: {len(tris) / 1e6:.2f} M triangles, {len(pos) / 1e6:.2f} M vertices; '
          f'overhanging {area[down].sum() / 1e6:.2f} km2 ({down.mean() * 100:.1f}% of triangles); '
          f'bare rock {np.mean(rock > 0.5) * 100:.0f}% of vertices')
    tiles = []
    T = vol['tileMeters']
    cell = np.floor(pos[tris].mean(1)[:, [0, 2]] / T).astype(np.int64)
    tk = cell[:, 1] * 100000 + cell[:, 0]
    srt = np.argsort(tk, kind='stable')
    bounds = np.r_[0, np.nonzero(np.diff(tk[srt]))[0] + 1, len(srt)]
    for s0, s1 in zip(bounds[:-1], bounds[1:]):
        t = tris[srt[s0:s1]]
        u = np.unique(t)
        remap = np.full(len(pos), -1, np.int64)
        remap[u] = np.arange(len(u))
        tx, tz = cell[srt[s0]]
        split(u, remap[t], pos, tx * T, tz * T, T, 65535, tiles)
    blobs = [pack(0, pos[g], t, col[g], facet[g]) for g, t in tiles]
    write_ground_state(args.out, [attr[g] for g, _ in tiles], [rock[g] for g, _ in tiles])
    write_ground_bin(args.out, cfg, step, blobs, t0)


def write_ground_state(out, attrs, rocks):
    """ground-state.npz: the ground at every vertex of ground.bin's ground
    meshes, in their order (the hand-off to what grows and the colours):
    loose (m of loose material over the rock: 0 on bare rock), coarse (m of
    it that is blocks and gravel), rock (0..1, how bare: the colours' and the
    plants' one answer), counts (vertices per mesh, to check the order)."""
    a = np.concatenate(attrs)
    np.savez(os.path.join(out, 'ground-state.npz'), loose=a[:, 0].astype(np.float32),
             coarse=a[:, 1].astype(np.float32), rock=np.concatenate(rocks).astype(np.float32),
             counts=np.array([len(x) for x in attrs], np.int64))


def write_ground_bin(out, cfg, step, blobs, t0):
    """ground.bin: the ground blobs, then the water meshes built now."""
    prep = os.path.join(out, 'volume-prep')
    wpos, wtris, nlake = water_meshes(out, cfg, step, prep)
    nground = len(blobs)
    # lakes (kind 1) and rivers (kind 2) apart: the browser draws a lake as
    # see-through water over its bed, a river as a ribbon
    for kind, tr in ((1, wtris[:nlake]), (2, wtris[nlake:])):
        wt = []
        if len(tr):
            u = np.unique(tr)
            remap = np.full(len(wpos), -1, np.int64)
            remap[u] = np.arange(len(u))
            split(u, remap[tr], wpos, 0.0, 0.0, 65536.0, 65535, wt)
        blobs = blobs + [pack(kind, wpos[g], t) for g, t in wt]
    data = struct.pack('<4sI', b'ISL2', len(blobs)) + b''.join(blobs)
    with open(os.path.join(out, 'ground.bin'), 'wb') as fh:
        fh.write(data)
    print(f'ground.bin: {len(blobs)} meshes ({nground} ground), {len(data) / 1e6:.1f} MB raw; '
          f'water {len(wtris)} triangles; total {time.time() - t0:.0f} s')


def read_blobs(out, kind):
    """The packed meshes of one kind in an existing ground.bin, as bytes."""
    buf = open(os.path.join(out, 'ground.bin'), 'rb').read()
    assert buf[:4] == b'ISL2'
    pad = lambda n: (n + 3) & ~3
    o, res = 8, []
    for _ in range(struct.unpack_from('<I', buf, 4)[0]):
        k, nv, nt, ib = struct.unpack_from('<4I', buf, o)
        n = 40 + pad(nv * 6) + (pad(nv * 3) + pad(nv) if k == 0 else 0) + pad(nt * 3 * ib)
        if k == kind:
            res.append(buf[o:o + n])
        o += n
    return res


if __name__ == '__main__':
    main()
