"""RL-0 commands with one image-only 12-vector per VI. Run inside Felk."""
from collections import namedtuple

import rl1_vision
from rl0.environment import Tennis as RGB, NEUTRAL, SWING, RETURN

Observation = namedtuple("Observation",
    "episode frame_id xfb_ticks source_vi delivery_vi source vector")


class Tennis(RGB):
    def __init__(self):
        super().__init__(tracker_factory=rl1_vision.create, audit=self._observe)
        self._latest = None

    def _observe(self, frame, issued, polled):
        # RL-0 invokes this even on intermediate fields of a multi-VI command.
        source, vector = self.tracker(frame.rgb, frame.frame_id, frame.xfb_ticks, frame.source_vi)
        self._latest = Observation(*frame[:-1], source, vector)

    def _result(self, frame):
        if self._latest is None or self._latest[:5] != frame[:-1]:
            raise RuntimeError("missing or stale RL-1 observation")
        return self._latest

    async def reset(self):
        self._latest = None
        return self._result(await super().reset())

    async def step(self, action=NEUTRAL, frames=None):
        return self._result(await super().step(action, frames))
