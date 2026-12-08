"""The island as one solid volume: compiled kernels for bake-volume.py.

  weather():  the rock weathers back from where it started, as a front
              moving into it at a speed set by how weak the rock is
              (geology.hardness_at, 3D: beds, intrusions, joints). Where
              the front has reached is gone; behind it is rock. Soft beds
              under hard ones are cut back (overhangs, cliff bands), open
              joints are followed in as slots, hard rock stands proud.
              Solved as the arrival time of the front (fast marching,
              first-order eikonal) on a voxel grid. Returns the rock's
              field f (< 0 solid, > 0 air).
  rock_top(): the topmost rock surface per column of a field.
  settle():   loose material (the 2D bake's soil and the debris of the rock
              that weathered off) poured onto the rock and left to come to
              rest at its angle of repose: it runs into hollows, off cliffs,
              and what reaches a channel, lake or the sea is carried away.
  surface():  the boundary between solid and air as a mesh (surface nets:
              one vertex per voxel cell the surface passes through, at the
              mean of the crossings on the cell's edges, quads across every
              voxel edge the surface crosses). Vertices are keyed by their
              global cell, so pieces built separately join exactly.
  decimate(): spend triangles only where the shape needs them: quadric
              edge collapse (Garland-Heckbert; the iteration of Sp4cerat's
              Fast-Quadric-Mesh-Simplification), collapsing every edge whose
              error (mean squared distance to the original surface around
              it) stays under a tolerance, no triangle flips, edges no
              longer than a limit above the sea. Locked vertices never move.

Voxel cell (i, j, k) spans [i, i+1] x [j, j+1] x [k, k+1] voxels:
x = i * h east, z = j * h south, y = k * h up. Arrays are indexed
[i, j, k] (k fastest).
"""
import numpy as np
import numba as nb

import geology

KEY_Y0 = 4096  # cell k is stored as k + KEY_Y0 in vertex keys (keys stay positive)


# ---------------------------------------------------------------- weathering

@nb.njit(cache=True)
def _speed(c, i, j, k, k0, h, X, Z, S, up, folded, vj, und, opn, blk, roof, P, vsoft, vratio, V, E, R):
    if V[c] < 0:
        y = (k0 + k) * h
        H = geology.hardness_at(y - up[i, j], y - S[i, j], X[i, j], Z[i, j], folded[i, j], vj[i, j], und[i, j], opn[i, j], blk[i, j], roof[i, j], P)
        # saprolite: above its base (E - depth) the rock has rotted in place:
        # its structure, little of its strength (R per column: depth (m),
        # how fully rotted 0..1, the rotted rock's strength share)
        # the layers the run laid on the rock (timeline.Stack: R[i, j, 3 + 3 m] = (thickness, hardness,
        # soluble 0/1) of layer m, top first): at this depth under the 2D bedrock, its hardness, not the
        # pile's. (Soluble rock weathers at its hardness's speed: what solution takes leaves as dissolved
        # load, not as a faster front and a thicker loose layer; its caves are _karst_caves'. With a speed
        # factor, reef limestone and eolianite also counted as the weakest rock in the collapse rule,
        # which reads strength from speed: no roof of theirs held more than 3 m.)
        K = (R.shape[2] - 3) // 3
        if K > 0 and R[i, j, 3] > 0:
            depth = max(E[i, j] - y, 0.0)
            cum = 0.0
            for m in range(K):
                t = R[i, j, 3 + 3 * m]
                if t <= 0:
                    break
                if depth < cum + t:
                    H = R[i, j, 4 + 3 * m]
                    break
                cum += t
        if R[i, j, 1] > 0 and y > E[i, j] - R[i, j, 0]:
            H *= 1.0 - (1.0 - R[i, j, 2]) * R[i, j, 1]
        V[c] = vsoft * vratio ** H
    return V[c]


@nb.njit(cache=True)
def _hash3(ix, iy, iz):
    """0..1, a fixed hash of a lattice point (no randomness: the same every bake)."""
    hsh = (ix * 374761393 + iy * 668265263 + iz * 2147483647) & 0xFFFFFFFF
    hsh = ((hsh ^ (hsh >> 13)) * 1274126177) & 0xFFFFFFFF
    hsh = hsh ^ (hsh >> 16)
    return (hsh & 0xFFFFFF) / 16777215.0


# (a fixed rotation, about the axis (1, 2, 3) by 37 degrees: no lattice axis
# of the porosity noise lies along x, y or z)
_ROT = np.array([[0.8130, -0.4538, 0.3648], [0.5113, 0.8562, -0.0745], [-0.2785, 0.2471, 0.9281]])


@nb.njit(cache=True)
def _porosity(x, y, z, cell):
    """The soluble rock's uneven porosity, 0..1: value noise of `cell` and a
    finer octave (0.45 cell, weight 0.35), on lattices turned off the grid's
    axes (_ROT, and the fine one by the same turn twice). Single-octave value
    noise on the grid's own axes, thresholded, gave the caves square
    chambers: 0.30 of their walls' normals within 10 degrees of x or z
    against 0.22 for no direction (diag lab: scratch noiselab.py)."""
    R = _ROT
    u = R[0, 0] * x + R[0, 1] * y + R[0, 2] * z
    v = R[1, 0] * x + R[1, 1] * y + R[1, 2] * z
    w = R[2, 0] * x + R[2, 1] * y + R[2, 2] * z
    a = _noise3(u, v, w, cell)
    u2 = R[0, 0] * u + R[0, 1] * v + R[0, 2] * w
    v2 = R[1, 0] * u + R[1, 1] * v + R[1, 2] * w
    w2 = R[2, 0] * u + R[2, 1] * v + R[2, 2] * w
    b = _noise3(u2 + 1000.0, v2, w2, 0.45 * cell)
    # (the sum's spread is narrower than one octave's: stretched back about 0.5 so the threshold keeps its meaning)
    return min(1.0, max(0.0, 0.5 + ((0.65 * a + 0.35 * b) - 0.5) * 1.35))


@nb.njit(cache=True)
def _noise3(x, y, z, cell):
    """Value noise, trilinear between hashed lattice points `cell` apart."""
    fx, fy, fz = x / cell, y / cell, z / cell
    ix, iy, iz = int(np.floor(fx)), int(np.floor(fy)), int(np.floor(fz))
    tx, ty, tz = fx - ix, fy - iy, fz - iz
    tx = tx * tx * (3 - 2 * tx); ty = ty * ty * (3 - 2 * ty); tz = tz * tz * (3 - 2 * tz)
    v = 0.0
    for a in range(2):
        for b in range(2):
            for c in range(2):
                w = (tx if a else 1 - tx) * (ty if b else 1 - ty) * (tz if c else 1 - tz)
                v += w * _hash3(ix + a, iy + b, iz + c)
    return v


