"""Replay only the logged A-to-swing input delay from the source toss."""
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(os.environ["ROOT"])))
from mayhem.returns import guest

h = guest.h
trial = guest.trial


async def replay(env,job,arm):
    class InputLog:
        # Native serve() asserts the first post-restore callback is toss+10.
        def __init__(self):
            self.age = 9

        def step(self,scene):
            self.age += 1
            return self.age==job["input_delay"]
    h.Apex = InputLog
    row = await trial(env,job,arm)
    assert row["delay"]==job["input_delay"]
    return row


h.point = replay
