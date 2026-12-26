"""Compare motion on fixed development shots with read-only outcome checks."""
import ctypes, json, os, sys
from pathlib import Path
from types import coroutine
sys.dont_write_bytecode = True
root = Path(os.environ["ROOT"])
sys.path[:0] = [str(root)]+[str(root/"build"/s) for s in ("rl1","mm2","mm3")]
from dolphin import memory
from mayhem.game import Court
from mayhem.motion import report,REST
from mayhem.mm3.common import library,animation,near,out,tile,worker
from mayhem.bf.motion import directions
from mayhem.bf.policy import Cycle
from mayhem.bf.rapid import Rapid
from mayhem.bf.wild import Wild
from mayhem.bf.scatter import Scatter
from mayhem.bf.rally import Rally
from mayhem.mm2.scene import Scene

(ctypes.c_uint64*8).in_dll(ctypes.CDLL(None),"mm4_counters")[:2] = 4,2
jobs = json.loads(os.environ["MM4_TASKS"])


@coroutine
def send(accel):
    yield (accel,),1


async def measure(env):
    g = env._game
    with (out/f"worker{worker}.jsonl").open("x") as stream:
        for job in jobs:
            key = job["key"]
            g.library,m = library(key[:2])
            g.cases = {r["key"]:r for r in m["cases"] if "state" in r}
            g.tosses = m["tosses"]
            for case in job["cases"]:
                await env.reset(key)
                rapid = job.get("rapid",False)
                if job.get("compare")=="rally":
                    # Exercise isolated saved shots at prescribed visual counts.
                    # Live play always starts the count at zero.
                    cycle = Rally(job["seed"])
                    cycle.approaches = case-1
                    outgoing = []
                    modes = []
                elif job.get("compare"):
                    variant = Scatter if job["compare"]=="scatter" else Wild
                    cycle = variant(case) if case is not None else Rapid()
                    outgoing = []
                else:
                    amp,hold = case
                    cycle = (Rapid if rapid else Cycle)(amp,hold) if job.get("gate") else None
                    waves = directions(amp,amp if job.get("depth") else 0.)
                starts = []
                events = [[],[]]
                prev = [animation(p)&1 for p in near]
                clipped = 0
                adc = []
                while g.active:
                    i = g.elapsed
                    if cycle:
                        a,role,start = cycle.step(g.tracker)
                        if job.get("compare")=="rally" and cycle.mode:
                            modes.append((i,cycle.mode))
                        if start is not None:
                            if not rapid:
                                assert start==len(starts)%4
                            starts.append((i,role))
                    else:
                        a = waves[(i//hold)%4] if i<48 and amp else REST
                    if a!=REST: g.swung = True
                    await send(a)
                    if job.get("compare") and g.judge.contact and len(outgoing)<2:
                        outgoing.append(g.ball[3:])
                    d = tuple(memory.read_s16(0x80410702+j)+512 for j in (0,2,4))
                    expected,n = report(a)
                    assert d==expected,(d,expected)
                    if (a!=REST if rapid else i%hold==0) and len(adc)<4: adc.append(d)
                    clipped += n
                    for j,p in enumerate(near):
                        current = animation(p)&1
                        if current and not prev[j]: events[j].append(g.elapsed)
                        prev[j] = current
                assert tile.is_tiled()==1
                row = dict(key=key,vis=g.elapsed,clipped=clipped,adc=adc,
                           events=events,starts=starts,result=g.judge.reason,won=int(g.reward>0))
                if job.get("compare")=="rally":
                    row.update(seed=job["seed"],approach=case,modes=modes,outgoing=outgoing)
                elif job.get("compare"):
                    row.update(seed=case,outgoing=outgoing)
                else:
                    row.update(amp=amp,hold=hold)
                    if rapid:
                        row["hz"] = row.pop("hold")
                stream.write(json.dumps(row,separators=(",",":"))+"\n")
                stream.flush()
            print("BF calibrated",key,flush=True)


court = Court(*library(jobs[0]["key"][:2]))
if jobs[0].get("gate"):
    court._game._factory = Scene
court.run(measure)
