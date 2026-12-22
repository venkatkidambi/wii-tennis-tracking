"""Offline M2 timing checks and M3 camera projection after image-only replay."""
import csv
import hashlib
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
OUT=HERE/"results"
sys.path[:0]=[str(HERE.parent/"milestone2"),str(HERE.parent/"milestone3")]
from check import decode
from project import project,table


def save(path,rows,columns=None):
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,columns if columns is not None else rows[0],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def frozen():
    for line in (OUT/"tracks.sha256").read_text().splitlines():
        sha,name=line.split()
        if hashlib.sha256((OUT/name).read_bytes()).hexdigest()!=sha:
            raise ValueError("Run replay before evaluation")


def extract(clip,resources):
    point=clip["point"]
    root=HERE/"telemetry"/clip["run"]
    samples={int(r["offset"]):r for r in table(root/"samples.csv")}
    matrices={int(r["vi"]):r for r in table(root/"camera.csv")}
    draws={Path(r["png"]).name:r for r in table(root/"draws.csv") if r["png"]}
    rows=[]
    sha=hashlib.sha256()
    for i,path in enumerate(sorted((HERE/"clips"/point).glob("*.png"))):
        d=draws[path.name]
        src,rx,tick=[int(d[k]) for k in ("source","delivery","xfb_ticks")]
        if (rx-src!=1 or d["same_rgb"]!="0" or [k for k in range(rx-7,rx+1)
                if k in samples and 0<=int(samples[k]["cpu_ticks"])-tick<10000]!=[src]):
            raise ValueError("Ambiguous presentation timing")
        sample=samples[src-2]
        vi=int(sample["vi"])
        fid=int(d["frame_id"])
        if (path.stem!=f"{fid:06d}-{tick}" or int(samples[rx]["vi"])!=vi+3
                or int(samples[src]["vi"])!=vi+2 or (i and
                (rows[-1]["frame_id"]+1!=fid or rows[-1]["xyz_vi"]+1!=vi))):
            raise ValueError("Broken synchronization")
        sha.update(decode(path,d))
        c=matrices[vi]
        v=tuple(float(c[f"v{j}"]) for j in range(12))
        p=tuple(float(c[f"p{j}"]) for j in range(16))
        vp=tuple(float(c[j]) for j in "left top width height near far".split())
        if (c["same"]!="1" or vp!=(0,0,640,456,0,1) or p[14:]!=(-1,0)
                or any(p[j] for j in (1,3,4,7,8,9,12,13))):
            raise ValueError(f"Invalid camera on {point}/{fid}")
        x,y,z=(float(sample[k]) for k in "xyz")
        u,w,inside=project((v,p,vp),(x,y,z))
        # A returned toss is held briefly. These non-rendered intervals were
        # also checked visually on the original B3 and B4 images.
        held=i>0 and all(rows[-1][k]==float(sample[k]) for k in "xyz")
        phase="seed" if not i else "held" if held else "target" if inside else "outside"
        rows.append(dict(point=point,index=i,png=path.name,frame_id=fid,xfb_ticks=tick,
                         xyz_vi=vi,offset=rx-int(clip["offset"]),x=x,y=y,z=z,ref_u=u,ref_v=w,
                         phase=phase,event="",window=""))
    if any(r["rgb_sha256"]!=sha.hexdigest() for r in resources if r["point"]==point):
        raise ValueError("Scored RGB differs from replay")
    if not (len(rows)==int(clip["images"]) and 5<rows[0]["y"]<8 and rows[0]["z"]==123):
        raise ValueError(f"Release mismatch {point} {rows[0]}")
    return rows


def describe(rows,clip):
    cue=int(clip["cue"]) if clip["cue"] else 9999
    z=[r["z"] for r in rows]
    y=[r["y"] for r in rows]
    serve=next(i for i in range(1,len(rows)) if z[i]-z[i-1]<-1)
    rows[serve]["event"]="serve"
    returns=volleys=bounces=walls=crossings=0
    last=serve
    for i in range(serve+1,len(rows)-1):
        if rows[i]["offset"]>cue:
            break
        if z[i]*z[i-1]<0:
            crossings+=1
        if (z[i+1]-z[i])*(z[i]-z[i-1])<0:
            if abs(z[i])>=190:
                rows[i]["event"]="wall"
                walls+=1
            else:
                volley=all(r["event"]!="bounce" for r in rows[last+1:i])
                rows[i]["event"]="volley" if volley else "return"
                returns+=1
                volleys+=int(volley)
                last=i
        elif y[i-1]>y[i]<y[i+1] and y[i]<4:
            rows[i]["event"]="bounce"
            bounces+=1
    for i,r in enumerate(rows):
        if r["event"]:
            for q in rows[max(0,i-2):i+3]:
                q["window"]=r["event"]
        r["side"]="right" if rows[0]["x"]>0 else "left"
        r["stage"]="result" if r["offset"]>=cue else "toss" if i<serve else "flight"
    extended=returns>=3 and crossings>=3
    for r in rows:
        r["extended"]=int(extended)
    return dict(point=clip["point"],side=rows[0]["side"],images=len(rows),
                scored=sum(r["phase"]=="target" for r in rows),held=sum(r["phase"]=="held" for r in rows),
                outside=sum(r["phase"]=="outside" for r in rows),serve_index=serve,
                serve_dz=round(z[serve+1]-z[serve],2),contacts=1+returns,volleys=volleys,
                net_crossings=crossings,bounces=bounces,walls=walls,extended=int(extended))


if __name__=="__main__":
    frozen()
    resources=table(OUT/"resources.csv")
    all_rows,points=[],[]
    for manifest in sorted(HERE.glob("plan-*.csv")):
        for clip in table(manifest):
            rows=extract(clip,resources)
            points.append(describe(rows,clip))
            all_rows.extend(rows)
    save(OUT/"labels.csv",all_rows)
    save(OUT/"points.csv",points)
    print("Validated",len(all_rows),"RGB frames")
    for field in ("scored","held","outside","contacts","volleys","bounces","walls","extended"):
        print(field,sum(p[field] for p in points))
