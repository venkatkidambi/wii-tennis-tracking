"""Use the local replay. No emulator, network, screen capture or ground truth."""
import csv
import hashlib
from math import hypot, isfinite
from types import SimpleNamespace

from mayhem.court.replay import CLIPS, OUT, Court, Mapping, Scene, pixels
from mayhem.court.spatial import MISSING

# Exclude timing. This digest includes the original IDs, DIC outputs, line
# transform, source labels, abstentions and all three court coordinates.
path = OUT/"frames.csv"
rows = path.read_bytes().splitlines()
signature = hashlib.sha256(b"\n".join(r.rsplit(b",",1)[0] for r in rows)).hexdigest()
assert signature == "50aeddbdfa735fec939c165dd63150d9c24a3bfdc513c49bbd2f6850e84817d6"
with path.open() as f:
    for r in csv.DictReader(f):
        if r["dic"] in ("abstain","verified"):
            assert r["ball_source"]=="missing"
        for role in ("ball","front","back"):
            valid = r[role+"_source"]!="missing"
            for a in ("x","z"):
                assert valid==isfinite(float(r[role+"_"+a]))
            if valid:
                assert isfinite(float(r["s"]))
        if isfinite(float(r["s"])):
            m = Mapping(*(float(r[k]) for k in Mapping._fields))
            for x,z in ((-1,-1),(0,0),(1,1),(.75,.54)):
                p = m.ground(*m.pixel(x,z))
                assert hypot(p.x-x,p.z-z)<1e-12

scene,court = Scene(),Court()
for i,file in enumerate(sorted((CLIPS/"A1").glob("*.png"))[:29]):
    fid,ticks = map(int,file.stem.split("-"))
    rgb = pixels(file)
    scene(rgb,fid,ticks,i+1)
    frame = court(rgb,scene)
assert frame.ball.source=="shadow" and frame.front.source==frame.back.source=="feet"
# A discontinuity invalidates shadow history. The old result must not leak.
view = SimpleNamespace(fid=fid+2,ticks=ticks+2,vi=i+3,kind="measured",
                       u=scene.u,v=scene.v,d=scene.d,poses=scene.poses)
assert court(rgb,view).ball is MISSING
view.fid += 1
view.vi += 1
view.ticks += 1
assert court(rgb,view).ball.source=="shadow"
# The mapping is independent of ball coordinates. A missing DIC result
# cannot suppress otherwise visible players, or become a predicted ball.
view.kind = "abstain"
view.u,view.v,view.d = 0,0,3
other = Court()(rgb,view)
assert other.mapping==frame.mapping and other.ball is MISSING
assert (other.front,other.back)==(frame.front,frame.back)
blank = court(bytes(len(rgb)),view)
assert blank.mapping is None and all(x is MISSING for x in blank[-3:])
try:
    Court()(b"",view)
except ValueError:
    pass
else:
    raise AssertionError("short RGB buffer accepted")
print("Replay fingerprint, inverse projection, gaps, observation isolation and invalid frames passed.")
