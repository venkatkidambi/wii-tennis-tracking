"""Small offline invariants. No Dolphin or emulator-derived observations."""
from math import nan
from types import SimpleNamespace
from mayhem.bf.policy import Cycle
from mayhem.bf.rapid import Rapid
from mayhem.bf.serve import Apex
from mayhem.bf.wild import Wild
from mayhem.bf.scatter import Scatter, PULSES
from mayhem.bf.rally import Rally, QUIET
from mayhem.bf.motion import directions,REST
from mayhem.motion import report

assert [report(a)[0] for a in directions(38,38)]==[
    (512,914,1016),(915,108,616),(512,914,212),(109,108,616)]
assert not any(report(a)[1] for a in directions(38,38))
assert report(directions(48,48)[0])[1]==1


def scene(vi,front=nan,back=nan,closing=80,dy=.1,growth=.1,valid=1):
    q = [0.]*12
    q[4],q[11] = dy,valid
    return SimpleNamespace(vi=vi,q=q,growth=growth,relative=[
        SimpleNamespace(proximity=d,closing=closing) for d in (front,back)])


cycle = Cycle()
for i in range(12):
    role = i%2
    s = scene(i,front=3.5) if role==0 else scene(i,back=3.0)
    assert cycle.step(s)==(directions(38,38)[i%4],role,i%4)
for s in (scene(12,4.51,3.41),scene(13,1,1,closing=69),scene(14,1,dy=-.1),
          scene(15,1,growth=.04),scene(16),scene(17,1,valid=0)):
    assert cycle.step(s)==(REST,None,None)
assert cycle.step(scene(18,4.5,1))[1:]==(1,0)
assert cycle.step(scene(19))==(REST,None,None)
assert cycle.step(scene(20,2))[2]==1
try:
    cycle.step(scene(22,2))
except ValueError:
    pass
else:
    raise AssertionError("accepted a skipped observation")
print("Cardinal ADC, axis order, both roles, neutral, abstention, continuity and active cadence passed")

for hz in (15,20,30):
    rapid = Rapid(32,hz)
    for i in range(60):
        s = scene(i,front=3.5) if i%2==0 else scene(i,back=3.0)
        accel,role,negative = rapid.step(s)
        assert role==i%2 and negative==int((i*hz)%60>=30)
        value = -32 if negative else 32
        assert accel==(value,value,REST[2]+value) and not report(accel)[1]
    assert rapid.step(scene(60,1))[0]!=REST
    for s in (scene(61,4.51,3.41),scene(62,1,closing=69),scene(63,1,dy=-.1),
              scene(64,1,growth=.04),scene(65),scene(66,1,valid=0)):
        assert rapid.step(s)==(REST,None,None)
    assert rapid.step(scene(67,back=2))==(rapid.wave[0],1,0)
    try:
        rapid.step(scene(69,1))
    except ValueError:
        pass
    else:
        raise AssertionError("rapid pulse accepted a skipped observation")
print("Rapid reversal, both roles, immediate neutral, restart and continuity passed")


def rise(vi,apex,kind="measured",valid=1,drift=0):
    s = scene(vi,dy=(vi-apex)*.2*60/456,valid=valid)
    s.kind = kind
    s.q[3],s.q[7] = drift,.2*60**2/456
    return s


for peak in (35,41,56):
    trigger = Apex()
    assert [i for i in range(65) if trigger.step(rise(i,peak))]==[peak-11]
for bad in (rise(29,40,"verified"),rise(29,40,"abstain"),rise(29,40,valid=0),
            rise(29,40,drift=1),rise(29,28),rise(29,45),None):
    trigger = Apex()
    assert not trigger.step(rise(27,40)) and not trigger.step(rise(28,40))
    if bad:assert not trigger.step(bad)
    assert not trigger.step(rise(30,40))
    assert not trigger.step(rise(31,40))
    assert not trigger.step(rise(32,40))
print("Visual apex shifts, one shot per toss, lost/uncertain samples, direction and late rejection passed")


