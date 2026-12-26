"""Deterministic return policy. No access to emulator state or outcome logs."""
from mayhem.intercept.motion import Swing, waveform
from mayhem.motion import REST


def delay(aim,lead):
    if not aim or aim[1] is None:
        return 0
    return min(2,max(0,round(aim[1]-lead)))


class Predict(Swing):
    def __init__(self,config,mode="adaptive"):
        super().__init__(config["fixed"],config["shape"],config["length"])
        self.mode = mode
        self.lead = config["lead"]
        self.left,self.right = config["left"],config["right"]
        self.waves = {s:waveform(s,config["shape"],config["length"])
                      for s in {self.signs,self.left,self.right}}
        self.skips = 0
        self.retreat = 0
        self.choice = None

    def choose(self,role,aim):
        # Sample the incoming path once per uninterrupted opportunity.
        if self.enter==self.last:
            sign = self.signs
            if self.mode=="adaptive" and aim and aim.source!="away":
                sign = self.left if aim.offset<0 else self.right
            self.choice = sign,self.waves[sign],delay(aim,self.lead)
        return self.choice

    def step(self,scene):
        # A rapidly shrinking ball for several measured fields also permits
        # the next approach after a quick volley. Never unlock on a dropout.
        self.retreat = self.retreat+1 if scene.growth<-.12 else 0
        if self.retreat==5:
            self.used.clear()
        command = super().step(scene)
        if self.prev is not None:
            aim = scene.forecasts[self.prev]
            if aim and (aim.source=="away" or
                        (aim.source=="xz" and (aim.eta>28 or
                         (0<=aim.eta<=12 and abs(aim.offset)>.55)))):
                if self.active and self.active[0]==scene.vi:
                    self.used.discard(self.prev)
                    self.decisions.pop()
                self.active = self.prev = None
                self.skips += 1
                return REST,None,None
        return command


def controller(config,mode):
    if mode=="short":
        return Swing(config["fixed"],config["shape"],config["length"])
    if mode not in ("timed","adaptive"):
        raise ValueError(mode)
    return Predict(config,mode)
