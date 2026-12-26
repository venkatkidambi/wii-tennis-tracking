"""All-axis pulses while MM-2 sees an approaching ball within either player's reach."""
from mayhem.mm2.control import Config,Control
from mayhem.motion import REST,burst


class Rapid:
    def __init__(self,amplitude=32,hz=30):
        if hz not in (15,20,30):
            raise ValueError("expected a whole number of fields per cycle")
        self.gate = Control(Config(),())
        self.wave = burst("pulse",amplitude,hz,"+++",0,60//hz)
        self.index = 0
        self.last = None

    def step(self,scene):
        if self.last is not None and scene.vi!=self.last+1:
            raise ValueError("missing or stale scene")
        self.last = scene.vi
        role = self.gate.select(scene,0)
        if role is None:
            self.index = 0
            return REST,None,None
        sample = self.wave[self.index]
        self.index = (self.index+1)%len(self.wave)
        return sample,role,int(sample[0]<0)
