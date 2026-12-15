"""Water routing for the island bake (numba).

  route(): Priority-Flood over the height grid from the sea (and grid edge).
     Gives a filled surface (pits raised to their spill level plus a tiny
     slope, so all water reaches the sea), and the order cells were reached,
     which is lowest-first: every cell comes after the cell it drains into.
  receivers(): each cell drains to its steepest-descent neighbour on the
     filled surface; receivers_rho8(): the same without the grid's bias in
     direction (Rho8).
  accumulate(): drainage (area, or area x rain) through every cell.
Plus small polyline helpers for river courses.
"""
import heapq
import numpy as np
from numba import njit

DY = np.array([-1, -1, -1, 0, 0, 1, 1, 1])
DX = np.array([-1, 0, 1, -1, 1, -1, 0, 1])
DD = np.array([2 ** 0.5, 1, 2 ** 0.5, 1, 1, 2 ** 0.5, 1, 2 ** 0.5])


@njit(cache=True)
def _route(h, outlet, eps):
    H, W = h.shape
    N = H * W
    f = h.ravel().copy()
    out = outlet.ravel()
    done = np.zeros(N, np.bool_)
    order = np.empty(N, np.int64)
    n = 0
    heap = [(0.0, np.int64(0))]
    heap.pop()
    for i in range(N):
        y, x = i // W, i % W
        if out[i] or y == 0 or x == 0 or y == H - 1 or x == W - 1:
            done[i] = True
            heapq.heappush(heap, (f[i], np.int64(i)))
    while heap:
        hi, i = heapq.heappop(heap)
        order[n] = i
        n += 1
        y, x = i // W, i % W
        for k in range(8):
            ny, nx = y + DY[k], x + DX[k]
            if ny < 0 or nx < 0 or ny >= H or nx >= W:
                continue
            j = ny * W + nx
            if done[j]:
                continue
            done[j] = True
            if f[j] <= hi:
                f[j] = hi + eps
            heapq.heappush(heap, (f[j], np.int64(j)))
    return f.reshape(H, W), order


def route(h, outlet, eps=1e-3):
    """-> (filled height, cell order lowest-first as flat indices)."""
    return _route(np.ascontiguousarray(h, np.float64), np.ascontiguousarray(outlet), eps)


def settle_levels(top, outlet, labels, levels, margin=24):
    """Lakes on the ground as it finally lies. top: the ground, raised to the
    water's surface where a river runs (water stands in a channel at the
    river's surface, not at its bed); outlet: the sea. labels: lake per cell
    (0 none); levels[i]: each lake's level so far. Water can't stand higher
    than the lowest point of the rim around it: each lake falls to the spill
    level of the hollow at its deepest point (never rises: a lake lower than
    its rim is one that evaporation keeps down) and covers the ground below
    that level connected to that point. -> (labels, levels; NaN: no hollow,
    no lake)."""
    from scipy import ndimage as nd
    filled, _ = route(top, outlet, 0.0)
    H, W = top.shape
    out = np.zeros((H, W), np.int32)
    new = np.array(levels, np.float64).copy()
    for i in range(1, len(new)):
        m = labels == i
        if np.isnan(new[i]) or not m.any():
            new[i] = np.nan
            continue
        ys, xs = np.nonzero(m)
        ky, kx = np.unravel_index(np.argmin(np.where(m, top, np.inf)), m.shape)
        lev = min(new[i], filled[ky, kx])
        if not top[ky, kx] < lev:
            new[i] = np.nan
            continue
        g = margin
        while True:   # a box round the lake, grown until the water at that level stays inside it
            y0, y1 = max(0, ys.min() - g), min(H, ys.max() + g + 1)
            x0, x1 = max(0, xs.min() - g), min(W, xs.max() + g + 1)
            sub = top[y0:y1, x0:x1]
            k = (ky - y0, kx - x0)
            comps, _ = nd.label(sub < lev)
            c = comps == comps[k]
            edge = c[0].any() or c[-1].any() or c[:, 0].any() or c[:, -1].any()
            if not edge or (y0 == 0 and x0 == 0 and y1 == H and x1 == W):
                break
            g *= 2
        put = c & (out[y0:y1, x0:x1] == 0)
        out[y0:y1, x0:x1][put] = i
        new[i] = lev
    return out, new


