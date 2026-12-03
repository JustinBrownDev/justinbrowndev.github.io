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
