"""Only RGB-derived MM-2 scene fields enter this controller."""
from mayhem.bf.motion import directions,REST
from mayhem.mm2.control import Config,Control


class Cycle:
    def __init__(self,amplitude=38,hold=1):
        self.gate = Control(Config(),())
        self.wave = directions(amplitude,amplitude)
        self.hold = hold
        self.index = self.remaining = 0
        self.last = None

    def step(self,scene):
        if self.last is not None and scene.vi!=self.last+1:
            raise ValueError("missing or stale scene")
        self.last = scene.vi
        role = self.gate.select(scene,0)
        if role is None:
            self.remaining = 0
            return REST,None,None
        if self.remaining==0:
            start = self.index
            self.index = (self.index+1)%4
            self.remaining = self.hold
        else:
            start = None
        self.remaining -= 1
        return self.wave[self.index-1],role,start
