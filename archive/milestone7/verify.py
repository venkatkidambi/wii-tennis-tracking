"""Regression against the two previous native CLIs on every retained PNG."""
import csv
from contextlib import ExitStack
from pathlib import Path
import subprocess as sp
import tempfile

HERE=Path(__file__).resolve().parent
BIN=HERE.parent/"build"

if __name__=="__main__":
    with (HERE/"results/tracks.csv").open() as f:
        tracks=list(csv.DictReader(f))
    for folder in sorted((HERE/"clips").iterdir()):
        if not folder.is_dir():
            continue
        expected={k:[r for r in tracks if r["method"]==k and r["point"]==folder.name]
                  for k in ("dic","blend")}
        seed=expected["dic"][0]
        args=[seed["u"],seed["v"],"1"]
        with ExitStack() as ctx:
            jobs={}
            for key,cmd in [("dic",[BIN/"m4/dic","scale"]),("blend",[BIN/"m6/recovery"])]:
                out=ctx.enter_context(tempfile.TemporaryFile())
                p=ctx.enter_context(sp.Popen(cmd+args,stdin=sp.PIPE,stdout=out,stderr=sp.PIPE))
                jobs[key]=p,out
            with sp.Popen(["ffmpeg","-v","error","-nostdin","-threads","1","-pattern_type","glob",
                           "-i",str(folder/"*.png"),"-threads","1","-pix_fmt","rgb24","-f",
                           "rawvideo","pipe:1"],stdout=sp.PIPE) as dec:
                image=bytearray(640*456*3)
                while n:=dec.stdout.readinto(image):
                    assert n==len(image)
                    for p,_ in jobs.values():
                        p.stdin.write(image)
                assert dec.wait()==0
            for key,(p,out) in jobs.items():
                p.stdin.close()
                assert p.wait()==0
                out.seek(0)
                for r,s in zip(csv.DictReader(out.read().decode().splitlines()),expected[key],strict=True):
                    assert all(r[v]==s[v] for v in ("index","u","v")), (folder.name,r,s)
                    assert r.get("status",r.get("dic_status"))==s["dic_status"]
                    if key=="blend":
                        assert r["fallback"]==s["gate"]
        print(folder.name,len(expected["dic"]),"matched",flush=True)
