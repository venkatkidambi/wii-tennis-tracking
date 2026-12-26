"""Randomized, reproducible high-frequency returns. Only Scene and a local RNG."""
from random import Random

from mayhem.mm2.control import Config, Control
from mayhem.motion import REST, burst


class Wild:
    def __init__(self,seed):
        self.rng = Random(seed)
        self.gate = Control(Config(),())
        self.last = None
        self.delay = None
        self.wave = ()
        self.index = 0

    def _burst(self):
        r = self.rng
        shape = r.choice(("pulse","sine","triangle"))
        hz = r.randint(27,30)
        # Start near an extremum. At 30 Hz a sine sampled at a zero crossing
        # would be inert for the entire burst. Sign is independent per axis.
        phase = r.uniform(.19,.31)
        length = r.randint(2,6)
        axes = tuple(r.choice((-1,1))*r.randint(32,38) for _ in REST)
        wave = burst(shape,1,hz,"+++",phase,length)
        return tuple((x*axes[0],x*axes[1],REST[2]+x*axes[2]) for x,_,_ in wave)

    def step(self,scene):
        if self.last is not None and scene.vi!=self.last+1:
            raise ValueError("missing or stale scene")
        self.last = scene.vi
        role = self.gate.select(scene,0)
        if role is None:
            self.delay = None
            self.wave = ()
            self.index = 0
            return REST,None,None
        if self.delay is None:
            self.delay = self.rng.getrandbits(1)
            if self.delay:
                return REST,None,None
        if self.index==len(self.wave):
            self.wave = self._burst()
            self.index = 0
        sample = self.wave[self.index]
        self.index += 1
        return sample,role,int(sample[0]<0)
