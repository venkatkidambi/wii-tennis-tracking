"""Post-run scoring only. This file is never imported by the tracker or replay."""
import csv
import hashlib
import math
from pathlib import Path
import statistics as st
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
OUT=HERE/"results"
sys.path.insert(0,str(ROOT/"milestone4"))
from evaluate import read, p95, TOLERANCE


def save(name,rows):
    with (OUT/name).open("w",newline="") as f:
        w=csv.DictWriter(f,rows[0],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def join(k,rows):
    if len(rows)!=155:
        raise ValueError("Wrong clip length")
    if k!="e":
        old=read(ROOT/f"milestone4/results/{k}-scale.csv")
        for r,m in zip(rows,old,strict=True):
            if r["png"]!=m["png"] or any(r["dic_"+key]!=m[key] for key in ("u","v","status")):
                raise ValueError("M4 output changed")
    if k!="d":
        folder=HERE/"rally-e" if k=="e" else ROOT/f"milestone3/rally-{k}"
        truth=[t for t in read(folder/"projected.csv") if t["released"]==t["in_frustum"]=="1"]
        if [r["png"] for r in rows]!=[Path(t["png"]).name for t in truth]:
            raise ValueError("Unexpected evaluation frames")
    for i,r in enumerate(rows):
        if int(r["index"])!=i or (r["dic_status"]=="seed")!=(i==0):
            raise ValueError("Unexpected initialization")
        ref=None if k=="d" else truth[i]
        if ref and (ref["frame_id"]!=r["frame_id"] or
                    int(ref["xfb_ticks"])!=int(Path(r["png"]).stem.split("-")[1])):
            raise ValueError("Frame identity mismatch")
        if r["dic_u"]:
            if r["fallback"]!="off" or (r["dic_u"],r["dic_v"])!=(r["u"],r["v"]):
                raise ValueError("Changed accepted estimate")
        elif (r["fallback"]=="color")!=bool(r["u"]):
            raise ValueError("Invalid recovery")
        r.update(ref_u=ref["u"] if ref else "",ref_v=ref["v"] if ref else "")
        for prefix in ("dic_",""):
            verdict="seed" if not i else "unscored"
            err=""
            if i and ref:
                verdict="rejected"
                if r[prefix+"u"]:
                    err=math.hypot(*(float(r[prefix+v])-float(ref[v]) for v in ("u","v")))
                    verdict="pass" if err<=TOLERANCE else "outlier"
            r[prefix+"error_px"]=err
            r[prefix+"evaluation"]=verdict


def summary(label,method,rows):
    p="dic_" if method=="dic" else ""
    n=len(rows)
    values=[r[p+"error_px"] for r in rows if r[p+"error_px"]!=""]
    accepted=sum(bool(r[p+"u"]) for r in rows)
    bad=sum(r[p+"evaluation"]=="outlier" for r in rows)
    return dict(rally=label,method=method,frames=n,accepted=accepted,rejections=n-accepted,
                coverage_pct=100*accepted/n if n else "",outliers=bad if label!="d" else "",
                passed=accepted-bad if label!="d" else "",
                failure_pct=100*(n-accepted+bad)/n if label!="d" and n else "",
                mean_px=st.mean(values) if values else "",
                rms_px=math.sqrt(st.mean(x*x for x in values)) if values else "",
                p95_px=p95(values) if values else "",max_px=max(values,default=""))


def timing(label,rows):
    def values(key,seq=rows):
        return [float(r[key]) for r in seq]
    rejects=[r for r in rows if not r["dic_u"]]
    attempts=values("extra_us",rejects)
    baseline=st.mean(values("dic_us"))
    total=st.mean(values("total_us"))
    return dict(rally=label,frames=len(rows),rejections=len(rejects),
                standalone_mean_us=st.mean(values("standalone_us")),
                paired_dic_mean_us=baseline,paired_dic_p95_us=p95(values("dic_us")),
                combined_mean_us=total,combined_p95_us=p95(values("total_us")),
                paired_delta_us=total-baseline,paired_delta_pct=100*(total/baseline-1),
                dispatch_mean_us=st.mean(values("extra_us")),
                reject_mean_us=st.mean(attempts) if attempts else "",
                reject_p95_us=p95(attempts) if attempts else "",
                reject_max_us=max(attempts,default=""))


def gaps(k,rows):
    i=0
    while i<len(rows):
        if rows[i]["dic_u"]:
            i+=1
            continue
        first=i
        while i<len(rows) and not rows[i]["dic_u"]:
            i+=1
        chunk=rows[first:i]
        def delay(prefix):
            if k=="d":
                return ""
            return next((j for j,r in enumerate(rows[first:]) if r[prefix+"evaluation"]=="pass"),"")
        yield dict(rally=k,first=chunk[0]["frame_id"],last=chunk[-1]["frame_id"],
                   length=len(chunk),emitted=sum(bool(r["u"]) for r in chunk),
                   correct=sum(r["evaluation"]=="pass" for r in chunk) if k!="d" else "",
                   false=sum(r["evaluation"]=="outlier" for r in chunk) if k!="d" else "",
                   dic_delay_frames=delay("dic_"),combined_delay_frames=delay(""))


def audit(rows):
    """Reconstruct the pre-detection motion estimate from logged M4 coordinates only."""
    for r in rows:
        if r["index"]=="0":
            x,y=float(r["dic_u"]),float(r["dic_v"])
            vx=vy=0.
            age=0
            continue
        age+=1
        if r["dic_u"]:
            u,v=float(r["dic_u"]),float(r["dic_v"])
            a=.74 if age==1 else .85
            vx+=a*((u-x)/age-vx)
            vy+=a*((v-y)/age-vy)
            x,y,age=u,v,0
            continue
        px,py=x+age*vx,y+age*vy
        error=math.hypot(px-float(r["ref_u"]),py-float(r["ref_v"])) if r["ref_u"] else ""
        yield dict(rally=r["rally"],frame_id=r["frame_id"],age=age,pred_u=px,pred_v=py,
                   pred_error_px=error,fallback=r["fallback"],output_error_px=r["error_px"])


if __name__=="__main__":
    for entry in (OUT/"tracks.sha256").read_text().splitlines():
        expected,name=entry.split()
        if hashlib.sha256((OUT/name).read_bytes()).hexdigest()!=expected:
            raise ValueError("Prediction digest mismatch")
    frames=read(OUT/"tracks.csv")
    intervals,stats,costs=[],[],[]
    for k in "abcde":
        clip=[r for r in frames if r["rally"]==k]
        join(k,clip)
        intervals.extend(gaps(k,clip[1:]))
    for label in ("a","b","c","abc","d","e"):
        rows=[r for r in frames if r["rally"] in label and r["index"]!="0"]
        rejects=[r for r in rows if not r["dic_u"]]
        stats.extend([summary(label,"dic",rows),summary(label,"combined",rows),
                      summary(label,"on_reject",rejects)])
        costs.append(timing(label,rows))
    save("frames.csv",frames)
    save("rejections.csv",[r for r in frames if not r["dic_u"]])
    save("accuracy.csv",stats)
    save("intervals.csv",intervals)
    save("timing.csv",costs)
    save("motion-audit.csv",list(audit(frames)))
    print("Verified M4 match and post-run scoring",len(frames),"rows")
