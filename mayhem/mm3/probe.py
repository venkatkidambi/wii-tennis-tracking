"""Bounded read-only score discovery, sampling transitions on four open-loop matches."""
import ctypes
import json
import os
from pathlib import Path
import struct
import sys
import traceback

sys.dont_write_bytecode = True
root = Path(os.environ["ROOT"])
sys.path.insert(0,str(root))
from dolphin import event, controller, memory
from benchmarks.guest import inputs
from rl0.environment import _write, _REST, _SWING
from rl2.state import phase, sample
from mayhem.motion import burst

index = int(os.environ["MM3_ID"])
tile = ctypes.CDLL(os.environ["MM3_TILE"])
tile.tile(index)
base = 0x92130000
words = range(base,base+0x30000,8)
pack = struct.Struct(">"+str(len(words))+"Q").pack
wave = ((),_SWING[:12],burst("sine",32,20,"+++",0,24),burst("pulse",32,20,"+++",0,24))[index]
rows, data = [], []
prior = served = None
stopped = False


def finish():
    markers = {}
    opening = [i for i,r in enumerate(rows) if r[1]==9]
    for offset,first in enumerate(data[opening[0]]):
        if first: continue
        seq = [data[i][offset] for i in opening]
        if len(set(seq))<2 or max(seq)>7: continue
        if sum(a!=b for a,b in zip(seq,seq[1:]))<2: continue
        markers[hex(base+offset)] = [d[offset] for d in data]
    path = Path(os.environ["MM3_OUT"])/f"probe{index}.json"
    path.write_text(json.dumps(dict(rows=rows,markers=markers)))
    print("RL0_COMPLETE",index,len(opening),len(markers),flush=True)


def tick():
    global served,prior,entered,stopped
    if stopped: return
    try:
        vi = event.vi_info()[0]
        if vi<3300:
            inputs(vi,vi-3300)
            return
        p = phase()
        if p!=prior:
            entered = vi
            if p==8: served = None
        if p!=prior or (p==10 and vi==entered+40):
            rows.append([vi,p,*sample()])
            data.append(pack(*map(memory.read_u64,words)))
        if p==12 or vi>=26000:
            stopped = True
            assert tile.is_tiled()==1 and p==12
            finish()
            os.kill(os.getpid(),2)
            return
        a,press = _REST,False
        if p==8:
            if vi==3300 or vi-(entered if served is None else served)>=210:
                served = vi
            press = served is not None and vi-served<6
        elif p!=9:
            press = (vi-entered)%45<5
        k = vi-served-27 if served is not None else -1
        if 0<=k<len(_SWING):
            a = _SWING[k]
        elif p==9 and wave:
            pos = (vi-entered)%45
            if pos<len(wave): a = wave[pos]
        _write(a)
        if press: controller.set_wiimote_buttons(0,{"A":True})
        prior = p
    except Exception:
        stopped = True
        print("FAIL",traceback.format_exc(),flush=True)
        os.kill(os.getpid(),2)


event.on_frameadvance(tick)
