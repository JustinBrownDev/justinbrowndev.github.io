"""One clock for the island's history: what changes through the run besides
the landscape processes themselves, and what the run leaves on record.

The evolution (erode._level) runs one ice-age cycle (erode.sea_level: the
sea falls to seaLevel.lowMeters, stays, rises back). Everything here reads
that clock, so features formed at a waterline, a water table or a climate
line move with it:

  cooling():  the climate cools with the sea (`timeline.coolingAtLowStand`
     degrees at the low stand, in proportion to how far the sea is down).
  activity(): volcanism moving south (`volcanism`): a front of volcanic
     building passes from the island's north to its south through the run;
     each latitude gets its construction (the uplift the run gives it) while
     the front is near, and sinks afterwards (the old volcano's load bends
     the plate: subsidence).
  waterline_work(): what the waves did to bare rock at the waterline this
     step (`history`), recorded per shore cell at the rock's own frame
     (sea level minus the cell's cumulative uplift: a level in the rock that
     later uplift or subsidence carries with it) for the volume's notches,
     sea caves and flank-margin caves at every level the sea stood.
  reef_growth(): coral reef (`reef`): carbonate grows on hard ground in
     light, warm, clear water, up to low water; it keeps up with a rising
     sea and dies under mud or sand. What it builds is limestone (`lime`,
     thickness at the top of the rock).
  dissolve(): karst (`karst`): limestone above the sea dissolves in the rain
     (chemical denudation) and swallows part of it (the water sinks into
     the rock instead of running off).

All pure functions of their inputs (no state here but `History`, which only
collects records), so each piece can be tested alone (tests/test_timeline.py)
and switched off by its own block in island.json.
"""
import numpy as np


def _smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ climate

def cooling(L, cfg):
    """Degrees colder than today when the sea stands at L (m, <= 0): the
    ice-age climate, in proportion to how far the sea is down."""
    tl = cfg.get('timeline') or {}
    rec = cfg['seaLevel'].get('record') or {}
    # (with the real record: coolingAtLowStand at its glacial maxima, glacialMeters below today's)
    low = -abs(rec.get('glacialMeters', 120)) if rec.get('enabled') else cfg['seaLevel'].get('lowMeters', 0)
    if not tl.get('coolingAtLowStand') or low == 0:
        return 0.0
    return float(tl['coolingAtLowStand']) * float(np.clip(L / low, 0.0, 1.0))


# ------------------------------------------------------------------ volcanism

class Volcanism:
    """The front of volcanic building moving south. Per latitude z (m
    south): the front passes at t_pass(z), uniformly from the island's
    northern edge (zNorth) to its southern (zSouth) between startShare and
    endShare of the run. The activity there is a Gaussian in time around
    t_pass (activeShare of the run wide). `background` of each column's
    construction comes evenly through the run (the whole island keeps
    building a little: rift zones, flank vents); the rest with the
    activity, so every column gets the uplift the run gives it, only at
    different times. After the front has passed, the ground subsides at
    subsidenceMeters over the rest of the run (the plate bending under the
    load: old ground sinks). Lava resurfaces the active ground
    (resurfaceShare a step at full activity: the loose layer buried, the
    saprolite and limestone under fresh rock) and fills its valleys
    (fillShare a step of the depth below the ground's level over
    fillMeters)."""

    def __init__(self, vc, Z, land, total):
        self.vc = vc
        self.total = total
        zs = Z[land] if land.any() else Z.ravel()
        self.zN, self.zS = float(np.percentile(zs, 1)), float(np.percentile(zs, 99))
        tt = np.arange(total)
        # normalise per latitude: the mean activity through the run (on a grid of latitudes)
        zl = np.linspace(min(self.zN, Z.min()), max(self.zS, Z.max()), 256)
        A = self._raw(zl[:, None], tt[None, :])
        self._zl, self._norm = zl, np.maximum(A.mean(axis=1), 1e-9)

    def t_pass(self, z):
        vc = self.vc
        f = np.clip((z - self.zN) / max(self.zS - self.zN, 1.0), 0.0, 1.0)
        return (vc['startShare'] + (vc['endShare'] - vc['startShare']) * f) * self.total

    def _raw(self, z, t):
        w = self.vc['activeShare'] * self.total
        return np.exp(-((t - self.t_pass(z)) / w) ** 2)

    def activity(self, Z, t):
        """0..1: how active the volcano is at latitude Z at step t."""
        return self._raw(Z, t)

    def build_factor(self, Z, t):
        """The share of a column's mean construction rate it gets at step t
        (mean 1 over the run)."""
        bg = self.vc['background']
        norm = np.interp(Z, self._zl, self._norm)
        return bg + (1 - bg) * self._raw(Z, t) / norm

    def subsidence(self, Z, t):
        """Metres the ground sinks at step t (>= 0): after the front has
        passed (one activeShare later), at an even rate to the end of the run."""
        vc = self.vc
        if vc.get('subsidenceMeters', 0) <= 0:
            return np.zeros_like(Z)
        start = self.t_pass(Z) + vc['activeShare'] * self.total
        return np.where(t >= start, vc['subsidenceMeters'] / self.total, 0.0)


