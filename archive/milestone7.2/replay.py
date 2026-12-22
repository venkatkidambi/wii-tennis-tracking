"""One decode, four independent native processes. No projection or memory input."""
import csv
import hashlib
import os
from contextlib import ExitStack
from pathlib import Path
import subprocess as sp
import sys
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
M7=ROOT/"milestone7"
METHODS=("baseline","identity","reacquire","combined")


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def save(path,rows):
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,rows[0],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def track(clip,reps,exe):
    label=clip["point"]
    folder=M7/"clips"/label
    paths=sorted(folder.glob("*.png"))
    if (len(paths)!=int(clip["images"]) or paths[0].name!=clip["first"]
            or paths[-1].name!=clip["last"]):
        raise ValueError("Wrong clip")
    decode=["ffmpeg","-v","error","-nostdin","-threads","1","-pattern_type","glob",
            "-i",str(folder/"*.png"),"-threads","1","-pix_fmt","rgb24","-f","rawvideo","pipe:1"]
    rows,resources=[],[]
    with ExitStack() as stack:
        jobs={}
        for m in METHODS:
            temp=stack.enter_context(tempfile.TemporaryFile())
            cmd=[exe,m,clip["seed_x"],clip["seed_y"],str(reps)]
            jobs[m]=(stack.enter_context(sp.Popen(cmd,stdin=sp.PIPE,stdout=temp,stderr=sp.PIPE)),temp)
        buf=bytearray(640*456*3)
        crc=hashlib.sha256()
        with sp.Popen(decode,stdout=sp.PIPE,env=dict(os.environ,LC_ALL="C")) as source:
            for path in paths:
                if source.stdout.readinto(buf)!=len(buf):
                    raise ValueError(path)
                crc.update(buf)
                for p,_ in jobs.values():
                    p.stdin.write(buf)
            if source.stdout.read(1) or source.wait():
                raise ValueError("Unexpected decode length")
        answers={}
        for m,(p,temp) in jobs.items():
            p.stdin.close()
            msg=p.stderr.read().decode()
            if p.wait():
                raise RuntimeError(msg)
            n,rss,rgb,work=map(int,msg.split(","))
            resources.append(dict(point=label,method=m,frames=n,repeats=reps,rss_bytes=rss,
                                  buffer_bytes=rgb,work_bytes=work,rgb_sha256=crc.hexdigest()))
            temp.seek(0)
            answers[m]=list(csv.DictReader(temp.read().decode().splitlines()))
            if len(answers[m])!=len(paths) or n!=len(paths):
                raise ValueError("Tracker missing frames")
    for i,path in enumerate(paths):
        for m in METHODS:
            r=answers[m][i]
            if int(r["index"])!=i or (i and r["before"]!=answers[m][i-1]["after"]):
                raise ValueError("Missing or discontinuous update")
            rows.append(dict(point=label,method=m,frame_id=int(path.stem.split("-")[0]),png=path.name,**r))
    print(label,len(paths),"images",flush=True)
    return rows,resources


if __name__=="__main__":
    reps=int(sys.argv[1]) if len(sys.argv)>1 else 11
    out=Path(sys.argv[2]) if len(sys.argv)>2 else HERE/"results"
    exe=Path(sys.argv[3]) if len(sys.argv)>3 else ROOT/"build/m72/tracker"
    out.mkdir(parents=True,exist_ok=True)
    tracks,resources=[],[]
    for manifest in sorted(M7.glob("plan-*.csv")):
        for clip in read(manifest):
            rows,stats=track(clip,reps,exe)
            tracks.extend(rows)
            resources.extend(stats)
    old=[r for r in read(M7/"results/tracks.csv") if r["method"]=="verified"]
    current=[r for r in tracks if r["method"]=="baseline"]
    keys="point index frame_id png dic_status confidence source u v".split()
    for a,b in zip(old,current,strict=True):
        if any(a[k]!=str(b[k]) for k in keys):
            raise ValueError(f"Baseline changed {a} {b}")
    print(len(current),"baseline rows matched M7")
    save(out/"tracks.csv",tracks)
    save(out/"resources.csv",resources)
    with (out/"tracks.sha256").open("w") as f:
        for name in ("tracks.csv","resources.csv"):
            print(hashlib.sha256((out/name).read_bytes()).hexdigest(),name,sep="  ",file=f)
