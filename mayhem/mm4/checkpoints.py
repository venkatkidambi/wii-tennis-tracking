"""Time grouped RL-3 resets with MM-3's gated arms, retaining only the numerical digest."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import sys
from time import perf_counter as clock
from types import coroutine

sys.dont_write_bytecode = True
root = Path(os.environ["ROOT"])
sys.path[:0] = [str(root)]+[str(root/"build"/s) for s in ("rl1","mm2","mm3")]
from mayhem.game import Court
from mayhem.mm3.common import gated,library,Log,near,out,policy,tile,worker
from mayhem.mm3.vision import View


@coroutine
def send(accel):
    yield (accel,),1


class Digest:
    # Send the original numerical rows to a digest instead of a compressed file.
    index = 0
    def __init__(self):
        self.csv = self
        self.hash = hashlib.sha256()

    def writerow(self,row):
        self.hash.update((",".join(map(str,[*row[1:3],row[4],*row[7:]]))+"\n").encode())


jobs = json.loads(os.environ["MM4_TASKS"])
(ctypes.c_uint64*8).in_dll(ctypes.CDLL(None),"mm4_counters")[:2] = jobs[0]["interval"],jobs[0]["raw"]


async def check(env):
    g = env._game
    with (out/f"worker{worker}.jsonl").open("x") as stream:
        for task in jobs:
            key = task["key"]
            g.library,manifest = library(key[:2])
            g.tosses = manifest["tosses"]
            g.cases = {c["key"]:c for c in manifest["cases"] if "state" in c}
            for arm in gated:
                start = clock()
                first = await env.reset(key)
                t = clock()
                view = g.tracker
                ctrl = policy(arm)
                contact = None
                trace = Digest()
                while g.active:
                    assert first.delivery_vi+g.elapsed==view.vi+1
                    accel,role = ctrl.step(view)
                    if role is not None: g.swung = True
                    Log.sample(trace,view,0,role)
                    await send(accel)
                    if g.judge.contact and contact is None:
                        contact = g.elapsed
                assert tile.is_tiled()==1 and g.reward in (-1,1)
                end = clock()
                row = dict(key=key,arm=arm,begin=start,active=t,end=end,sha256=trace.hash.hexdigest(),
                           won=int(g.reward>0),vis=g.elapsed,starts=ctrl.count,reason=g.judge.reason,
                           hitter=near.index(g.judge.contact) if contact else None,contact=contact)
                stream.write(json.dumps(row,separators=(",",":"))+"\n")
                stream.flush()


env = Court(*library(jobs[0]["key"][:2]))
env._game._factory = View
env.run(check)
