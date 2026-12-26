"""Vary only late front-player responses. One instance per point, RGB inputs only."""
from random import Random

from mayhem.bf.rapid import Rapid
from mayhem.bf.scatter import PULSES
from mayhem.motion import REST

# Bridge short gate dropouts and the front-to-back passage of a single ball.
QUIET = 60


class Rally(Rapid):
    def __init__(self,seed):
        super().__init__()
        self.rng = Random(seed)
        self.approaches = 0
        self.last_gate = self.direction = self.mode = None
        self.delay = 0
        self.release = None

    def step(self,scene):
        base = super().step(scene)
        _,role,phase = base
        if role is None:
            self.direction = self.mode = None
            return base
        vi = scene.vi
        if self.last_gate is None or vi-self.last_gate>QUIET:
            self.approaches += 1
            self.release = None
        self.last_gate = vi
        if role==1 or self.approaches<=5:
            self.mode = "back" if role==1 else "early"
            self.direction = None
            return base

        if self.direction is None:
            self.direction = self.rng.choice(PULSES)
            # Draw at most one onset delay per approach. A gate interruption
            # cancels a pending delay, and a back-player trigger always wins.
            self.delay = 0
            if self.release is None and self.approaches>10:
                self.delay = self.rng.randrange(2 if self.approaches<=15 else 3)
            self.release = vi+self.delay
        if vi<self.release:
            self.mode = "wait"
            return REST,None,None
        self.mode = "scatter" if self.approaches<=10 else "late"
        sample = self.direction[(phase-self.delay)%2]
        return sample,role,int(sample[0]<0)