@njit(cache=True)
def receivers(f, outlet):
    """Steepest-descent neighbour on the filled surface (-1 for outlets),
    and the distance to it in cells."""
    H, W = f.shape
    ff = f.ravel()
    out = outlet.ravel()
    recv = -np.ones(H * W, np.int64)
    dist = np.ones(H * W)
    for i in range(H * W):
        if out[i]:
            continue
        y, x = i // W, i % W
        best = 0.0
        for k in range(8):
            ny, nx = y + DY[k], x + DX[k]
            if ny < 0 or nx < 0 or ny >= H or nx >= W:
                continue
            j = ny * W + nx
            s = (ff[i] - ff[j]) / DD[k]
            if s > best:
                best, recv[i], dist[i] = s, j, DD[k]
    return recv, dist


@njit(cache=True)
def receivers_rho8(f, outlet, r):
    """Like receivers(), but unbiased in direction (Rho8, Fairfield &
    Leymarie 1991): the slope to a diagonal neighbour is taken over a
    distance of 2 - r instead of sqrt(2), r (0 .. 1) a fixed value per cell
    (a hash of position, not random), so over many cells flow follows the
    true downslope direction instead of locking onto the grid's eight
    (single-direction routing on an even slope sends every cell the same
    way: channels and valleys in dead straight grid lines). The distance
    returned is the true one."""
    H, W = f.shape
    ff = f.ravel()
    out = outlet.ravel()
    rr = r.ravel()
    recv = -np.ones(H * W, np.int64)
    dist = np.ones(H * W)
    for i in range(H * W):
        if out[i]:
            continue
        y, x = i // W, i % W
        best = 0.0
        for k in range(8):
            ny, nx = y + DY[k], x + DX[k]
            if ny < 0 or nx < 0 or ny >= H or nx >= W:
                continue
            j = ny * W + nx
            dd = 1.0 if DD[k] == 1.0 else 2.0 - rr[i]
            s = (ff[i] - ff[j]) / dd
            if s > best:
                best, recv[i], dist[i] = s, j, DD[k]
    return recv, dist


@njit(cache=True)
def accumulate(order, recv, weight):
    """Sum of `weight` (per cell, e.g. area x rainfall) draining through every
    cell, its own included."""
    A = weight.copy()
    for t in range(order.shape[0] - 1, -1, -1):
        i = order[t]
        r = recv[i]
        if r >= 0:
            A[r] += A[i]
    return A


def chaikin(pts, iterations=3):
    """Corner-cutting smoothing of an open polyline (endpoints kept)."""
    p = np.asarray(pts, float)
    for _ in range(iterations):
        if len(p) < 3:
            break
        q = 0.75 * p[:-1] + 0.25 * p[1:]
        r = 0.25 * p[:-1] + 0.75 * p[1:]
        mid = np.empty((2 * len(q), 2))
        mid[0::2], mid[1::2] = q, r
        p = np.vstack([p[:1], mid, p[-1:]])
    return p


def resample(pts, spacing):
    """Points every `spacing` along a polyline."""
    p = np.asarray(pts, float)
    if len(p) < 2:
        return p
    seg = np.hypot(*np.diff(p, axis=0).T)
    s = np.concatenate([[0], np.cumsum(seg)])
    n = max(2, int(s[-1] / spacing) + 1)
    t = np.linspace(0, s[-1], n)
    return np.c_[np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])]


@njit(cache=True)
def accumulate_spread_many(f, order, weights, p):
    """accumulate_spread() for several weights at once (weights[cell, j]; returns the same shape): one pass down the
    drainage for all of them, the neighbours' shares worked out once. Each column is the same arithmetic in the same
    order as accumulate_spread() on it alone, so the same numbers to the bit (the floods' days: 27 passes in one)."""
    H, W = f.shape
    ff = f.ravel()
    A = weights.copy()
    nb = A.shape[1]
    w = np.zeros(8)
    for t in range(order.shape[0] - 1, -1, -1):
        i = order[t]
        y, x = i // W, i % W
        tot = 0.0
        for k in range(8):
            ny, nx = y + DY[k], x + DX[k]
            w[k] = 0.0
            if ny < 0 or nx < 0 or ny >= H or nx >= W:
                continue
            s = (ff[i] - ff[ny * W + nx]) / DD[k]
            if s > 0:
                w[k] = s ** p
                tot += w[k]
        if tot <= 0:
            continue
        for k in range(8):
            if w[k] > 0:
                j = (y + DY[k]) * W + x + DX[k]
                for b in range(nb):
                    A[j, b] += A[i, b] * w[k] / tot
    return A


