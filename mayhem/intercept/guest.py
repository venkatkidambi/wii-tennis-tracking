"""MM-4 opening-shot experiment. Privileged measurements stay in this observer."""
import json
import os
from pathlib import Path
import sys
from time import perf_counter_ns

sys.dont_write_bytecode = True
root = Path(os.environ["ROOT"])
sys.path[:0] = [str(root),str(root/"build/court")]
from dolphin import memory
from mayhem.bf import join_guest as join
from mayhem.intercept.scene import View
from mayhem.intercept.motion import Swing
from mayhem.mm3.common import out, worker, near, animation, tile
from mayhem.motion import REST, report

sweep = join.sweep


async def shot(env,job,arm):
    g = env._game
    obs = await sweep.reset(env,job)
    ctrl = Swing(*arm)
    starts,events,outgoing = [],[[],[]],[]
    prev = [animation(p)&1 for p in near]
    bounce = contact = None
    cost = 0
    while g.active:
        scene = g.tracker
        assert scene.vi==obs.source_vi+g.elapsed
        start = perf_counter_ns()
        a,role,_ = ctrl.step(scene)
        cost += scene.extra_ns+perf_counter_ns()-start
        if a!=REST:
            starts.append([g.elapsed,role])
            g.swung = True
        await sweep.send(a)
        actual = tuple(memory.read_s16(0x80410702+j)+512 for j in (0,2,4))
        assert report(a)==(actual,0),(a,actual,report(a))
        if g.judge.contact:
            if contact is None:
                contact = [g.elapsed,near.index(g.judge.contact)]
            if len(outgoing)<2:
                outgoing.append(g.ball[3:])
            if bounce is None and g.ball.bounces and g.ball.hitter==g.judge.contact:
                bounce = g.ball[3:]
        for j,p in enumerate(near):
            active = animation(p)&1
            if active and not prev[j]:
                events[j].append(g.elapsed)
            prev[j] = active
    assert tile.is_tiled()==1
    first = [ctrl.first[0]-obs.source_vi,ctrl.first[1]] if ctrl.first else None
    return dict(key=job["key"],arm=arm,first=first,starts=starts,events=events,
                vis=g.elapsed,result=g.judge.reason,contact=contact,outgoing=outgoing,bounce=bounce,
                decisions=ctrl.decisions,trace=ctrl.trace,eligible=ctrl.eligible,ns=cost)


async def run(env):
    with (out/f"worker{worker}.jsonl").open("x",buffering=1) as f:
        for job in sweep.jobs:
            g = env._game
            g.active = False
            g.key = None
            g.prefix.clear()
            await (join.from_previous if "previous" in job else join.prepare)(g,job)
            for arm in job["arms"]:
                row = await shot(env,job,arm)
                print(json.dumps(row,separators=(",",":"),allow_nan=False),file=f)
            print("Intercept",job["key"],len(job["arms"]),flush=True)


sweep.game._factory = View
sweep.game._policy.close()
sweep.game._policy = run(sweep.court)
