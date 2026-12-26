"""RGB-only observations. The hand outputs are observational and never alter MM-2."""
from collections import deque, namedtuple
from math import hypot, isfinite, nan
from time import perf_counter_ns
import mm3_hands
from mayhem.mm2.scene import Scene

Hand = namedtuple("Hand","x y scale zncc confidence reacquired dx dy speed excursion distance swing near")


class Motion:
    def __init__(self):
        self.samples = deque(maxlen=9)
        self.next = 0

    def measure(self,scene,p,center,grip):
        x,y = grip[:2]
        if not isfinite(x) or p.source in ("seed","reacquired"):
            self.samples.clear()
        if not isfinite(x):
            return Hand(*grip,nan,nan,nan,nan,nan,False,False)
        dx,dy = (x-center[0])/p.height,(y-center[1])/p.height
        r = hypot(x-scene.u,y-scene.v)/p.height if scene.kind not in ("verified","abstain") else nan
        a = self.samples
        a.append((scene.ticks,dx,dy,r))
        speed = excursion = nan
        swing = near = False
        if len(a)>=3:
            t,u,v,_ = a[-3]
            speed = hypot(dx-u,dy-v)*729000000/(scene.ticks-t)
            excursion = max(hypot(dx-i,dy-j) for _,i,j,_ in a)
            if scene.vi>=self.next and speed>=8 and excursion>=.40:
                swing = True
                self.next = scene.vi+24
                near = any(d<=1.9 for _,_,_,d in a)
        return Hand(*grip,dx,dy,speed,excursion,r,swing,near)


class View(Scene):
    def __init__(self):
        super().__init__()
        self.grips = mm3_hands.create()
        self.motion = (Motion(),Motion())

    def __call__(self,rgb,fid,ticks,vi):
        result = super().__call__(rgb,fid,ticks,vi)
        t = perf_counter_ns()
        # MM-1's head-only midpoint carries the most recent paired offset.
        centers = [(2*p.x-p.hx,2*p.y-p.hy,p.height) if p.source=="head"
                   else (p.tx,p.ty,p.height) for p in self.poses]
        grips = self.grips(rgb,fid,*centers[0],*centers[1])
        self.hands = tuple(m.measure(self,p,c,g) for m,p,c,g in zip(self.motion,self.poses,centers,grips))
        self.hand_ns = perf_counter_ns()-t
        return result
