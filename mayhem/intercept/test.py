"""Pure image-control regression tests. No Dolphin session or label file."""
from collections import deque
from math import isclose
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/"build"/d) for d in ("court","rl1","mm2")]
from mayhem.intercept.aim import Aim, closest
from mayhem.intercept.scene import intercept,fit
from mayhem.intercept.motion import DIRECTIONS, SHAPES, LENGTHS, waveform
from mayhem.intercept.predict import controller
from mayhem.motion import REST, report

for signs in DIRECTIONS:
    for n in LENGTHS:
        for shape in SHAPES:
            wave = waveform(signs,shape,n)
            assert len(wave)==n and all(report(a)[1]==0 and a[2]==REST[2] for a in wave)
            assert max(abs(a[0]) for a in wave)==32
            assert all((a[0]*wave[0][0]<0)==(shape=="alternate" and i%2==1)
                       for i,a in enumerate(wave))
ball = [(i,.3-.02*i,.02*i) for i in range(6)]
player = [(i,0,.2) for i in range(6)]
p = intercept(fit(ball,5),fit(player,5))
assert p.eta==5 and p.offset==.1 and p.age==0
assert fit(ball,9) is None and fit(ball[:2],2) is None
assert closest(deque([(6,-30),(6,-25),(6,-20),(6,-15)]),20)==Aim("uv",3,.3,0)

config = dict(fixed="-+",shape="alternate",length=4,lead=6,left="++",right="-+")


def scene(vi,role=0,aim=None):
    relative = [SimpleNamespace(closing=100,proximity=1 if role==j else 10) for j in (0,1)]
    return SimpleNamespace(vi=vi,growth=.1,relative=relative,q=[1.]*12,forecasts=(aim,aim))


c = controller(config,"adaptive")
left = Aim("xz",9,-.12,0)
for i in range(12):
    a,r,index = c.step(scene(i,0,left))
    if 2<=i<=5:
        assert index==i-2 and a==waveform("++","alternate",4)[index] and r==0
    else:
        assert a==REST and r is None
assert c.step(scene(12,None))[0]==REST and c.step(scene(13))[0]==REST
assert c.step(scene(14,1))[1:]==(1,0)
assert c.step(scene(15,None))[0]==REST
for i in range(16,75):
    assert c.step(scene(i,None))[0]==REST
assert c.step(scene(75,1,Aim("uv",3,.1,0)))[1:]==(1,0)
try:
    c.step(scene(77))
except ValueError:
    pass
else:
    raise AssertionError("accepted a stale VI")
for blocked in (Aim("away",None,.2,0), Aim("xz",38,.1,0), Aim("xz",8,-.7,0)):
    c = controller(config,"adaptive")
    for i in range(4):
        assert c.step(scene(i,0,blocked))[0]==REST
    assert c.step(scene(4))[0]==waveform("-+","alternate",4)[0]
print("Waveforms, kinematics, mirrored timing, abort, pass-through, reset and fallback passed.")