def lava(b, s, g, w, stack, a, sa, A, h_level, vc):
    """Fresh lava on the active ground, in place: a share of the loose layer
    is buried (turns to rock), the rotted rock and the limestone under the
    new flows are fresh rock now (their thickness shrinks by that share),
    and the flows fill the ground below its level (h_level: the ground
    smoothed over fillMeters) by fillShare a step. Returns the metres of
    rock added per cell."""
    f = np.clip(vc['resurfaceShare'] * A, 0.0, 1.0)
    bury = s * f
    fill = vc['fillShare'] * A * np.maximum(h_level - (b + s), 0.0)
    gshare = np.where(s > 0, g / np.maximum(s, 1e-9), 0.0)
    ashare = np.where(s > 0, a / np.maximum(s, 1e-9), 0.0)
    sshare = np.where(s > 0, sa / np.maximum(s, 1e-9), 0.0)
    s -= bury
    g -= bury * gshare
    a -= bury * ashare
    sa -= bury * sshare
    b += bury + fill
    w *= 1 - f
    stack.scale(1 - f)
    stack.deposit(MID['lava'], bury + fill)
    return bury + fill


# ------------------------------------------------------------------ history

def waterline_work(b, s, sea, edge, expo, L, uplift, hc):
    """The waves' work on bare rock at the waterline this step, per cell
    (0 where none): land cells beside the sea whose rock reaches the
    waterline (rock top above L - bandMeters), by the exposure of the water
    beside them, times how bare the rock is there (exp(-loose /
    bareMeters): a beach or talus apron shields it). And the level it was
    done at in the rock's own frame (L - uplift)."""
    import scipy.ndimage as nd
    land = ~sea
    shore = land & nd.binary_dilation(sea & ~edge)
    ex = nd.maximum_filter(np.where(sea, expo, 0.0), size=3)
    reach = b > L - hc['bandMeters']
    work = np.where(shore & reach, ex * np.exp(-s / hc['bareMeters']), 0.0)
    return work, L - uplift