def simulate(seed):
    controller = Wild(seed)
    samples = []
    for i in range(400):
        s = scene(i,front=2) if i%40<20 else scene(i,back=2)
        if i%20==19:
            s.q[11] = 0
        a,role,index = controller.step(s)
        if i%20==19 or role is None:
            assert (a,role,index)==(REST,None,None) and i%20 in (0,19)
        else:
            assert role==(i%40>=20) and index==int(a[0]<0)
            assert 2<=len(controller.wave)<=6 and not report(a)[1]
            assert all(abs(x-base)<=38.000001 for x,base in zip(a,REST))
        samples.append((a,role,index))
    try:
        controller.step(scene(401,front=2))
    except ValueError:
        pass
    else:
        raise AssertionError("wild accepted a skipped observation")
    return samples


samples = simulate(7)
assert simulate(7)==samples and simulate(8)!=samples
assert len({tuple(v>base for v,base in zip(a,REST)) for a,role,_ in samples if role is not None})==8
assert {samples[i][1] is None for i in range(0,400,20)}=={False,True}
print("Wild seed replay, all octants, bounds, onset jitter, gate loss and continuity passed")


def scatter_test(seed):
    reference,controller = Rapid(),Scatter(seed)
    starts = []
    previous = None
    for i in range(2400):
        s = scene(i,front=2) if i%2 else scene(i,back=2)
        if i%19==18:
            s.q[11] = 0
        base,role,phase = reference.step(s)
        a,target,index = controller.step(s)
        assert role==target
        if role is None:
            assert a==base==REST and index is None
            previous = None
            continue
        assert index==int(a[0]<0) and not report(a)[1]
        for x,y,z in zip(a,base,REST):
            assert abs(x-z)==abs(y-z)==32
        if previous is None:
            assert phase==0
            starts.append(a)
        else:
            assert all(x-z==-(y-z) for x,y,z in zip(a,previous,REST))
        previous = a
    assert set(starts)=={wave[0] for wave in PULSES}
    return starts


assert scatter_test(7)==scatter_test(7)!=scatter_test(8)
print("Scatter preserves Rapid gate, role, strength and every reversal across all eight directions")


def rally_test(seed):
    ctrl,reference = Rally(seed),Rapid()
    vi = 0
    trace = []
    for n in range(1,21):
        for i in range(10+QUIET):
            # Brief gate loss, re-entry and transfer to the back Mii must
            # leave the count unchanged. Then allow a full quiet interval.
            if i<5 or i==6:
                s = scene(vi,front=2)
            elif 7<=i<10:
                s = scene(vi,back=2)
            else:
                s = scene(vi,valid=0)
            action,baseline = ctrl.step(s),reference.step(s)
            assert ctrl.approaches==n
            if n<=5 or baseline[1]!=0:
                assert action==baseline
            elif ctrl.mode=="wait":
                assert n>10 and i<(2 if n>=16 else 1) and action==(REST,None,None)
            else:
                assert ctrl.mode==("scatter" if n<=10 else "late")
                assert action[1]==0 and not report(action[0])[1]
                if i<5:
                    assert action[0]==ctrl.direction[(i-ctrl.delay)%2]
            if i==0:
                trace.append((ctrl.mode,ctrl.delay))
            vi += 1
    return trace


traces = [rally_test(seed) for seed in range(12)]
assert traces[0]==rally_test(0)
assert {delay for t in traces for _,delay in t[5:10]}=={0}
assert {delay for t in traces for _,delay in t[10:15]}=={0,1}
assert {delay for t in traces for _,delay in t[15:]}=={0,1,2}
for gap in (1,36,QUIET-1,QUIET):
    ctrl = Rally(1)
    assert ctrl.step(scene(0,front=2))[1]==0
    for i in range(1,gap+1):
        assert ctrl.step(scene(i))==(REST,None,None)
    assert ctrl.step(scene(gap+1,front=2))[1]==0
    assert ctrl.approaches==1+int(gap>=QUIET)
for seed in range(32):
    ctrl,reference = Rally(seed),Rapid()
    ctrl.approaches = 15
    front = scene(0,front=2)
    reference.step(front)
    action = ctrl.step(front)
    if ctrl.delay==2:
        assert action==(REST,None,None)
        back = scene(1,back=2)
        assert ctrl.step(back)==reference.step(back)
        break
else:
    raise AssertionError("missing pending delay for back-player handoff")
print("Rally transitions, counter reset, gate dropouts, timing bounds and back-player Rapid equivalence passed")
