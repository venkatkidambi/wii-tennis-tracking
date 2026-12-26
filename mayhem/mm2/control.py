"""Causal command generator. A shared remote controls both teammates."""
from dataclasses import dataclass
from math import isfinite

from mayhem.motion import REST, burst
from rl3.controllers import act


@dataclass(frozen=True)
class Config:
    shape: str = "sine"
    duration: int = 24
    front: float = 4.5
    back: float = 3.4
    speed: float = 70.
    cooldown: int = 28
    growth: float = 0.05

    def __post_init__(self):
        if (self.shape not in ("sine","triangle","pulse") or self.duration not in (12,24)
            or not all(isfinite(x) and 0<x<=12 for x in (self.front,self.back))
            or not 0<=self.speed<=3000 or not -100<=self.growth<=5
            or not self.duration<=self.cooldown<=180):
            raise ValueError("invalid MM-2 settings or cooldown shorter than burst")


class Control:
    def __init__(self, config, fixed, mode="proximity"):
        self.cfg, self.mode = config, mode
        self.wave = (burst(config.shape,32,20,"+++",0,config.duration)
                     if mode=="proximity" else fixed[:12])
        self.until = self.offset = self.count = 0
        self.target = self.last = None
        self.aborts = 0

    def select(self, scene, age):
        if self.mode in ("fixed","vision"):
            if not self.count and act(self.mode,60 if self.mode=="fixed" else 58,age,scene.q):
                return -1
            return None
        if not scene.q[11] or scene.q[4]<=0 or not scene.growth>=self.cfg.growth:
            return None
        best, cost = None, 2.
        for i, radius in enumerate((self.cfg.front,self.cfg.back)):
            r = scene.relative[i]
            if r.closing>=self.cfg.speed and r.proximity<=radius and r.proximity/radius<cost:
                best, cost = i, r.proximity/radius
        return best

    def step(self, scene, age=0):
        # Returns one VI command, with the trigger role only on the first sample.
        vi = scene.vi
        if self.last is not None and vi!=self.last+1:
            raise ValueError("stale or skipped decision")
        self.last = vi
        start = None
        if self.offset:
            if self.target>=0 and (scene.kind in ("abstain","verified","seed","reinit") or
                                   scene.poses[self.target].source in ("missing","seed","reacquired")):
                self.offset = 0
                self.aborts += 1
                return REST, None
        else:
            if vi<self.until:
                return REST, None
            start = self.select(scene,age)
            if start is None:
                return REST, None
            self.target = start
            self.until = vi+self.cfg.cooldown
            self.count += 1
        a = self.wave[self.offset]
        self.offset = (self.offset+1)%len(self.wave)
        return a, start

