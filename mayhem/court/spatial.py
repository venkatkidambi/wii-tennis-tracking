"""Causal court positions from the same packed RGB and completed MM-2 Scene."""
from collections import deque, namedtuple
from math import hypot, isfinite, nan

import court_rgb

Position = namedtuple("Position", "source x z")
Frame = namedtuple("Frame", "fid ticks vi mapping ball front back")
MISSING = Position("missing", nan, nan)


class Mapping(namedtuple("Mapping", "s c w dc dw k")):
    """Doubles sidelines x = ±1, net z = 0, friendly baseline z = +1."""
    __slots__ = ()

    def ground(self, u, v, source="ground"):
        t = v - self.s
        width = self.w + self.dw*t
        if not (width > 0 and isfinite(u) and isfinite(v)):
            return MISSING
        return Position(source, (u-self.c-self.dc*t)/width, .54+self.k*t/width)

    def pixel(self, x, z):
        t = self.w*(z-.54)/(self.k-self.dw*(z-.54))
        return self.c+self.dc*t+x*(self.w+self.dw*t), self.s+t


class Court:
    """One instance per ordered stream. No template updates or controller inputs."""
    def __init__(self):
        self.last = None
        self.samples = deque(maxlen=5)
        self.pending = None
        self.stances = (deque(maxlen=7), deque(maxlen=7))
        self.jumps = [None, None]

    def _player(self, role, i, p):
        if p is MISSING:
            return p
        # An abrupt forward excursion of the shoe plane is common on jumps.
        # Suppress the estimate through landing, never hold the last position.
        recent = self.stances[role]
        if self.jumps[role] is not None:
            start, z = self.jumps[role]
            if i-start <= 36 and p.z < z-.06:
                return MISSING
            self.jumps[role] = None
            recent.clear()
        high = max((z for j,z in recent if i-j<=7), default=p.z)
        if p.z < high-.09:
            self.jumps[role] = (i, high)
            return MISSING
        recent.append((i, p.z))
        return p

    def _ball(self, scene, m, p):
        h = self.samples
        i = scene.vi
        if scene.kind in ("seed", "reinit", "abstain"):
            h.clear()
            self.pending = None
        if scene.kind in ("abstain", "verified"):
            return MISSING
        while h and i-h[0][0] > 8:
            h.popleft()
        if not h or i-h[-1][0] > 4:
            # Require a second compatible shadow after initialization or a loss.
            h.clear()
            if p is MISSING:
                return MISSING
            if self.pending:
                j, q = self.pending
                if i-j <= 2 and hypot(p.x-q.x, p.z-q.z) < .095*(i-j):
                    h.append((j,q))
            self.pending = (i,p)
            if not h:
                return MISSING
        self.pending = None
        j,q = h[-1]
        age = i-j
        if p is not MISSING and hypot(p.x-q.x,p.z-q.z) <= .092*age:
            a,first = h[0]
            # Reject a sudden off-path jump to a nearby player's shadow.
            if len(h)<3 or abs(p.z-q.z-(q.z-first.z)*age/(j-a)) < .056+.012*age:
                h.append((i,p))
                return p
        # Bridge short gaps only when the DIC ball still agrees with the
        # projected location and scale. Never feed predictions into the fit.
        if len(h)<3 or age>4:
            return MISSING
        a,first = h[0]
        vx,vz = (q.x-first.x)/(j-a), (q.z-first.z)/(j-a)
        if any(hypot(r.x-q.x-vx*(t-j),r.z-q.z-vz*(t-j))>.025 for t,r in h):
            return MISSING
        x,z = q.x+vx*age, q.z+vz*age
        if not -1<z<1.1:
            return MISSING
        u,v = m.pixel(x,z)
        mid = scene.u+(319.5-scene.u)*(v-scene.v)/3200
        ratio = scene.d*19/(m.w+m.dw*(v-m.s))
        if abs(mid-u)>4 or v<scene.v or not .84<ratio<1.1:
            return MISSING
        return Position("predicted",x,z)

    def __call__(self, rgb, scene):
        ids = scene.fid, scene.ticks, scene.vi
        if self.last:
            fid,ticks,vi = self.last
            if scene.fid!=fid+1 or scene.ticks<=ticks or scene.vi!=vi+1:
                self.__init__()
        self.last = ids
        f,b = scene.poses
        raw = court_rgb.analyse(rgb, scene.u, scene.v, scene.d,
                                f.tx,f.ty,f.height,b.tx,b.ty,b.height)
        if raw is None:
            self.samples.clear()
            self.pending = None
            return Frame(*ids, None, MISSING, MISSING, MISSING)
        params,ball,front,back = raw
        m = Mapping(*params)
        return Frame(*ids,m,self._ball(scene,m,m.ground(*ball,"shadow")),
                     self._player(0,scene.vi,m.ground(*front,"feet")),
                     self._player(1,scene.vi,m.ground(*back,"feet")))
