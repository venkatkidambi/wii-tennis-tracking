"""Point-local control. Only input is the existing causal RGB Scene."""
from math import radians, sqrt

from mayhem.bf.direction import Direction
from mayhem.bf.rally import QUIET

# Name -> first direction, hold fields, Z fraction, angle (degrees), return m/s.
SIGNS = ((1,1),(-1,1),(-1,-1),(1,-1))
SETTINGS = {f"d{i}x{n}": (i,n,0.,90,40.) for i in range(4) for n in (1,2,3)}
SETTINGS.update(zplus=(0,1,.5,90,40.), zminus=(0,1,-.5,90,40.),
                a45=(0,1,0.,45,40.), a135=(0,1,0.,135,40.),
                r10=(0,1,0.,90,10.), r25=(0,1,0.,90,25.))
BASE = "d0x1"
HYBRIDS = tuple(f"h{i}" for i in range(1,6))
BREAKERS = ("mirror3","phase3","cycle3","cycle5")


class Response:
    def __init__(self,name):
        self.gate = Direction(("-++",0))
        self.name = name
        self.rapid = int(name[1:]) if name in HYBRIDS else 0
        if name in HYBRIDS+BREAKERS:
            name = BASE
        self.direction,self.hold,z,angle,speed = SETTINGS[name]
        cfg = (1.,40.,speed,radians(angle))
        self.center = (0.,0.,0.,*cfg)
        d = sqrt(1-z*z)/sqrt(2)
        self.paths = tuple(tuple((s*x*d,s*y*d,s*z,*cfg) for s in (1,-1)) for x,y in SIGNS)
        self.count = self.native = self.direct = 0
        self.index = self.direction

    def step(self,scene):
        last = self.gate.last_gate
        cmd,role,phase = self.gate.step(scene)
        if role is None:
            return (cmd if self.count<=self.rapid and self.rapid else self.center),None,None
        if last is None or scene.vi-last>QUIET:
            self.count += 1
            if self.name in BREAKERS:
                k = self.count-int(self.name[-1])
                if k>=0:
                    self.index = (k+1)%4 if self.name.startswith("cycle") else (1 if self.name=="mirror3" else 2)
        if self.count<=self.rapid:
            self.direct += 1
            return cmd,role,phase
        self.native += 1
        j = ((self.gate.age-1)//self.hold)%2
        return self.paths[self.index][j],role,j
