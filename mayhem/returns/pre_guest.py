"""Rebuild full toss RGB history and use the actual Apex decision on replay."""
import os
from math import dist
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(os.environ["ROOT"])))
from mayhem.returns import guest

h = guest.h


async def serve(g,job):
    g._saved_clock,g._snapshot = h.load(guest.root/job["folder"],job["toss"])
    toss = g._saved_clock[0]+2
    g.preparing = True
    obs = await h.Vision.reset(g)
    g.preparing = False
    g.prefix.clear()
    assert obs.delivery_vi==toss
    trigger = h.Apex()
    for i in range(6):
        assert not trigger.step(g.tracker)
        await h.join.press_a(g)
    while not trigger.step(g.tracker):
        assert h.event.vi_info()[0]<toss+60
        await g.step()
    delay = h.event.vi_info()[0]-toss
    flight = []
    def log(frame,issued,obs):
        if h.phase()==9:
            q = h.sample()
            assert q.hitter in h.near
            flight.append((frame.delivery_vi,q))
    g.audit = log
    await g.step(h.SWING)
    g.audit = None
    assert len(flight)>=4 and flight[3][0]==flight[0][0]+3
    speed = dist(flight[0][1][3:],flight[3][1][3:])/3
    return dict(live=flight[0][0],entry=flight[0][1],speed=speed,delay=delay)


h.serve = serve

from mayhem.returns.trace import Traced


async def trial(env,job,arm):
    row = await guest.trial(env,job,arm)
    ctrl = h.policy(arm)
    row.update(digest=ctrl.digest.hexdigest(),prefix=ctrl.prefix)
    return row


guest.Return = Traced
h.point = trial
