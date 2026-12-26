"""Replay one incoming ball at a time. Only the observer accesses game memory."""
import ctypes
import json
import os
from pathlib import Path
import sys
from types import coroutine

sys.dont_write_bytecode = True
root = Path(os.environ["ROOT"])
sys.path[:0] = [str(root)]+[str(root/"build"/s) for s in ("rl1","mm2")]
from dolphin import event, memory, savestate
from mayhem.bf.direction import Direction
from mayhem.game import Court
from mayhem.mm2.scene import Scene
from mayhem.mm3.common import library, near, out, tile, worker, animation
from mayhem.motion import report, REST
from rl1.environment import Tennis as Vision
from rl2.state import load, sample, phase
from rl2.judge import Judge

(ctypes.c_uint64*8).in_dll(ctypes.CDLL(None),"mm4_counters")[:2] = 4,2
jobs = json.loads(os.environ["MM4_TASKS"])
court = Court(*library("T1"))
game = court._game
game._factory = Scene
begin = game._begin
game.fork_at = None


def fork():
    # Keep the pre-serve RGB history in RAM for RL-2's causal prefix join.
    if game.fork_at is not None and event.vi_info()[0]==game.fork_at:
        game.fork_at = None
        game.fork_clock = event.vi_info()
        game._snapshot = savestate.save_to_bytes()
    begin()


async def prepare(g,job):
    g.active = False
    g.key = None
    g.prefix.clear()
    if "state" not in job:
        g.library,m = library(job["key"][:2])
        g.cases = {r["key"]:r for r in m["cases"] if "state" in r}
        g.tosses = m["tosses"]
        return
    g._saved_clock,g._snapshot = load(root/job["folder"],job["state"])
    g.preparing = True
    obs = await Vision.reset(g)
    assert 3<=job["live"]-obs.delivery_vi<=210 and phase()==8
    g.fork_at = job["live"]-2
    await g.step(frames=job["live"]-1-obs.delivery_vi)
    g.preparing = False
    assert g.fork_at is None and phase()==8
    g._saved_clock = g.fork_clock


async def reset(env,job):
    if "state" not in job:
        return await env.reset(job["key"])
    g = env._game
    g.starting = True
    obs = await Vision.reset(g)
    g.ball,g.phase = sample(),phase()
    assert obs.delivery_vi==job["live"] and list(g.ball)==job["entry"] and g.ball.hitter not in near
    g.judge = Judge(g.ball,g.phase)
    g.elapsed = g.reward = 0
    g.swung = False
    g.active = True
    return obs


@coroutine
def send(accel):
    yield (accel,),1


async def measure(env):
    g = env._game
    with (out/f"worker{worker}.jsonl").open("x",buffering=1) as stream:
        for job in jobs:
            await prepare(g,job)
            for signs,delay in job["cases"]:
                obs = await reset(env,job)
                ctrl = Direction((signs,delay))
                starts,events,outgoing = [],[[],[]],[]
                prev = [animation(p)&1 for p in near]
                while g.active:
                    a,role,sign = ctrl.step(g.tracker)
                    if a!=REST:
                        starts.append([g.elapsed,role])
                        g.swung = True
                    await send(a)
                    if g.judge.contact and len(outgoing)<2:
                        outgoing.append(g.ball[3:])
                    adc = tuple(memory.read_s16(0x80410702+j)+512 for j in (0,2,4))
                    assert report(a)==(adc,0)
                    for j,p in enumerate(near):
                        active = animation(p)&1
                        if active and not prev[j]:
                            events[j].append(g.elapsed)
                        prev[j] = active
                assert tile.is_tiled()==1
                first = [ctrl.first[0]-obs.source_vi,ctrl.first[1]] if ctrl.first else None
                row = dict(key=job["key"],signs=signs,delay=delay,first=first,starts=starts,events=events,
                           vis=g.elapsed,result=g.judge.reason,won=int(g.reward>0),outgoing=outgoing)
                print(json.dumps(row,separators=(",",":")),file=stream)
            print("BF sweep",job["key"],flush=True)


game._begin = fork
court.run(measure)
