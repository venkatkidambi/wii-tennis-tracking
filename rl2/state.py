"""Private emulator side of RL-2. No imports from the vision engine."""
from collections import namedtuple
import hashlib
import math
import zlib
from dolphin import memory

BALL = 0x9213AC30
Sample = namedtuple("Sample","hitter bounces collision x y z")


def phase():
    return memory.read_u32(0x92140D50)


def sample():
    b = BALL
    if (memory.read_u32(b+0x78)!=b-0x1f8 or memory.read_u32(b-0x1f8)!=0x803c40c8 or
            memory.read_u32(b-0x124c)!=0x803c40c8):
        raise RuntimeError("unrecognized ball object")
    q = Sample(memory.read_u32(b-0x1c), memory.read_u32(b-0x2c), memory.read_u32(b-0x14),
               memory.read_f32(b),memory.read_f32(b+4),memory.read_f32(b+8))
    if not all(map(math.isfinite,q[3:])):
        raise RuntimeError("invalid ball geometry")
    return q


def store(folder,name,clock,data):
    with (folder/(name+".z")).open("xb") as f:
        f.write(zlib.compress(data,1))
    return dict(name=name, clock=clock, size=len(data), sha256=hashlib.sha256(data).hexdigest())


def load(folder,meta):
    # Only trusted local states made by this exact Dolphin build.
    data = zlib.decompress((folder/(meta["name"]+".z")).read_bytes())
    if len(data)!=meta["size"] or hashlib.sha256(data).hexdigest()!=meta["sha256"]:
        raise ValueError("damaged checkpoint")
    return tuple(meta["clock"]),data