@njit(cache=True)
def accumulate_spread(f, order, weight, p):
    """Like accumulate(), but each cell passes its water to every lower
    neighbour, weighted by slope^p (multiple-flow-direction). Hillslope
    water spreads and converges naturally instead of running in parallel
    grid-aligned lines."""
    H, W = f.shape
    ff = f.ravel()
    A = weight.copy()
    w = np.zeros(8)
    for t in range(order.shape[0] - 1, -1, -1):
        i = order[t]
        y, x = i // W, i % W
        tot = 0.0
        for k in range(8):
            ny, nx = y + DY[k], x + DX[k]
            w[k] = 0.0
            if ny < 0 or nx < 0 or ny >= H or nx >= W:
                continue
            s = (ff[i] - ff[ny * W + nx]) / DD[k]
            if s > 0:
                w[k] = s ** p
                tot += w[k]
        if tot <= 0:
            continue
        for k in range(8):
            if w[k] > 0:
                A[(y + DY[k]) * W + x + DX[k]] += A[i] * w[k] / tot
    return A


@njit(cache=True)
def accumulate_spread_ch(f, order, weight, p, cap, recv, single):
    """accumulate_spread_sink(), but a cell whose water has reached `single`
    (a channel's: area-equivalent, as weight) passes it all to its one
    receiver recv[i] instead of spreading it (multiple flow directions are
    the hillslope's sheet flow; a channel is one thread: Quinn et al. 1995).
    cap all zero: no sinks. Returns (A, sunk)."""
    H, W = f.shape
    ff = f.ravel()
    A = weight.copy()
    sunk = np.zeros_like(A)
    w = np.zeros(8)
    for t in range(order.shape[0] - 1, -1, -1):
        i = order[t]
        if cap[i] > 0 and A[i] > weight[i]:
            d = min(cap[i], A[i] - weight[i])
            A[i] -= d
            sunk[i] = d
        if A[i] >= single:
            j = recv[i]
            if j >= 0 and j != i:
                A[j] += A[i]
                continue
        y, x = i // W, i % W
        tot = 0.0
        for k in range(8):
            ny, nx = y + DY[k], x + DX[k]
            w[k] = 0.0
            if ny < 0 or nx < 0 or ny >= H or nx >= W:
                continue
            s = (ff[i] - ff[ny * W + nx]) / DD[k]
            if s > 0:
                w[k] = s ** p
                tot += w[k]
        if tot <= 0:
            continue
        for k in range(8):
            if w[k] > 0:
                A[(y + DY[k]) * W + x + DX[k]] += A[i] * w[k] / tot
    return A, sunk


@njit(cache=True)
def accumulate_spread_sink(f, order, weight, p, cap):
    """accumulate_spread(), but each cell takes up to cap[i] of the water
    coming into it from upstream underground before passing the rest on (a
    stream crossing limestone loses its water down the ponors: small
    streams sink at the contact, big rivers cross with less; the cell's own
    rain is its weight, already less what sinks where it falls). Returns
    (A, sunk): the water through each cell after its loss, and what each
    cell took."""
    H, W = f.shape
    ff = f.ravel()
    A = weight.copy()
    sunk = np.zeros_like(A)
    w = np.zeros(8)
    for t in range(order.shape[0] - 1, -1, -1):
        i = order[t]
        if cap[i] > 0 and A[i] > weight[i]:
            d = min(cap[i], A[i] - weight[i])
            A[i] -= d
            sunk[i] = d
        y, x = i // W, i % W
        tot = 0.0
        for k in range(8):
            ny, nx = y + DY[k], x + DX[k]
            w[k] = 0.0
            if ny < 0 or nx < 0 or ny >= H or nx >= W:
                continue
            s = (ff[i] - ff[ny * W + nx]) / DD[k]
            if s > 0:
                w[k] = s ** p
                tot += w[k]
        if tot <= 0:
            continue
        for k in range(8):
            if w[k] > 0:
                A[(y + DY[k]) * W + x + DX[k]] += A[i] * w[k] / tot
    return A, sunk