@nb.njit(cache=True)
def _notch(T, V, thr, HW, NP, LG, E, h, k0, nx, nz, ny, X, Z, S, up, folded, vj, und, opn, blk, roof, P, vsoft, vratio, R, BK, base):
    """The waves' notches at every waterline of the run, in place: HW[i, j, q]
    the waves' work on bare rock per column at the height (final frame)
    NP[3] + q h (timeline.History, spread over the coast's rock); LG[i, j] =
    (-, the 2D ground surface, the rock's offset) in this pass's frame. Per
    layer a front from the open air (above the 2D ground) sideways into the
    rock at the rock's own speed; a sample is cut where the front reaches it
    within NP[0] (m per unit of work) x the work there, at most NP[1] m;
    NP[7] (waves.quarryContrast, 1: none) raises the rock's speed contrast
    for the waves alone (quarrying along joints and weak beds).
    BK[i, j] = (bottom, top, m): a stream's flood stage beside the column (final
    frame) and how far its floods cut sideways into the rock at that height
    (bake-volume.bank_field: undercut banks), cut by the same front. In a
    band's columns the ground the base level holds (y < base: the front
    took it, the field keeps it solid) is rock to the notch too: a fall's
    pool lies below its lip's base level. Cut samples get T = 0 (air; a
    band's -2: kept open below the base level). The roofs are left to the
    collapse rule."""
    nw = HW.shape[2]
    for k in range(ny):
        y = (k0 + k) * h
        lim = np.zeros(nx * nz)
        byb = np.zeros(nx * nz, np.bool_)   # (the column's cut is a stream's or a fall's band: kept open below the base level)
        anyc = False
        for i in range(nx):
            for j in range(nz):
                q = int(np.floor((y - LG[i, j, 2] - NP[3]) / h + 0.5))
                if q >= 0 and q < nw and HW[i, j, q] > 0:
                    lim[i * nz + j] = min(NP[1], NP[0] * HW[i, j, q])
                if BK[i, j, 2] > 0:
                    yb = y - LG[i, j, 2]
                    if yb >= BK[i, j, 0] and yb <= BK[i, j, 1]:
                        if BK[i, j, 2] > lim[i * nz + j]:
                            lim[i * nz + j] = BK[i, j, 2]
                            byb[i * nz + j] = True
                        if BK[i, j, 2] * vsoft >= 0.5 * h:
                            anyc = True   # (the softest rock goes vsoft x the cut: a bank's soft bed)
                if lim[i * nz + j] >= 0.5 * h:
                    anyc = True
        if not anyc:
            continue
        D = np.full(nx * nz, np.inf)
        hk = np.empty(nx * nz * 4 + 16)
        hc = np.empty(nx * nz * 4 + 16, np.int64)
        n = 0
        # seeds: open air beside rock (air is free, so this is the same as all the open air)
        for i in range(nx):
            for j in range(nz):
                c = (i * nz + j) * ny + k
                if T[c] <= thr[i, j] and y > LG[i, j, 1]:
                    edge = False
                    for e in range(4):
                        ii, jj = i, j
                        if e == 0: ii -= 1
                        elif e == 1: ii += 1
                        elif e == 2: jj -= 1
                        else: jj += 1
                        if ii >= 0 and ii < nx and jj >= 0 and jj < nz and lim[ii * nz + jj] > 0 \
                                and (T[(ii * nz + jj) * ny + k] > thr[ii, jj] or (byb[ii * nz + jj] and y < base[ii, jj])) \
                                and not (byb[ii * nz + jj] and y < base[i, j]):
                            edge = True
                    if edge:
                        D[i * nz + j] = 0.0
                        hk[n] = 0.0; hc[n] = i * nz + j
                        _up(hk, hc, n); n += 1
        while n > 0:
            d, q = hk[0], hc[0]
            n -= 1
            hk[0], hc[0] = hk[n], hc[n]
            _down(hk, hc, n, 0)
            if d > D[q]:
                continue
            i, j = q // nz, q % nz
            for e in range(4):
                ii, jj = i, j
                if e == 0: ii -= 1
                elif e == 1: ii += 1
                elif e == 2: jj -= 1
                else: jj += 1
                if ii < 0 or ii >= nx or jj < 0 or jj >= nz:
                    continue
                cc = (ii * nz + jj) * ny + k
                qq = ii * nz + jj
                held = byb[qq] and y < base[ii, jj] and T[cc] <= thr[ii, jj]
                if T[cc] <= thr[ii, jj] and not held:
                    if y <= LG[ii, jj, 1]:
                        continue   # air under the ground surface: the loose material's place
                    nd_ = d
                else:
                    if lim[qq] <= 0:
                        continue
                    sp_ = _speed(cc, ii, jj, k, k0, h, X, Z, S, up, folded, vj, und, opn, blk, roof, P, vsoft, vratio, V, E, R)
                    if NP[7] != 1.0:
                        # quarrying: the waves pry out joint-bounded blocks and follow weak beds far
                        # faster than they wear intact rock (the speed's contrast raised to NP[7])
                        sp_ = vsoft * (sp_ / vsoft) ** NP[7]
                    nd_ = d + h / sp_
                    if nd_ > lim[qq]:
                        continue
                if nd_ < D[qq]:
                    D[qq] = nd_
                    if n < hk.shape[0]:
                        hk[n] = nd_; hc[n] = qq
                        _up(hk, hc, n); n += 1
        for i in range(nx):
            for j in range(nz):
                c = (i * nz + j) * ny + k
                if D[i * nz + j] < np.inf and (T[c] > thr[i, j] or (byb[i * nz + j] and y < base[i, j])):
                    # (a band's cut: -2, kept open below the base level as a tube is; the base level holds
                    # the open ground a stream drains to, and a hollow under a lip or a bank was never cut by
                    # the weathering front it limits; the waves' notches: 0, as before)
                    T[c] = -2.0 if byb[i * nz + j] else 0.0


