"""Deterministic subpixel warps and failures, independent of the tennis data."""
import csv
import math
from pathlib import Path
import subprocess
import sys

bin_path = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/"build/m4/dic"


def field(*spots):
    # A smooth synthetic speckled disk on a uniform zero-chroma field.
    image = bytearray(bytes([210,198,198])*(640*456))
    for x, y, scale in spots:
        for j in range(int(y)-14,int(y)+15):
            for i in range(int(x)-14,int(x)+15):
                u, v = (i-x)/scale, (j-y)/scale
                brightness = ((0.75 + 0.18*math.cos(u)*math.sin(1.5*v)) /
                              (1+math.exp((u*u+0.8*v*v-30)/6)))
                k = 3*(j*640+i)
                image[k+1] = image[k+2] = min(image[k+1], 198-round(70*brightness))
    return image


def run(mode, frames):
    p = subprocess.run([bin_path,mode,"320","240","1"], input=b"".join(frames),
                       capture_output=True, check=True)
    return list(csv.DictReader(p.stdout.decode().splitlines()))


seed = field((320,240,1))
blank = field()
twins = field((312,240,1),(328,240,1))
for mode in ("translation","scale"):
    samples = [(320+1.36*t,240-0.69*t,1.0 if mode=="translation" else 1-.065*t) for t in range(6)]
    rows = run(mode,[field(p) for p in samples])
    for row,(x,y,s) in zip(rows[1:], samples[1:]):
        assert row["status"]=="ok", row
        assert math.hypot(x-float(row["u"]),y-float(row["v"]))<.15, row
        assert abs(s-float(row["scale"]))<.05, row
    rows = run(mode,[seed,blank,seed,twins,seed]+[blank]*8+[seed])
    assert rows[1]["status"]=="no_peak" and rows[2]["status"]=="recovered", rows[1:3]
    assert rows[3]["status"]=="ambiguous" and rows[4]["status"]=="recovered", rows[3:5]
    assert rows[-1]["status"]=="lost"
    for row in [rows[1], rows[3], *rows[5:]]:
        assert not row["u"] and not row["v"] and not row["scale"], row
    print(mode, "subpixel fit, temporary occlusion, competing peaks and terminal loss passed")
