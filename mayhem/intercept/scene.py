"""Synchronized visual histories. No game state enters these estimates."""
from collections import deque, namedtuple
from time import perf_counter_ns
from mayhem.court.spatial import Court
from mayhem.mm2.scene import Scene

Forecast = namedtuple("Forecast","dx dz vx vz eta offset age")


def fit(history,now):
    # Fit measured positions against source field time. No predicted
    # samples enter regression, and a stale position cannot authorize a hit.
    if len(history)<3 or now-history[-1][0]>3 or now-history[0][0]>10:
        return None
    n = len(history)
    t = sum(s[0] for s in history)/n
    var = sum((i-t)**2 for i,x,z in history)
    vx = sum((i-t)*x for i,x,z in history)/var
    vz = sum((i-t)*z for i,x,z in history)/var
    x = sum(s[1] for s in history)/n+vx*(now-t)
    z = sum(s[2] for s in history)/n+vz*(now-t)
    if any(abs(u-x-vx*(i-now))>.055 or abs(v-z-vz*(i-now))>.055 for i,u,v in history):
        return None
    return x,z,vx,vz,now-history[-1][0]


def intercept(ball, player):
    if ball is None or player is None:
        return None
    dx,dz,vx,vz = (a-b for a,b in zip(ball[:4],player[:4]))
    eta = -dz/vz if abs(vz)>.003 else None
    x = dx+vx*min(16,max(0,eta)) if eta is not None else dx
    return Forecast(*(round(q,5) if q is not None else None for q in (dx,dz,vx,vz,eta,x)),max(ball[4],player[4]))


class View(Scene):
    def __init__(self):
        super().__init__()
        self.court = Court()
        self.recent = [deque(maxlen=6) for _ in range(3)]
        self.previous = None

    def __call__(self,rgb,fid,ticks,vi):
        result = super().__call__(rgb,fid,ticks,vi)
        start = perf_counter_ns()
        frame = self.court(rgb,self)
        if self.previous!=(vi-1,fid-1) or frame.mapping is None:
            for h in self.recent:
                h.clear()
        self.previous = vi,fid
        if self.kind in ("abstain","seed","reinit"):
            self.recent[0].clear()
        for h,p in zip(self.recent,frame[-3:]):
            if p.source in ("shadow","feet"):
                h.append((vi,p.x,p.z))
        ball,front,back = (fit(h,vi) for h in self.recent)
        self.forecasts = (intercept(ball,front),intercept(ball,back))
        self.extra_ns = perf_counter_ns()-start
        return result
