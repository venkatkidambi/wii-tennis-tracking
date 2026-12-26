"""Find a guest report mirror using constant, unequal acceleration plateaus in RAM only."""
import ctypes
import json
import os
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
root = Path(os.environ["ROOT"])
sys.path[:0] = [str(root),str(root/"build/rl1")]
from dolphin import memory, savestate
from mayhem.game import Court
from mayhem.motion import report

tile = ctypes.CDLL(str(root/"build/rl4/tile.dylib"))
tile.tile(0)
folder = root/"build/rl3/library/T1"


def lookup(accel):
    data = savestate.save_to_bytes()
    digital,_ = report(accel)
    possible = set()
    base = 0x80000000
    mark = struct.pack(">4Q",*(memory.read_u64(base+j) for j in range(0,32,8)))
    offset = data.find(mark)
    assert offset>=0
    pattern = struct.pack(">3h",*(x-512 for x in digital))
    pos = offset
    while (pos:=data.find(pattern,pos,offset+0x1800000))>=0:
        possible.add(base+pos-offset)
        pos += 1
    return possible


async def test(env):
    g = env._game
    candidates = None
    for v in [(11.,19.,29.),(-7.,-14.,31.),(30.,-13.,-17.)]:
        await env.reset("T1L-18")
        await g.emit((v,)*10)
        hit = lookup(v)
        candidates = hit if candidates is None else candidates&hit
        print("digital",v,report(v),len(hit),len(candidates),flush=True)
    # Separate rolling history buffers from a current, per-VI report.
    from mayhem.motion import burst
    v = burst("sine",71,7.5,"+-+",.19,28)+burst("triangle",39,4,"0++",.4,14)
    await env.reset("T1L-18")
    fields = sorted(candidates)
    rows = []
    def scan(*_):
        rows.append([tuple(memory.read_s16(k+j)+512 for j in (0,2,4)) for k in fields])
    g.audit = scan
    await g.emit(v)
    await g.step(frames=5)
    g.audit = None
    values = [report(x)[0] for x in v]
    scores = sorted((sum(a!=b for a,b in zip(values,col[lag:])),lag,hex(k)) for lag in range(6)
                    for k,col in zip(fields,zip(*rows)))
    print("lag test",scores[:12],flush=True)
    assert (0,0,"0x80410702") in scores
    assert tile.is_tiled()==1


Court(folder,json.loads((folder/"manifest.json").read_text())).run(test)
