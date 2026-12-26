"""Image-only experiment. Swing targets are in Dolphin's UI frame."""
from math import pi, sqrt
from mayhem.bf.direction import Direction

# Felk overrides Force after it converts cm and degrees to metres and radians.
SETTINGS = (1.,40.,40.,pi/2)
CENTER = (0.,0.,0.,*SETTINGS)
D = 1/sqrt(2)
PATHS = {
    "wasd": tuple((x,y,0.,*SETTINGS) for x,y in ((0.,1.),(-1.,0.),(0.,-1.),(1.,0.))),
    "diagonal": ((D,D,0.,*SETTINGS),(-D,-D,0.,*SETTINGS)),
}
UP,LEFT = PATHS["wasd"][:2]
UP_LEFT = (-D,D,0.,*SETTINGS)
# W, WA, WAS, WASD, WAS, WA, W, released. Opposite keys cancel.
# Eight 10 ms OS X events and a 100 ms pause, sampled in emulated time.
CHORD = (UP,UP_LEFT,LEFT,CENTER,LEFT,UP_LEFT,UP)+(CENTER,)*11
OFFSETS = {"chord":0,"chord_half":6_081_075}
ARMS = ("rapid",*PATHS,*OFFSETS)


class Native(Direction):
    def __init__(self,arm):
        super().__init__(("-++",0))
        self.path = PATHS.get(arm)
        self.offset = OFFSETS.get(arm)

    def step(self,scene):
        _,role,_ = super().step(scene)
        if role is None:
            return CENTER,None,None
        if self.offset is not None:
            if self.age==1:
                self.start = scene.ticks
            index = ((scene.ticks-self.start+self.offset)//7_290_000)%len(CHORD)
            return CHORD[index],role,index
        index = (self.age-1)%len(self.path)
        return self.path[index],role,index


def policy(arm):
    return Direction(("-++",0)) if arm=="rapid" else Native(arm)
