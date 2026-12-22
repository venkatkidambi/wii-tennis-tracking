"""One immutable boot group. Schedule both tosses before exploring the serves."""
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
root = os.environ["ROOT"]
sys.path[:0] = [root,root+"/build/rl1"]
from dolphin import event, savestate
from benchmarks.guest import inputs
from rl1.environment import SWING
from rl2.stream import Stream
from rl2.state import sample, phase, store

split = os.environ["RL3_SPLIT"]
number = int(os.environ["RL3_BOOT"])
group = split[0].upper()+str(number)
folder = Path(os.environ["RL3_HOME"])/"library"/group
folder.mkdir(parents=True,exist_ok=False)
record = dict(boot=group,split=split,tosses={},cases=[])
manifest = folder/"manifest.json"


class Recorder(Stream):
    pending = False

    def _begin(self):
        try:
            # Keep RL-0 in its pre-reset phase until the M7.3 second toss.
            if self._boot==3307:
                vi = event.vi_info()[0]
                if vi==3308:
                    self.first = (event.vi_info(),savestate.save_to_bytes())
                if vi<4588:
                    t = vi-3300
                    # A single first serve, no returns, then the next toss.
                    inputs(vi,t+3 if t<110 else t-1280)
                    return
                if vi!=4588:
                    raise RuntimeError("unexpected second toss clock")
                self.second = (event.vi_info(),savestate.save_to_bytes())
                self._saved_clock,self._snapshot = self.first
                self._resume(None)
            super()._begin()
            if self.pending and not self._finished:
                self.pending = False
                self.saved = event.vi_info(),savestate.save_to_bytes(),sample()
        except Exception:
            import traceback
            self._stop("RL0_FAIL "+traceback.format_exc())

    def _draw(self,*args):
        # Reuse the checked neutral join for the later toss too.
        self.starting = self._warmup==1
        super()._draw(*args)
        self.starting = False


async def collect(env):
    for index,(side,toss) in enumerate((("R",env.first),("L",env.second))):
        env._saved_clock,env._snapshot = toss
        record["tosses"][side] = store(folder,side,*toss)
        seen = set()
        order = [17,20,24,16,19,23,21,18,15,22,25,26,14]
        start = (number-1+2*index)%5
        for delay in order[start:]+order[:start]:
            obs = await env.reset()
            initial = sample()
            if initial.x!={"R":30,"L":-20}[side] or initial.z!=123:
                print("unavailable",side,initial,flush=True)
                record["tosses"][side]["unavailable"] = list(initial)
                break
            gate = (-44,40,-12,12)[(len(seen)+number-1+index)%4]
            key = f"{group}{side}-{delay}"
            case = dict(key=key,side=side,toss_x=initial.x,wait=delay,gate=gate)
            record["cases"].append(case)
            await env.step(frames=delay)
            await env.step(SWING)
            await env.step(frames=8)
            prev = sample()
            server = prev.hitter
            identity = None
            for _ in range(185):
                obs = await env.step()
                ball = sample()
                if phase()==10:
                    break
                if server and ball.hitter and ball.hitter!=server and 0<ball.z-prev.z<10:
                    if identity is None:
                        identity = tuple(ball[3:])+tuple(prev[3:])
                    if phase()==9 and ball.bounces<2 and prev.z<gate<=ball.z:
                        if identity in seen:
                            case["excluded"] = "duplicate opponent shot"
                            break
                        env.pending = True
                        await env.step()
                        clock,data,entry = env.saved
                        if clock[0]!=obs.delivery_vi+1:
                            raise RuntimeError("capture skipped VI")
                        hidden = await env.step()
                        guard = sample()
                        await env.step()
                        if phase()!=9 or sample().hitter!=ball.hitter or sample().bounces>1:
                            case["excluded"] = "point over before first decision"
                            break
                        case.update(state=store(folder,key,clock,data),entry=entry,reset=guard,
                                    initial=hidden.vector,server=server,shot=identity,
                                    velocity=[x-y for x,y in zip(ball[3:],prev[3:])])
                        seen.add(identity)
                        break
                prev = ball
            if "state" not in case:
                case.setdefault("excluded","no live crossing")
            manifest.write_text(json.dumps(record,indent=2)+"\n")
            print(key,case.get("excluded","saved"),len(seen),flush=True)
            if len(seen)==4:
                break
    manifest.write_text(json.dumps(record,indent=2)+"\n")
    print("captured",group,sum("state" in c for c in record["cases"]),flush=True)


Recorder(folder).run(collect)