class History:
    """Collects waterline_work records through the run, kept at the finest
    evolution cell (`fine` m): a record on a coarser grid covers each fine
    cell under it. Per record: the fine cell's centre (m south, m east), the
    level in the rock's frame (m) and the work (full exposure on bare rock
    for one step = 1). Compacted (summed per cell and level bin) as it
    grows."""

    def __init__(self, bin_m=1.0):
        self.parts = []
        self.n = 0
        self.bin_m = bin_m

    def add(self, work, level, cell, fine, min_work=1e-3):
        k = work > min_work
        if not k.any():
            return
        iy, ix = np.nonzero(k)
        f = max(1, int(round(cell / fine)))
        oy, ox = np.meshgrid(np.arange(f), np.arange(f), indexing='ij')
        zz = ((iy[:, None] * f + oy.ravel()[None, :]) + 0.5) * fine
        xx = ((ix[:, None] * f + ox.ravel()[None, :]) + 0.5) * fine
        lv = np.repeat(level[k][:, None], f * f, axis=1)
        wk = np.repeat(work[k][:, None], f * f, axis=1)
        self.parts.append(np.stack([zz.ravel(), xx.ravel(), lv.ravel(), wk.ravel()], axis=1).astype(np.float32))
        self.n += zz.size
        if self.n > 4_000_000:
            self._compact(fine)

    def _compact(self, fine):
        d = self.aggregate(fine, self.bin_m)
        self.parts = [np.stack([d['z'], d['x'], d['level'], d['work']], axis=1).astype(np.float32)]
        self.n = len(self.parts[0])

    def clear(self):
        self.parts = []
        self.n = 0

    def aggregate(self, cell, bin_m):
        """The records summed per cell of `cell` metres and level bin of
        bin_m: arrays z, x (cell centres, m), level (bin centre, m in the
        rock frame), work."""
        if not self.parts:
            return {k: np.zeros(0, np.float32) for k in ('z', 'x', 'level', 'work')}
        R = np.concatenate(self.parts).astype(np.float64)
        iz = np.floor(R[:, 0] / cell).astype(np.int64)
        ix = np.floor(R[:, 1] / cell).astype(np.int64)
        il = np.floor(R[:, 2] / bin_m).astype(np.int64)
        key = (iz * 1_000_003 + ix) * 100_003 + (il + 50_000)
        u, inv = np.unique(key, return_inverse=True)
        work = np.bincount(inv.ravel(), weights=R[:, 3], minlength=len(u))
        il_u = u % 100_003 - 50_000
        izx = u // 100_003
        iz_u, ix_u = izx // 1_000_003, izx % 1_000_003
        return {'z': ((iz_u + 0.5) * cell).astype(np.float32), 'x': ((ix_u + 0.5) * cell).astype(np.float32),
                'level': ((il_u + 0.5) * bin_m).astype(np.float32), 'work': work.astype(np.float32)}


# ------------------------------------------------------------------ reef

def reef_growth(b, s, L, sea, edge, mud, sst, rc, tide, deep_d=None):
    """Metres of reef grown this step per cell: in the sea (not the open
    ocean's held edge), on rock under little loose cover (sand and mud
    smother coral: exp(-loose / smotherMeters)), with light (full down to
    depthOptMeters, none below depthMaxMeters), warmth (sea surface
    temperature sst: none below tempMin, full above tempOpt) and clear
    water (exp(-mud in the water / mudMeters)), up to low water (L - tide /
    2) and never more than the room left to it. deep_d: the distance (m) to
    the open ocean (deeper than depthMaxMeters): the reef grows fastest at
    its margin, flushed by ocean water (plankton, clean cool water), and
    slower inside (interiorShare, reached over marginMeters): the margin
    outpaces a sinking island and leaves a lagoon behind it (Darwin)."""
    depth = L - b
    light = np.where(depth <= rc['depthOptMeters'], 1.0,
                     np.clip((rc['depthMaxMeters'] - depth) / (rc['depthMaxMeters'] - rc['depthOptMeters']), 0.0, 1.0))
    warm = float(_smooth(rc['tempMin'], rc['tempOpt'], sst))
    clear = np.exp(-mud / rc['mudMeters'])
    cover = np.exp(-s / rc['smotherMeters'])
    room = np.maximum(L - tide / 2 - b, 0.0)
    grow = rc['growthMeters'] * light * warm * clear * cover
    if deep_d is not None and rc.get('marginMeters'):
        ins = rc.get('interiorShare', 1.0)
        grow = grow * (ins + (1.0 - ins) * np.exp(-deep_d / rc['marginMeters']))
    return np.where(sea & ~edge & (depth > 0), np.minimum(grow, room), 0.0)


# ------------------------------------------------------------------ the layer stack

# The materials the run lays down on top of the rock (`materials` in
# island.json gives each its properties by name). 0 is no layer: the
# volcanic pile under the stack, whose geology is fixed in the rock frame.
MATERIALS = ('none', 'limestone', 'lava', 'duricrust', 'beachrock', 'eolianite', 'peat')
MID = {n: i for i, n in enumerate(MATERIALS)}


