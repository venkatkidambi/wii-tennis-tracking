"""No Dolphin, UI events, sleep, game telemetry or third-party packages."""
from math import isclose, pi, sqrt
from types import SimpleNamespace
from mayhem.bf.native_motion import ARMS, CENTER, SETTINGS, CHORD, policy
from mayhem.bf.native_run import plan
from mayhem.bf.direction import Direction

assert SETTINGS==(1.,40.,40.,pi/2)
assert len(plan())==54 and all(set(j["arms"])==set(ARMS) for j in plan().values())
held = set()
for n,(key,command) in enumerate(zip("wasddsaw",CHORD)):
    (held.add if n<4 else held.remove)(key)
    x = int("d" in held)-int("a" in held)
    y = int("w" in held)-int("s" in held)
    scale = max(1,sqrt(x*x+y*y))
    assert command==(x/scale,y/scale,0.,*SETTINGS)
assert len(CHORD)==18 and all(c==CENTER for c in CHORD[7:])


def scene(vi,role):
    distances = [SimpleNamespace(proximity=1 if i==role else 8,closing=100) for i in range(2)]
    return SimpleNamespace(q=[1.]*12,vi=vi,ticks=vi*12_162_150,growth=.2,relative=distances)


for arm in ARMS:
    p,base = policy(arm),Direction(("-++",0))
    for vi in range(154):
        role = None if vi in (0,120,121,140) else vi%2
        view = scene(vi,role)
        a,r,idx = candidate = p.step(view)
        control = base.step(view)
        assert r==control[1]==role
        if arm=="rapid":
            assert candidate==control
        elif role is None:
            assert a==CENTER and idx is None
        else:
            elapsed = vi-max(i for i in (0,121,140) if i<vi)-1
            assert a[2]==0 and a[3:]==SETTINGS and a[0]**2+a[1]**2<=1.000001
            if arm=="wasd":
                assert a[:2]==((0,1),(-1,0),(0,-1),(1,0))[elapsed%4]
            elif arm=="diagonal":
                assert isclose(a[0],(-1)**elapsed/sqrt(2)) and a[0]==a[1]
            else:
                t = (elapsed+(0.5 if arm=="chord_half" else 0))*12_162_150
                assert idx==int(t/7_290_000)%18 and a==CHORD[idx]
    try:
        p.step(scene(155,0))
    except ValueError:
        pass
    else:
        raise AssertionError("accepted skipped field")
print("All five cases passed. Checked exact gate, target, timing, release, restart and continuity.")
