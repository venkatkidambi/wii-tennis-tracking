"""One ordered stream, only RGB and its IDs. No Dolphin or reference imports."""
from collections import deque, namedtuple
from math import hypot, nan
from time import perf_counter_ns

import mm2_miis
import rl1_vision

Pose = namedtuple("Pose", "source x y scale height hx hy tx ty")
Relative = namedtuple("Relative", "dx dy distance proximity closing height_ratio")
ROLES = ("front", "back")
MISSING = Relative(*(nan,)*6)


class Scene:
    def __init__(self):
        self.ball = rl1_vision.create()
        self.team = mm2_miis.create()
        self.history = [deque(maxlen=4), deque(maxlen=4)]
        self.diameters = deque(maxlen=7)

    def __call__(self, rgb, fid, ticks, vi):
        start = perf_counter_ns()
        self.kind, self.q = self.ball(rgb, fid, ticks, vi)
        self.poses = tuple(Pose(*p) for p in self.team(rgb, fid))
        self.fid, self.vi, self.ticks = fid, vi, ticks
        self.u, self.v, self.d = (640*self.q[0], 456*self.q[1], 640*self.q[2]) if self.kind!="abstain" else (nan,)*3
        d = self.diameters
        if self.kind in ("abstain","verified","seed","reinit"):
            d.clear()
        if self.kind not in ("abstain","verified"):
            d.append(self.d)
        # Downward image motion also occurs on the far side of an outgoing arc.
        self.growth = (d[4]+d[5]+d[6]-d[0]-d[1]-d[2])/3 if len(d)==7 else nan
        self.relative = tuple(self.measure(i) for i in range(2))
        self.ns = perf_counter_ns()-start
        return self.kind, self.q

    def measure(self, i):
        p, history = self.poses[i], self.history[i]
        if self.kind in ("abstain","verified","seed","reinit") or p.source!="both":
            history.clear()
        if self.kind in ("abstain","verified") or p.source=="missing":
            return MISSING
        dx, dy = p.x-self.u, p.y-self.v
        r = hypot(dx, dy)
        closing = nan
        if p.source=="both":
            history.append((self.ticks, r))
            if len(history)==history.maxlen:
                t, old = history[0]
                closing = (old-r)*729000000/(self.ticks-t)
        return Relative(dx,dy,r,r/p.height,closing,p.height/self.d)

