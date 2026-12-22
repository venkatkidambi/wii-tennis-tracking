"""Open-loop cross-boot replay without a judge, early stops or post-terminal feedback."""
import csv
import hashlib
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
root = os.environ["ROOT"]
sys.path[:0] = [root,root+"/build/rl1"]
from rl1.environment import RETURN
from rl2.evidence import add, delays, red_pixels
from rl2.stream import Stream
from rl2.state import sample

out = Path(os.environ["RL0_RUN"])
score = os.environ["RL2_MODE"]=="score"


def save_score(name,rgb):
    # Validation only. Filter-zero RGB PNG as in archive/capture.py.
    import struct
    import zlib
    def chunk(tag,b):
        return struct.pack(">I",len(b))+tag+b+struct.pack(">I",zlib.crc32(tag+b))
    data = b"".join(b"\x00"+rgb[i:i+1920] for i in range(0,len(rgb),1920))
    header = struct.pack(">IIBBBBB",640,456,8,2,0,0,0)
    (out/name).write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",header)+
                           chunk(b"IDAT",zlib.compress(data,1))+chunk(b"IEND",b""))


class Probe(Stream):
    def _observe(self,frame,issued,polled):
        super()._observe(frame,issued,polled)
        if self.preparing:
            return
        add(self.digest,self._latest)
        red = red_pixels(frame.rgb)
        if score:
            if self.cue is None and red>=75:
                self.cue = self.age
            if self.cue is not None and self.age-self.cue in (12,40,65):
                save_score(f"{self.key}_{self.delay}_{self.age}.png",frame.rgb)
        self.writer.writerow((self.key,self.delay,self.age,frame.delivery_vi,
                              *sample()[3:],red,self.digest.hexdigest()))
        self.age += 1


async def replay(env):
    with (out/"extended.csv").open("x",newline="") as f:
        env.writer = csv.writer(f,lineterminator="\n")
        env.writer.writerow("key delay t vi x y z red digest".split())
        for key in os.environ["RL2_KEYS"].split(","):
            for delay in delays(key):
                env.cue = None
                env.age,env.delay,env.digest = 0,delay,hashlib.sha256()
                await env.incoming(key)
                if delay>=0:
                    if delay:
                        await env.step(frames=delay)
                    await env.step(RETURN)
                await env.step(frames=211-env.age)
                assert env.age==211
                f.flush()
            print("extended",key,flush=True)


Probe(os.environ["RL2_LIBRARY"]).run(replay)
