"""One bounded acceleration command per player opportunity. Image input only."""
from math import pi, sin
from mayhem.motion import REST, burst
from mayhem.mm2.control import Control, Config
from mayhem.bf.rally import QUIET

DIRECTIONS = ("-+", "++", "--", "+-")
SHAPES = ("pulse", "alternate", "half")
LENGTHS = (2, 4, 6, 8, 12)


def waveform(signs, shape, length):
    # Planar diagonals. Z stays at gravity. Preserve the third axis when
    # explicitly asking for the short version of X-flipped Rapid.
    axis = signs+"0" if len(signs)==2 else signs
    if shape=="pulse":
        return burst("pulse",32,30,axis,0,1)*length
    if shape=="alternate":
        return burst("pulse",32,30,axis,0,length)
    if shape!="half" or length<2:
        raise ValueError("unknown waveform")
    peak = max(sin(pi*(i+.5)/length) for i in range(length))
    return tuple(tuple(v+a*32*sin(pi*(i+.5)/length)/peak
                       for v,a in zip(REST, (1 if c=="+" else -1 if c=="-" else 0 for c in axis)))
                 for i in range(length))


class Swing:
    def __init__(self, signs, shape, length, wait=0):
        self.gate = Control(Config(),())
        self.samples = waveform(signs,shape,length)
        self.signs = signs
        self.wait = wait
        self.last = self.last_gate = self.first = self.prev = None
        self.used = set()
        self.active = None
        self.decisions = []
        self.eligible = 0
        self.trace = []

    def choose(self, role, forecast):
        return self.signs, self.samples, self.wait

    def step(self,scene):
        vi = scene.vi
        if self.last is not None and vi!=self.last+1:
            raise ValueError("nonconsecutive source VI")
        self.last = vi
        role = self.gate.select(scene,0)
        if role is None:
            self.active = self.prev = None
            return REST,None,None
        self.eligible += 1
        if self.first is None:
            self.first = (vi,role)
        if self.last_gate is None or vi-self.last_gate>QUIET:
            self.used.clear()
        self.last_gate = vi
        pred = scene.forecasts[role]
        if role!=self.prev:
            self.active = None
            self.prev = role
            self.enter = vi
            self.trace.append((vi,role,pred))
        if self.active is None:
            if role in self.used:
                return REST,None,None
            signs,samples,wait = self.choose(role,pred)
            if vi-self.enter<wait:
                return REST,None,None
            self.active = (vi,samples)
            self.used.add(role)
            self.decisions.append((vi,role,signs,vi-self.enter,pred))
        start,samples = self.active
        i = vi-start
        if i>=len(samples):
            return REST,None,None
        return samples[i],role,i
