"""Post-hoc strategy and event comparisons. Tracker binaries never read this module."""
from collections import defaultdict
import math
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from labels import OUT, frozen, table, save
sys.path.insert(0,str(OUT.parents[1]/"milestone4"))
from evaluate import p95, TOLERANCE


def metrics(group,method,rows):
    est=[r for r in rows if r["u"]]
    errors=[r["error_px"] for r in est]
    n=len(rows)
    ok=sum(x<=TOLERANCE for x in errors)
    return dict(group=group,method=method,frames=n,success=ok,success_pct=100*ok/n,
                accepted=len(est),accepted_pct=100*len(est)/n,abstained=n-len(est),
                measured=sum(r["source"]=="measured" for r in est),
                added=sum(r["source"]!="measured" for r in est),
                false_outputs=len(est)-ok,
                false_added=sum(r["source"]!="measured" and r["evaluation"]=="outlier" for r in est),
                mean_px=st.mean(errors) if errors else "",
                rms_px=math.sqrt(st.mean(x*x for x in errors)) if errors else "",
                p95_px=p95(errors) if errors else "",max_px=max(errors,default=""))


def timings(method,rows,resources):
    us=[float(r["us"]) for r in rows]
    active=[float(r["us"]) for r in rows if r["dic_status"]!="lost"]
    misses=[float(r["us"]) for r in rows if r["dic_status"] not in ("ok","recovered","lost")]
    rec=[r for r in resources if r["method"]==method]
    return dict(method=method,updates=len(us),mean_us=st.mean(us),p95_us=p95(us),
                attempted=len(active),active_mean_us=st.mean(active),active_p95_us=p95(active),
                rejected_active_mean_us=st.mean(misses),peak_rss_mib=max(int(r["rss_bytes"]) for r in rec)/2**20,
                rgb_bytes=rec[0]["buffer_bytes"],work_bytes=rec[0]["work_bytes"])


def gaps(point,method,rows):
    # Use identical DIC rejection episodes, even when a strategy never abstains.
    i=0
    while i<len(rows):
        if not rows[i]["age"]:
            i+=1
            continue
        a=i
        while i<len(rows) and rows[i]["age"]:
            i+=1
        b=i-1
        start=next((j for j in range(a,i) if rows[j]["phase"]=="target"),None)
        if start is None:
            continue
        hit=next((j for j in range(start,len(rows)) if rows[j]["evaluation"]=="pass"),None)
        yield dict(point=point,method=method,first=rows[start]["frame_id"],last=rows[b]["frame_id"],
                   duration=i-start,delay_frames=hit-start if hit is not None else "",
                   censored=int(hit is None),observed_frames=len(rows)-start,
                   filled=sum(r["evaluation"]=="pass" for r in rows[start:i]),
                   false=sum(r["evaluation"]=="outlier" for r in rows[start:i]))


def main():
    frozen()
    refs=table(OUT/"labels.csv")
    tracks=table(OUT/"tracks.csv")
    resources=table(OUT/"resources.csv")
    methods=("dic","blend","motion","verified")
    if len(tracks)!=4*len(refs):
        raise ValueError("Prediction length mismatch")
    grouped=defaultdict(list)
    sequences=defaultdict(list)
    combined=[]
    times=[]
    for method in methods:
        raw=[r for r in tracks if r["method"]==method]
        age=0
        for r,t in zip(raw,refs,strict=True):
            if any(r[k]!=t[k] for k in ("point","png","frame_id","index")):
                raise ValueError("Frame mismatch")
            age=0 if r["dic_status"] in ("seed","ok","recovered") else age+1
            verdict=t["phase"]
            error=""
            if verdict=="target":
                verdict="rejected"
                if r["u"]:
                    error=math.hypot(*(float(r[k])-float(t["ref_"+k]) for k in ("u","v")))
                    verdict="pass" if error<=TOLERANCE else "outlier"
            elif verdict=="held" and r["u"]:
                verdict="absent_output"
            i=int(t["index"])
            point=t["point"]
            info=dict(**r,**{k:t[k] for k in ("side","stage","event","window","phase","extended","ref_u","ref_v")},
                      age=age,error_px=error,evaluation=verdict)
            combined.append(info)
            sequences[point,method].append(info)
            if t["phase"]!="target":
                continue
            groups=["all",point,t["side"],t["stage"]]
            if age:
                groups.append("dic_rejections")
            if t["window"]:
                groups.append("near_"+t["window"])
            if t["extended"]=="1":
                groups.append("extended")
            if i in (8,9,10):
                groups.append("server_overlay")
            if t["stage"]=="result" and (i==0 or sequences[point,method][i-2]["stage"]!="result"):
                groups.append("first_two_arrow")
            if t["stage"]=="flight" and t["window"] not in ("serve","return","volley","wall","bounce"):
                groups.append("other_flight")
            for g in groups:
                grouped[g,method].append(info)
        times.append(timings(method,[r for r in raw if r["index"]!="0"],resources))
    stats=[metrics(g,m,rows) for (g,m),rows in grouped.items()]
    # Same ungated candidates restricted to the M6 horizon, with no visual gate.
    capped=[dict(r,u="",v="",error_px="",source="abstain",evaluation="rejected") if r["age"]>2 else r
            for r in grouped["all","motion"]]
    stats.append(metrics("all","motion_2_only",capped))
    episodes=[gap for (point,m),rows in sequences.items() for gap in gaps(point,m,rows)]
    delay=[]
    for m in methods:
        selected=[r for r in episodes if r["method"]==m]
        v=[r["delay_frames"] for r in selected if not r["censored"]]
        delay.append(dict(method=m,episodes=len(selected),immediate=v.count(0),censored=len(selected)-len(v),
                          mean_resolved=st.mean(v),median_resolved=st.median(v),p95_resolved=p95(v),
                          absent_outputs=sum(r["evaluation"]=="absent_output" for r in combined if r["method"]==m)))
    save(OUT/"frames.csv",combined)
    save(OUT/"summary.csv",[r for r in stats if r["group"]=="all"])
    save(OUT/"breakdown.csv",stats)
    save(OUT/"timing.csv",times)
    save(OUT/"gaps.csv",episodes)
    save(OUT/"recovery.csv",delay)
    save(OUT/"wrong-measurements.csv",[r for r in combined if r["method"]=="dic" and r["evaluation"]=="outlier"],
         combined[0].keys())


if __name__=="__main__":
    main()
