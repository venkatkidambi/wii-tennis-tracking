"""Matched incoming checkpoints and immediate command controls."""
import os
from pathlib import Path
import sys
from time import perf_counter as clock
from types import coroutine

sys.dont_write_bytecode = True
root = Path(os.environ["ROOT"])
sys.path[:0] = [str(root)]+[str(root/"build"/s) for s in ("rl1","mm2","mm3")]
from mayhem.game import Motion
from mayhem.mm3.common import worker,library,near,rounds,gated,direct,duration,command,policy,Log
from mayhem.mm3.vision import View
from rl3.environment import Tennis


class Game(Motion):
    @coroutine
    def send(self,accel):
        yield (accel,),1


class Games(Tennis):
    def __init__(self):
        self.episode = 0
        self._game = Game(*library(f"T{worker+1}"))
        self._game._factory = View


async def compare(env):
    g = env._game
    log = Log()
    for rep in range(rounds):
        for index,key in enumerate(g.cases):
            arms = ("neutral",)+direct+gated
            if os.environ["MM3_STAGE"]=="duration":
                arms = duration
            elif not index:
                arms += ("mm2","fixed")  # exact reruns of two different policies
            for arm in arms:
                t = clock()
                first = await env.reset(key)
                view = g.tracker
                ctrl = policy(arm)
                start,contact,count = clock(),None,0
                while g.active:
                    assert first.delivery_vi+g.elapsed==view.vi+1
                    a,trigger = command(arm,ctrl,view,g.elapsed)
                    if trigger is not None:
                        count += 1
                        g.swung = True
                    log.sample(view,0,trigger)
                    await g.send(a)
                    if g.judge.contact and contact is None:
                        contact = g.elapsed
                assert g.reward in (-1,1) and g.judge.reason!="uncommanded"
                log.finish(boot=key[:2],key=key,arm=arm,rep=rep,success=int(g.reward>0),reason=g.judge.reason,
                           contact=contact,hitter=near.index(g.judge.contact) if contact else None,
                           vis=g.elapsed,starts=count,ms=round((clock()-start)*1000,3),reset_ms=round((start-t)*1000,3))
            print("MM3",key,"compared",flush=True)
    log.close()


Games().run(compare)
