"""Stream caves in soluble rock: where a stream runs off ground that does not
dissolve (the volcanic core) onto rock that does (raised reef limestone,
eolianite), it sinks at the contact and carries on underground, dissolving
a conduit to a spring at the coast: contact karst, as on Mangaia, where the
streams off the volcanic centre sink into the makatea ring, or Barbados's
Harrison's Cave under its coral cap.

  sinks: a channel (at least `sinkMinAreaKm2` draining through) on ground
     without soluble rock on top whose next cell downstream has at least
     `minThickMeters` of it;
  path: the stream's way on (the 2D drainage, downstream) while the rock
     stays soluble, to the sea (the spring) or until it leaves the soluble
     rock (a resurgence: it ends); the cells' path (Rho8: no direction
     favoured over distance) smoothed along its length over
     `pathSmoothMeters` (Gaussian, the ends held) so the steps between
     cells don't show, at most `maxLengthMeters`;
  height: from the sink a vadose canyon descends at `vadoseSlope` until it
     meets the water table, which stands at sea level at the spring and
     rises inland at `tableGradient` (a karst table is nearly flat: the
     conduits drain it). Carved wherever it is in the soluble rock and not
     wholly above the rock's surface: where the surface comes down to it
     (the swallow hole at the sink, the spring at the coast) it is open,
     and how much roof holds over a thin cover is the volume's collapse
     rule's (a roofless stretch: a gorge);
  size: radius `radiusMeters` (min .. max) from the stream's catchment:
     min + perKm2 x area^0.5 (bigger streams, bigger conduits).
Only under soluble rock. Nothing random. Returns tubes as tubes.tubes does
((N, 4): x, y today, z, radius m), carved the same way (bake-volume)."""
import numpy as np
from scipy import ndimage as nd


def conduits(E, sea, sol, recv, area, step, cfg, log=print):
    """E the bedrock surface, sea (bool), sol the thickness of soluble rock
    at the top of the stack (m), recv/area the 2D drainage (flat receivers,
    km2 draining through each cell) on the bake's grid of `step` m."""
    if not cfg or not cfg.get('enabled', True):
        return []
    H, W = E.shape
    Ef, sf, solf = E.ravel(), sea.ravel(), sol.ravel()
    soluble = solf >= cfg['minThickMeters']
    chan = area >= cfg['sinkMinAreaKm2']
    r_ = np.maximum(recv, 0)
    sink = chan & ~soluble & ~sf & (recv >= 0) & soluble[r_] & ~sf[r_]
    idx = np.nonzero(sink)[0]
    # (the biggest first: where two sinks share a way on, the smaller joins the bigger's conduit)
    idx = idx[np.argsort(-area[idx], kind='stable')]
    taken = np.zeros(H * W, bool)
    out = []
    stats = dict(sinks=len(idx), springs=0, resurgences=0, length=0.0, out=0.0, open=0.0)
    r0, r1 = cfg['radiusMeters']
    for s in idx:
        cells = [s]
        c = recv[s]
        L = 0.0
        end = 'length'
        while c >= 0 and L < cfg['maxLengthMeters']:
            cells.append(c)
            if sf[c]:
                end = 'spring'
                break
            if not soluble[c]:
                end = 'resurgence'
                break
            if taken[c]:
                end = 'joined'
                break
            taken[c] = True
            L += step
            c = recv[c]
        if len(cells) < 4:
            continue
        stats['springs'] += end == 'spring'
        stats['resurgences'] += end == 'resurgence'
        P = np.array([divmod(int(q), W) for q in cells], float) * step + step / 2      # (z, x) m
        seg = np.hypot(*np.diff(P, axis=0).T)
        t = np.r_[0, np.cumsum(seg)]
        n = max(int(t[-1] / cfg['spacingMeters']), 2)
        ts = np.linspace(0, t[-1], n)
        zz, xx = np.interp(ts, t, P[:, 0]), np.interp(ts, t, P[:, 1])
        # (smoothed with the ends held: the offsets from the straight line between them, filtered)
        sg = cfg['pathSmoothMeters'] / (ts[1] - ts[0])
        lz, lx = np.linspace(zz[0], zz[-1], n), np.linspace(xx[0], xx[-1], n)
        zz = lz + nd.gaussian_filter1d(zz - lz, sg, mode='constant')
        xx = lx + nd.gaussian_filter1d(xx - lx, sg, mode='constant')
        at = lambda a: nd.map_coordinates(a, [zz / step - 0.5, xx / step - 0.5], order=1, mode='nearest')
        Ep, solp = at(E), at(sol)
        rad = np.full(n, min(r1, r0 + cfg['radiusPerKm2'] * float(area[s]) ** 0.5))
        # the water table: sea level at the spring (the path's end), rising inland
        table = cfg['tableGradient'] * (ts[-1] - ts) if end == 'spring' else \
            np.maximum(Ep[-1] - 2 * rad, 0.0) + cfg['tableGradient'] * (ts[-1] - ts)
        # the vadose canyon from the sink: down at vadoseSlope from the stream's bed there
        vad = Ep[0] - cfg['vadoseSlope'] * ts
        y = np.maximum(table + rad, vad)
        # in the soluble rock, not wholly above its surface
        ok = (y - rad < Ep) & (y >= Ep - solp) & (solp >= cfg['minThickMeters'])
        stats['out'] += float(np.sum(~ok) * (ts[1] - ts[0]))
        stats['open'] += float(np.sum(ok & (y + rad > Ep)) * (ts[1] - ts[0]))
        lab, nr = nd.label(ok)
        for k in range(1, nr + 1):
            m = lab == k
            if m.sum() >= 3:
                out.append(np.c_[xx[m], y[m], zz[m], rad[m]])
                stats['length'] += float(m.sum() * (ts[1] - ts[0]))
    log(f"stream caves: {stats['sinks']} sinks at soluble rock, {stats['springs']} reach the sea, "
        f"{stats['resurgences']} come out of it; {len(out)} conduits, {stats['length'] / 1000:.2f} km carved "
        f"({stats['open'] / 1000:.2f} km of it reaching the surface; {stats['out'] / 1000:.2f} km of the ways on out of the soluble rock)")
    return out
