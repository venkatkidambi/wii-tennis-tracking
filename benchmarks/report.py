"""Post-run scoring only. Pass a new output directory followed by the run directories."""
import csv
import math
import shutil
from statistics import mean
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def table(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def save(path, rows):
    with path.open("w", newline="") as f:
        w=csv.DictWriter(f, rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def pct(values,p):
    a=sorted(values)
    i=(len(a)-1)*p
    return a[int(i)]+(i-int(i))*(a[math.ceil(i)]-a[int(i)])


def dist(a):
    return dict(n=len(a),mean=round(mean(a),5),median=round(pct(a,.5),5),
                p95=round(pct(a,.95),5),maximum=round(max(a),5))


def validate(folder, frames, out):
    from ground_truth.projection import project
    # Match only the M2 offset and M3 projection. Never interpolate labels through cuts.
    ref={int(r["vi"]):r for r in table(folder/"reference.csv")}
    rows=[]
    pre_cut=True
    for r in frames:
        vi=int(r["vi"])-2
        s=ref[vi]
        assert vi==int(r["delivery_vi"])-3
        m,p=(tuple(float(s[f"{key}{i}"]) for i in range(size)) for key,size in (("v",12),("p",16)))
        vp=tuple(float(s[k]) for k in "left top width height near far".split())
        valid=(s["valid"]=="1" and vp==(0,0,640,456,0,1) and p[14]==-1
               and all(math.isfinite(a) for a in m+p) and not any(p[i] for i in (1,3,4,7,8,9,12,13,15)))
        xyz=tuple(float(s[k]) for k in "xyz")
        if not valid:
            pre_cut=False
        u,v,inside=project((m,p,vp),xyz) if valid else (None,None,False)
        source=r["source"]
        tag=("seed" if source=="seed" else "invalid" if not valid else
             "outside" if not inside else "abstain" if source=="abstain" else "accepted")
        err=""
        if tag=="accepted":
            err=math.hypot(u-float(r["u"]),v-float(r["v"]))
            tag="correct" if err<=3 else "wrong"
        rows.append(dict(fid=r["fid"],xyz_vi=vi,before_cut=int(pre_cut),source=source,
                         x=xyz[0],y=xyz[1],z=xyz[2],ref_u=u,ref_v=v,
                         u=r["u"],v=r["v"],error_px=err,verdict=tag))
    save(out/"validation.csv",rows)
    stats=[]
    for label, group in [("before_first_invalid", [r for r in rows if r["before_cut"]]),("entire_window",rows)]:
        counts={key:sum(r["verdict"]==key for r in group)
                for key in ("seed","invalid","outside","abstain","correct","wrong")}
        errors=[r["error_px"] for r in group if r["error_px"]!=""]
        if errors:
            stats.append(dict(window=label,**counts,**dist(errors),rms=round(math.sqrt(mean(e*e for e in errors)),5)))
    if stats:
        save(out/"accuracy.csv",stats)


def check(frames):
    for i,r in enumerate(frames):
        assert int(r["delivery_vi"])==int(r["vi"])+1
        if i:
            prev=frames[i-1]
            assert int(r["ticks"])>int(prev["ticks"])
            for key in ("index","vi","fid"):
                assert int(r[key])>int(prev[key])
        empty=r["source"]=="abstain"
        assert all(math.isnan(float(r[k]))==empty for k in ("u","v","diameter"))
        assert (int(r["points"])==0)==empty
        assert 0<=int(r["points"])<=12
        assert float(r["origin"])<=float(r["callback"])<=float(r["returned"])
        if float(r["completed"]):
            assert float(r["callback"])<=float(r["completed"]) and int(r["queued"])
        if float(r["present"]):
            assert 0<float(r["completed"])<=float(r["present"])<=float(r["handler"])
    for key in ("completed","present"):
        seq=[float(r[key]) for r in frames if float(r[key])>0]
        assert all(a<=b for a,b in zip(seq, seq[1:]))


def latency(speed,frames):
    # All timestamps are seconds on the Mac's monotonic timebase.
    def diff(a,b):
        return [(float(r[b])-float(r[a]))*1000 for r in frames if float(r[b])]
    metrics={"tracker":[float(r["tracker_us"])/1000 for r in frames],
             "source_to_callback":diff("origin","callback"),
             "callback_cpu":diff("callback","returned"),
             "callback_to_gpu_end":diff("callback","completed"),
             "source_to_gpu_end":diff("origin","completed"),
             "callback_to_present":diff("callback","present"),
             "source_to_present":diff("origin","present"),
             "gpu_blit":[float(r["gpu_s"])*1000 for r in frames if float(r["completed"])]}
    for phase in ("tracking","uncertain","searching"):
        metrics["tracker_out_"+phase]=[float(r["tracker_us"])/1000 for r in frames if r["phase"]==phase]
    return [dict(speed=speed,metric_ms=key,**dist(a)) for key,a in metrics.items() if a]


def main(out,folders):
    out.mkdir(parents=True,exist_ok=False)
    runs=[]
    groups={}
    for folder in folders:
        raw=out/folder.name
        raw.mkdir()
        for name in ("run.csv","gpu.csv","frames.csv","reference.csv"):
            if (folder/name).exists():
                shutil.copyfile(folder/name,raw/name)
        r,=table(raw/"run.csv")
        mode,speed=r["mode"],r["speed"]
        frames=table(raw/"frames.csv")
        check(frames)
        if mode=="validate":
            validate(raw,frames,out)
            continue
        assert mode in ("baseline","bench")
        gpu=[float(q["device_pct"]) for q in table(raw/"gpu.csv")]
        assert len(gpu)==80 and min(gpu)>=0
        count=int(r["vis"])
        span=float(r["seconds"])
        counts=dict(callbacks=len(frames),queued=sum(int(f["queued"]) for f in frames),
                    completed=sum(float(f["completed"])>0 for f in frames),
                    handlers=sum(float(f["handler"])>0 for f in frames),
                    confirmed=sum(float(f["present"])>0 for f in frames),
                    distinct=len({float(f["present"]) for f in frames if float(f["present"])>0}))
        if mode=="bench":
            groups.setdefault(speed,[]).extend(frames)
        runs.append(dict(run=folder.name,speed=speed,mode=mode,seconds=span,
                         vi_s=count/span,cpu_pct=100*float(r["cpu_seconds"])/span,
                         device_gpu_pct=mean(gpu),peak_MiB=int(r["peak_rss"])/2**20,
                         invalid=r["bad"],missing_vi=count-len(frames) if mode=="bench" else "",
                         missing_id=sum(int(b["fid"])-int(a["fid"])-1 for a,b in zip(frames,frames[1:])),
                         **counts))
    if not runs:
        return
    save(out/"runs.csv",runs)
    stats=[]
    for speed in sorted(groups):
        for mode in ("baseline","bench"):
            selected=[r for r in runs if r["speed"]==speed and r["mode"]==mode]
            if selected:
                stats.append(dict(speed=speed,mode=mode,n=len(selected),
                                  **{key:round(mean(r[key] for r in selected),4)
                                     for key in ("vi_s","cpu_pct","device_gpu_pct","peak_MiB")},
                                  **{key:sum(r[key] for r in selected)
                                     for key in ("callbacks","queued","completed","handlers","confirmed","distinct")}))
    if stats:
        save(out/"summary.csv",stats)
        save(out/"latency.csv",[r for speed,a in groups.items() for r in latency(speed,a)])


if __name__=="__main__":
    main(Path(sys.argv[1]),[Path(a) for a in sys.argv[2:]])
