"""Load a local incoming checkpoint and rebuild its causal image-only tracker state."""
import json
from pathlib import Path
from dolphin import event
import rl0.environment as rgb
from rl1.environment import Tennis as Vision, SWING
from rl2.state import load, sample


class Stream(Vision):
    def __init__(self, library):
        super().__init__()
        self.library = Path(library)
        self.key = None
        self.prefix = []
        self.preparing = False
        self.starting = False
        self.active = False

    async def select(self, key):
        if self.key==key:
            return
        group,delay=key.split("-")
        if not group.isalnum() or not delay.isdigit():
            raise ValueError("invalid case")
        folder = self.library/group
        manifest = json.loads((folder/"manifest.json").read_text())
        case = next(c for c in manifest["cases"] if c["key"]==key)
        if "state" not in case:
            raise ValueError("no incoming checkpoint for "+key)
        self.prefix.clear()
        self.active = False
        self.preparing = True
        self._saved_clock,self._snapshot = load(folder,manifest["toss"])
        await super().reset()
        await super().step(frames=case["wait"])
        serve = await super().step(SWING)
        end = case["state"]["clock"][0]+1
        if not serve.delivery_vi < end <= 3540:
            raise ValueError("invalid prefix interval")
        last = await super().step(frames=end-serve.delivery_vi)
        if list(sample())!=case["reset"] or list(last.vector)!=case["initial"]:
            raise RuntimeError("source trajectory or visual history changed during reconstruction")
        self.preparing = False
        self._saved_clock,self._snapshot = load(folder,case["state"])
        self.key = key
        self.case = case

    def _draw(self,w,h,data,fid,ticks):
        # RL-0 writes neutral on the second discarded field. For a later
        # checkpoint use that real command to validate the first incoming field.
        final_flush = self.starting and self._warmup==1
        super()._draw(w,h,data,fid,ticks)
        if final_flush and not self._finished:
            self._last_frame = fid
            # The discarded timestamp belongs to the timeline we left. Use
            # the restored CPU clock as a lower bound for the first new XFB.
            self._last_xfb = self._saved_clock[1]
            self._issued = (event.vi_info()[0],rgb.NEUTRAL,0,rgb._REST)

    def _observe(self,frame,issued,polled):
        if self.preparing:
            self.prefix.append(frame)
        if self.starting:
            self.starting = False
            end = self.prefix[-1]
            if (frame.delivery_vi!=self._saved_clock[0]+2 or frame.source_vi!=end.source_vi+1
                    or frame.xfb_ticks<=end.xfb_ticks):
                raise RuntimeError("incoming state failed temporal join")
            # Presenter restoration can add a swap. Shift only the hidden
            # prefix IDs into the new stream. Never rewrite time or policy IDs.
            self.shift = frame.frame_id-end.frame_id-1
            for f in self.prefix:
                self.tracker(f.rgb,f.frame_id+self.shift,f.xfb_ticks,f.source_vi)
        super()._observe(frame,issued,polled)

    async def incoming(self,key):
        await self.select(key)
        self.starting = True
        return await super().reset()
