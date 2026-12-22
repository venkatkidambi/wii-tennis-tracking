"""Feed identical unmarked RGB to the standalone M4 and M6 executables."""
from contextlib import ExitStack
import csv
import hashlib
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
FOLDERS={k:ROOT/f"milestone3/rally-{k}/frames" for k in "abc"}
FOLDERS.update(d=ROOT/"milestone2/sequence/frames",e=HERE/"rally-e/frames")
SEED=["344","370"]


def save(path,rows):
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,rows[0],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def replay(k,reps,exe):
    folder=FOLDERS[k]
    files=sorted(folder.glob("*.png"))
    paths=files[25:]
    if [int(p.stem.split("-")[0]) for p in paths]!=list(range(3259,3414)):
        raise ValueError("Wrong input sequence")
    dec=["ffmpeg","-v","error","-nostdin","-threads","1","-pattern_type","glob",
         "-i",str(folder/"*.png"),"-vf","trim=start_frame=25","-threads","1",
         "-pix_fmt","rgb24","-f","rawvideo","pipe:1"]
    args=[[ROOT/"build/m4/dic","scale",*SEED,reps],[exe,*SEED,reps]]
    with ExitStack() as stack:
        handles=[stack.enter_context(tempfile.TemporaryFile()) for _ in args]
        procs=[stack.enter_context(sp.Popen(cmd,stdin=sp.PIPE,stdout=out,stderr=sp.PIPE))
               for cmd,out in zip(args,handles)]
        buf=bytearray(640*456*3)
        sha=hashlib.sha256()
        with sp.Popen(dec,stdout=sp.PIPE,env=dict(os.environ,LC_ALL="C")) as src:
            for p in paths:
                if src.stdout.readinto(buf)!=len(buf):
                    raise ValueError(f"Incomplete RGB at {p}")
                sha.update(buf)
                for proc in procs:
                    proc.stdin.write(buf)
            if src.stdout.read(1) or src.wait():
                raise ValueError("Decode failed")
        runs,resources=[],[]
        for method,p,f in zip(("dic","recovery"),procs,handles):
            p.stdin.close()
            err=p.stderr.read().decode()
            if p.wait():
                raise RuntimeError(err)
            n,rss,image,state=map(int,err.split(","))
            if n!=len(paths):
                raise ValueError("Incomplete run")
            resources.append(dict(rally=k,method=method,frames=n,repeats=reps,peak_rss_bytes=rss,
                                  image_bytes=image,state_bytes=state,rgb_sha256=sha.hexdigest()))
            f.seek(0)
            runs.append(list(csv.DictReader(f.read().decode().splitlines())))
    rows=[]
    for i,(b,r,path) in enumerate(zip(*runs,paths,strict=True)):
        if int(b["index"])!=i or int(r["index"])!=i or any(
                b[key]!=r["dic_"+key] for key in ("status","u","v")):
            raise ValueError(f"M4 state changed at {k}/{i}")
        if (r["fallback"]=="off")!=bool(b["u"]) or (b["u"] and
                (r["u"],r["v"])!=(b["u"],b["v"])):
            raise ValueError("Fallback ran on an accepted DIC observation")
        rows.append(dict(rally=k,frame_id=i+3259,png=path.name,**r,confidence=b["confidence"],
                         scale=b["scale"],standalone_us=b["us"]))
    print(k,len(rows),"DIC rejects",sum(not r["dic_u"] for r in rows),
          "color outputs",sum(r["fallback"]=="color" for r in rows))
    return rows,resources


if __name__=="__main__":
    reps=sys.argv[1] if len(sys.argv)>1 else "15"
    keys=sys.argv[2] if len(sys.argv)>2 else "abcde"
    out=Path(sys.argv[3]) if len(sys.argv)>3 else HERE/"results"
    exe=Path(sys.argv[4]) if len(sys.argv)>4 else ROOT/"build/m6/recovery"
    out.mkdir(parents=True,exist_ok=True)
    tracks,resources=[],[]
    for k in keys:
        rows,stats=replay(k,reps,exe)
        tracks.extend(rows)
        resources.extend(stats)
    save(out/"tracks.csv",tracks)
    save(out/"resources.csv",resources)
    with (out/"tracks.sha256").open("w") as f:
        for name in ("tracks.csv","resources.csv"):
            print(hashlib.sha256((out/name).read_bytes()).hexdigest(),name,sep="  ",file=f)
