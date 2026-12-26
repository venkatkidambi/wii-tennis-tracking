"""Offline regression tests for the frozen grid. No emulator required."""
from math import nan
from types import SimpleNamespace

from mayhem.bf.direction import Direction, GRID, SIGNS
from mayhem.bf.rapid import Rapid
from mayhem.bf.scatter import PULSES
from mayhem.motion import REST, report


def scene(vi,role):
    rel = [SimpleNamespace(proximity=2 if i==role else nan,closing=90) for i in range(2)]
    return SimpleNamespace(vi=vi,relative=rel,q=[1.]*12,growth=.2)


assert len(set(GRID))==24 and PULSES[0]==Rapid().wave
for entry in GRID:
    signs,delay = entry
    baseline,trial = Rapid(),Direction(entry)
    age = 0
    for vi,role in enumerate(([0,1,0,1,None,0,None,1,None]*2+[1]*15+[None]*62+[0]*14)):
        view = scene(vi,role)
        base = baseline.step(view)
        result = trial.step(view)
        if entry==GRID[0]:
            assert result==base
        if role is None:
            age = 0
        if role is None or age<delay:
            assert result==(REST,None,None)
        else:
            a,r,s = result
            assert r==role and a==PULSES[SIGNS.index(signs)][(age-delay)%2]
            assert s==int(a[0]<0) and not report(a)[1]
            assert all(abs(abs(x-y)-32)<1e-9 for x,y in zip(a,REST))
        if role is not None:
            age += 1
    try:
        trial.step(scene(vi+2,0))
    except ValueError:
        pass
    else:
        raise AssertionError("accepted discontinuous scene")
test = Direction(GRID[0],GRID[1],GRID[2])
for vi in range(126):
    role = {0:0,1:1,62:1,125:0}.get(vi)
    a = test.step(scene(vi,role))[0]
    assert a=={0:PULSES[2][0],1:PULSES[2][1],62:PULSES[1][0],125:PULSES[0][0]}.get(vi,REST)
print("24 directions/onsets, rapid equality, continuity, bounds, release, cancellation and routing passed")
