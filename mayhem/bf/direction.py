"""Deterministic direction and onset, on top of the original Rapid gate."""
from itertools import product

from mayhem.bf.rapid import Rapid
from mayhem.bf.scatter import PULSES
from mayhem.bf.rally import QUIET
from mayhem.motion import REST

SIGNS = tuple(map("".join, product("+-",repeat=3)))
GRID = tuple((s,d) for d in range(3) for s in SIGNS)


class Direction(Rapid):
    def __init__(self,front,back=None,receive=None):
        super().__init__()
        self.settings = (front,back or front)
        self.receive = receive
        for pair in (*self.settings,receive):
            if pair is not None and pair not in GRID:
                raise ValueError("invalid direction or onset")
        self.last_gate = self.first = None
        self.age = 0

    def step(self,scene):
        _,role,_ = super().step(scene)
        if role is None:
            self.age = 0
            return REST,None,None
        if self.last_gate is None or scene.vi-self.last_gate>QUIET:
            if self.first is None:
                self.first = (scene.vi,role)
            # Choose only on the first visual trigger of this approach.
            signs,self.delay = self.receive or self.settings[role]
            self.receive = None
            self.pulse = PULSES[SIGNS.index(signs)]
        self.last_gate = scene.vi
        index = self.age-self.delay
        self.age += 1
        if index<0:
            return REST,None,None
        sample = self.pulse[index%2]
        return sample,role,int(sample[0]<0)
