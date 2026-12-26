"""Causal toss trigger. Input is the same RGB-only Scene as Rapid."""
from collections import deque


class Apex:
    def __init__(self):
        self.forecasts = deque(maxlen=3)
        self.last = None
        self.lead = None

    def step(self,scene):
        if self.lead is not None:
            return False
        if self.last is not None and scene.vi!=self.last+1:
            self.forecasts.clear()
        self.last = scene.vi
        q = scene.q
        # RL-1 fits seven consecutive XFBs. Image v increases downwards.
        # Require a decelerating, near-vertical rise on measured positions.
        if (scene.kind not in ("measured","continued") or not q[11] or
                not (q[4]<0 and abs(q[3])*640 < -q[4]*456 and q[7]>0)):
            self.forecasts.clear()
            return False
        f = self.forecasts
        f.append(scene.vi-60*q[4]/q[7])
        if len(f)<3 or max(f)-min(f)>3:
            return False
        # At this callback, contact is 8 fields after dispatch and the
        # visible minimum in v trails the physical apex by about 3 fields.
        lead = sum(f)/3-scene.vi
        if 8.5<=lead<=11:
            self.lead = lead
            return True
        return False
