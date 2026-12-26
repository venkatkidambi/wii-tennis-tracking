"""Replay source tosses. Only the independent logger sees emulator ball state."""
import ctypes, json, os, sys
from pathlib import Path
sys.dont_write_bytecode = True
root = Path(os.environ["ROOT"])
sys.path[:0] = [str(root)]+[str(root/"build"/s) for s in ("rl1","mm2")]
from rl1.environment import Tennis as Vision, SWING
from rl2.state import load, phase, sample
from mayhem.game import Court
from mayhem.mm2.scene import Scene
from mayhem.mm3.common import library,near,out,tile,worker
from mayhem.bf.serve import Apex

(ctypes.c_uint64*8).in_dll(ctypes.CDLL(None),"mm4_counters")[:2] = 4,2
jobs = json.loads(os.environ["MM4_TASKS"])


async def measure(env):
    g = env._game
    with (out/f"worker{worker}.jsonl").open("x") as stream:
        for job in jobs:
            folder,m = library(job["boot"])
            g._saved_clock,g._snapshot = load(folder,m["tosses"][job["side"]])
            toss = g._saved_clock[0]-8
            def audit(frame,issued,obs):
                q = sample()
                s = g.tracker
                track = [] if s.kind=="abstain" else [round(z,3) for z in (s.u,s.v,s.d)]
                trace.append([obs.delivery_vi-toss,obs.source_vi-toss,phase(),int(q.hitter in near),
                              *q[3:],s.kind,*track])
            g.audit = audit
            for mode in job["delays"]:
                trace = []
                g.preparing = True
                obs = await Vision.reset(g)
                g.preparing = False
                g.prefix.clear()
                assert obs.delivery_vi==toss+10
                delay,lead = mode,None
                if mode=="dic":
                    trigger = Apex()
                    delay = 0
                    while obs.delivery_vi<toss+60:
                        if trigger.step(g.tracker):
                            delay,lead = obs.delivery_vi-toss,trigger.lead
                            break
                        obs = await g.step()
                if delay:
                    if mode!="dic":
                        await g.step(frames=delay-10)
                    obs = await g.step(SWING)
                if obs.delivery_vi<toss+72:
                    await g.step(frames=toss+72-obs.delivery_vi)
                assert tile.is_tiled()==1 and len(trace)==63
                row = dict(key=job["boot"]+job["side"],delay=delay,trace=trace)
                if mode=="dic":
                    row.update(dic=True,lead=lead)
                stream.write(json.dumps(row,separators=(",",":"))+"\n")
                stream.flush()
            print("BF serve",job["boot"],job["side"],flush=True)


court = Court(*library(jobs[0]["boot"]))
court._game._factory = Scene
court.run(measure)