@nb.njit(cache=True)
def _karst_caves(T, V, thr, CW, NP, LG, E, R, h, k0, nx, nz, ny, X, Z):
    """Flank-margin caves, in place: in soluble rock (R's layers with a
    speed factor > 1) where the fresh water of the island met the sea's
    (CW[i, j, q]: the waves' work at that height, summed, fading inland over
    the lens margin's width: where the sea stood long, the margin stood
    long too, and it dissolves the rock a few tens of metres in from the
    shore of its time, not further; Mylroie & Carew's flank-margin caves
    of the Bahamas, Bermuda, Isla de Mona), a sample is dissolved hollow
    where fixed value noise (NP[5] m cells: the rock's uneven porosity,
    what makes the caves spongework) falls under NP[4] (the most of the
    rock dissolved) x (1 - exp(-CW / NP[6])) (more the longer). Hollows are
    voids from before (T = -1, V = 2, as lava tubes): their roofs held
    only as far as the collapse rule allows."""
    nw = CW.shape[2]
    K = (R.shape[2] - 3) // 3
    if K <= 0:
        return 0
    cut = 0
    for i in range(nx):
        for j in range(nz):
            for k in range(ny):
                c = (i * nz + j) * ny + k
                if T[c] <= thr[i, j]:
                    continue
                y = (k0 + k) * h
                yf = y - LG[i, j, 2]
                q = int(np.floor((yf - NP[3]) / h + 0.5))
                if q < 0 or q >= nw or CW[i, j, q] <= 0:
                    continue
                # the layer at this depth under the 2D bedrock (E in this pass's frame, as y): soluble?
                depth = max(E[i, j] - y, 0.0)
                cum = 0.0
                sol = False
                for kk in range(K):
                    t = R[i, j, 3 + 3 * kk]
                    if t <= 0:
                        break
                    if depth < cum + t:
                        sol = R[i, j, 5 + 3 * kk] > 0.5
                        break
                    cum += t
                if not sol:
                    continue
                p = NP[4] * (1.0 - np.exp(-CW[i, j, q] / NP[6]))
                if _porosity(X[i, j], yf, Z[i, j], NP[5]) < p:
                    T[c] = -1.0
                    V[c] = 2.0
                    cut += 1
    return cut


@nb.njit(cache=True)
def splat_history(Wp, r, X0, Z0, h, pc, y0, band):
    """Each record's work over its evolution cell's columns, its height
    spread by the band (Gaussian), summed into Wp (N, N, nw), in place."""
    N, nw = Wp.shape[0], Wp.shape[2]
    rq = int(np.ceil(3 * band / h))
    for t in range(r.shape[0]):
        z, x, yn, wk, cm = r[t, 0], r[t, 1], r[t, 2], r[t, 3], r[t, 4]
        half = cm / 2
        i0 = max(0, int(np.floor((x - half - X0) / h)) + pc); i1 = min(N, int(np.ceil((x + half - X0) / h)) + pc)
        j0 = max(0, int(np.floor((z - half - Z0) / h)) + pc); j1 = min(N, int(np.ceil((z + half - Z0) / h)) + pc)
        qc = int(np.floor((yn - y0) / h + 0.5))
        for q in range(max(0, qc - rq), min(nw, qc + rq + 1)):
            w = wk * np.exp(-(((y0 + q * h) - yn) / band) ** 2)
            for i in range(i0, i1):
                for j in range(j0, j1):
                    Wp[i, j, q] += w


