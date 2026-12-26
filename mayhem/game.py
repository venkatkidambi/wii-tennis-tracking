"""Embedded, single-core input adapter. No memory reads in the command path."""
from types import coroutine
from dolphin import event
from acquisition import frames
from rl0.environment import _write
from rl3.environment import Game, Tennis


class Motion(Game):
    @coroutine
    def emit(self, samples):
        if not self.active or self.swung or not samples:
            raise RuntimeError("expected one precomputed burst per reset")
        self.swung = True
        yield samples,len(samples)

    def _apply(self, vi):
        if not isinstance(self._action,tuple):
            return super()._apply(vi)
        if event.vi_info()!=frames.recent[-1][:2] or vi!=frames.recent[-1][0]:
            raise RuntimeError("VI advanced before motion command")
        accel = self._action[self._sample]
        _write(accel)
        self._issued = (vi,"burst",self._sample,accel)
        self._sample += 1
        self._remaining -= 1


class Court(Tennis):
    def __init__(self,folder,manifest):
        self.episode = 0
        self._game = Motion(folder,manifest)
