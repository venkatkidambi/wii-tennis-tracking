"""Privileged metrics only. No references or feedback are exposed to the controller."""
from collections import deque
from math import hypot
from ground_truth import reference
from ground_truth.projection import project


class Reference:
    def __init__(self):
        # Keep the prefix reference through the two discarded restore fields.
        self.samples = deque(maxlen=9)

    def sample(self, vi):
        reference.sample(vi)
        self.samples.append(reference.samples.pop())

    def error(self, scene):
        for row in reversed(self.samples):
            vi, valid, *a = row
            if vi==scene.vi-2 and valid and tuple(a[31:])==(0,0,640,456,0,1):
                u,v,in_view = project((a[3:15],a[15:31],a[31:]),a[:3])
                if in_view:
                    return hypot(scene.u-u,scene.v-v)
        return None

