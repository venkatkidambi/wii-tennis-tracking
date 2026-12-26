"""Two causal interception estimates. Court first, then the image plane."""
from collections import deque, namedtuple
from math import hypot
from time import perf_counter_ns

from mayhem.intercept.scene import View, fit, intercept

# Offset is in court half-widths for XZ, head heights for UV. Time is
# measured in source fields. Each forecast records its evidence and age.
Aim = namedtuple("Aim","source eta offset age")


def closest(history,height):
    # Fit relative pixel velocity. Use time to closest approach when the
    # shadow is hidden. This cannot measure depth or a physical impact time.
    if len(history)<4:
        return None
    n = len(history)
    t = (n-1)/2
    var = n*(n*n-1)/12
    vx = sum((i-t)*x for i,(x,y) in enumerate(history))/var
    vy = sum((i-t)*y for i,(x,y) in enumerate(history))/var
    x = sum(a for a,b in history)/n+t*vx
    y = sum(b for a,b in history)/n+t*vy
    if vx*vx+vy*vy<1 or any(hypot(x+vx*(1+i-n)-a,y+vy*(1+i-n)-b)>.3*height
                            for i,(a,b) in enumerate(history)):
        return None
    eta = -(x*vx+y*vy)/(vx*vx+vy*vy)
    if not 0<=eta<=32:
        return None
    return Aim("uv",round(eta,4),round((x+min(eta,16)*vx)/height,4),0)


class AimView(View):
    def __init__(self):
        super().__init__()
        self.pairs = [deque(maxlen=6),deque(maxlen=6)]

    def __call__(self,rgb,fid,ticks,vi):
        gap = self.previous!=(vi-1,fid-1)
        result = super().__call__(rgb,fid,ticks,vi)
        start = perf_counter_ns()
        # A long net occlusion can leave an old sample at the beginning
        # of an otherwise useful track. Fit just the fresh suffix.
        trimmed = False
        for h in self.recent:
            while h and vi-h[0][0]>10:
                h.popleft()
                trimmed = True
        forecasts = []
        for role,(h,pose,p) in enumerate(zip(self.pairs,self.poses,self.forecasts)):
            if trimmed and p is None:
                p = intercept(fit(self.recent[0],vi),fit(self.recent[1+role],vi))
            if gap or self.kind not in ("measured","continued") or pose.source!="both":
                h.clear()
            if self.kind in ("measured","continued") and pose.source=="both":
                h.append((self.u-pose.x,self.v-pose.y))
            if p and p.vz>.006 and p.eta is not None and -2<=p.eta<=50:
                a = Aim("xz",p.eta,p.offset,p.age)
            elif p and p.vz<-.012 and p.age==0:
                a = Aim("away",None,p.dx,0)
            elif self.q[11] and self.relative[role].closing>=70:
                a = closest(h,pose.height)
            else:
                a = None
            forecasts.append(a)
        self.forecasts = tuple(forecasts)
        self.extra_ns += perf_counter_ns()-start
        return result