@nb.njit(cache=True)
def weather(X, Z, S, cosT, thr, Hs, up, folded, vj, und, opn, blk, roof, P,
            h, k0, ny, vsoft, vhard, sea_floor, LG, cant, base, E, R, air, HW, CW, NP, BK):
    """(f, fallen): f (nx, nz, ny) float32 for the samples (i, j, k) of a
    chunk (sample k at y = (k0 + k) * h); fallen (nx, nz): metres of rock
    per column that collapsed (its debris, for the loose material).
    E the 2D bedrock surface (in this pass's frame: plus the rock's offset,
    LG[..., 2]) and R the saprolite under it (depth, how fully
    rotted, the rotted rock's strength share) per column: rotted rock
    weathers like soft rock. Per column (nx, nz): S where the front starts
    (the rock's surface before it weathered back), cosT the cosine of its
    slope, thr how long the front has run there (m of travel at speed 1;
    0 near water), Hs the soil surface (far below where there is none),
    up the uplift (rock frame b = y - up), the rest geology's x, z-only parts.
    Speed = vsoft * (vhard / vsoft) ** hardness. The waves (LG per column:
    unused, the 2D ground surface and the rock's offset in this pass's frame)
    cut notches, with NP[2] = 1, at every waterline of the run (_notch:
    HW the waves' work per column and height from NP[3] in steps of h), and
    flank-margin caves in soluble rock (_karst_caves: CW, that work spread
    inland over the lens). R: saprolite (depth, rotted, strength) and the
    layers of the stack (thickness, hardness, speed factor), per column.
    cant = (soft, hard) cantilever (m): how far rock can reach out over air
    from rock that is held up from below (0 = no collapse); rock reaching
    further falls (its debris is not kept yet). base: below it the rock
    stays (the base level: weathering can't go lower than its debris drains).
    air (nx, nz, nq): voids in the rock before it weathers (lava tubes), by
    depth under the column's weathered top (q at top + (q - nq) h): air, their
    roofs held only as far as the collapse rule allows."""
    nx, nz = S.shape
    N = nx * nz * ny
    T = np.full(N, np.inf)
    V = np.full(N, -1.0, np.float32)
    state = np.zeros(N, np.uint8)  # 0 far, 1 trial, 2 known
    vratio = vhard / vsoft
    tmax = 0.0
    for i in range(nx):
        for j in range(nz):
            tmax = max(tmax, thr[i, j])

    # Known at the start: everything above the starting surface (and a
    # cell and a half into it), at its distance from it (planar estimate).
    for i in range(nx):
        for j in range(nz):
            kS = S[i, j] / h - k0
            ks = int(np.floor(kS))
            kc = min(ny - 1, max(0, ks))
            vS = _speed((i * nz + j) * ny + kc, i, j, kc, k0, h, X, Z, S, up, folded, vj, und, opn, blk, roof, P, vsoft, vratio, V, E, R)
            kb = max(0, int(np.ceil(kS - 1.5)))
            # (air above S: no more than a few cells' time before the start. Unbounded, air standing
            # far above a low S (the map's open edge, a sheer drop) handed the rock beside it all that
            # time, and the front ran hundreds of metres in from the side: diag/block3d.py's coast)
            tair = -3.0 * h / vS
            for k in range(kb, ny):
                c = (i * nz + j) * ny + k
                T[c] = max((S[i, j] - (k0 + k) * h) * cosT[i, j] / vS, tair)
                V[c] = vS
                state[c] = 2

    cap = 1 << 16
    hk = np.empty(cap)
    hc = np.empty(cap, np.int64)
    n = 0
    stride_i, stride_j = nz * ny, ny

    # seed: far neighbours of the known cells
    for i in range(nx):
        for j in range(nz):
            for k in range(ny):
                c = (i * nz + j) * ny + k
                if state[c] != 0:
                    continue
                near = False
                if k + 1 < ny and state[c + 1] == 2:
                    near = True
                elif i > 0 and state[c - stride_i] == 2:
                    near = True
                elif i + 1 < nx and state[c + stride_i] == 2:
                    near = True
                elif j > 0 and state[c - stride_j] == 2:
                    near = True
                elif j + 1 < nz and state[c + stride_j] == 2:
                    near = True
                if not near:
                    continue
                t = _solve(c, i, j, k, nx, nz, ny, T, state, h / _speed(c, i, j, k, k0, h, X, Z, S, up, folded, vj, und, opn, blk, roof, P, vsoft, vratio, V, E, R))
                T[c] = t
                state[c] = 1
                if n == cap:
                    cap *= 2
                    hk2 = np.empty(cap); hk2[:n] = hk[:n]; hk = hk2
                    hc2 = np.empty(cap, np.int64); hc2[:n] = hc[:n]; hc = hc2
                hk[n] = t; hc[n] = c
                _up(hk, hc, n)
                n += 1

    while n > 0:
        t, c = hk[0], hc[0]
        n -= 1
        hk[0], hc[0] = hk[n], hc[n]
        _down(hk, hc, n, 0)
        if state[c] == 2 or t > T[c]:
            continue
        if t > tmax:
            break
        state[c] = 2
        i = c // stride_i
        j = (c // ny) % nz
        k = c % ny
        for d in range(6):
            ii, jj, kk = i, j, k
            if d == 0: ii -= 1
            elif d == 1: ii += 1
            elif d == 2: jj -= 1
            elif d == 3: jj += 1
            elif d == 4: kk -= 1
            else: kk += 1
            if ii < 0 or ii >= nx or jj < 0 or jj >= nz or kk < 0 or kk >= ny:
                continue
            cc = (ii * nz + jj) * ny + kk
            if state[cc] == 2:
                continue
            tn = _solve(cc, ii, jj, kk, nx, nz, ny, T, state,
                        h / _speed(cc, ii, jj, kk, k0, h, X, Z, S, up, folded, vj, und, opn, blk, roof, P, vsoft, vratio, V, E, R))
            if tn < T[cc]:
                T[cc] = tn
                state[cc] = 1
                if n == cap:
                    cap *= 2
                    hk2 = np.empty(cap); hk2[:n] = hk[:n]; hk = hk2
                    hc2 = np.empty(cap, np.int64); hc2[:n] = hc[:n]; hc = hc2
                hk[n] = tn; hc[n] = cc
                _up(hk, hc, n)
                n += 1

    # the waves' notch at the waterline, from the open water in (before the
    # collapse rule, which drops a roof that reaches too far over it)
    if NP[2] > 0:
        _notch(T, V, thr, HW, NP, LG, E, h, k0, nx, nz, ny, X, Z, S, up, folded, vj, und, opn, blk, roof, P, vsoft, vratio, R, BK, base)

    # voids that were there before the weathering (lava tubes), by depth
    # under each column's weathered rock top: air[i, j, q] at y = top + (q - nq) h
    nq = air.shape[2]
    for i in range(nx):
        for j in range(nz):
            kt = -1
            for k in range(ny - 1, -1, -1):
                if T[(i * nz + j) * ny + k] > thr[i, j]:
                    kt = k
                    break
            if kt < 0:
                continue
            for q in range(nq):
                k = kt + q - nq
                if 0 <= k < ny and air[i, j, q]:
                    c = (i * nz + j) * ny + k
                    T[c] = -1.0
                    V[c] = 2.0   # (marks a tube: kept as air below the base level too)

    # flank-margin caves in soluble rock at the old waterlines (marked as voids from before, like tubes)
    if NP[2] > 0 and NP[4] > 0:
        _karst_caves(T, V, thr, CW, NP, LG, E, R, h, k0, nx, nz, ny, X, Z)

    # Collapse: layer by layer from the bottom, rock is held if the rock
    # under it is held, or if it is within its cantilever reach (along the
    # layer, through rock) of rock that is.
    fallen = np.zeros((nx, nz))
    if cant[1] > 0:
        held = np.zeros((nx, nz), np.bool_)
        prev = np.ones((nx, nz), np.bool_)
        dist = np.empty((nx, nz))
        lnr = np.log(vratio)
        for k in range(ny):
            for i in range(nx):
                for j in range(nz):
                    c = (i * nz + j) * ny + k
                    rock = T[c] > thr[i, j]
                    dist[i, j] = 0.0 if (rock and prev[i, j]) else (np.inf if rock else -1.0)
            # chamfer distance through rock (-1 = air, never passed)
            for rep_ in range(2):
                for i in range(nx):
                    for j in range(nz):
                        if dist[i, j] <= 0: continue
                        d = dist[i, j]
                        if i > 0 and dist[i - 1, j] >= 0: d = min(d, dist[i - 1, j] + 1)
                        if j > 0 and dist[i, j - 1] >= 0: d = min(d, dist[i, j - 1] + 1)
                        if i > 0 and j > 0 and dist[i - 1, j - 1] >= 0: d = min(d, dist[i - 1, j - 1] + 1.4142)
                        if i > 0 and j + 1 < nz and dist[i - 1, j + 1] >= 0: d = min(d, dist[i - 1, j + 1] + 1.4142)
                        dist[i, j] = d
                for i in range(nx - 1, -1, -1):
                    for j in range(nz - 1, -1, -1):
                        if dist[i, j] <= 0: continue
                        d = dist[i, j]
                        if i + 1 < nx and dist[i + 1, j] >= 0: d = min(d, dist[i + 1, j] + 1)
                        if j + 1 < nz and dist[i, j + 1] >= 0: d = min(d, dist[i, j + 1] + 1)
                        if i + 1 < nx and j + 1 < nz and dist[i + 1, j + 1] >= 0: d = min(d, dist[i + 1, j + 1] + 1.4142)
                        if i + 1 < nx and j > 0 and dist[i + 1, j - 1] >= 0: d = min(d, dist[i + 1, j - 1] + 1.4142)
                        dist[i, j] = d
            for i in range(nx):
                for j in range(nz):
                    if dist[i, j] < 0:
                        held[i, j] = False
                        continue
                    if dist[i, j] == 0:
                        held[i, j] = True
                        continue
                    c = (i * nz + j) * ny + k
                    v = _speed(c, i, j, k, k0, h, X, Z, S, up, folded, vj, und, opn, blk, roof, P, vsoft, vratio, V, E, R)
                    H = min(1.0, max(0.0, np.log(v / vsoft) / lnr)) if lnr != 0 else 0.5
                    reach = cant[0] + (cant[1] - cant[0]) * H
                    held[i, j] = dist[i, j] * h <= reach
                    if not held[i, j]:
                        T[c] = -1.0   # fallen: air (its debris counted for the loose material)
                        V[c] = 1.0
                        fallen[i, j] += h
            for i in range(nx):
                for j in range(nz):
                    prev[i, j] = held[i, j]

    # The field: rock behind the front (arrival later than thr), soil up to
    # Hs, everything below the sea floor solid. Clamped to +-2 cells.
    f = np.empty((nx, nz, ny), np.float32)
    lim = 2 * h
    for i in range(nx):
        for j in range(nz):
            for k in range(ny):
                c = (i * nz + j) * ny + k
                y = (k0 + k) * h
                if T[c] == np.inf:
                    fr = -lim
                else:
                    fr = (thr[i, j] - T[c]) * (V[c] if V[c] > 0 else 1.0)
                fs = y - Hs[i, j]
                v = min(fr, fs, y - sea_floor, y - base[i, j])
                if V[c] == 2.0 and T[c] == -1.0 and y > sea_floor:
                    v = lim   # a void from before (a lava tube) whose roof held: air, whatever the base level
                elif T[c] == -2.0 and y > sea_floor:
                    v = lim   # a band's cut (an undercut bank, the hollow behind a fall): air
                f[i, j, k] = max(-lim, min(lim, v))
    return f, fallen


@nb.njit(cache=True)
def rock_top(f, k0, h):
    """Per column (nx, nz): the height of the topmost rock surface in the
    field f (< 0 solid), interpolated between samples; -1e9 where none."""
    nx, nz, ny = f.shape
    out = np.full((nx, nz), -1e9)
    for i in range(nx):
        for j in range(nz):
            for k in range(ny - 1, -1, -1):
                if f[i, j, k] < 0:
                    y = (k0 + k) * h
                    if k + 1 < ny:
                        a, b = f[i, j, k], f[i, j, k + 1]
                        y += h * a / (a - b)
                    out[i, j] = y
                    break
    return out


@nb.njit(cache=True)
def settle(R, t, g, sink, tan_f, tan_g, cell, max_moves):
    """Loose material at rest on the rock. R the rock's top per cell, t the
    loose depth on it, g how much of that is coarse (blocks, gravel). Where
    the loose surface R + t stands steeper towards a neighbour than its angle
    of repose (tan_f fines .. tan_g coarse, by its share of coarse), the
    excess slides down to the lower neighbours (in proportion to how far
    each is over); what reaches a sink (channels, lakes, the sea: carried
    away) is gone. A queue of cells to look at, so material can run all
    the way down a slope into a hollow. Changes t and g in place; returns
    (depth carried away (sum, m), moves)."""
    H, W = R.shape
    dy = np.array([-1, -1, -1, 0, 0, 1, 1, 1])
    dx = np.array([-1, 0, 1, -1, 1, -1, 0, 1])
    dd = np.array([1.4142135, 1.0, 1.4142135, 1.0, 1.0, 1.4142135, 1.0, 1.4142135]) * cell
    n = H * W
    queue = np.empty(n, np.int64)
    inq = np.zeros(n, np.bool_)
    head = 0
    cnt = 0
    for c in range(n):
        y, x = c // W, c % W
        if t[y, x] > 1e-4 and not sink[y, x]:
            queue[cnt] = c; cnt += 1; inq[c] = True
    gone = 0.0
    moves = 0
    exc = np.empty(8)
    while cnt > 0 and moves < max_moves:
        c = queue[head]; head = (head + 1) % n; cnt -= 1; inq[c] = False
        y, x = c // W, c % W
        ti = t[y, x]
        if ti <= 1e-4 or sink[y, x]:
            continue
        share = min(1.0, max(0.0, g[y, x] / ti))
        tn = tan_f + (tan_g - tan_f) * share
        Li = R[y, x] + ti
        tot = 0.0
        mx = 0.0
        for d in range(8):
            yy, xx = y + dy[d], x + dx[d]
            exc[d] = 0.0
            if yy < 0 or xx < 0 or yy >= H or xx >= W:
                continue
            e = Li - (R[yy, xx] + t[yy, xx]) - tn * dd[d]
            if e > 0:
                exc[d] = e
                tot += e
                mx = max(mx, e)
        if tot <= 1e-4:
            continue
        m = min(ti, 0.5 * mx)          # half the worst excess: both sides meet at the slope
        mg = m * share
        t[y, x] = ti - m
        g[y, x] = max(0.0, g[y, x] - mg)
        moves += 1
        for d in range(8):
            if exc[d] <= 0:
                continue
            yy, xx = y + dy[d], x + dx[d]
            a = m * exc[d] / tot
            if sink[yy, xx]:
                gone += a
                continue
            t[yy, xx] += a
            g[yy, xx] += mg * exc[d] / tot
            cc = yy * W + xx
            if not inq[cc]:
                queue[(head + cnt) % n] = cc; cnt += 1; inq[cc] = True
        if not inq[c] and t[y, x] > 1e-4:
            queue[(head + cnt) % n] = c; cnt += 1; inq[c] = True
    return gone, moves


@nb.njit(cache=True)
def _solve(c, i, j, k, nx, nz, ny, T, state, F):
    """First-order eikonal update from the known neighbours; F = h / speed."""
    sx, sz = nz * ny, ny
    a = np.inf
    if i > 0 and state[c - sx] == 2: a = T[c - sx]
    if i + 1 < nx and state[c + sx] == 2: a = min(a, T[c + sx])
    b = np.inf
    if j > 0 and state[c - sz] == 2: b = T[c - sz]
    if j + 1 < nz and state[c + sz] == 2: b = min(b, T[c + sz])
    e = np.inf
    if k > 0 and state[c - 1] == 2: e = T[c - 1]
    if k + 1 < ny and state[c + 1] == 2: e = min(e, T[c + 1])
    # sort a <= b <= e
    if a > b: a, b = b, a
    if b > e: b, e = e, b
    if a > b: a, b = b, a
    t = a + F
    if t > b:
        t = 0.5 * (a + b + np.sqrt(max(0.0, 2 * F * F - (a - b) ** 2)))
        if t > e:
            s = a + b + e
            q = a * a + b * b + e * e - F * F
            t = (s + np.sqrt(max(0.0, s * s - 3 * q))) / 3
    return t


@nb.njit(cache=True)
def _up(hk, hc, i):
    while i > 0:
        p = (i - 1) >> 1
        if hk[p] <= hk[i]:
            break
        hk[p], hk[i] = hk[i], hk[p]
        hc[p], hc[i] = hc[i], hc[p]
        i = p


@nb.njit(cache=True)
def _down(hk, hc, n, i):
    while True:
        l = 2 * i + 1
        if l >= n:
            break
        m = l
        if l + 1 < n and hk[l + 1] < hk[l]:
            m = l + 1
        if hk[i] <= hk[m]:
            break
        hk[m], hk[i] = hk[i], hk[m]
        hc[m], hc[i] = hc[i], hc[m]
        i = m


# ---------------------------------------------------------------- surface

@nb.njit(cache=True)
def surface(f, i0, j0, k0, ci, cj, C, h, NX, NZ):
    """Surface nets over a chunk: f samples (nx, nz, ny), sample (i, j, k)
    at global voxel (i0 + i, j0 + j, k0 + k). The chunk owns the voxel
    edges whose lower sample lies in its core columns [ci, ci + C) x
    [cj, cj + C) (local), and makes the vertices of cells [ci - 1, ci + C)
    (those of its own core, plus the ring its edges reach into).
    Returns (keys int64, positions (n, 3), triangles (m, 3) int32 into them)."""
    nx, nz, ny = f.shape
    vid = np.full((C + 1, C + 1, ny - 1), -1, np.int32)
    pos = np.empty((4 * (C + 1) * (C + 1) * 2, 3))
    keys = np.empty(pos.shape[0], np.int64)
    nv = 0
    for a in range(C + 1):
        i = ci - 1 + a
        for b in range(C + 1):
            j = cj - 1 + b
            for k in range(ny - 1):
                inside = 0
                for q in range(8):
                    if f[i + (q & 1), j + ((q >> 1) & 1), k + (q >> 2)] < 0:
                        inside += 1
                if inside == 0 or inside == 8:
                    continue
                sx = sy = sz = 0.0
                m = 0
                for e in range(12):
                    # edge e: axis = e // 4, the other two bits from e % 4
                    ax = e // 4
                    u, w = e & 1, (e >> 1) & 1
                    if ax == 0:
                        p0 = (0, u, w); p1 = (1, u, w)
                    elif ax == 1:
                        p0 = (u, 0, w); p1 = (u, 1, w)
                    else:
                        p0 = (u, w, 0); p1 = (u, w, 1)
                    fa = f[i + p0[0], j + p0[1], k + p0[2]]
                    fb = f[i + p1[0], j + p1[1], k + p1[2]]
                    if (fa < 0) == (fb < 0):
                        continue
                    t = fa / (fa - fb)
                    sx += p0[0] + (p1[0] - p0[0]) * t
                    sz += p0[1] + (p1[1] - p0[1]) * t
                    sy += p0[2] + (p1[2] - p0[2]) * t
                    m += 1
                if nv == pos.shape[0]:
                    p2 = np.empty((pos.shape[0] * 2, 3)); p2[:nv] = pos[:nv]; pos = p2
                    k2 = np.empty(pos.shape[0], np.int64); k2[:nv] = keys[:nv]; keys = k2
                gi, gj, gk = i0 + i, j0 + j, k0 + k
                pos[nv, 0] = (gi + sx / m) * h
                pos[nv, 1] = (gk + sy / m) * h
                pos[nv, 2] = (gj + sz / m) * h
                keys[nv] = ((gk + KEY_Y0) * NZ + gj) * NX + gi
                vid[a, b, k] = nv
                nv += 1

    tris = np.empty((4 * C * C * 4, 3), np.int32)
    nt = 0
    for a in range(1, C + 1):          # sample i = ci - 1 + a, in [ci, ci + C)
        i = ci - 1 + a
        for b in range(1, C + 1):
            j = cj - 1 + b
            for k in range(ny):
                f0 = f[i, j, k]
                for ax in range(3):
                    if ax == 0:
                        if i + 1 >= nx or k < 1 or k >= ny - 1: continue
                        f1 = f[i + 1, j, k]
                    elif ax == 1:
                        if j + 1 >= nz or k < 1 or k >= ny - 1: continue
                        f1 = f[i, j + 1, k]
                    else:
                        if k + 1 >= ny: continue
                        f1 = f[i, j, k + 1]
                    if (f0 < 0) == (f1 < 0):
                        continue
                    # the four cells around the edge (a, b index vid; cell = sample - 1 .. sample)
                    if ax == 0:    # along x: cells (a, b-1..b, k-1..k)
                        q0 = vid[a, b - 1, k - 1]; q1 = vid[a, b, k - 1]; q2 = vid[a, b, k]; q3 = vid[a, b - 1, k]
                    elif ax == 1:  # along z: cells (a-1..a, b, k-1..k)
                        q0 = vid[a - 1, b, k - 1]; q1 = vid[a, b, k - 1]; q2 = vid[a, b, k]; q3 = vid[a - 1, b, k]
                    else:          # along y: cells (a-1..a, b-1..b, k)
                        q0 = vid[a - 1, b - 1, k]; q1 = vid[a, b - 1, k]; q2 = vid[a, b, k]; q3 = vid[a - 1, b, k]
                    if q0 < 0 or q1 < 0 or q2 < 0 or q3 < 0:
                        continue
                    # outward = from solid to air along the edge's axis
                    out = 1.0 if f0 < 0 else -1.0
                    # split along the shorter diagonal
                    d02 = 0.0; d13 = 0.0
                    for s in range(3):
                        d02 += (pos[q0, s] - pos[q2, s]) ** 2
                        d13 += (pos[q1, s] - pos[q3, s]) ** 2
                    if d02 <= d13:
                        A0, A1, A2, B0, B1, B2 = q0, q1, q2, q0, q2, q3
                    else:
                        A0, A1, A2, B0, B1, B2 = q0, q1, q3, q1, q2, q3
                    # orient: the quad's normal along the axis must point outward
                    ux = pos[q2, 0] - pos[q0, 0]; uy = pos[q2, 1] - pos[q0, 1]; uz = pos[q2, 2] - pos[q0, 2]
                    vx = pos[q3, 0] - pos[q1, 0]; vy = pos[q3, 1] - pos[q1, 1]; vz = pos[q3, 2] - pos[q1, 2]
                    nxv = uy * vz - uz * vy; nyv = uz * vx - ux * vz; nzv = ux * vy - uy * vx
                    along = nxv if ax == 0 else (nzv if ax == 1 else nyv)
                    flip = along * out < 0
                    if nt + 2 > tris.shape[0]:
                        t2 = np.empty((tris.shape[0] * 2, 3), np.int32); t2[:nt] = tris[:nt]; tris = t2
                    if flip:
                        tris[nt, 0] = A0; tris[nt, 1] = A2; tris[nt, 2] = A1
                        tris[nt + 1, 0] = B0; tris[nt + 1, 1] = B2; tris[nt + 1, 2] = B1
                    else:
                        tris[nt, 0] = A0; tris[nt, 1] = A1; tris[nt, 2] = A2
                        tris[nt + 1, 0] = B0; tris[nt + 1, 1] = B1; tris[nt + 1, 2] = B2
                    nt += 2
    return keys[:nv].copy(), pos[:nv].copy(), tris[:nt].copy()


# ---------------------------------------------------------------- decimation

@nb.njit(cache=True)
def _qerr(Q, x, y, z):
    return (Q[0] * x * x + 2 * Q[1] * x * y + 2 * Q[2] * x * z + 2 * Q[3] * x + Q[4] * y * y
            + 2 * Q[5] * y * z + 2 * Q[6] * y + Q[7] * z * z + 2 * Q[8] * z + Q[9])


@nb.njit(cache=True)
def _edge(P, Q, W, i0, i1, out):
    """Error of collapsing edge i0-i1 and the best position (into out)."""
    q = Q[i0] + Q[i1]
    w = max(W[i0] + W[i1], 1e-12)
    det = q[0] * (q[4] * q[7] - q[5] * q[5]) - q[1] * (q[1] * q[7] - q[5] * q[2]) + q[2] * (q[1] * q[5] - q[4] * q[2])
    best = np.inf
    mx = 0.5 * (P[i0, 0] + P[i1, 0]); my = 0.5 * (P[i0, 1] + P[i1, 1]); mz = 0.5 * (P[i0, 2] + P[i1, 2])
    L2 = (P[i0, 0] - P[i1, 0]) ** 2 + (P[i0, 1] - P[i1, 1]) ** 2 + (P[i0, 2] - P[i1, 2]) ** 2
    if abs(det) > 1e-12 * (abs(q[0]) + abs(q[4]) + abs(q[7]) + 1e-30) ** 3:
        x = -(q[3] * (q[4] * q[7] - q[5] * q[5]) - q[1] * (q[6] * q[7] - q[5] * q[8]) + q[2] * (q[6] * q[5] - q[4] * q[8])) / det
        y = -(q[0] * (q[6] * q[7] - q[8] * q[5]) - q[3] * (q[1] * q[7] - q[5] * q[2]) + q[2] * (q[1] * q[8] - q[6] * q[2])) / det
        z = -(q[0] * (q[4] * q[8] - q[5] * q[6]) - q[1] * (q[1] * q[8] - q[6] * q[2]) + q[3] * (q[1] * q[5] - q[4] * q[2])) / det
        if (x - mx) ** 2 + (y - my) ** 2 + (z - mz) ** 2 <= L2:  # stay near the edge
            best = _qerr(q, x, y, z) / w
            out[0] = x; out[1] = y; out[2] = z
    for s in range(3):
        if s == 0: x, y, z = P[i0, 0], P[i0, 1], P[i0, 2]
        elif s == 1: x, y, z = P[i1, 0], P[i1, 1], P[i1, 2]
        else: x, y, z = mx, my, mz
        e = _qerr(q, x, y, z) / w
        if e < best:
            best = e
            out[0] = x; out[1] = y; out[2] = z
    return max(best, 0.0)


@nb.njit(cache=True)
def _tri_normal(P, T, t, out):
    a, b, c = T[t, 0], T[t, 1], T[t, 2]
    ux = P[b, 0] - P[a, 0]; uy = P[b, 1] - P[a, 1]; uz = P[b, 2] - P[a, 2]
    vx = P[c, 0] - P[a, 0]; vy = P[c, 1] - P[a, 1]; vz = P[c, 2] - P[a, 2]
    nx = uy * vz - uz * vy; ny = uz * vx - ux * vz; nz = ux * vy - uy * vx
    L = np.sqrt(nx * nx + ny * ny + nz * nz)
    if L > 0:
        out[0] = nx / L; out[1] = ny / L; out[2] = nz / L
    return 0.5 * L


@nb.njit(cache=True)
def _flipped(P, T, TN, tdel, rt, rv, start, count, p, i0, i1, dele, max_edge2, sea_y):
    for k in range(count):
        t = rt[start + k]
        if tdel[t]:
            continue
        s = rv[start + k]
        id1 = T[t, (s + 1) % 3]
        id2 = T[t, (s + 2) % 3]
        if id1 == i1 or id2 == i1:
            dele[k] = 1
            continue
        d1x = P[id1, 0] - p[0]; d1y = P[id1, 1] - p[1]; d1z = P[id1, 2] - p[2]
        d2x = P[id2, 0] - p[0]; d2y = P[id2, 1] - p[1]; d2z = P[id2, 2] - p[2]
        l1 = d1x * d1x + d1y * d1y + d1z * d1z
        l2 = d2x * d2x + d2y * d2y + d2z * d2z
        if l1 <= 0 or l2 <= 0:
            return True
        if max(P[id1, 1], P[id2, 1], p[1]) > sea_y and max(l1, l2) > max_edge2:
            return True
        l1 = np.sqrt(l1); l2 = np.sqrt(l2)
        d1x /= l1; d1y /= l1; d1z /= l1; d2x /= l2; d2y /= l2; d2z /= l2
        if abs(d1x * d2x + d1y * d2y + d1z * d2z) > 0.999:
            return True
        nx = d1y * d2z - d1z * d2y; ny = d1z * d2x - d1x * d2z; nz = d1x * d2y - d1y * d2x
        L = np.sqrt(nx * nx + ny * ny + nz * nz)
        if L <= 0:
            return True
        if (nx * TN[t, 0] + ny * TN[t, 1] + nz * TN[t, 2]) / L < 0.3:
            return True
        dele[k] = 0
    return False


@nb.njit(cache=True)
def decimate(P, T, locked, tol, max_edge, sea_y, max_iter):
    """Collapse edges while the error stays under tol (m, rms distance).
    P (n, 3) float64 is modified in place; T (m, 3) int32. Returns the
    surviving triangles (vertex indices into P). Vertices on an open edge
    of the mesh are held unless both ends are below sea_y."""
    nv = P.shape[0]
    T = T.copy()
    nt = T.shape[0]
    tol2 = tol * tol
    max_edge2 = max_edge * max_edge
    Q = np.zeros((nv, 10))
    W = np.zeros(nv)
    TN = np.zeros((nt, 3))
    TE = np.zeros((nt, 4))
    tdel = np.zeros(nt, np.bool_)
    tdirty = np.zeros(nt, np.bool_)
    nrm = np.zeros(3)
    for t in range(nt):
        area = _tri_normal(P, T, t, nrm)
        TN[t, 0] = nrm[0]; TN[t, 1] = nrm[1]; TN[t, 2] = nrm[2]
        a, b, c = nrm[0], nrm[1], nrm[2]
        d = -(a * P[T[t, 0], 0] + b * P[T[t, 0], 1] + c * P[T[t, 0], 2])
        w = area + 1e-9
        for s in range(3):
            v = T[t, s]
            Q[v, 0] += w * a * a; Q[v, 1] += w * a * b; Q[v, 2] += w * a * c; Q[v, 3] += w * a * d
            Q[v, 4] += w * b * b; Q[v, 5] += w * b * c; Q[v, 6] += w * b * d
            Q[v, 7] += w * c * c; Q[v, 8] += w * c * d; Q[v, 9] += w * d * d
            W[v] += w
    # open edges: an edge used by one triangle (counted via sorted pairs)
    hold = locked.copy()
    E = np.empty((nt * 3, 2), np.int64)
    for t in range(nt):
        for s in range(3):
            a = T[t, s]; b = T[t, (s + 1) % 3]
            E[t * 3 + s, 0] = min(a, b); E[t * 3 + s, 1] = max(a, b)
    ek = E[:, 0] * nv + E[:, 1]
    order = np.argsort(ek)
    m = 0
    while m < len(order):
        r = m
        while r + 1 < len(order) and ek[order[r + 1]] == ek[order[m]]:
            r += 1
        if r == m:
            a = E[order[m], 0]; b = E[order[m], 1]
            if P[a, 1] > sea_y or P[b, 1] > sea_y:
                hold[a] = True; hold[b] = True
        m = r + 1
    tmp = np.zeros(3)
    for t in range(nt):
        for s in range(3):
            TE[t, s] = _edge(P, Q, W, T[t, s], T[t, (s + 1) % 3], tmp)
        TE[t, 3] = min(TE[t, 0], TE[t, 1], TE[t, 2])

    rcap = nt * 3 * 2
    rt = np.empty(rcap, np.int32)
    rv = np.empty(rcap, np.int8)
    tstart = np.zeros(nv, np.int64)
    tcount = np.zeros(nv, np.int64)
    p = np.zeros(3)
    for it in range(max_iter):
        # compact and rebuild the vertex -> triangle references
        w_ = 0
        for t in range(nt):
            if not tdel[t]:
                if w_ != t:
                    T[w_] = T[t]; TN[w_] = TN[t]; TE[w_] = TE[t]
                tdel[w_] = False
                w_ += 1
        nt = w_
        tdirty[:nt] = False
        tcount[:] = 0
        for t in range(nt):
            for s in range(3):
                tcount[T[t, s]] += 1
        acc = 0
        for v in range(nv):
            tstart[v] = acc
            acc += tcount[v]
        if acc * 2 > rcap:
            rcap = acc * 2
            rt = np.empty(rcap, np.int32)
            rv = np.empty(rcap, np.int8)
        tcount[:] = 0
        for t in range(nt):
            for s in range(3):
                v = T[t, s]
                rt[tstart[v] + tcount[v]] = t
                rv[tstart[v] + tcount[v]] = s
                tcount[v] += 1
        nref = acc
        collapsed = 0
        for t in range(nt):
            if tdel[t] or tdirty[t] or TE[t, 3] > tol2:
                continue
            for s in range(3):
                if TE[t, s] > tol2:
                    continue
                i0 = T[t, s]; i1 = T[t, (s + 1) % 3]
                if hold[i0] or hold[i1]:
                    continue
                _edge(P, Q, W, i0, i1, p)
                d0 = np.zeros(tcount[i0], np.int8)
                d1 = np.zeros(tcount[i1], np.int8)
                if _flipped(P, T, TN, tdel, rt, rv, tstart[i0], tcount[i0], p, i0, i1, d0, max_edge2, sea_y):
                    continue
                if _flipped(P, T, TN, tdel, rt, rv, tstart[i1], tcount[i1], p, i1, i0, d1, max_edge2, sea_y):
                    continue
                P[i0, 0] = p[0]; P[i0, 1] = p[1]; P[i0, 2] = p[2]
                Q[i0] += Q[i1]
                W[i0] += W[i1]
                st = nref
                for pass_ in range(2):
                    iv = i0 if pass_ == 0 else i1
                    dd = d0 if pass_ == 0 else d1
                    for k in range(tcount[iv]):
                        r = tstart[iv] + k
                        tt = rt[r]
                        if tdel[tt]:
                            continue
                        if dd[k]:
                            tdel[tt] = True
                            continue
                        T[tt, rv[r]] = i0
                        tdirty[tt] = True
                        _tri_normal(P, T, tt, nrm)
                        TN[tt, 0] = nrm[0]; TN[tt, 1] = nrm[1]; TN[tt, 2] = nrm[2]
                        for e in range(3):
                            TE[tt, e] = _edge(P, Q, W, T[tt, e], T[tt, (e + 1) % 3], tmp)
                        TE[tt, 3] = min(TE[tt, 0], TE[tt, 1], TE[tt, 2])
                        if nref == rcap:
                            rcap *= 2
                            rt2 = np.empty(rcap, np.int32); rt2[:nref] = rt[:nref]; rt = rt2
                            rv2 = np.empty(rcap, np.int8); rv2[:nref] = rv[:nref]; rv = rv2
                        rt[nref] = tt; rv[nref] = rv[r]
                        nref += 1
                cnt = nref - st
                if cnt <= tcount[i0]:
                    for k in range(cnt):
                        rt[tstart[i0] + k] = rt[st + k]; rv[tstart[i0] + k] = rv[st + k]
                    nref = st
                else:
                    tstart[i0] = st
                tcount[i0] = cnt
                collapsed += 1
                break
        if collapsed == 0:
            break
    out = np.empty((nt, 3), np.int32)
    w_ = 0
    for t in range(nt):
        if not tdel[t]:
            out[w_] = T[t]
            w_ += 1
    return out[:w_]