class Stack:
    """The layers the run lays down on top of the rock, per column: up to K
    (material, thickness) slots, top first. Erosion takes from the top down;
    a new material goes on top (the deepest slot merges into the pile when
    the stack is full: its record is lost, its rock stays). Uplift carries
    the stack (it is thickness, not height)."""

    def __init__(self, shape, K=6):
        self.mat = np.zeros((K,) + tuple(shape), np.uint8)
        self.thk = np.zeros((K,) + tuple(shape), np.float64)

    @property
    def K(self):
        return self.mat.shape[0]

    def copy(self):
        c = Stack(self.mat.shape[1:], self.K)
        c.mat[:], c.thk[:] = self.mat, self.thk
        return c

    def erode(self, dz):
        """Take dz (>= 0, per column) off the top, layer by layer."""
        rem = np.maximum(dz, 0.0).copy()
        for k in range(self.K):
            take = np.minimum(self.thk[k], rem)
            self.thk[k] -= take
            rem -= take
        self._compact()

    def deposit(self, m, dz):
        """Lay dz (>= 0) of material m on top."""
        dz = np.maximum(dz, 0.0)
        on = dz > 0
        if not on.any():
            return
        same = on & ((self.mat[0] == m) | (self.thk[0] <= 0))
        self.mat[0] = np.where(same, m, self.mat[0])
        self.thk[0] = np.where(same, self.thk[0] + dz, self.thk[0])
        push = on & ~same
        if push.any():
            self.mat[:, push] = np.concatenate([np.full((1, int(push.sum())), m, np.uint8), self.mat[:-1, push]])
            self.thk[:, push] = np.concatenate([dz[push][None, :], self.thk[:-1, push]])

    def _compact(self):
        """Empty slots out of the stack, the rest moved up in order."""
        empty = self.thk <= 1e-9
        if not empty.any():
            return
        order = np.argsort(empty, axis=0, kind='stable')
        self.mat = np.take_along_axis(np.where(empty, 0, self.mat), order, axis=0).astype(np.uint8)
        self.thk = np.take_along_axis(np.where(empty, 0.0, self.thk), order, axis=0)

    def scale(self, keep, kinds=None):
        """Multiply the thickness of the layers (of `kinds`, or all) by keep
        (0..1 per column): what fresh lava makes fresh rock of leaves the record."""
        for k in range(self.K):
            sel = np.ones(self.mat[k].shape, bool) if kinds is None else np.isin(self.mat[k], kinds)
            self.thk[k] = np.where(sel, self.thk[k] * keep, self.thk[k])
        self._compact()

    def total(self, kinds=None):
        sel = np.ones(self.mat.shape, bool) if kinds is None else np.isin(self.mat, kinds)
        return np.where(sel, self.thk, 0.0).sum(axis=0)

    def top_run(self, kinds):
        """Thickness of the layers of `kinds` from the top down, until the
        first layer of another kind (what the rain reaches)."""
        out = np.zeros(self.mat.shape[1:])
        going = np.ones(self.mat.shape[1:], bool)
        for k in range(self.K):
            ok = going & np.isin(self.mat[k], kinds) & (self.thk[k] > 0)
            out += np.where(ok, self.thk[k], 0.0)
            going = ok
        return out

    def top_property(self, values, thin, base):
        """A property of the rock at the surface: the top layer's (values[m])
        blended over the first `thin` metres with what lies under it (the
        next layer's, or base: the pile's own, per column)."""
        values = np.asarray(values)
        v0 = np.where(self.thk[0] > 0, values[self.mat[0]], base)
        v1 = np.where(self.thk[1] > 0, values[self.mat[1]], base) if self.K > 1 else base
        f = np.clip(self.thk[0] / thin, 0, 1)
        return v0 * f + v1 * (1 - f)

    def resize(self, shape, resize):
        """To another grid: thickness with `resize` (linear), material nearest."""
        import scipy.ndimage as nd
        K = self.K
        out = Stack(shape, K)
        fy, fx = shape[0] / self.mat.shape[1], shape[1] / self.mat.shape[2]
        for k in range(K):
            out.thk[k] = np.maximum(resize(self.thk[k], shape), 0.0)
            m = nd.zoom(self.mat[k], (fy, fx), order=0)
            m = np.pad(m, ((0, max(0, shape[0] - m.shape[0])), (0, max(0, shape[1] - m.shape[1]))), mode='edge')
            out.mat[k] = m[:shape[0], :shape[1]]
        out.thk = np.where(out.mat == 0, 0.0, out.thk)
        out._compact()
        return out


