"""One incoming ball. Only RL-1 observations, a terminal bit and sparse reward leave this boundary."""
from collections import namedtuple
import os
from rl1.environment import RETURN, NEUTRAL
from rl2.stream import Stream
from rl2.state import sample, phase
from rl2.judge import Judge

WAIT, SWING = 0,1
Step = namedtuple("Step","observation reward done")


class _Game(Stream):
    remaining_limit = 210
    audit = None

    def _observe(self, frame, issued, polled):
        super()._observe(frame,issued,polled)
        if self.active:
            self.elapsed += 1
            self.ball = sample()
            self.phase = phase()
            self.reward = self.judge.advance(self.ball,self.phase,self.swung,self.elapsed>=self.remaining_limit)
            if self.reward:
                self._remaining = 0  # stop a late swing exactly on the terminal VI
                self.active = False
        if self.audit is not None:
            self.audit(frame,issued,self._latest)


class Tennis:
    def __init__(self, library=None):
        self._game = _Game(library or os.environ["RL2_LIBRARY"])
        self.episode = 0

    def run(self,rollout):
        self._game.run(lambda _: rollout(self))

    async def reset(self,key):
        game = self._game
        game.active = False
        obs = await game.incoming(key)
        game.ball = sample()
        game.phase = phase()
        game.judge = Judge(game.ball,game.phase)
        game.elapsed = game.reward = 0
        game.swung = False
        game.active = True
        self.episode += 1
        return obs._replace(episode=self.episode)

    async def step(self,action):
        g = self._game
        if not g.active:
            raise RuntimeError("reset before stepping a new episode")
        if type(action) is not int or action not in (WAIT,SWING):
            raise ValueError("choose WAIT (0) or SWING (1)")
        if action==SWING:
            if g.swung:
                raise ValueError("only one swing per incoming ball")
            g.swung = True
        obs = await g.step(RETURN if action==SWING else NEUTRAL)
        return Step(obs._replace(episode=self.episode),g.reward,not g.active)
