"""Headless checks of the native stream, motion guards and score decoder."""
from math import nan, isnan
from types import SimpleNamespace
from mayhem.mm3.replay import View, ROOT, pixels
from mayhem.mm3.vision import Motion, mm3_hands
from mayhem.mm3.outcomes import validate
from mayhem.mm2.scene import Scene


def kinematics():
    pose = SimpleNamespace(source="both",height=20)
    s = SimpleNamespace(u=51,v=50,kind="measured")
    def sample(i,x,center=50):
        s.vi,s.ticks = i,i*12150000
        return motion.measure(s,pose,(center,50),(x,50,1,1,1,0))
    for kind in ("measured","verified","abstain"):
        motion = Motion()
        s.kind = kind
        assert isnan(sample(0,50).speed) and isnan(sample(1,56,51).speed)
        v = sample(2,62,52)
        assert v.speed==15 and v.excursion==.5 and v.swing and v.near==(kind=="measured")
        assert not sample(3,68,53).swing
        assert isnan(sample(4,nan).speed)
        assert isnan(sample(5,60).speed) and isnan(sample(6,60).speed)
        assert sample(7,60).speed==0
        pose.source = "reacquired"
        assert isnan(sample(8,65).speed)
        pose.source = "both"


def stream():
    blank = bytes(640*456*3)
    grips = mm3_hands.create()
    args = (10,10,20,620,420,43)
    assert all(isnan(v[0]) for v in grips(blank,1,*args))
    for image,i in ((blank,1),(blank,3),(b"",2)):
        try:
            grips(image,i,*args)
        except ValueError:
            continue
        raise AssertionError("bad hand input accepted")
    # Compare all MM-2 observations on the same ordered RGB stream.
    baseline,current = Scene(),View()
    for i,path in enumerate(sorted((ROOT/"archive/milestone7/clips/A1").glob("*.png"))):
        fid,ticks = map(int,path.stem.split("-"))
        args = pixels(path),fid,ticks,i+1
        def observe(view):
            state = view(*args)
            return repr((state,view.poses,view.relative,view.growth))
        assert observe(baseline)==observe(current)
    assert i>60


def deuce():
    log = []
    for game in range(2):
        before = [0,0,game]
        for side in (0,1,0,1,0,1,0,1,1,0,0,0):
            after = before.copy()
            after[side] += 1
            if after[:2]==[4,4]:
                after[:2] = [3,3]
            if after[:2]==[5,3]:
                after[2] += 1
            log.append(dict(before=before,after=after,won=1-side,winner=side,last_near=1-side,bounces=2))
            before = after
    assert validate(log,[1,1])==0
    log[-1]["bounces"] = 1
    assert validate(log,[1,1])==1
    log[-1]["winner"] = 1
    try:
        validate(log,[1,1])
    except AssertionError:
        return
    raise AssertionError("inconsistent winner accepted")


if __name__=="__main__":
    kinematics()
    stream()
    deuce()
    print("MM-3 stream, MM-2 equivalence, motion, abstention, deuce and score checks passed")