def material_values(cfg, key, default):
    """Per material id, the value of `key` from `materials` (default where
    it isn't given; for 'none' always default)."""
    mc = cfg.get('materials') or {}
    return np.array([default if n == 'none' else float((mc.get(n) or {}).get(key, default)) for n in MATERIALS])


def soluble_kinds(cfg):
    sol = material_values(cfg, 'soluble', 0.0)
    return [i for i in range(len(MATERIALS)) if sol[i] > 0]


# ------------------------------------------------------------------ old ground: duricrust

def duricrust(w, rain, lowered, cc):
    """Metres of duricrust (laterite: iron and aluminium oxides left behind,
    hardened at the top of the saprolite) formed this step per land cell:
    rateMeters at best, where the rock is rotted deeper than sapMeters (only
    long weathering leaves enough), the rain is between rainMin and rainOpt
    (relative; it forms under seasonal wetting and drying) and the ground is
    stable (lowered less than stableMeters this step: an eroding surface
    keeps stripping it)."""
    deep = _smooth(cc['sapMeters'] * 0.5, cc['sapMeters'], w)
    wet = _smooth(cc['rainMin'], cc['rainOpt'], rain)
    stable = np.clip(1 - lowered / cc['stableMeters'], 0.0, 1.0)
    return cc['rateMeters'] * deep * wet * stable


# ------------------------------------------------------------------ beach sand: where it came from

def provenance(carb, terr, shore_mask, cell, mix_m):
    """The carbonate share of the beach sand (0..1) where there is shore:
    the sand sources (carbonate from the reef, terrigenous from the rivers
    and cliffs, each a recent sum) mixed along the coast over mix_m (the
    drift's reach): a provenance mixing model, not a tracer."""
    import scipy.ndimage as nd
    sg = mix_m / cell
    c = nd.gaussian_filter(carb, sg)
    t = nd.gaussian_filter(terr, sg)
    return np.where(shore_mask & ((c + t) > 1e-9), c / np.maximum(c + t, 1e-9), 0.0)


def cement(sand, zone, share, rate):
    """Metres of loose sand cemented to rock this step: rate x the carbonate
    share of the sand (calcite cement needs carbonate grains) x the sand, in
    zone, never more than the sand."""
    return np.where(zone, np.minimum(sand, rate * share * sand), 0.0)


# ------------------------------------------------------------------ karst

def dissolve(lime, s, sea, rain, kc, sunk=None):
    """Metres of limestone dissolved this step per land cell (lime: the
    soluble rock the rain reaches, from the top): rateMeters
    a step at relative rain 1 on bare limestone (under loose cover the water
    reaches it as soil water, still dissolving: soilShare of it), never more
    than there is. sunk: the streams' water a cell swallowed (in cells of
    rain at relative rain 1: from the volcanic rock upstream, sinking at the
    contact), dissolving allogenicShare as much per unit of water as the
    rain: aggressive water from outside the karst digs the contact down
    (Mangaia's ring of swamps between the basalt and the makatea; drowned,
    the moat behind a barrier reef: Purdy's karst-made lagoons)."""
    bare = np.where(s < kc['bareMeters'], 1.0, kc['soilShare'])
    d = kc['rateMeters'] * rain * bare
    if sunk is not None and kc.get('allogenicShare', 0) > 0:
        d = d + kc['rateMeters'] * kc['allogenicShare'] * sunk
    return np.where(~sea, np.minimum(d, lime), 0.0)


def infiltration(lime, s, kc):
    """0..1 per cell: the share of the rain that sinks into the limestone
    (through its joints and dolines) instead of running off: sinkShare where
    the limestone is thicker than fullMeters, less on thin limestone."""
    return kc['sinkShare'] * np.clip(lime / kc['fullMeters'], 0.0, 1.0)
