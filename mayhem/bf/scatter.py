"""Rapid with one random starting direction per uninterrupted activation."""
from itertools import product
from random import Random

from mayhem.bf.rapid import Rapid
from mayhem.motion import burst

# Each choice has the same per-axis magnitude and two-field period as Rapid.
PULSES = tuple(burst("pulse",32,30,signs,0,2) for signs in product("+-",repeat=3))


class Scatter(Rapid):
    def __init__(self,seed):
        super().__init__()
        self.rng = Random(seed)
        self.direction = None

    def step(self,scene):
        sample,role,phase = super().step(scene)
        if phase is None:
            self.direction = None
            return sample,role,phase
        if self.direction is None:
            self.direction = self.rng.choice(PULSES)
        sample = self.direction[phase]
        return sample,role,int(sample[0]<0)
