"""Segment four points from the stored RGB files without reading the telemetry."""
import csv
from pathlib import Path
import subprocess
import sys
import zlib

HERE=Path(__file__).resolve().parent
HI=bytes(i>=200 for i in range(256))
LO=bytes(i<=80 for i in range(256))


def rgb(path):
    raw=zlib.decompress(path.read_bytes()[41:-16])
    if len(raw)!=1921*456 or any(raw[::1921]):
        raise ValueError("Unexpected PNG")
    return b"".join(raw[i+1:i+1921] for i in range(0,len(raw),1921))


def overlay(path):
    # The point-ending red glyphs persist for many frames. Check actual boundaries
    # visually as well. These pixels are never supplied as a signal to the tracker.
    d=rgb(path)
    return (int.from_bytes(d[::3].translate(HI)) & int.from_bytes(d[1::3].translate(LO))
            & int.from_bytes(d[2::3].translate(LO))).bit_count()>=75


def prepare(session,run,starts):
    files=sorted((run/"frames").glob("*.png"))
    if len(files)!=1945:
        raise ValueError(f"Unexpected callback count in {run}: {len(files)}")
    for n in range(4):
        point=f"{session}{n+1}"
        seq=files[5+485*n:5+485*(n+1)]
        cue=None
        for i in range(50,485,7):
            if overlay(seq[i]):
                cue=next(j for j in range(i-6,i+1) if overlay(seq[j]))
                break
        selected=seq[starts[n]:cue+6 if cue else None]
        path=HERE/"clips"/point
        path.mkdir(parents=True,exist_ok=False)
        subprocess.run(["cp","-c",*selected,path],check=True)
        # Both camera orientations show the guest serving with the same hand.
        # The query is the manual seed. Check the unmarked input before replay.
        print(point,selected[0].name,selected[-1].name,len(selected),cue,flush=True)
        yield [point,run.name,n*1100,selected[0].name,selected[-1].name,len(selected),cue,344,370]


if __name__=="__main__":
    if len(sys.argv)!=7:
        raise SystemExit("prepare.py SESSION CAPTURE_RUN START1 START2 START3 START4")
    label=sys.argv[1]
    with (HERE/f"plan-{label}.csv").open("x",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("point run offset first last images cue seed_x seed_y".split())
        w.writerows(prepare(label,Path(sys.argv[2]),list(map(int,sys.argv[3:]))))
