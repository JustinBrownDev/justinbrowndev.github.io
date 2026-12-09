"""Frames of the 2D evolution, for watching it happen (diag/animate.py).

Every `frames.everySteps` steps (and the run's last step) the ground is
sampled onto one fixed grid of `frames.cellMeters` (the same at every
level, so the frames line up across the coarse-to-fine hand-offs): the
surface height, the loose layer's depth, the sand in it, the top layer the
run laid on the rock (timeline.MATERIALS index, 0 = the pile) and the sea,
with the step and the sea level. Saved as frames.npz by bake-heightmap.
It only reads the state: the bake's outputs are the same with it on or off."""
import numpy as np
from scipy import ndimage as nd


class Recorder:
    def __init__(self):
        self.clear()

    def clear(self):
        self.on = False
        self.rec = []

    def start(self, shape, cell, cfg, total):
        """shape, cell: the finest grid (the world is shape * cell metres)."""
        self.clear()
        cfg = cfg or {}
        self.on = bool(cfg.get('enabled'))
        if not self.on:
            return
        self.every = max(1, int(cfg.get('everySteps', 5)))
        fm = float(cfg.get('cellMeters', 240))
        self.shape = (max(2, int(round(shape[0] * cell / fm))), max(2, int(round(shape[1] * cell / fm))))
        self.cell = shape[0] * cell / self.shape[0]
        self.total = total

    def _fit(self, a, cell, order):
        k = self.cell / cell
        a = np.asarray(a, np.float64)
        if order > 0 and k > 1.5:
            a = nd.gaussian_filter(a, 0.5 * k)   # (an area mean, roughly: no aliasing of one-cell gullies)
        zoom = (self.shape[0] / a.shape[0], self.shape[1] / a.shape[1])
        out = nd.zoom(a, zoom, order=order, mode='nearest', grid_mode=True)
        return out[:self.shape[0], :self.shape[1]]

    def step(self, t, cell, b, s, sa, top, sea, L):
        """After step t (0-based) on a grid of `cell` m."""
        if not self.on or not (t % self.every == 0 or t == self.total - 1):
            return
        self.rec.append(dict(
            step=t + 1, sea=float(L),
            height=self._fit(b + s, cell, 1).astype(np.float32),
            soil=self._fit(np.maximum(s, 0), cell, 1).astype(np.float16),
            sand=self._fit(np.maximum(sa, 0), cell, 1).astype(np.float16),
            mat=self._fit(top, cell, 0).astype(np.uint8),
            water=self._fit(sea.astype(np.float64), cell, 1) > 0.5,
            cell=float(cell)))

    def save(self, path):
        if not self.on or not self.rec:
            return False
        r = self.rec
        np.savez_compressed(path, cellMeters=self.cell, total=self.total,
                            step=np.array([f['step'] for f in r], np.int32),
                            seaLevel=np.array([f['sea'] for f in r], np.float32),
                            levelCell=np.array([f['cell'] for f in r], np.float32),
                            **{k: np.stack([f[k] for f in r]) for k in ('height', 'soil', 'sand', 'mat', 'water')})
        return True
