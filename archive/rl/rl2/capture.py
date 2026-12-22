"""One fresh guest boot. Fixed serve schedule and capture gates precede scoring."""
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
root = os.environ["ROOT"]
sys.path[:0] = [root,root+"/build/rl1"]
from dolphin import event,savestate
from rl1.environment import Tennis,SWING
from rl2.state import sample,store

folder = Path(os.environ["RL2_DEST"])
folder.mkdir(parents=True,exist_ok=False)
manifest = dict(boot=folder.name,split=os.environ["RL2_SPLIT"],cases=[])


class Recorder(Tennis):
    pending = None

    def _begin(self):
        super()._begin()
        if self.pending and not self._finished:
            name,previous = self.pending
            self.pending = None
            clock = event.vi_info()
            if clock[0]!=previous+1:
                raise RuntimeError("capture skipped VI")
            self.saved = store(folder,name,clock,savestate.save_to_bytes())
            self.entry = sample()


async def collect(env):
    manifest["toss"] = store(folder,"toss",env._saved_clock,env._snapshot)
    for delay,gate in ((17,-32),(20,40)):
        item = dict(key=f"{folder.name}-{delay}",wait=delay,gate=gate)
        manifest["cases"].append(item)
        await env.reset()
        await env.step(frames=delay)
        await env.step(SWING)
        await env.step(frames=8)
        serve = sample().hitter
        item["server"] = serve
        previous = sample()
        for _ in range(170):
            obs = await env.step()
            ball = sample()
            if (serve and ball.hitter and ball.hitter!=serve and ball.bounces<2
                    and previous.z<gate<=ball.z and 0<ball.z-previous.z<10):
                env.pending = item["key"],obs.delivery_vi
                await env.step()
                first = await env.step()
                item.update(state=env.saved,entry=env.entry,reset=sample(),
                            source=first.source,initial=first.vector,
                            velocity=[a-b for a,b in zip(ball[3:],previous[3:])])
                break
            previous = ball
        if "state" not in item:
            item["exclusion"]="no qualifying incoming crossing"
        print("case",item["key"],item.get("entry"),item.get("source"),flush=True)
    (folder/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")


Recorder().run(collect)
