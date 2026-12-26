"""Run predeclared schedules in an embedded, tiled Dolphin guest. Numerical results only."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import socket
import struct
import sys

sys.dont_write_bytecode = True
root = Path(os.environ["ROOT"])
sys.path[:0] = [str(root),str(root/"build/rl1")]
from dolphin import memory
from rl0.environment import _REST, _SWING
from rl2.environment import SWING
from mayhem.game import Court
from mayhem.motion import burst, report

PLAYERS = (0x91c21880,0x91c3c600)
ADC = 0x80410702
windows = ctypes.CDLL(str(root/"build/rl4/tile.dylib"))
windows.tile(int(os.environ["RL4_ID"]))
sock = socket.socket(fileno=int(os.environ["RL4_FD"]))


def library(boot):
    if boot not in ("T1","T2","T3","T4"):
        raise ValueError(boot)
    path = root/"build/rl3/library"/boot
    m = json.loads((path/"manifest.json").read_text())
    assert m["split"]=="train" and m["boot"]==boot
    return path,m


def animations(base):
    # A player can have simultaneous motion entries, in varying slots.
    ids = []
    for slot in range(base+0x168,base+0x188,4):
        ptr = memory.read_u32(slot)
        if ptr:
            if (not 0x80000000<=ptr<0x81800000 or memory.read_u32(ptr)!=0x80396170
                    or memory.read_u32(ptr+8)!=slot):
                raise RuntimeError(f"unexpected animation object {ptr:x} in {slot:x}")
            ids.append(memory.read_u32(ptr+0x78))
    return sorted(ids)


async def trial(env,key,cmd):
    shape,delay,*args = cmd
    if shape=="pair":
        gap, = args
        assert 12<=gap<=96
        wave = _SWING[:12]+(_REST,)*(gap-12)+_SWING[:12]
    elif shape not in ("neutral","fixed"):
        wave = burst(shape,*args)
    first = await env.reset(key)
    game = env._game
    events = [[],[]]
    clips = [[],[]]
    contact = []
    bad = []
    peak = [0,0,0]
    h = hashlib.sha256()
    polls = clipped = rails = active = 0

    def observe(frame,issued,obs):
        nonlocal polls,clipped,rails,active
        t = game.elapsed
        assert frame.delivery_vi==first.delivery_vi+t
        q = game.ball
        vals = []
        for base,changes,history in zip(PLAYERS,events,clips):
            ids = animations(base)
            if not history or history[-1][1]!=ids:
                history.append((t,ids))
            ptr = memory.read_u32(base+0x16c)
            state = memory.read_u32(base+0x1b8)
            vals.extend((ptr,state))
            if not changes or changes[-1][1]!=ptr:
                changes.append((t,ptr,state))
        if game.judge.contact and len(contact)<3 and q.hitter==game.judge.contact and not q.bounces:
            if not contact or t==contact[-1][0]+1:
                contact.append((t,*q[3:]))
        if issued is not None:
            actual = tuple(memory.read_s16(ADC+i)+512 for i in (0,2,4))
            expected,n = report(issued[3])
            polls += 1
            if actual!=expected:
                bad.append((t,expected,actual))
            if issued[1]!="neutral":
                active += 1
                clipped += n
                for i,(x,limit) in enumerate(zip(actual,(1023,1022,1020))):
                    peak[i] = max(peak[i],abs(x-512))
                    rails += int(x==0 or x==limit)
            vals.extend(actual)
        else:
            vals.extend((0,0,0))
        h.update(struct.pack(">4I3H4I3f",*vals,game.phase,*q))

    observe(first,None,None)
    game.audit = observe
    if delay:
        await game.step(frames=delay)
    if game.active:
        if shape=="fixed":
            await env.step(SWING)
        elif shape!="neutral":
            await game.emit(wave)
    if game.active:
        await game.step(frames=game.remaining_limit)
    game.audit = None
    assert not game.active and game.reward in (-1,1) and polls==game.elapsed
    assert windows.is_tiled()==1 and game.judge.reason!="uncommanded"
    return dict(key=key,cmd=cmd,vi=first.delivery_vi,n=polls,issued=active,clipped=clipped,
                rails=rails,peak=peak,adc_errors=len(bad),examples=bad[:2],events=events,
                clips=clips,hit=game.judge.contact,flight=contact,reward=game.reward,reason=game.judge.reason,
                digest=h.hexdigest())


async def play(env):
    reader = sock.makefile("rb")
    sock.sendall(b"R")
    for line in reader:
        key,cmd = json.loads(line)
        game = env._game
        if game.library.name!=key[:2]:
            game.library,m = library(key[:2])
            game.cases = {c["key"]:c for c in m["cases"] if "state" in c}
            game.tosses = m["tosses"]
        row = await trial(env,key,cmd)
        sock.sendall(json.dumps(row,allow_nan=False,separators=(",",":")).encode()+b"\n")


Court(*library("T1")).run(play)
