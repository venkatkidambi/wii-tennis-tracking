"""Headless checks for the shared remote, causal motion and reset behavior."""
import sys
from math import isnan
from pathlib import Path
from types import SimpleNamespace

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root/"build/mm2"),str(root/"build/rl1")]
from mayhem.mm2.control import Config, Control, REST, burst
from mayhem.mm2.scene import Scene, Pose, Relative
from mayhem.miis.replay import pixels

scene = Scene()
blank = bytes(640*456*3)
for i in range(12):
    scene(blank,i+1,12162150*(i+1),i+1)
    assert scene.kind=="abstain" and all(p.source=="missing" for p in scene.poses)
    assert all(isnan(r.closing) for r in scene.relative)

# A single plausible image must never seed an episode.
first = pixels(sorted((root/"archive/milestone7/clips/A1").glob("*.png"))[0])
scene(first,13,13*12162150,13)
assert scene.poses[0].source=="missing"

# Constant closing speed and gap handling on the emulated clock.
scene.kind,scene.d = "measured",10
scene.poses = [Pose("both",100,100,1,20,100,90,100,110)]*2
for i in range(4):
    scene.ticks, scene.u, scene.v = 12150000*i, 220-i*2, 100
    r = scene.measure(0)
    if i<3:
        assert isnan(r.closing)
assert r.closing==120 and r.proximity==114/20 and r.dx==-114 and r.height_ratio==2
for scene.kind in ("abstain","verified","reinit"):
    assert isnan(scene.measure(0).closing)

p = SimpleNamespace(source="both")
r = Relative(20,0,20,1,120,2)
far = r._replace(proximity=9)
s = SimpleNamespace(kind="measured",q=(1,)*12,relative=(r,far),poses=(p,p),growth=.15)
cfg = Config()
ctrl = Control(cfg,())
wave = burst(cfg.shape,32,20,"+++",0,cfg.duration)
for s.vi in range(cfg.cooldown):
    a, start = ctrl.step(s)
    assert start==(0 if s.vi==0 else None)
    assert a==(wave[s.vi] if s.vi<len(wave) else REST)
s.vi += 1
s.relative = far,r
assert ctrl.step(s)[1]==1
s.vi += 1
s.kind = "abstain"
assert ctrl.step(s)==(REST,None) and ctrl.aborts==1
try:
    ctrl.step(s)
    raise AssertionError("duplicate frame went through")
except ValueError:
    pass
s.kind = "measured"
s.growth = -.4
assert Control(cfg,()).step(s)==(REST,None)
s.growth = .12
p.source = "missing"
s.relative = far,r._replace(closing=float("nan"))
assert Control(cfg,()).step(s)==(REST,None)
print("MM-2 stream, kinematics, waveform, cooldown, repeated burst and abstention checks passed")
