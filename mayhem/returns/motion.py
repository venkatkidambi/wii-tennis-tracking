"""Cycle5 with two optional, strictly local, image-gated substitutions."""
from mayhem.deterministic.motion import Response, BASE, SETTINGS
from mayhem.bf.rally import QUIET

CONTROL = "cycle5"
RECEIVE = ("r10","a45","d2x1","d3x1","zplus")
LATE = ("a45","a135","d3x1","d0x2","zplus","r10")


class Return(Response):
    def __init__(self,arm,own_toss=False):
        super().__init__(BASE if arm==BASE else CONTROL)
        self.own_toss = own_toss
        self.replace = {}
        self.used = []
        self.current = None
        self.fifth = None
        if arm not in (BASE,CONTROL):
            for name in arm.split("+"):
                key,option = name.split("-")
                if key=="rx" and option in RECEIVE:
                    n = 1
                elif key=="late" and option in LATE:
                    n = 5
                else:
                    raise ValueError(name)
                assert n not in self.replace
                # Use the frozen target table without another gate or history.
                spec = Response(option)
                self.replace[n] = (spec.paths[spec.direction],spec.center,spec.hold)

    def step(self,scene):
        count = self.count
        command,role,index = super().step(scene)
        if count!=self.count:
            if self.count==5:
                self.fifth = scene.vi
            self.current = self.replace.get(self.count)
            if self.count==1 and self.own_toss:
                self.current = None
            if self.current:
                self.used.append(self.count)
        if self.current:
            path,center,hold = self.current
            if role is not None:
                j = ((self.gate.age-1)//hold)%2
                return path[j],role,j
            if scene.vi-self.gate.last_gate<=QUIET:
                return center,None,None
            self.current = None
        return command,role,index
