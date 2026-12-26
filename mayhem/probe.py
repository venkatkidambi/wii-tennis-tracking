"""Read-only search for input-linked player state changes. Run in a single visible guest."""
import ctypes
import json
import os
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
root = Path(os.environ["ROOT"])
sys.path[:0] = [str(root),str(root/"build/rl1")]
from dolphin import memory
from rl3.environment import Tennis
from rl2.environment import SWING

tile = ctypes.CDLL(str(root/"build/rl4/tile.dylib"))
tile.tile(0)
players = (0x91c21880,0x91c3c600)
addresses = [base+i for base in players for i in range(0,0x4000,8)]
pack = struct.Struct(">"+str(len(addresses))+"Q").pack
folder = root/"build/rl3/library/T1"


async def probe(env):
    trials = {}
    g = env._game
    for delay in [-1,0,12,24,48,78]:
        first = await env.reset("T1L-18")
        rows = []
        def scan(*_):
            rows.append(pack(*map(memory.read_u64,addresses)))
        scan()
        g.audit = scan
        if delay>0:
            await g.step(frames=delay)
        if delay>=0:
            await env.step(SWING)
        if g.active and g.elapsed<104:
            await g.step(frames=104-g.elapsed)
        g.audit = None
        assert tile.is_tiled()==1
        print("probe",delay,first.delivery_vi,len(rows),g.judge.contact,flush=True)
        trials[delay] = rows

    # Keep compact change points for fields with an input-locked onset.
    result = {}
    for i in range(0,len(rows[0]),4):
        def value(row):
            return int.from_bytes(row[i:i+4],"big")
        base = [value(b) for b in trials[-1]]
        def diff(d):
            return next((j-d for j,row in enumerate(trials[d]) if value(row)!=base[j]),999)
        delays = [diff(d) for d in (0,12,24)]
        if min(delays)<2 or max(delays)>11:
            continue
        if len(set(base))>10:
            continue
        traces = {}
        for d,trial in trials.items():
            v = [value(row) for row in trial]
            changes = [(j,x) for j,x in enumerate(v) if not j or v[j-1]!=x]
            traces[d] = changes[:52]
        result[hex(addresses[i//8]+i%8)] = traces
    print("input linked",len(result),flush=True)
    with (Path(os.environ["RL0_RUN"])/"changes.json").open("x") as f:
        json.dump(result,f)


Tennis(folder,json.loads((folder/"manifest.json").read_text())).run(probe)
