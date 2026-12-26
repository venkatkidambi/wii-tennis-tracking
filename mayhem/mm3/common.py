"""Embedded experiment plumbing. The animation reader is used only by the logger."""
import csv
import ctypes
import gzip
import json
import os
from pathlib import Path
from dolphin import memory
from rl0.environment import _REST,_SWING
from mayhem.mm2.control import Config, Control
from mayhem.motion import burst

worker = int(os.environ["MM3_ID"])
out = Path(os.environ["MM3_OUT"])
rounds = int(os.environ["MM3_ROUNDS"])
root = Path(os.environ["ROOT"])
tile = ctypes.CDLL(os.environ["MM3_TILE"])
tile.tile(worker)
near = (0x91c21880,0x91c3c600)
gated = ("near_fixed","mm2","near_triangle","near_pulse")
direct = ("fixed","sine","triangle","pulse")
waves = {"neutral":(), "fixed":_SWING[:12]}
waves.update({name:burst(name,32,20,"+++",0,24) for name in direct[1:]})
duration = ("fixed24","sine12","triangle12","pulse12")
waves["fixed24"] = waves["fixed"]*2
waves.update({name+"12": waves[name][:12] for name in direct[1:]})


def policy(name):
    if name in gated:
        shape = {"near_pulse":"pulse","near_triangle":"triangle"}.get(name,"sine")
        return Control(Config(shape=shape),_SWING,"near_fixed" if name=="near_fixed" else "proximity")
    return None


def command(name,ctrl,view,age):
    if ctrl:
        return ctrl.step(view)
    wave = waves[name]
    return (wave[age],-1 if age==0 else None) if age<len(wave) else (_REST,None)


def library(boot):
    assert boot in ("T1","T2","T3","T4")
    folder = root/"build/rl3/library"/boot
    m = json.loads((folder/"manifest.json").read_text())
    assert m["boot"]==boot and m["split"]=="train"
    return folder,m


def animation(base):
    bits = 0
    for slot in range(base+0x168,base+0x188,4):
        ptr = memory.read_u32(slot)
        if not ptr:
            continue
        if not (0x80000000<=ptr<0x81800000 and memory.read_u32(ptr)==0x80396170
                and memory.read_u32(ptr+8)==slot):
            raise RuntimeError("unrecognized animation slot")
        code = memory.read_u32(ptr+0x78)
        if 8<=code<=12:
            bits |= 1<<code
    return int(bits&0x1800==0x1800)+2*int(bits&0x300==0x300)


class Log:
    def __init__(self):
        self.file = gzip.open(out/f"motions{worker}.csv.gz","xt",compresslevel=2)
        self.csv = csv.writer(self.file,lineterminator="\n")
        fields = "x y rho confidence reacquired dx dy speed excursion distance swing near anim".split()
        self.csv.writerow(["trial","point","vi","fid","trigger","hand_ns","scene_ns"]+
                          [role+k for role in "fb" for k in fields])
        self.trials = (out/f"trials{worker}.jsonl").open("x")
        self.index = 0

    def sample(self,view,point,trigger):
        row = [self.index,point,view.vi,view.fid,"" if trigger is None else trigger,
               view.hand_ns,view.ns+view.hand_ns]
        for hand,base in zip(view.hands,near):
            row.extend((round(hand.x,3),round(hand.y,3),round(hand.zncc,3),round(hand.confidence,3),
                        hand.reacquired,round(hand.dx,4),round(hand.dy,4),round(hand.speed,4),
                        round(hand.excursion,4),round(hand.distance,4),int(hand.swing),int(hand.near),
                        animation(base)))
        self.csv.writerow(row)

    def finish(self,**fields):
        assert tile.is_tiled()==1
        fields.update(trial=self.index,worker=worker)
        self.trials.write(json.dumps(fields,allow_nan=False,separators=(",",":"))+"\n")
        self.trials.flush()
        self.index += 1

    def close(self):
        self.file.close()
        self.trials.close()
