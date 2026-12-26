"""Replay only archived pixels and frame identifiers. No labels or emulator APIs."""
import csv
from pathlib import Path
import sys
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/"build"/k) for k in ("rl1", "mm2", "court")]
from mayhem.court.spatial import Court, Mapping
from mayhem.miis.replay import pixels
from mayhem.mm2.scene import Scene

OUT = ROOT/"build/court"
CLIPS = ROOT/"archive/milestone7/clips"


def run(groups):
    with (OUT/"frames.csv").open("w") as out:
        writer = csv.writer(out,lineterminator="\n")
        writer.writerow(["clip","index","fid","ticks","vi","dic","u","v","d",*Mapping._fields,
                         *(name+"_"+key for name in ("ball","front","back") for key in ("source","x","z")),"us"])
        for folder in sorted(CLIPS.glob("??")):
            if folder.name[0] not in groups:
                continue
            scene, court = Scene(), Court()
            for i,path in enumerate(sorted(folder.glob("*.png"))):
                fid,ticks = map(int,path.stem.split("-"))
                rgb = pixels(path)
                scene(rgb,fid,ticks,i+1)
                start = perf_counter_ns()
                frame = court(rgb, scene)
                us = (perf_counter_ns()-start)/1000
                assert (frame.fid,frame.ticks,frame.vi)==(fid,ticks,i+1)
                writer.writerow([folder.name,i,fid,ticks,i+1,scene.kind,scene.u,scene.v,scene.d,
                                 *(frame.mapping or (float("nan"),)*6),
                                 *frame.ball,*frame.front,*frame.back,us])
    print(OUT/"frames.csv")


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv)>1 else "ABCD")
