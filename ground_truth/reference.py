"""Optional validation session only. No import from, or channel back to, the tracker."""
import csv
from dolphin import memory

samples = []


def read(a, n):
    return tuple(memory.read_f32(a+i*4) for i in range(n))


def sample(vi):
    b = 0x9213AC30
    view, proj = read(0x91BE4598,12), read(0x91BE45C8,16)
    valid = (memory.read_u32(0x80000000)==0x52535045 and memory.read_u32(0x80000004)==0x30310001
             and memory.read_u32(b+0x78)==b-0x1f8 and memory.read_u32(b-0x1f8)==0x803c40c8
             and memory.read_u32(b-0x124c)==0x803c40c8 and view==read(0x803EFBD4,12)
             and proj==read(0x803F01D4,16))
    samples.append((vi, int(valid), *read(b,3), *view, *proj, *read(0x91BE4674,6)))


def save(run):
    with open(run+"/reference.csv","x",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow(["vi","valid","x","y","z"]+[f"v{i}" for i in range(12)]
                   +[f"p{i}" for i in range(16)]+"left top width height near far".split())
        w.writerows(samples)
